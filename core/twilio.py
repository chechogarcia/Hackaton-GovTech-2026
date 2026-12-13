"""Envío de mensajes de WhatsApp con Twilio. Lo usan el bot y el acceso al pasaporte."""
import requests

from core import config

LIMITE = 1500  # Twilio admite 1600 caracteres por mensaje


class ErrorEnvio(Exception):
    """El mensaje no salió. El texto nunca incluye el teléfono ni el contenido."""


def disponible() -> bool:
    return all(
        config.obtener(c) for c in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM")
    )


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


def enviar(telefono: str, texto: str) -> None:
    """`telefono` en formato E.164."""
    if not disponible():
        raise ErrorEnvio("Faltan los datos de Twilio")
    cuenta = config.obtener("TWILIO_ACCOUNT_SID")
    desde = config.obtener("TWILIO_WHATSAPP_FROM")
    for parte in dividir(texto):
        try:
            r = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{cuenta}/Messages.json",
                auth=(cuenta, config.obtener("TWILIO_AUTH_TOKEN")),
                data={
                    "From": desde if desde.startswith("whatsapp:") else f"whatsapp:{desde}",
                    "To": f"whatsapp:{telefono}",
                    "Body": parte,
                },
                timeout=15,
            )
        except requests.RequestException as e:
            raise ErrorEnvio(type(e).__name__) from None
        if r.status_code >= 300:
            try:
                codigo = r.json().get("code")
            except ValueError:
                codigo = None
            raise ErrorEnvio(f"Twilio respondió {r.status_code} (código {codigo})")
