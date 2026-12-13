"""Envío de mensajes de WhatsApp con Kapso. Lo usan el bot y el acceso al pasaporte."""
import requests

from core import config

BASE = "https://api.kapso.ai/meta/whatsapp/v24.0"
LIMITE = 3500  # WhatsApp admite 4096 caracteres por mensaje
LIMITE_BOTONES = 1024


class ErrorEnvio(Exception):
    """El mensaje no salió. El texto nunca incluye el teléfono ni el contenido."""


def disponible() -> bool:
    return all(config.obtener(c) for c in ("KAPSO_API_KEY", "KAPSO_PHONE_NUMBER_ID"))


def dividir(texto: str) -> list[str]:
    """Parte un texto largo entre párrafos; si un párrafo no cabe, lo corta entre palabras."""
    partes, actual = [], ""
    for parrafo in texto.split("\n\n"):
        while len(parrafo) > LIMITE:
            corte = parrafo.rfind(" ", 0, LIMITE)
            corte = corte if corte > 0 else LIMITE
            if actual:
                partes.append(actual)
                actual = ""
            partes.append(parrafo[:corte])
            parrafo = parrafo[corte:].lstrip()
        if actual and len(actual) + len(parrafo) + 2 > LIMITE:
            partes.append(actual)
            actual = parrafo
        else:
            actual = f"{actual}\n\n{parrafo}" if actual else parrafo
    return [*partes, actual] if actual else partes


def _contenido(texto: str, botones: tuple[str, ...]) -> dict:
    if not botones or len(texto) > LIMITE_BOTONES:
        return {"type": "text", "text": {"body": texto}}
    return {
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": texto},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": f"opcion_{i}", "title": b}}
                    for i, b in enumerate(botones, 1)
                ]
            },
        },
    }


def enviar(telefono: str, texto: str, botones: tuple[str, ...] = ()) -> None:
    """`telefono` en formato E.164. Los botones (máximo 3, de 20 letras) van en la última parte."""
    if not disponible():
        raise ErrorEnvio("Faltan los datos de Kapso")
    partes = dividir(texto)
    for i, parte in enumerate(partes, 1):
        try:
            r = requests.post(
                f"{config.obtener('KAPSO_URL', BASE)}/{config.obtener('KAPSO_PHONE_NUMBER_ID')}/messages",
                headers={"X-API-Key": config.obtener("KAPSO_API_KEY")},
                json={
                    "messaging_product": "whatsapp",
                    "to": telefono.lstrip("+"),
                    **_contenido(parte, botones if i == len(partes) else ()),
                },
                timeout=15,
            )
        except requests.RequestException as e:
            raise ErrorEnvio(type(e).__name__) from None
        if r.status_code >= 300:
            raise ErrorEnvio(f"Kapso respondió {r.status_code}")
