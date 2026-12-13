"""Mensajes, audios y documentos de WhatsApp con Kapso. Lo usan el bot y el acceso al pasaporte."""
from urllib.parse import quote, urlsplit

import requests

from core import config

BASE = "https://api.kapso.ai/meta/whatsapp/v24.0"
LIMITE = 3500  # WhatsApp admite 4096 caracteres por mensaje
LIMITE_BOTONES = 1024


class ErrorEnvio(Exception):
    """Kapso no respondió bien. El texto nunca incluye el teléfono ni el contenido."""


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
        _mensaje(telefono, _contenido(parte, botones if i == len(partes) else ()))


def enviar_audio(telefono: str, mp3: bytes) -> None:
    if not disponible():
        raise ErrorEnvio("Faltan los datos de Kapso")
    r = _pedir(
        "post",
        f"{_base()}/{config.obtener('KAPSO_PHONE_NUMBER_ID')}/media",
        data={"messaging_product": "whatsapp", "type": "audio/mpeg"},
        files={"file": ("respuesta.mp3", mp3, "audio/mpeg")},
    )
    _mensaje(telefono, {"type": "audio", "audio": {"id": _dato(r, "id")}})


def enviar_documento(telefono: str, pdf: bytes, nombre: str, texto: str = "") -> None:
    if not disponible():
        raise ErrorEnvio("Faltan los datos de Kapso")
    r = _pedir(
        "post",
        f"{_base()}/{config.obtener('KAPSO_PHONE_NUMBER_ID')}/media",
        data={"messaging_product": "whatsapp", "type": "application/pdf"},
        files={"file": (nombre, pdf, "application/pdf")},
    )
    documento = {"id": _dato(r, "id"), "filename": nombre, **({"caption": texto} if texto else {})}
    _mensaje(telefono, {"type": "document", "document": documento})


def descargar(id_audio: str) -> bytes:
    """Una nota de voz recibida. Kapso entrega un enlace temporal y de ahí sale el archivo."""
    if not disponible():
        raise ErrorEnvio("Faltan los datos de Kapso")
    r = _pedir(
        "get",
        f"{_base()}/{quote(id_audio, safe='')}",
        params={"phone_number_id": config.obtener("KAPSO_PHONE_NUMBER_ID")},
    )
    enlace = _dato(r, "download_url")
    if urlsplit(enlace)[:2] != urlsplit(BASE)[:2]:
        raise ErrorEnvio("Kapso entregó un enlace inesperado")
    return _pedir("get", enlace, con_clave=False).content


def _base() -> str:
    return config.obtener("KAPSO_URL", BASE)


def _mensaje(telefono: str, contenido: dict) -> None:
    _pedir(
        "post",
        f"{_base()}/{config.obtener('KAPSO_PHONE_NUMBER_ID')}/messages",
        json={"messaging_product": "whatsapp", "to": telefono.lstrip("+"), **contenido},
    )


def _pedir(metodo: str, url: str, con_clave: bool = True, **datos) -> requests.Response:
    if con_clave:
        datos["headers"] = {"X-API-Key": config.obtener("KAPSO_API_KEY")}
    try:
        r = getattr(requests, metodo)(url, timeout=15, **datos)
    except requests.RequestException as e:
        raise ErrorEnvio(type(e).__name__) from None
    if r.status_code >= 300:
        raise ErrorEnvio(f"Kapso respondió {r.status_code}")
    return r


def _dato(r: requests.Response, clave: str) -> str:
    try:
        return str(r.json()[clave])
    except (ValueError, KeyError, TypeError):
        raise ErrorEnvio("Kapso respondió algo inesperado") from None
