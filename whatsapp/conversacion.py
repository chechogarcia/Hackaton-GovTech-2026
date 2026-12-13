"""Conversación de WhatsApp: mismo flujo de core/, un mensaje a la vez.

El estado dura 1 hora y guarda la clasificación, nunca el relato ni los hechos que van al PDF. Las
preguntas opcionales (documentos, estadísticas y pasaporte) van después de la respuesta.
"""
import re
from dataclasses import asdict

from psycopg.types.json import Json

from core import db, defensa, divipola, documentos, flujo, pasaporte, registro, rutas, ubicacion
from core.flujo import Pregunta, Resultado
from core.interprete import Clasificacion, dice_autolesion, hay_alerta
from core.texto import normalizar
from whatsapp import mensajes

MAX_CARACTERES = 2000
SI = {"si", "acepto", "si acepto"}
NO = {"no", "no acepto", "no gracias"}
SALTAR = NO | {"saltar", "omitir", "no se", "prefiero no decirlo"}
INTRODUCCION = re.compile(r"^((yo|vivo|estoy|soy|en|de|el municipio|la ciudad|municipio|ciudad) )+")
NUMEROS = {"uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}
RELLENO = {"opcion", "numero", "la", "el", "es"}  # «la opción dos», en una nota de voz


# --- Estado ------------------------------------------------------------------------------


def leer(telefono: str) -> dict | None:
    with db.conexion() as c:
        return c.execute(
            "select paso, datos from conversaciones where telefono = %s and expira > now()",
            (telefono,),
        ).fetchone()


def guardar(telefono: str, paso: str, datos: dict | None = None) -> None:
    with db.conexion() as c:
        c.execute("delete from conversaciones where expira <= now()")
        c.execute(
            """insert into conversaciones (telefono, paso, datos, expira)
               values (%s, %s, %s, now() + interval '1 hour')
               on conflict (telefono) do update set paso = excluded.paso,
                   datos = excluded.datos, expira = excluded.expira""",
            (telefono, paso, Json(datos or {})),
        )


def olvidar(telefono: str) -> None:
    with db.conexion() as c:
        c.execute("delete from conversaciones where telefono = %s", (telefono,))


def _a_datos(r: Resultado) -> dict:
    d = asdict(r)
    d["fila"] = r.fila["id"] if r.fila else None
    return d  # la explicación sale de la fila, no del relato: se usa en el PDF


def _a_resultado(d: dict) -> Resultado:
    fila = next((f for f in rutas.rutas() if f["id"] == d["fila"]), None)
    if fila:
        datos = d["clasificacion"]["datos"]
        proteccion = rutas.de_proteccion(datos)  # puede traer otra ruta que se activa a la vez
        fila = proteccion if proteccion and proteccion["id"] == fila["id"] else fila
        fila = flujo.sin_topes(rutas.tras_intento(fila, datos), datos)
    return Resultado(
        **{
            **d,
            "clasificacion": Clasificacion(**d["clasificacion"]) if d["clasificacion"] else None,
            "pregunta": Pregunta(**d["pregunta"]) if d["pregunta"] else None,
            "fila": fila,
        }
    )


# --- Conversación ------------------------------------------------------------------------


def _repetir(texto: str, respuesta: str) -> list[str]:
    """La persona no respondió lo esperado: si contó un peligro, los contactos van primero."""
    return [*([mensajes.ayuda_urgente(texto)] if hay_alerta(texto) else []), respuesta]


def acepto_aviso(telefono: str) -> bool:
    estado = leer(telefono)
    return estado is not None and estado["paso"] != "aviso"


def _numero(orden: str) -> int | None:
    """El número que eligió la persona, escrito o dicho. Solo si no dijo nada más."""
    palabras = [p for p in orden.split() if p not in RELLENO]
    if len(palabras) != 1:
        return None
    return int(palabras[0]) if palabras[0].isdecimal() else NUMEROS.get(palabras[0])


def atender(telefono: str, texto: str) -> list[str]:
    """Procesa un mensaje y devuelve las respuestas, en orden."""
    texto = texto.strip()
    orden = " ".join("".join(c if c.isalnum() else " " for c in normalizar(texto)).split())
    estado = leer(telefono)

    if estado is None:
        guardar(telefono, "aviso")
        # Las frases de alerta se buscan por código: se puede ayudar antes del consentimiento.
        return _repetir(texto, mensajes.aviso())
    paso, datos = estado["paso"], estado["datos"]

    if paso == "aviso":
        if orden in SI:
            guardar(telefono, "relato")
            return [mensajes.pedir_relato()]
        if orden in NO:
            olvidar(telefono)
            return [mensajes.ADIOS]
        if not texto:  # una nota de voz: todavía no se puede escuchar
            return [mensajes.AUDIO_SIN_ACEPTAR]
        return _repetir(
            texto, "Para empezar necesito que aceptes el aviso. " + mensajes.NO_ENTENDI
        )

    if orden in ("nuevo", "empezar", "volver a empezar"):
        guardar(telefono, "relato")
        return [mensajes.pedir_relato()]
    if orden in ("borrar", "borrar mi pasaporte") and pasaporte.buscar(telefono):
        guardar(telefono, "borrar")
        return [mensajes.BORRAR]
    return _PASOS[paso](telefono, texto, orden, datos)


def _relato(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    if len(texto.split()) < 3 and not defensa.detectar(texto):
        return ["Cuéntame un poco más para poder orientarte."]
    return _mostrar(telefono, flujo.iniciar(texto[:MAX_CARACTERES]), primera=True)


def _pregunta(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    anterior = _a_resultado(datos)
    opciones = anterior.pregunta.opciones
    valor = texto[:60]
    if opciones:
        valores = list(opciones)
        etiquetas = {normalizar(e): v for v, e in opciones.items()}
        numero = _numero(orden)
        if numero and 1 <= numero <= len(valores):
            valor = valores[numero - 1]
        elif orden in etiquetas:
            valor = etiquetas[orden]
        else:
            return _repetir(texto, f"Responde con un número del 1 al {len(valores)}.")
    alerta = [mensajes.ayuda_urgente(texto)] if not opciones and hay_alerta(texto) else []
    return [*alerta, *_mostrar(telefono, flujo.responder(anterior, valor))]


def _mostrar(telefono: str, r: Resultado, primera: bool = False) -> list[str]:
    alerta = [mensajes.emergencia()] if r.riesgo and primera and r.motivo != flujo.AUTOLESION else []
    if alerta and r.clasificacion and r.clasificacion.autolesion:
        alerta = [mensajes.autolesion(), *alerta]
    if r.tipo == "pregunta":
        guardar(telefono, "pregunta", _a_datos(r))
        return [*alerta, mensajes.pregunta(r.pregunta)]
    respuestas = [*alerta, mensajes.resultado(r)]
    if registro.a_fila(r, "whatsapp") is None:  # error técnico o autolesión: no se guarda nada
        guardar(telefono, "relato")
        return [*respuestas, mensajes.OTRA]
    lugar = mensajes.pedir_lugar(r)
    if lugar:
        guardar(telefono, "lugar", _a_datos(r))
        return [*respuestas, lugar]
    return [*respuestas, _opcionales(telefono, r)]


def _opcionales(telefono: str, r: Resultado) -> str:
    """Primera pregunta opcional: los documentos si hay ruta; si no, las estadísticas."""
    con_documentos = documentos.se_puede(r)
    guardar(telefono, "documentos" if con_documentos else "estadisticas", _a_datos(r))
    return mensajes.ofrecer_documentos(r) if con_documentos else mensajes.oferta("estadisticas")


def _donde(texto: str) -> dict[str, str]:
    """Municipio y localidad que dijo la persona: «Bosa», «vivo en Bosa», «en Chía»."""
    lugar = INTRODUCCION.sub("", normalizar(texto.strip(" .,;:!¡¿?\n"))[:80])
    if localidad := divipola.localidad(lugar) or divipola.localidad_en(texto[:200]):
        return {"municipio": "Bogotá", "localidad": localidad}
    codigo = divipola.codigo_municipio(lugar)
    if not codigo:
        return {}
    if codigo == divipola.BOGOTA:
        return {"municipio": "Bogotá"}
    departamento = divipola.departamentos()[codigo[:2]]
    return {"municipio": f"{divipola.municipios()[codigo]} {departamento}"}


def _lugar(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    """Un paso propio: las preguntas opcionales esperan a que la persona diga dónde está."""
    if orden in SALTAR:
        return [_opcionales(telefono, _a_resultado(datos))]
    nuevos = _donde(texto)
    if not nuevos:
        return _repetir(texto, mensajes.LUGAR_DESCONOCIDO)
    r = _a_resultado(datos)
    c = r.clasificacion.datos
    c.update(nuevos)
    sedes = mensajes.sedes(ubicacion.lugar(r.fila), c["municipio"], c)
    falta = mensajes.pedir_lugar(r)  # dijo «Bogotá»: con la localidad se elige mejor
    if falta:
        guardar(telefono, "lugar", _a_datos(r))
    return [x for x in (sedes, falta or _opcionales(telefono, r)) if x]


def _documentos(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    if orden not in SI | NO:
        return _repetir(texto, f"{mensajes.NO_ENTENDI} {mensajes.OTRA}")
    if orden in SI:
        guardar(telefono, "hechos", datos)
        return [rutas.cargar("documentos")["whatsapp"]["hechos"]]
    guardar(telefono, "estadisticas", datos)
    return [mensajes.oferta("estadisticas")]


def _hechos(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    """Lo que escribe la persona va directo al PDF: no se guarda ni pasa por el intérprete."""
    if orden in SI:
        return [rutas.cargar("documentos")["whatsapp"]["hechos"]]
    hechos = "" if orden in SALTAR else texto
    if dice_autolesion(hechos):
        guardar(telefono, "relato")
        return [mensajes.autolesion(), mensajes.OTRA]
    r = _a_resultado(datos)
    alerta = [mensajes.emergencia()] if hechos and hay_alerta(hechos) else []
    r.riesgo = r.riesgo or bool(alerta)
    guardar(telefono, "estadisticas", datos)
    return [*alerta, *mensajes.documentos_pdf(r, hechos), mensajes.oferta("estadisticas")]


def _estadisticas(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    if orden not in SI | NO:
        return _repetir(texto, f"{mensajes.NO_ENTENDI} {mensajes.OTRA}")
    r = _a_resultado(datos)
    if orden in SI:
        registro.guardar(r, "whatsapp")
    existente = pasaporte.buscar(telefono)
    if existente:
        pasaporte.agregar_orientacion(existente, r)
        guardar(telefono, "fin")
        return [f"Guardamos esta orientación en tu pasaporte. {mensajes.OTRA}"]
    guardar(telefono, "pasaporte", datos)
    return [mensajes.oferta("pasaporte")]


def _pasaporte(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    if orden not in SI | NO:
        return _repetir(texto, f"{mensajes.NO_ENTENDI} {mensajes.OTRA}")
    guardar(telefono, "fin")
    if orden in NO:
        return [f"Listo, no guardamos nada más. {mensajes.OTRA}"]
    pasaporte.agregar_orientacion(pasaporte.crear(telefono), _a_resultado(datos))
    return [
        "Creamos tu pasaporte y guardamos esta orientación. Entra a *Mi pasaporte* en nuestra "
        "página con este mismo número.\n\nPara eliminarlo, escribe *BORRAR*. "
        + mensajes.OTRA
    ]


def _borrar(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    if orden not in SI | NO:
        return [mensajes.NO_ENTENDI]
    if orden in NO:
        guardar(telefono, "fin")
        return [f"No borramos nada. {mensajes.OTRA}"]
    existente = pasaporte.buscar(telefono)
    if existente:
        pasaporte.borrar(existente)
    olvidar(telefono)
    return ["Borramos tu pasaporte y todos sus datos."]


def _fin(telefono: str, texto: str, orden: str, datos: dict) -> list[str]:
    return _repetir(texto, mensajes.OTRA)


_PASOS = {
    "relato": _relato,
    "pregunta": _pregunta,
    "lugar": _lugar,
    "documentos": _documentos,
    "hechos": _hechos,
    "estadisticas": _estadisticas,
    "pasaporte": _pasaporte,
    "borrar": _borrar,
    "fin": _fin,
}
