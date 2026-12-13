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

from core import config, kapso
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


def extraer(evento: dict) -> tuple[str, str] | None:
    """(teléfono, texto) de un mensaje recibido. El texto va vacío si es audio, imagen, etc."""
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
    return f"+{numero}", str(texto)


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


def procesar(telefono: str, texto: str) -> None:
    """Nunca registra el teléfono ni el contenido del mensaje."""
    with _turnos[telefono]:
        try:
            respuestas = (
                conversacion.atender(telefono, texto) if texto.strip() else [mensajes.SOLO_TEXTO]
            )
        except Exception as e:  # noqa: BLE001
            log.error("No se pudo atender un mensaje (%s)", type(e).__name__)
            respuestas = [mensajes.ERROR]
        try:
            for respuesta in respuestas:
                kapso.enviar(telefono, respuesta, mensajes.botones(respuesta))
        except kapso.ErrorEnvio as e:
            log.error("No se pudo enviar una respuesta: %s", e)
