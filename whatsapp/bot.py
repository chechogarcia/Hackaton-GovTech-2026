"""Webhook de Kapso (FastAPI, en Render). Responde de inmediato y procesa en segundo plano.

Local: uvicorn whatsapp.bot:app --port 8000
"""
import hashlib
import hmac
import json
import logging
import re
from collections import OrderedDict, defaultdict
from threading import Lock

from fastapi import BackgroundTasks, FastAPI, Request, Response

from core import config, kapso, rutas, voz
from core.texto import normalizar
from whatsapp import conversacion, mensajes

log = logging.getLogger("whatsapp")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_turnos: defaultdict[str, Lock] = defaultdict(Lock)  # un mensaje a la vez por persona
_vistos: OrderedDict[str, None] = OrderedDict()  # Kapso reintenta: no responder dos veces


@app.api_route("/salud", methods=["GET", "HEAD"])
def salud() -> dict:
    return {"ok": True}


def _firma_valida(cuerpo: bytes, firma: str) -> bool:
    secreto = config.obtener("KAPSO_WEBHOOK_SECRET")
    if not secreto or not firma:
        return False
    calculada = hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(firma.encode(), calculada.encode())


def _repetido(id_mensaje: str) -> bool:
    if id_mensaje in _vistos:
        return True
    _vistos[id_mensaje] = None
    if len(_vistos) > 2000:
        _vistos.popitem(last=False)
    return False


def extraer(evento: dict) -> tuple[str, str, str] | None:
    """(teléfono, texto, id del audio) de un mensaje recibido. Con una imagen, etc., van vacíos."""
    mensaje = evento["message"]
    detalle = mensaje.get("kapso") or {}
    if detalle.get("direction", "inbound") != "inbound" or detalle.get("origin") == "history_sync":
        return None
    conversacion_ = evento.get("conversation") or {}
    numero = re.sub(r"\D", "", str(mensaje.get("from") or conversacion_.get("phone_number") or ""))
    if not numero:
        log.error("Llegó un mensaje sin teléfono")
        return None
    boton = (mensaje.get("interactive") or {}).get("button_reply") or {}
    texto = (mensaje.get("text") or {}).get("body") or boton.get("title") or ""
    if not texto and mensaje.get("type") == "reaction":
        return None
    audio = (mensaje.get("audio") or {}).get("id") or ""
    return f"+{numero}", str(texto), str(audio)


@app.post("/whatsapp")
async def recibir(peticion: Request, tareas: BackgroundTasks) -> Response:
    cuerpo = await peticion.body()
    if not _firma_valida(cuerpo, peticion.headers.get("X-Webhook-Signature", "")):
        return Response(status_code=403)
    try:
        aviso = json.loads(cuerpo)
        tipo = peticion.headers.get("X-Webhook-Event") or aviso.get("type")
        eventos = aviso["data"] if aviso.get("batch") else [aviso]
        for evento in eventos if tipo == "whatsapp.message.received" else []:
            entrada = extraer(evento)
            if entrada and not _repetido(str(evento["message"].get("id"))):
                tareas.add_task(procesar, *entrada)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        log.error("Aviso de Kapso con un formato inesperado (%s)", type(e).__name__)
    return Response(status_code=200)


def escuchar(telefono: str, id_audio: str) -> list[str]:
    """Atiende una nota de voz. Antes de que la persona acepte el aviso, no se descarga."""
    if not voz.disponible():
        return [mensajes.solo_texto()]
    if not conversacion.acepto_aviso(telefono):
        return conversacion.atender(telefono, "")
    try:
        texto = voz.transcribir(kapso.descargar(id_audio), "nota.ogg").rstrip(" .")
    except (kapso.ErrorEnvio, voz.ErrorVoz) as e:
        log.error("No se pudo escuchar una nota de voz: %s", e)
        return [mensajes.NO_SE_OYE]
    if normalizar(texto) in ("", "gracias"):  # lo que Whisper inventa en silencio
        return [mensajes.NO_SE_OYE]
    return conversacion.atender(telefono, texto)


def responder_con_voz(telefono: str, respuestas: list[str]) -> None:
    """El texto ya salió: si el audio falla, la persona no pierde nada."""
    try:
        kapso.enviar_audio(telefono, voz.leer(mensajes.hablado(respuestas)))
    except (kapso.ErrorEnvio, voz.ErrorVoz) as e:
        log.error("No se pudo enviar la respuesta en audio: %s", e)


def enviar_archivo(telefono: str, archivo: mensajes.Archivo) -> None:
    """Si el PDF no sale, se avisa y la conversación sigue."""
    try:
        kapso.enviar_documento(telefono, archivo.pdf, archivo.nombre, str(archivo))
    except kapso.ErrorEnvio as e:
        log.error("No se pudo enviar un documento: %s", e)
        kapso.enviar(telefono, rutas.cargar("documentos")["whatsapp"]["error"])


def procesar(telefono: str, texto: str, id_audio: str = "") -> None:
    """Nunca registra el teléfono ni el contenido del mensaje."""
    with _turnos[telefono]:
        try:
            if id_audio:
                respuestas = escuchar(telefono, id_audio)
            elif texto.strip():
                respuestas = conversacion.atender(telefono, texto)
            else:
                respuestas = [mensajes.solo_texto()]
        except Exception as e:  # noqa: BLE001
            log.error("No se pudo atender un mensaje (%s)", type(e).__name__)
            respuestas = [mensajes.ERROR]
        try:
            for respuesta in respuestas:
                if isinstance(respuesta, mensajes.Archivo):
                    enviar_archivo(telefono, respuesta)
                else:
                    kapso.enviar(telefono, respuesta, mensajes.botones(respuesta))
        except kapso.ErrorEnvio as e:
            log.error("No se pudo enviar una respuesta: %s", e)
            return
        if id_audio and voz.disponible():  # a quien habla se le responde también con voz
            responder_con_voz(telefono, respuestas)


@app.post("/avisos")
def avisos(peticion: Request) -> Response:
    """Avisos diarios de los derechos de petición (vence hoy / ya se venció).

    Lo llama una vez al día el flujo .github/workflows/avisos.yml con la clave AVISOS_SECRET.
    """
    from core import seguimiento  # solo aquí: el webhook no depende de este módulo

    clave = config.obtener("AVISOS_SECRET")
    recibida = peticion.headers.get("Authorization", "").removeprefix("Bearer ")
    if not clave or not hmac.compare_digest(clave, recibida):
        return Response(status_code=403)
    try:
        conteo = seguimiento.enviar_avisos()
    except Exception as e:  # noqa: BLE001
        log.error("No se pudieron enviar los avisos (%s)", type(e).__name__)
        return Response(status_code=500)
    return Response(content=json.dumps(conteo), media_type="application/json")
