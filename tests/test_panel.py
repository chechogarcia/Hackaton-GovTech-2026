"""Pruebas del registro y el panel. Las que usan base de datos corren con TEST_DATABASE_URL."""
import os
import random
import uuid
from datetime import date, timedelta

import pytest
from streamlit.testing.v1 import AppTest

from core import auth_funcionarios as auth
from core import db, divipola, panel, registro
from core.flujo import Resultado
from core.interprete import Clasificacion
from scripts import simular_registros


def test_proteger_nunca_muestra_menos_de_10():
    azar = random.Random(1)
    for _ in range(2000):
        conteos = {str(i): azar.randint(0, 25) for i in range(azar.randint(0, 6))}
        salida = panel.proteger(conteos)
        assert all(n >= 10 for n in salida.values())
        assert not salida or sum(salida.values()) == sum(conteos.values())


def test_proteger_no_deja_deducir_por_resta():
    assert panel.proteger({"a": 20, "b": 8, "c": 2}) == {"a": 20, panel.OTROS: 10}
    assert panel.proteger({"a": 4}) == {}


def test_dos_niveles_sube_al_nivel_mayor():
    filas = [{"c": "x", "s": s} for s in "a" * 9 + "b" * 2] + [{"c": "y", "s": "a"}] * 3
    salida = panel.por_dos_campos(filas, "c", "s")
    assert salida == [(panel.OTROS, "Todos", 14)]


def test_tendencia_pasa_a_meses_si_hay_semanas_con_pocos():
    def casos(dia, n):
        return [{"fecha": dia}] * n

    lunes = date(2026, 10, 5)
    semanas = [f for i in range(3) for f in casos(lunes + timedelta(weeks=i), 12)]
    assert panel.tendencia(semanas)[0] == "semana"
    meses = casos(lunes, 11) + casos(lunes + timedelta(weeks=1), 2) + casos(date(2026, 11, 3), 12)
    assert panel.tendencia(meses) == ("mes", {date(2026, 10, 1): 13, date(2026, 11, 1): 12})
    assert panel.tendencia(casos(lunes, 3)) == ("", {})


@pytest.mark.parametrize("nombre,codigo", [
    ("bogota", "11001"), ("Bogotá, D.C.", "11001"), ("Soacha, Cundinamarca", "25754"),
    ("CALI", "76001"), ("Macondo", None), ("desconocido", None), (None, None),
])
def test_codigo_municipio(nombre, codigo):
    assert divipola.codigo_municipio(nombre) == codigo


def clasificacion(municipio="Soacha"):
    return Clasificacion("deuda", "prestamo", "alta", False, {"municipio": municipio})


def test_registro_sin_datos_personales():
    fila_tabla = {"id": "d1", "subcategoria": "prestamo", "tipo_responsabilidad": "contractual"}
    f = registro.a_fila(Resultado("ruta", False, clasificacion(), fila=fila_tabla), "web", "11001")
    assert (f["municipio"], f["departamento"], f["ruta_id"]) == ("25754", "25", "d1")
    assert set(f) == set(simular_registros.COLUMNAS) - {"fecha", "simulado"}
    f = registro.a_fila(Resultado("remision", False, clasificacion("x"), motivo="sin_categoria"), "web", "11001")
    assert (f["municipio"], f["categoria"], f["subcategoria"]) == ("11001", "no_se", None)
    assert registro.a_fila(Resultado("pregunta", False, clasificacion()), "web") is None
    assert registro.a_fila(Resultado("remision", True, motivo="error_tecnico"), "web") is None


def test_categoria_sugerida_solo_sin_ruta_clara():
    def fila(categoria, posible, motivo="sin_categoria", **extra):
        c = Clasificacion(categoria, "ninguna", "baja", False, {}, categoria_posible=posible)
        return registro.a_fila(Resultado("remision", False, c, motivo=motivo, **extra), "web")

    f = fila("no_se", "laboral")
    assert (f["categoria"], f["categoria_sugerida"], f["ruta_id"]) == ("no_se", "laboral", None)
    assert fila("no_se", "ninguna")["categoria_sugerida"] is None
    assert fila("deuda", "ninguna")["categoria_sugerida"] == "deuda"  # dudaba: queda como sugerencia
    assert fila("deuda", "laboral", "varias_rutas")["categoria_sugerida"] is None


def test_simulados_sin_categoria():
    i, j = (simular_registros.COLUMNAS.index(x) for x in ("categoria", "categoria_sugerida"))
    filas = simular_registros.generar(1500, date(2026, 12, 13))
    assert 0.03 < sum(f[i] == "no_se" for f in filas) / len(filas) < 0.07
    assert all(f[i] == "no_se" for f in filas if f[j])


# Estas pruebas vacían las tablas: solo se permiten contra una base en este equipo.
es_local = "@127.0.0.1" in os.environ.get("TEST_DATABASE_URL", "")
con_base = pytest.mark.skipif(not es_local, reason="sin TEST_DATABASE_URL local")
CLAVE = uuid.uuid4().hex


@pytest.fixture
def base(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    db.crear_tablas()
    db.crear_tablas()
    with db.conexion() as c:
        c.execute("truncate registros_anonimos, funcionarios, accesos_panel")
        with c.cursor() as cur, cur.copy(
            f"copy registros_anonimos ({', '.join(simular_registros.COLUMNAS)}) from stdin"
        ) as copia:
            for fila in simular_registros.generar(1500, date.today()):
                copia.write_row(fila)
    auth.crear("Bogota", "B", "E", "11", CLAVE)
    auth.crear("pais", "N", "E", "nacional", CLAVE)


def valor(sql):
    with db.conexion() as c:
        return list(c.execute(sql).fetchone().values())[0]


@con_base
def test_login_y_bloqueo(base):
    assert auth.entrar("BOGOTA ", CLAVE)["region"] == "11"
    assert valor("select count(*) from accesos_panel") == 1
    assert auth.entrar("nadie", CLAVE) is None
    for _ in range(5):
        assert auth.entrar("bogota", "mala") is None
    assert auth.entrar("bogota", CLAVE) is None  # bloqueado aunque la clave sea correcta
    with db.conexion() as c:
        c.execute("update funcionarios set bloqueado_hasta = now() - interval '1 second'")
    assert auth.entrar("bogota", CLAVE)
    with db.conexion() as c:
        c.execute("update funcionarios set activo = false")
    assert auth.entrar("bogota", CLAVE) is None and auth.vigente("bogota") is None
    assert CLAVE not in valor("select password_hash from funcionarios limit 1")


@con_base
def test_region_y_rls(base):
    assert {r["departamento"] for r in panel.consultar("11")} == {"11"}
    assert len(panel.consultar("nacional")) == 1500
    assert valor("select bool_and(relrowsecurity) from pg_class where relname in "
                 "('registros_anonimos', 'funcionarios', 'accesos_panel')")


@con_base
def test_insertar_registro(base):
    r = Resultado("remision", False, clasificacion(), motivo="varias_rutas")
    registro.insertar(registro.a_fila(r, "web"))
    assert valor("select count(*) from registros_anonimos where not simulado") == 1


@con_base
@pytest.mark.parametrize("usuario,departamento", [("bogota", "Bogotá D.C."), ("pais", "Todos")])
def test_pagina_del_panel(base, usuario, departamento):
    at = AppTest.from_file("../paginas/panel_entidades.py", default_timeout=60).run()
    assert not at.metric
    at.text_input[0].input(usuario)
    at.text_input[1].input("mala")
    at.button[0].click().run()
    assert at.error and not at.metric
    at.text_input[0].input(usuario)
    at.text_input[1].input(CLAVE)
    at.button[0].click().run()
    assert not at.exception and len(at.metric) == 2
    assert at.selectbox[0].options == [departamento] or at.selectbox[0].options[0] == departamento
    assert "simulados" in at.warning[0].value
    at.button[0].click().run()
    assert not at.metric
