"""Orquesta la orientación, sin depender del canal (web o WhatsApp).

El relato solo existe durante `iniciar`: no se guarda en el estado ni en logs.
"""
import logging
from dataclasses import dataclass, field

from core import defensa, divipola, interprete, monto, privacidad, redactor, rutas, validador, verificador
from core.interprete import Clasificacion
from core.llm import ErrorLLM
from core.texto import normalizar

log = logging.getLogger(__name__)

MAX_PREGUNTAS = 2
MAX_SIN_IA = 4  # sin relato hay que preguntar más
AUTOLESION = "autolesion"  # la persona habla de hacerse daño: no se muestra ninguna ruta
PERSONA = "persona"  # respuesta «Hablar con alguien», disponible en todas las preguntas
NO_SABE = {"no se", "no lo se", "ni idea", rutas.DESCONOCIDO, ""}
MENSAJES_REMISION = {
    "sin_categoria": "Tu caso no encaja con claridad en los que sabemos orientar.",
    "datos_insuficientes": "Nos falta información para decirte con seguridad a dónde ir.",
    "varias_rutas": "Hay más de una autoridad posible para tu caso.",
    "riesgo": "Por lo que cuentas puede haber peligro. No busques a la otra persona por tu cuenta.",
    PERSONA: "Está bien.",
    "error_tecnico": "Tuvimos un problema técnico y no pudimos analizar tu caso.",
}


OPCIONAL = "🔒 Esta pregunta es opcional. Si prefieres no decirlo, elige «No sé»."
TEMA_SIN_RUTA = (
    "Todavía no tenemos una ruta completa para este tema. Esto te sirve para empezar, pero "
    "confirma tu caso con una persona."
)


def tema(r: "Resultado") -> dict | None:
    """Orientación breve cuando el problema es claro pero la tabla no lo cubre."""
    if r.motivo != "sin_categoria" or r.clasificacion is None:
        return None
    t = rutas.tema(r.clasificacion.tema)
    # Con señales de peligro no se propone un paso que exija hablar con la otra persona.
    return {**t, "primer_paso": ""} if t and r.riesgo and t["evitar_con_riesgo"] else t


def guia(r: "Resultado") -> dict | None:
    """Guía en lenguaje claro de los abogados: qué decir, qué llevar y para qué sirve cada papel.

    Acompaña a la ruta, nunca la cambia. Con peligro no propone escribirle a la otra persona.
    """
    c = r.clasificacion
    if r.tipo == "ruta":
        clave = f"ruta:{r.fila['id']}"
    elif c is None or r.tipo != "remision":
        return None
    elif tema(r):
        clave = f"tema:{c.tema}"
    elif r.motivo == "riesgo":
        clave = f"riesgo:{c.categoria}"
    elif r.motivo == "datos_insuficientes":
        clave = f"remision:{c.categoria}"
    else:
        return None
    g = rutas.cargar("guias").get(clave)
    if g and r.riesgo and (g["a_la_otra_persona"] or c.solo_corte):
        return {**g, "frase": "" if g["a_la_otra_persona"] else g["frase"], "entender": ""}
    return g


def abogado(fila: dict, texto: str, g: dict | None) -> str:
    """Si depende del valor del caso, manda la cuenta del código; si no, primero la guía."""
    if not g or fila.get("abogado_por_monto") or texto.startswith("No necesitas"):
        return texto
    return f"{g['abogado']} {texto}"


def mensaje_remision(motivo: str) -> str:
    adivinar = "" if motivo in ("riesgo", PERSONA) else " Preferimos no adivinar."
    return f"{MENSAJES_REMISION[motivo]}{adivinar} Aquí te pueden ayudar:"


@dataclass
class Pregunta:
    clave: str
    texto: str
    opciones: dict[str, str]  # valor -> etiqueta; vacío si la respuesta es libre
    ayuda: str = ""


@dataclass
class Resultado:
    tipo: str  # "pregunta" | "ruta" | "remision"
    riesgo: bool
    clasificacion: Clasificacion | None = None
    preguntadas: list[str] = field(default_factory=list)
    pregunta: Pregunta | None = None
    fila: dict | None = None
    explicacion: dict[str, str] | None = None  # None: se muestra la fila tal cual
    motivo: str | None = None
    # Por qué no hay explicación: redactor_error, validador, verificador o verificador_error.
    rechazo: str | None = None


def iniciar(relato: str, *, seleccion: str = "") -> Resultado:
    recibida = seleccion or defensa.detectar(relato)
    alerta = interprete.hay_alerta(relato)
    try:
        c = interprete.interpretar(privacidad.limpiar(relato))
    except ErrorLLM as e:
        log.warning("Intérprete no disponible: %s", e)
        motivo = AUTOLESION if interprete.dice_autolesion(relato) else "error_tecnico"
        if recibida and motivo != AUTOLESION:
            return recibir(recibida, alerta)
        return Resultado("remision", riesgo=alerta, motivo=motivo)
    c.autolesion = c.autolesion or interprete.dice_autolesion(relato)
    if divipola.codigo_municipio(c.datos.get("municipio")) == divipola.BOGOTA:
        if localidad := divipola.localidad_en(relato):
            c.datos["localidad"] = localidad  # para elegir la sede más cercana
    proteccion = rutas.de_proteccion(c.datos) is not None
    # Aprobado por los abogados: si el dueño cortó el agua o la luz y no hay otra señal de peligro,
    # se muestran los contactos de emergencia y también la ruta.
    c.solo_corte = (
        alerta and not (c.riesgo or proteccion or c.autolesion)
        and not interprete.hay_alerta(relato, sin=(interprete.CORTES,))
    )
    c.riesgo = c.riesgo or alerta or proteccion or c.autolesion
    if proteccion or interprete.hay_alerta(relato, sin=(interprete.ACCIDENTES,)):
        c.solo_accidente = False
    if not (proteccion or c.autolesion):
        clave = seleccion or defensa.detectar(relato, seguro=True) or c.recepcion
        if clave in defensa.opciones():
            return recibir(clave, c.riesgo, c.datos)
    return _avanzar(c, [])


def recibir(clave: str, riesgo: bool = False, datos: dict | None = None) -> Resultado:
    """La remisión no hereda la categoría, los pasos ni los documentos del reclamante."""
    if clave not in defensa.opciones():
        raise ValueError("Opción desconocida")
    lugar = {k: v for k, v in (datos or {}).items() if k in ("municipio", "localidad")}
    c = Clasificacion(interprete.NO_SE, rutas.NINGUNA, "alta", riesgo, lugar, recepcion=clave)
    return Resultado("remision", riesgo, c, motivo=clave)


def sin_ia() -> Resultado:
    """La persona elige su problema de una lista. No hay relato y no se llama al LLM."""
    datos = {k: rutas.DESCONOCIDO for k in [*rutas.valores_de_condiciones(), "municipio", "monto"]}
    c = Clasificacion(interprete.NO_SE, rutas.NINGUNA, "alta", False, datos, sin_ia=True)
    textos = rutas.cargar("botones")
    opciones = {
        "peligro": textos["peligro"],
        **{k: textos["categorias"].get(k, k.replace("_", " ").capitalize()) for k in rutas.categorias()},
        **defensa.opciones(),
        "otro": textos["otro"], PERSONA: "Hablar con alguien",
    }
    return Resultado("pregunta", False, c, pregunta=Pregunta("categoria", textos["pregunta"], opciones))


def _elegir(c: Clasificacion, clave: str, valor: str) -> Resultado:
    """Respuestas de la lista: categoría o tema."""
    if clave == "categoria" and valor in defensa.opciones():
        return recibir(valor)
    if clave == "tema":
        c.tema = valor
        return _avanzar(c, [])
    if valor == "peligro":
        c.riesgo = True
        return Resultado("remision", True, c, motivo="riesgo")
    if valor == "otro":
        textos = rutas.cargar("botones")
        temas = {k: t["nombre"] for k, t in rutas.cargar("temas").items()}
        opciones = {**temas, rutas.NINGUNO: textos["ninguno"], PERSONA: "Hablar con alguien"}
        return Resultado("pregunta", False, c, pregunta=Pregunta("tema", textos["pregunta_tema"], opciones))
    c.categoria = valor
    c.riesgo = all(f.get("activa_con") for f in rutas.rutas() if f["categoria"] == valor)
    return _avanzar(c, [])


def responder(anterior: Resultado, valor: str) -> Resultado:
    """Continúa el flujo con la respuesta a la pregunta de `anterior`."""
    c, clave = anterior.clasificacion, anterior.pregunta.clave
    respuesta = normalizar(valor).strip(" .!")
    if respuesta in (PERSONA, "hablar con alguien"):
        return Resultado("remision", c.riesgo, c, anterior.preguntadas, motivo=PERSONA)
    if clave in ("categoria", "tema"):
        return _elegir(c, clave, valor)
    config = rutas.cargar("preguntas").get(clave, {})
    if clave == "subcategoria":
        c.subcategoria = valor
    elif config.get("tipo") == "monto" and respuesta not in NO_SABE:
        if monto.leer(valor) is None and clave not in anterior.preguntadas:
            otra = Pregunta(clave, config["repetir"], {})  # no se entendió: una oportunidad más
            return Resultado("pregunta", c.riesgo, c, [*anterior.preguntadas, clave], pregunta=otra)
        c.datos = monto.completar({**c.datos, "monto": valor.strip()})
    elif not anterior.pregunta.opciones and respuesta in NO_SABE:
        c.datos[clave] = rutas.DESCONOCIDO
    else:
        c.datos[clave] = valor.strip() or rutas.DESCONOCIDO
    return _avanzar(c, [*anterior.preguntadas, clave])


def _avanzar(c: Clasificacion, preguntadas: list[str]) -> Resultado:
    def remitir(motivo: str) -> Resultado:
        return Resultado("remision", c.riesgo, c, preguntadas, motivo=motivo)

    def mostrar(fila: dict) -> Resultado:
        fila = sin_topes(rutas.tras_intento(fila, c.datos), c.datos)
        explicacion, rechazo = (None, "sin_ia") if c.sin_ia else _explicar(fila)
        return Resultado(
            "ruta", c.riesgo, c, preguntadas,
            fila=fila, explicacion=explicacion, rechazo=rechazo,
        )

    # La protección va primero, sin importar el conflicto que cuente la persona.
    if proteccion := rutas.de_proteccion(c.datos):
        return mostrar(proteccion)

    if c.autolesion:
        return remitir(AUTOLESION)

    if c.categoria == interprete.NO_SE or c.confianza == "baja":
        return remitir("sin_categoria")

    # En un accidente (p. ej. una mordida) sí se puede buscar un acuerdo con la otra persona.
    peligro = c.riesgo and not c.solo_accidente
    if peligro and not any(
        rutas.apta_con_riesgo(f, c.solo_corte)
        for f in rutas.rutas()
        if (f["categoria"], f["subcategoria"]) == (c.categoria, c.subcategoria)
    ):
        return remitir("riesgo")

    b = rutas.buscar(c.categoria, c.subcategoria, c.datos)
    if b.fila:
        if peligro and not rutas.apta_con_riesgo(b.fila, c.solo_corte):
            return remitir("riesgo")
        return mostrar(b.fila)
    if b.falta and b.falta not in preguntadas and len(preguntadas) < (MAX_SIN_IA if c.sin_ia else MAX_PREGUNTAS):
        return Resultado(
            "pregunta", c.riesgo, c, preguntadas, pregunta=_pregunta(b.falta, c.categoria, c.sin_ia)
        )
    return remitir(b.motivo)


def _pregunta(clave: str, categoria: str, con_ejemplos: bool = False) -> Pregunta:
    """`con_ejemplos`: sin IA la persona elige entre frases de la calle, no descripciones técnicas."""
    config = rutas.cargar("preguntas").get(clave, {})
    texto = config.get("pregunta", f"Cuéntanos un dato más: {clave.replace('_', ' ')}")
    if clave == "subcategoria":
        opciones: dict[str, str] = {}
        for f in rutas.rutas():
            if f["categoria"] == categoria:
                texto_opcion = f["ejemplos"][0] if con_ejemplos and f["ejemplos"] else f["descripcion_corta"]
                opciones.setdefault(f["subcategoria"], monto.sin_topes(texto_opcion))
        opciones[rutas.NINGUNA] = "Ninguna de estas"
    elif clave == "municipio" or config.get("tipo") == "monto":
        opciones = {}
    else:
        etiquetas = config.get("opciones", {})
        valores = rutas.valores_de_condiciones()[clave]
        # Primero en el orden de preguntas.json («Sí» antes que «No»).
        opciones = {v: t for v, t in etiquetas.items() if v in valores}
        for v in valores:
            opciones.setdefault(v, v.replace("_", " ").capitalize())
        opciones[rutas.DESCONOCIDO] = "No sé"
    if opciones:
        opciones[PERSONA] = "Hablar con alguien"
    return Pregunta(clave, texto, opciones, config.get("ayuda", ""))


def sin_topes(fila: dict, datos: dict[str, str]) -> dict:
    """La persona no ve topes, ni en salarios ni en pesos."""
    salarios = monto.en_salarios(datos)
    campos = ("descripcion_corta", "requisito_previo", "si_falla", "canal_alternativo", "alcance")
    return {**fila, **{k: monto.sin_topes(fila[k], salarios) for k in campos if fila.get(k)}}


def _explicar(fila: dict) -> tuple[dict[str, str] | None, str | None]:
    """Devuelve (explicación, rechazo). Si algo no cuadra, se muestra la fila sin redacción."""
    try:
        explicacion = redactor.redactar(fila)
    except ErrorLLM as e:
        log.warning("Redactor no disponible: %s", e)
        return None, "redactor_error"
    if not validador.es_valida(explicacion, fila):
        log.warning("El validador rechazó la explicación de %s", fila["id"])
        return None, "validador"
    try:
        consistente, motivo = verificador.verificar(explicacion, fila)
    except ErrorLLM as e:
        log.warning("Verificador no disponible: %s", e)
        return None, "verificador_error"
    if not consistente:
        log.warning("El verificador rechazó la explicación de %s: %s", fila["id"], motivo)
        return None, "verificador"
    return explicacion, None
