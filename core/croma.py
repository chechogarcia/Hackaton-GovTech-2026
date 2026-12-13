"""Cliente de Croma: estado de un proceso de la Rama Judicial por radicado.

Documentación: https://docs.usecroma.com/es/guides/colombia/rama-judicial
Cada consulta en vivo cuesta 10 créditos; quien llama guarda la respuesta en caché.
"""
import time

import requests

from core import config

URL = "https://api.croma.run/co/rama-judicial/cases-by-radicado/v1"
MAX_ACTUACIONES = 10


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
            {"fecha": a.get("action_date"), "tipo": a.get("action_type"), "nota": a.get("note")}
            for a in actuaciones[:MAX_ACTUACIONES]
        ],
    }
