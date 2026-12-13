"""Cliente de Croma: estado de un proceso de la Rama Judicial por radicado.

Documentación: https://docs.usecroma.com/es/guides/colombia/rama-judicial
Cada consulta en vivo cuesta 10 créditos; quien llama guarda la respuesta en caché.
"""
import re
import time

import requests

from core import config

URL = "https://api.croma.run/co/rama-judicial/cases-by-radicado/v1"
MAX_ACTUACIONES = 10
# Cédulas y NIT: con puntos (12.345.678) o precedidos por el tipo de documento.
DOCUMENTO = re.compile(
    r"\b\d{1,3}(?:\.\d{3}){2,3}(?:-\d)?\b"
    r"|(?<=\bCC)[\s.:#]*\d{5,11}\b"
    r"|(?:(?<=\bC\.C)|(?<=\bNIT)|(?<=\bCEDULA)|(?<=\bCÉDULA))[\s.:#]*\d{5,11}(?:-\d)?\b",
    re.IGNORECASE,
)


class ErrorCroma(Exception):
    """La consulta falló. El mensaje nunca incluye el radicado."""


def disponible() -> bool:
    return bool(config.obtener("CROMA_API_KEY"))


def consultar_radicado(radicado: str, actualizar: bool = False) -> dict:
    """Resumen del proceso. No conserva las partes: son datos de otras personas."""
    if not disponible():
        raise ErrorCroma("Falta CROMA_API_KEY")
    cuerpo = {"registration_number": radicado, "cache": not actualizar}
    for intento in range(2):
        try:
            r = requests.post(
                URL,
                json=cuerpo,
                headers={"Authorization": f"Bearer {config.obtener('CROMA_API_KEY')}"},
                timeout=30,
            )
        except requests.RequestException as e:
            raise ErrorCroma(type(e).__name__) from None
        if r.status_code < 500 or intento:
            break
        time.sleep(2)  # la fuente oficial falla a ratos
    if r.status_code != 200:
        raise ErrorCroma(f"Croma respondió {r.status_code}")
    try:
        return _resumir(r.json()["data"])
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ErrorCroma("Respuesta con un formato inesperado") from None


def _limpiar(nota: str | None) -> str | None:
    """Las notas son texto libre del despacho: oculta los documentos (puede haber nombres)."""
    return " ".join(DOCUMENTO.sub(" [documento oculto]", nota).split()) if nota else None


def _resumir(datos: dict) -> dict:
    casos = datos.get("cases") or []
    caso = {**(casos[0] if casos else {}), **(datos.get("primary_case") or {})}
    actuaciones = sorted(
        datos.get("actions") or [],
        key=lambda a: (a.get("action_date") or "", a.get("sequence") or 0),
        reverse=True,
    )
    return {
        "encontrado": bool(datos.get("found")),
        "privado": bool(datos.get("private_only") or caso.get("is_private")),
        "despacho": caso.get("court"),
        "tipo": caso.get("proceeding_type") or caso.get("proceeding_class"),
        "ultima_actuacion": caso.get("last_action_date"),
        "actuaciones": [
            {"fecha": a.get("action_date"), "tipo": a.get("action_type"), "nota": _limpiar(a.get("note"))}
            for a in actuaciones[:MAX_ACTUACIONES]
        ],
    }
