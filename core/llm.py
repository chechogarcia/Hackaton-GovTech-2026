"""Única puerta a la API de Claude: pide un JSON que cumple un esquema."""
import json
from functools import lru_cache

import anthropic

from core import config


class ErrorLLM(Exception):
    """La llamada falló. El mensaje nunca incluye el relato."""


@lru_cache
def _cliente(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key, timeout=25.0, max_retries=1)


def pedir_json(modelo: str, sistema: str, mensaje: str, esquema: dict) -> dict:
    api_key = config.obtener("ANTHROPIC_API_KEY")
    if not api_key:
        raise ErrorLLM("Falta ANTHROPIC_API_KEY")
    try:
        respuesta = _cliente(api_key).messages.create(
            model=modelo,
            max_tokens=4000,
            system=sistema,
            messages=[{"role": "user", "content": mensaje}],
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": esquema},
            },
        )
    except anthropic.APIStatusError as e:
        raise ErrorLLM(f"La API respondió {e.status_code}") from None
    except anthropic.APIError as e:
        raise ErrorLLM(f"No hubo conexión con la API ({type(e).__name__})") from None

    if respuesta.stop_reason != "end_turn":
        raise ErrorLLM(f"Respuesta incompleta ({respuesta.stop_reason})")
    texto = "".join(b.text for b in respuesta.content if b.type == "text")
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        raise ErrorLLM("La respuesta no es un JSON válido") from None


def modelo_rapido() -> str:
    return config.obtener("CLAUDE_MODEL_RAPIDO", "claude-haiku-5-5")


def modelo_redactor() -> str:
    return config.obtener("CLAUDE_MODEL", "claude-sonnet-5-5")
