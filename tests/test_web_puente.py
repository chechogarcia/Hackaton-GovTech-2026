"""La conexión de la web nueva: cada acción se atiende una vez y la vista siempre es JSON."""
import json

import pytest

from web import portal, puente


@pytest.fixture
def estado(monkeypatch):
    sesion: dict = {}
    monkeypatch.setattr(puente.st, "session_state", sesion)
    return sesion


def test_atiende_cada_n_una_vez(estado, monkeypatch):
    llamadas = []
    monkeypatch.setitem(puente.GENERAL, "prueba", lambda datos: llamadas.append(datos))
    mensaje = {"n": 7, "accion": "general.prueba", "datos": {"x": 1}}
    puente.atender(mensaje)
    puente.atender(mensaje)  # Streamlit vuelve a correr la página con el mismo valor
    assert llamadas == [{"x": 1}]
    puente.atender({**mensaje, "n": 8})
    assert len(llamadas) == 2


def test_accion_desconocida_deja_aviso(estado):
    puente.atender({"n": 1, "accion": "nada.que_ver", "datos": {}})
    assert estado["web_aviso"]["tipo"] == "error"


def test_error_en_accion_deja_aviso_sin_romper(estado, monkeypatch):
    def falla(datos):
        raise RuntimeError("dato privado que no debe salir")

    monkeypatch.setitem(puente.GENERAL, "falla", falla)
    puente.atender({"n": 2, "accion": "general.falla", "datos": {}})
    assert estado["web_aviso"]["texto"] == puente.ERROR_GENERAL


def test_mensajes_invalidos_se_ignoran(estado):
    for mensaje in (None, "texto", {"accion": "general.ir"}, {"n": "1", "accion": "general.ir"}):
        puente.atender(mensaje)
    assert "web_n" not in estado


def test_ir_solo_a_secciones_de_la_web_nueva(estado):
    puente.atender({"n": 3, "accion": "general.ir", "datos": {"seccion": "portal"}})
    assert estado["web_seccion"] == "portal"
    puente.atender({"n": 4, "accion": "general.ir", "datos": {"seccion": "pasaporte"}})
    assert estado["web_seccion"] == "portal"  # el pasaporte sigue en la página anterior


def test_vista_es_json_y_entrega_el_aviso_una_vez(estado):
    puente.avisar("Hola", "info")
    vista = puente.armar_vista()
    json.dumps(vista)
    assert vista["aviso"] == {"tipo": "info", "texto": "Hola"}
    assert puente.armar_vista()["aviso"] is None


def test_vista_rota_no_tumba_la_pagina(estado, monkeypatch):
    def rota():
        raise ValueError("sin base")

    monkeypatch.setattr(portal, "vista", rota)
    vista = puente.armar_vista()
    assert vista["datos"] == {"pantalla": "error"}
    assert vista["aviso"]["tipo"] == "error"


def test_volver_al_inicio_cambia_de_pagina(estado, monkeypatch):
    idas = []
    monkeypatch.setattr(puente.st, "html", lambda *_: None)
    monkeypatch.setattr(puente.st, "switch_page", idas.append)
    monkeypatch.setattr(puente, "_componente", lambda **_: None)
    monkeypatch.setattr(puente, "armar_vista", dict)
    estado["cercania"] = {"n": 5, "accion": "general.inicio", "datos": {}}
    puente.mostrar_portal("pagina de inicio")
    puente.mostrar_portal("pagina de inicio")  # al volver al portal, el mismo mensaje no lo saca otra vez
    assert idas == ["pagina de inicio"]
