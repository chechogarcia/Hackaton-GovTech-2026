"""Guías de los 30 casos y opción sin IA, con los datos reales de data/."""
import json
from pathlib import Path

import pytest

from core import flujo, interprete, llm, rutas
from core.interprete import Clasificacion
from whatsapp import mensajes

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(autouse=True)
def datos_reales(monkeypatch):
    monkeypatch.setattr(rutas, "cargar", lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8")))
    monkeypatch.setattr(llm, "pedir_json", lambda *a: pytest.fail("no debe llamar al LLM"))


def ruta(id_, riesgo=False):
    fila = next(f for f in rutas.rutas() if f["id"] == id_)
    c = Clasificacion(fila["categoria"], fila["subcategoria"], "alta", riesgo, {"municipio": "desconocido"})
    return flujo.Resultado("ruta", riesgo, c, fila=fila)


def test_cada_guia_tiene_su_ruta_o_su_tema():
    ids = {f["id"] for f in rutas.rutas()}
    for clave in rutas.cargar("guias"):
        tipo, nombre = clave.split(":")
        assert nombre in {"ruta": ids, "tema": rutas.cargar("temas")}.get(tipo, rutas.categorias()), clave


def test_la_guia_acompana_y_no_cambia_la_ruta():
    for clave in rutas.cargar("guias"):
        if clave.startswith("ruta:"):
            r = ruta(clave[5:])
            texto = mensajes.resultado(r)
            assert r.fila["autoridad"] in texto
            assert all(d in texto or d.rstrip(".") in texto for d in r.fila["llevar"]), clave


def test_con_peligro_no_propone_escribirle_a_la_otra_persona():
    assert flujo.guia(ruta("civ_deu_005"))["frase"]
    assert flujo.guia(ruta("civ_deu_005", riesgo=True))["frase"] == ""


def test_el_valor_del_caso_manda_sobre_la_guia():
    r = ruta("civ_deu_005")
    assert flujo.abogado(r.fila, "cuenta", flujo.guia(r)) == "cuenta"


def recorrer(valor):
    """Responde «no sé» a todo lo demás, como alguien que no tiene certeza."""
    r = flujo.responder(flujo.sin_ia(), valor)
    for _ in range(10):
        if r.tipo != "pregunta":
            return r
        opciones = list(r.pregunta.opciones)
        r = flujo.responder(r, rutas.DESCONOCIDO if rutas.DESCONOCIDO in opciones or not opciones else opciones[0])
    pytest.fail("no termina")


def test_sin_ia_todas_las_opciones_terminan():
    for valor in flujo.sin_ia().pregunta.opciones:
        assert recorrer(valor).tipo in ("ruta", "remision")


def test_sin_ia_peligro_muestra_emergencia():
    r = flujo.responder(flujo.sin_ia(), "peligro")
    assert r.riesgo and r.tipo == "remision"


def test_sin_ia_llega_a_una_ruta():
    r = flujo.responder(flujo.sin_ia(), "convivencia")
    assert r.pregunta.clave == "subcategoria"
    r = flujo.responder(r, next(iter(r.pregunta.opciones)))
    while r.tipo == "pregunta":
        r = flujo.responder(r, next(iter(r.pregunta.opciones), rutas.DESCONOCIDO))
    assert r.tipo == "ruta" and r.explicacion is None


def test_el_responsable_incompleto_no_se_publica():
    politica = (DATA / "politica_datos.md").read_text(encoding="utf-8")
    assert "{{" not in politica and politica.count("<!-- responsable -->") == 1


@pytest.mark.parametrize("relato, riesgo_llm, tipo", [
    ("El dueño me cortó el agua y no arregla una gotera", False, "ruta"),
    ("El dueño me cortó la luz", True, "remision"),  # la IA vio peligro
    ("El dueño me cortó la luz y me amenazó", False, "remision"),
    ("El dueño me cortó el agua para sacarme", False, "remision"),
    ("El dueño me cortó el agua y cambió la chapa", False, "remision"),
])
def test_corte_de_servicios_muestra_emergencia_y_ruta(monkeypatch, relato, riesgo_llm, tipo):
    c = Clasificacion("arriendo", "incumplimiento_arrendador_vivienda", "alta", riesgo_llm, {"municipio": "Bogotá"})
    monkeypatch.setattr(interprete, "interpretar", lambda _: c)
    monkeypatch.setattr(flujo, "_explicar", lambda fila: (None, "redactor_error"))
    r = flujo.iniciar(relato)
    assert r.riesgo and r.tipo == tipo
    if tipo == "ruta":
        assert r.fila["id"] == "civ_arr_007"
        assert flujo.guia(r)["entender"] == ""  # no propone escribirle al dueño
        assert "sin peligro" in mensajes.resultado(r)


def test_un_corte_no_permite_rutas_de_hablar_con_la_otra_persona():
    assert not rutas.apta_con_riesgo({"estrategia": "autogestion"}, solo_corte=True)
    assert not rutas.apta_con_riesgo({"estrategia": "conciliacion_derecho"})
