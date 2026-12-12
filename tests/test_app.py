"""Recorre la página con un LLM simulado."""
import pytest
from streamlit.testing.v1 import AppTest

from core import llm

EXPLICACION = {"por_que": "Motivo.", "antes": "Previo.", "siguiente_paso": "Paso."}


@pytest.fixture
def pagina(monkeypatch):
    def pedir_json(modelo, sistema, mensaje, esquema):
        if "consistente" in esquema["properties"]:
            return {"consistente": True, "motivo": "ninguna"}
        if "categoria" not in esquema["properties"]:
            return EXPLICACION
        return {
            "categoria": "cuota_alimentos", "subcategoria": "incumplimiento", "confianza": "alta",
            "riesgo": False, "municipio": "desconocido", "datos": {"hay_menores": "desconocido"},
        }

    monkeypatch.setattr(llm, "pedir_json", pedir_json)
    return AppTest.from_file("../app.py", default_timeout=60).run()


def textos(at):
    return " ".join(e.value for t in ("subheader", "markdown", "success", "error", "info") for e in at.get(t))


def test_sin_aceptar_no_hay_formulario(pagina):
    assert not pagina.text_area


def test_recorrido_completo(pagina):
    pagina.button[0].click().run()
    pagina.text_area[0].input("El papá me amenazó y no paga la cuota")
    pagina.button[0].click().run()
    assert "123" in pagina.error[0].value
    assert any(b.label == "No sé" for b in pagina.button)
    next(b for b in pagina.button if b.label == "Sí").click().run()
    assert not pagina.exception
    assert "PRUEBA Autoridad C" in textos(pagina) and "Motivo." in textos(pagina)
    next(b for b in pagina.button if b.label == "Volver a empezar").click().run()
    assert pagina.text_area and not pagina.error
