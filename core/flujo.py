"""Orquesta la orientación, sin depender del canal (web o WhatsApp).

El relato solo existe durante `iniciar`: no se guarda en el estado ni en logs.
"""
import logging
from dataclasses import dataclass, field

from core import interprete, redactor, rutas, validador, verificador
from core.interprete import Clasificacion
from core.llm import ErrorLLM

log = logging.getLogger(__name__)

MAX_PREGUNTAS = 2
MENSAJES_REMISION = {
    "sin_categoria": "Tu caso no encaja con claridad en los que sabemos orientar.",
    "datos_insuficientes": "Nos falta información para decirte con seguridad a dónde ir.",
    "varias_rutas": "Hay más de una autoridad posible para tu caso.",
    "error_tecnico": "Tuvimos un problema técnico y no pudimos analizar tu caso.",
}


@dataclass
class Pregunta:
    clave: str
    texto: str
    opciones: dict[str, str]  # valor -> etiqueta; vacío si la respuesta es libre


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


def iniciar(relato: str) -> Resultado:
    alerta = interprete.hay_alerta(relato)
    try:
        c = interprete.interpretar(relato)
    except ErrorLLM as e:
        log.warning("Intérprete no disponible: %s", e)
        return Resultado("remision", riesgo=alerta, motivo="error_tecnico")
    c.riesgo = c.riesgo or alerta
    return _avanzar(c, [])


def responder(anterior: Resultado, valor: str) -> Resultado:
    """Continúa el flujo con la respuesta a la pregunta de `anterior`."""
    c, clave = anterior.clasificacion, anterior.pregunta.clave
    if clave == "subcategoria":
        c.subcategoria = valor
    else:
        c.datos[clave] = valor.strip() or rutas.DESCONOCIDO
    return _avanzar(c, [*anterior.preguntadas, clave])


def _avanzar(c: Clasificacion, preguntadas: list[str]) -> Resultado:
    def remitir(motivo: str) -> Resultado:
        return Resultado("remision", c.riesgo, c, preguntadas, motivo=motivo)

    if c.categoria == interprete.NO_SE or c.confianza == "baja":
        return remitir("sin_categoria")

    b = rutas.buscar(c.categoria, c.subcategoria, c.datos)
    if b.fila:
        explicacion, rechazo = _explicar(b.fila)
        return Resultado(
            "ruta", c.riesgo, c, preguntadas,
            fila=b.fila, explicacion=explicacion, rechazo=rechazo,
        )
    if b.falta and b.falta not in preguntadas and len(preguntadas) < MAX_PREGUNTAS:
        return Resultado(
            "pregunta", c.riesgo, c, preguntadas, pregunta=_pregunta(b.falta, c.categoria)
        )
    return remitir(b.motivo)


def _pregunta(clave: str, categoria: str) -> Pregunta:
    config = rutas.cargar("preguntas").get(clave, {})
    texto = config.get("pregunta", f"Cuéntanos un dato más: {clave.replace('_', ' ')}")
    if clave == "subcategoria":
        opciones: dict[str, str] = {}
        for f in rutas.rutas():
            if f["categoria"] == categoria:
                opciones.setdefault(f["subcategoria"], f["descripcion_corta"])
        opciones[rutas.NINGUNA] = "Ninguna de estas"
    elif clave == "municipio":
        opciones = {}
    else:
        etiquetas = config.get("opciones", {})
        valores = rutas.valores_de_condiciones()[clave]
        # Primero en el orden de preguntas.json («Sí» antes que «No»).
        opciones = {v: t for v, t in etiquetas.items() if v in valores}
        for v in valores:
            opciones.setdefault(v, v.replace("_", " ").capitalize())
        opciones[rutas.DESCONOCIDO] = "No sé"
    return Pregunta(clave, texto, opciones)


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
