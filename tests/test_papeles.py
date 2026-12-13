"""Papeles que faltan: cada papel de las rutas tiene cómo conseguirse. Datos ficticios."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core import flujo, papeles, rutas
from core.interprete import Clasificacion
from core.peticion import Peticion


DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(autouse=True)
def datos_reales(monkeypatch, tabla_de_prueba):
    monkeypatch.setattr(rutas, "cargar", lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8")))


def resultado(id_ruta, riesgo=False):
    f = next(x for x in rutas.rutas() if x["id"] == id_ruta)
    return flujo.Resultado("ruta", riesgo, Clasificacion(f["categoria"], f["subcategoria"], "alta", riesgo, {}), fila=f)


def test_todos_los_papeles_estan_clasificados_una_sola_vez():
    d = papeles.datos()
    nombres = [n for p in d["papeles"].values() for n in p["nombres"]] + d["datos"]
    assert len(nombres) == len(set(nombres))
    for f in rutas.rutas():
        assert set(papeles.lista(resultado(f["id"]))) <= set(nombres), f["id"]


def test_solo_se_ofrece_la_peticion_si_una_entidad_tiene_el_papel():
    for p in papeles.datos()["papeles"].values():
        assert p["como"] and p["tipo"] in papeles.datos()["tipos"]
        assert bool(p["pedido"]) == bool(p["quien"]) == (p["tipo"] == "peticion")


def test_con_peligro_no_se_pide_reunir_papeles():
    assert papeles.lista(resultado("fam_ali_006"))
    assert papeles.lista(resultado("fam_ali_006", riesgo=True)) == []
    for f in rutas.rutas():
        if f.get("seguridad"):
            assert papeles.lista(resultado(f["id"])) == []


def test_un_papel_sin_clasificar_no_se_adivina():
    assert papeles.faltantes(["algo nuevo"], set())[0]["tipo"] == "preguntar"


def test_la_peticion_conserva_los_datos_y_cambia_el_pedido():
    papel = papeles.faltantes(["El papel donde quedó la cuota"], set())[0]
    anterior = Peticion(entidad="Otra", nombre="N", cedula="1", hechos=["viejo"],
                        tipo_documento="CE", celular="3000000000")
    p = papeles.empezar_peticion(papel, anterior)
    assert (p.tipo_documento, p.celular) == ("CE", "3000000000")
    assert (p.entidad, p.hechos, p.nombre, p.cedula) == ("", [], "N", "1")
    assert [x.texto for x in p.pedidos] == [papel["pedido"]]


@pytest.mark.parametrize("todos", [False, True])
def test_recorrido_en_la_web(todos):
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    next(b for b in at.button if b.label.startswith("Acepto")).click().run()
    at.session_state.resultado = resultado("fam_ali_006")
    at.run()
    casillas = [c for c in at.checkbox if str(c.key).startswith("papel_")]
    assert len(casillas) == 5  # el nombre de la empresa es un dato, no un papel
    for c in casillas if todos else casillas[:1]:
        c.check()
    next(b for b in at.button if b.label == "Ver qué me falta").click().run()
    assert not at.exception
    pedir = [b for b in at.button if "Pedir este papel" in b.label]
    assert len(pedir) == (0 if todos else 1)
    assert ("Te faltan 4 de 5" in " ".join(m.value for m in at.markdown)) != todos
    if pedir:
        for x in casillas[1:]:  # deja sin marcar solo el que se pide
            if "acuerdo" not in x.label:
                at.checkbox(key=x.key).check()
        next(b for b in at.button if b.label == "Ver qué me falta").click().run()
        assert "Te falta 1 de 5" in " ".join(m.value for m in at.markdown)
        pedir = [b for b in at.button if "Pedir este papel" in b.label]
        at.session_state.pet_enviada = {"destino": "prueba@ejemplo.test"}
        at.session_state.pet_grupo = "EPS"
        pedir[0].click().run()
        assert "pet_enviada" not in at.session_state and "pet_grupo" not in at.session_state
        assert not at.exception and at.session_state.pet_paso == "entidad"
        assert "Quién tiene el papel" in " ".join(i.value for i in at.info)
        assert not any(b.label.startswith("Usar:") for b in at.button)
