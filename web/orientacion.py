"""Sección orientacion de la web nueva. Todavía usa la página anterior de Streamlit."""
from typing import Callable

ACCIONES: dict[str, Callable[[dict], None]] = {}


def vista() -> dict:
    return {"pantalla": "pendiente"}
