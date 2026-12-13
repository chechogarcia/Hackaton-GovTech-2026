"""Webhook de Twilio (FastAPI, en Render). Responde de inmediato y procesa en segundo plano.

Local: uvicorn whatsapp.bot:app --port 8000
"""
import logging
from collections import defaultdict
from threading import Lock

from fastapi import BackgroundTasks, FastAPI, Request, Response
from twilio.request_validator import RequestValidator

from core import config, twilio
from whatsapp import conversacion, mensajes

log = logging.getLogger("whatsapp")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_turnos: defaultdict[str, Lock] = defaultdict(Lock)  # un mensaje a la vez por persona


@app.api_route("/salud", methods=["GET", "HEAD"])
def salud() -> dict:
    return {"ok": True}


def _firma_valida(ruta: str, campos: dict, firma: str) -> bool:
    token = config.obtener("TWILIO_AUTH_TOKEN")
    # Render define RENDER_EXTERNAL_URL; BOT_URL sirve para un túnel local.
    base = (config.obtener("BOT_URL") or config.obtener("RENDER_EXTERNAL_URL")).rstrip("/")
    return bool(token and base and firma) and RequestValidator(token).validate(
        base + ruta, campos, firma
    )


@app.post("/whatsapp")
async def recibir(peticion: Request, tareas: BackgroundTasks) -> Response:
    campos = dict(await peticion.form())
    if not _firma_valida("/whatsapp", campos, peticion.headers.get("X-Twilio-Signature", "")):
        return Response(status_code=403)
    telefono = str(campos.get("From", "")).removeprefix("whatsapp:")
    if telefono:
        tareas.add_task(procesar, telefono, str(campos.get("Body", "")))
    return Response("<Response/>", media_type="application/xml")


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
                twilio.enviar(telefono, respuesta)
        except twilio.ErrorEnvio as e:
            log.error("No se pudo enviar una respuesta: %s", e)
