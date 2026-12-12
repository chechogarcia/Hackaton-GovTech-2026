"""Normalización de texto para comparar sin tildes ni mayúsculas."""
import re
import unicodedata


def normalizar(texto: str) -> str:
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", str(texto)) if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", sin_tildes.lower()).strip()
