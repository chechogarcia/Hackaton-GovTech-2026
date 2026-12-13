"""Voz en la web y en WhatsApp: pasa a texto lo que la persona dice (Groq) y lee un texto en voz alta (gTTS)."""
import io
import re
from concurrent.futures import ThreadPoolExecutor

import requests
from gtts import gTTS

from core import config

URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MODELO = "whisper-large-v3-turbo"
MAX_BYTES = 25 * 1024 * 1024  # límite de Groq; son unos 13 minutos de grabación


class ErrorVoz(Exception):
    """No se pudo usar la voz. El mensaje nunca incluye lo que dijo la persona."""


def disponible() -> bool:
    return bool(config.obtener("GROQ_API_KEY"))


def transcribir(audio: bytes, archivo: str = "relato.wav") -> str:
    """Devuelve lo que dice el audio en español. El audio no se guarda.

    `archivo` solo le indica a Groq el formato: WAV en la web, OGG en WhatsApp.
    """
    if not disponible():
        raise ErrorVoz("Falta GROQ_API_KEY")
    if len(audio) > MAX_BYTES:
        raise ErrorVoz("El audio es demasiado largo")
    try:
        r = requests.post(
            URL,
            headers={"Authorization": f"Bearer {config.obtener('GROQ_API_KEY')}"},
            files={"file": (archivo, audio)},
            data={"model": MODELO, "language": "es", "response_format": "json"},
            timeout=30,
        )
    except requests.RequestException as e:
        raise ErrorVoz(type(e).__name__) from None
    if r.status_code != 200:
        raise ErrorVoz(f"Groq respondió {r.status_code}")
    try:
        return r.json()["text"].strip()
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ErrorVoz("Groq respondió algo inesperado") from None


def leer(texto: str) -> bytes:
    """MP3 con el texto leído en voz alta. Solo para lo que responde la app, nunca el relato."""
    frases = [f for f in re.split(r"(?<=[.?!;])\s+", texto.strip()) if f]
    try:
        with ThreadPoolExecutor(8) as hilos:  # en orden, un texto largo tardaría 20 segundos
            return b"".join(hilos.map(_leer_frase, frases))
    except Exception as e:  # gTTS deja pasar errores de red y propios
        raise ErrorVoz(type(e).__name__) from None


def _leer_frase(frase: str) -> bytes:
    salida = io.BytesIO()
    gTTS(frase, lang="es", tld="com.mx", timeout=10).write_to_fp(salida)
    return salida.getvalue()
