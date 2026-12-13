import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config, rutas  # noqa: E402

DATOS = Path(__file__).resolve().parent / "datos"


@pytest.fixture(autouse=True)
def sin_secretos_reales(monkeypatch):
    """Las pruebas nunca usan la clave de Claude ni la base de datos reales."""
    monkeypatch.setattr(config, "_secretos_locales", dict)
    for clave in ("ANTHROPIC_API_KEY", "DATABASE_URL", "CROMA_API_KEY", "DEMO_MODE",
                  "KAPSO_API_KEY", "KAPSO_PHONE_NUMBER_ID", "KAPSO_WEBHOOK_SECRET", "KAPSO_URL",
                  "GROQ_API_KEY", "SMTP_HOST", "SMTP_PORT", "SMTP_USUARIO", "SMTP_CLAVE", "SMTP_REMITENTE",
                  "SMTP_TLS", "AVISOS_SECRET"):
        monkeypatch.delenv(clave, raising=False)


@pytest.fixture(autouse=True)
def tabla_de_prueba(monkeypatch):
    """Las pruebas usan tests/datos: no dependen de lo que escriban los abogados."""
    original = rutas.cargar

    def cargar(nombre):
        archivo = DATOS / f"{nombre}.json"
        return json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else original(nombre)

    monkeypatch.setattr(rutas, "cargar", cargar)
