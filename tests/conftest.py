import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config  # noqa: E402


@pytest.fixture(autouse=True)
def sin_secretos_reales(monkeypatch):
    """Las pruebas nunca usan la clave de Claude ni la base de datos reales."""
    monkeypatch.setattr(config, "_secretos_locales", dict)
    for clave in ("ANTHROPIC_API_KEY", "DATABASE_URL", "CROMA_API_KEY", "DEMO_MODE"):
        monkeypatch.delenv(clave, raising=False)
