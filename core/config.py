"""Configuración: variables de entorno o, en local, .streamlit/secrets.toml."""
import os
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _secretos_locales() -> dict:
    ruta = RAIZ / ".streamlit" / "secrets.toml"
    if not ruta.exists():
        return {}
    # utf-8-sig: el Bloc de notas de Windows puede agregar un BOM.
    return tomllib.loads(ruta.read_text(encoding="utf-8-sig"))


def obtener(clave: str, defecto: str = "") -> str:
    return str(os.environ.get(clave) or _secretos_locales().get(clave) or defecto)
