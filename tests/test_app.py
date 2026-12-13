"""Recorre la página con un LLM simulado."""
import pytest
from streamlit.testing.v1 import AppTest

from core import db, llm, registro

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


def aceptar(at):
    next(b for b in at.button if b.label.startswith("Acepto")).click().run()


def test_sin_aceptar_no_hay_formulario(pagina):
    assert not pagina.text_area


def test_recorrido_completo(pagina):
    aceptar(pagina)
    pagina.text_area[0].input("El papá me amenazó y no paga la cuota")
    pagina.button[0].click().run()
    assert "123" in pagina.error[0].value
    assert any(b.label == "No sé" for b in pagina.button)
    next(b for b in pagina.button if b.label == "Sí").click().run()
    assert not pagina.exception
    assert "PRUEBA Autoridad C" in textos(pagina) and "Motivo." in textos(pagina)
    next(b for b in pagina.button if b.label == "Volver a empezar").click().run()
    assert pagina.text_area and not pagina.error


@pytest.mark.parametrize("acepta", [True, False])
def test_solo_registra_si_acepta_estadisticas(pagina, monkeypatch, acepta):
    guardados = []
    monkeypatch.setattr(db, "disponible", lambda: True)
    monkeypatch.setattr(registro, "guardar", lambda *datos: guardados.append(datos))
    pagina.run()
    assert pagina.checkbox[0].value is False  # desmarcado por defecto
    if acepta:
        pagina.checkbox[0].check().run()
        pagina.selectbox[0].select("25754").run()
    aceptar(pagina)
    pagina.text_area[0].input("El papá del niño no paga la cuota")
    pagina.button[0].click().run()
    next(b for b in pagina.button if b.label == "Sí").click().run()
    assert not pagina.exception
    finales = [registro.a_fila(*d) for d in guardados if d[0].tipo != "pregunta"]
    assert [f["municipio"] for f in finales] == (["25754"] if acepta else [])


def test_documentos_para_llevar(pagina):
    aceptar(pagina)
    pagina.text_area[0].input("El papá no paga la cuota de mi hija")
    pagina.button[0].click().run()
    next(b for b in pagina.button if b.label == "Sí").click().run()
    assert not pagina.get("download_button")
    pagina.text_area[0].input("No paga desde enero")
    next(b for b in pagina.button if b.label == "Preparar mis documentos").click().run()
    assert not pagina.exception and len(pagina.get("download_button")) == 2
    next(b for b in pagina.button if b.label == "Volver a empezar").click().run()
    assert "hechos_documento" not in pagina.session_state
