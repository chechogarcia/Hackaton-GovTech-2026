"""Las pruebas con base de datos corren solo con un TEST_DATABASE_URL local."""
import os

import pytest
import requests
from streamlit.testing.v1 import AppTest

from core import croma, db, pasaporte
from core.flujo import Resultado
from core.interprete import Clasificacion

TEL, RADICADO = "+573000000000", "1" * 23
RESPUESTA = {
    "found": True, "private_only": False,
    "cases": [{"court": "JUZGADO PRUEBA", "proceeding_type": "Ejecutivo",
               "parties": [{"name": "PERSONA SECRETA", "document_number": "123"}]}],
    "primary_case": {"court": "JUZGADO PRUEBA", "parties_text": "PERSONA SECRETA", "is_private": False},
    "actions": [
        {"action_date": "2026-01-01", "sequence": 1, "action_type": "Radicación", "note": None},
        {"action_date": "2026-03-01", "sequence": 2, "action_type": "Auto", "note": "Admite"},
    ],
}


@pytest.mark.parametrize("texto,esperado", [
    ("300 000 0000", TEL), ("+57 300-000-0000", TEL), ("573000000000", TEL),
    ("+14155550100", "+14155550100"), ("123", None), ("6011234567", None), ("", None),
])
def test_telefono(texto, esperado):
    assert pasaporte.normalizar_telefono(texto) == esperado


class Respuesta:
    def __init__(self, codigo, datos=None):
        self.status_code, self.datos = codigo, datos

    def json(self):
        return {"data": self.datos}


def simular_croma(monkeypatch, *respuestas):
    pendientes = list(respuestas)
    monkeypatch.setenv("CROMA_API_KEY", "PRUEBA")
    monkeypatch.setattr(croma.time, "sleep", lambda _: None)
    monkeypatch.setattr(requests, "post", lambda *a, **k: pendientes.pop(0))
    return pendientes


def test_croma_resume_sin_las_partes(monkeypatch):
    simular_croma(monkeypatch, Respuesta(502), Respuesta(200, RESPUESTA))  # reintenta una vez
    r = croma.consultar_radicado(RADICADO)
    assert (r["encontrado"], r["despacho"], r["tipo"]) == (True, "JUZGADO PRUEBA", "Ejecutivo")
    assert [a["tipo"] for a in r["actuaciones"]] == ["Auto", "Radicación"]
    assert "SECRETA" not in repr(r)


@pytest.mark.parametrize("nota", [
    "A PERSONA CC 12.345.678. ARCHIVO", "A PERSONA C.C. 12345678 ARCHIVO", "cc12345678", "NIT: 900123456-1",
    "CEDULA No 1.012.345.678", "cédula 1012345678",
])
def test_croma_oculta_documentos(nota):
    limpia = croma._limpiar(nota)
    assert "[documento oculto]" in limpia and "345" not in limpia and "900" not in limpia


def test_croma_conserva_fechas_y_numeros_utiles():
    nota = "15/11/2018. SALA 901. CUI 110016000017201803277 NI 318654 CAJA # 20451"
    assert croma._limpiar(nota) == nota
    assert croma._limpiar(None) is None


def test_croma_no_encontrado_y_errores(monkeypatch):
    vacio = {"found": False, "cases": [], "primary_case": None, "actions": []}
    simular_croma(monkeypatch, Respuesta(200, vacio), Respuesta(401), Respuesta(200, None))
    assert croma.consultar_radicado(RADICADO)["encontrado"] is False
    for _ in range(2):
        with pytest.raises(croma.ErrorCroma):
            croma.consultar_radicado(RADICADO)


es_local = "@127.0.0.1" in os.environ.get("TEST_DATABASE_URL", "")
con_base = pytest.mark.skipif(not es_local, reason="sin TEST_DATABASE_URL local")


@pytest.fixture
def base(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("DEMO_MODE", "true")
    db.crear_tablas()
    with db.conexion() as c:
        c.execute("truncate pasaportes, orientaciones, radicados, peticiones, codigos_acceso")


def sql(texto):
    with db.conexion() as c:
        return c.execute(texto)


def otro(codigo):
    return "000000" if codigo != "000000" else "111111"


@con_base
def test_codigo_un_solo_uso_y_vencimiento(base):
    codigo = pasaporte.solicitar_codigo(TEL)
    with pytest.raises(pasaporte.NoPermitido):  # menos de un minuto
        pasaporte.solicitar_codigo(TEL)
    assert not pasaporte.verificar_codigo(TEL, "")
    assert pasaporte.verificar_codigo(TEL, codigo)
    assert not pasaporte.verificar_codigo(TEL, codigo)
    sql("update codigos_acceso set usado = false, expira = now()")
    assert not pasaporte.verificar_codigo(TEL, codigo)


@con_base
def test_bloqueo_no_se_salta_pidiendo_otro_codigo(base):
    codigo = pasaporte.solicitar_codigo(TEL)
    for _ in range(4):
        assert not pasaporte.verificar_codigo(TEL, otro(codigo))
    sql("update codigos_acceso set solicitado = now() - interval '2 minutes'")
    codigo = pasaporte.solicitar_codigo(TEL)
    assert not pasaporte.verificar_codigo(TEL, otro(codigo))  # quinto error
    assert not pasaporte.verificar_codigo(TEL, codigo)
    with pytest.raises(pasaporte.NoPermitido):
        pasaporte.solicitar_codigo(TEL)


@con_base
def test_demo_no_abre_pasaportes_reales(base, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    real = pasaporte.crear(TEL)
    monkeypatch.setenv("DEMO_MODE", "true")
    assert pasaporte.buscar(TEL) is None and not pasaporte.existe(real)
    codigo = pasaporte.solicitar_codigo(TEL)
    monkeypatch.setenv("DEMO_MODE", "false")
    assert not pasaporte.verificar_codigo(TEL, codigo)


@con_base
def test_radicados_y_borrado(base, monkeypatch):
    uno, dos = pasaporte.crear(TEL), pasaporte.crear("+573000000001")
    with pytest.raises(pasaporte.NoPermitido):
        pasaporte.agregar_radicado(uno, "123")
    pasaporte.agregar_radicado(uno, "1" * 10 + "-" + "1" * 13, "Mi caso")
    pasaporte.agregar_radicado(uno, RADICADO)  # repetido: se ignora
    pendientes = simular_croma(monkeypatch, Respuesta(200, RESPUESTA), Respuesta(200, RESPUESTA))
    pasaporte.consultar_radicado(uno, pasaporte.radicados(uno)[0])
    fila = pasaporte.radicados(uno)[0]
    assert fila["cache_json"]["despacho"] == "JUZGADO PRUEBA"
    pasaporte.consultar_radicado(uno, fila)
    assert len(pendientes) == 1  # la segunda salió del caché
    pasaporte.quitar_radicado(dos, fila["id"])  # otra persona no puede quitarlo
    assert len(pasaporte.radicados(uno)) == 1 and not pasaporte.radicados(dos)

    c = Clasificacion("deuda", "prestamo", "alta", False, {})
    pasaporte.agregar_orientacion(uno, Resultado("remision", False, c, motivo="varias_rutas"))
    pasaporte.agregar_orientacion(uno, Resultado("remision", False, motivo="error_tecnico"))
    assert len(pasaporte.historial(uno)) == 1
    pasaporte.solicitar_codigo(TEL)
    pasaporte.borrar(uno)
    for tabla in ("orientaciones", "radicados", "codigos_acceso"):
        with db.conexion() as con:
            assert con.execute(f"select count(*) as n from {tabla}").fetchone()["n"] == 0
    assert pasaporte.existe(dos)


def boton(at, texto):
    return next(b for b in at.button if b.label == texto)


@con_base
def test_pagina_recorrido(base, monkeypatch):
    monkeypatch.setattr("streamlit.page_link", lambda *a, **k: None)  # la página se abre fuera del menú
    at = AppTest.from_file("../paginas/mi_pasaporte.py", default_timeout=60).run()
    at.text_input[0].input("300 000 0000")
    boton(at, "Pedir código").click().run()
    codigo = at.session_state["codigo_demo"]
    at.text_input[0].input(otro(codigo))
    boton(at, "Entrar").click().run()
    assert at.error
    at.text_input[0].input(codigo)
    boton(at, "Entrar").click().run()
    assert boton(at, "Crear mi pasaporte").disabled
    at.checkbox[0].check().run()
    boton(at, "Crear mi pasaporte").click().run()
    assert not at.exception and len(at.tabs) == 3
    simular_croma(monkeypatch, Respuesta(200, RESPUESTA))
    at.text_input[0].input("123")
    boton(at, "Agregar").click().run()
    assert at.text_input[0].value == "123" and len(at.warning) == 2  # no se pierde lo escrito
    at.text_input[0].input(RADICADO)
    boton(at, "Agregar").click().run()
    boton(at, "Consultar ahora").click().run()
    assert not at.exception and any("JUZGADO PRUEBA" in m.value for m in at.markdown)
    assert not at.text_input[0].value and any("01/03/2026" in t.value for t in at.text)
    at.checkbox[0].check().run()
    boton(at, "Borrar mi pasaporte").click().run()
    assert at.success and pasaporte.buscar(TEL) is None


def test_pagina_sin_demo_no_da_codigos(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x")
    at = AppTest.from_file("../paginas/mi_pasaporte.py", default_timeout=60).run()
    assert at.info and not at.text_input


@con_base
def test_la_orientacion_se_guarda_en_el_pasaporte_abierto(base, monkeypatch):
    from core import llm

    def pedir_json(modelo, sistema, mensaje, esquema):
        if "categoria" not in esquema["properties"]:
            raise llm.ErrorLLM("PRUEBA")  # sin redacción: se muestra la fila
        return {
            "categoria": "cuota_alimentos", "subcategoria": "incumplimiento", "confianza": "alta",
            "riesgo": False, "municipio": "desconocido", "datos": {"hay_menores": "si"},
        }

    monkeypatch.setattr(llm, "pedir_json", pedir_json)
    uno = pasaporte.crear(TEL)
    at = AppTest.from_file("../app.py", default_timeout=60)
    at.session_state["pasaporte"] = uno
    at.run()
    next(b for b in at.button if "empezar" in b.label).click().run()
    at.text_area[0].input("No paga la cuota")
    next(b for b in at.button if "dónde voy" in b.label).click().run()
    assert not at.exception
    assert any("en tu pasaporte" in c.value for c in at.caption)
    (guardada,) = pasaporte.historial(uno)
    assert guardada["categoria"] == "cuota_alimentos" and guardada["autoridad"]
