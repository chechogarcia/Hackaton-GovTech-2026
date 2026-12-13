"""Portal de entidades de la web nueva. Las pruebas con base de datos corren con TEST_DATABASE_URL."""
import json
import logging
import os
import re
import secrets
import uuid
from collections import Counter
from datetime import date

import psycopg
import pytest
from psycopg_pool import PoolTimeout

from core import auth_funcionarios as auth
from core import db, divipola, panel
from scripts import simular_registros
from web import portal, puente

CUENTA_DEMO = portal.cuenta_demo
TITULOS = [
    "Casos por semana", "Conflictos más frecuentes", "Detalle por tipo de conflicto",
    "De qué podrían tratarse los otros temas", "Conflictos por municipio",
    "Por qué se remite a una persona", "Qué conflictos se remiten más", "Tipo de responsabilidad",
]


@pytest.fixture
def estado(monkeypatch):
    """Las pruebas del acceso con usuario corren con el tablero cerrado; las del abierto lo abren."""
    sesion: dict = {}
    monkeypatch.setattr(puente.st, "session_state", sesion)
    monkeypatch.setattr(portal.st, "session_state", sesion)
    monkeypatch.setattr(portal, "ABIERTO", False)
    monkeypatch.setattr(portal, "cuenta_demo", lambda: None)
    return sesion


def accion(nombre: str, datos: dict) -> None:
    """Como lo manda el navegador: pasa por el puente con un n nuevo cada vez."""
    n = puente.st.session_state.get("web_n", 0) + 1
    puente.atender({"n": n, "accion": f"portal.{nombre}", "datos": datos})


def solo_json(valor) -> bool:
    if isinstance(valor, dict):
        return all(isinstance(k, str) and solo_json(v) for k, v in valor.items())
    if isinstance(valor, list):
        return all(solo_json(v) for v in valor)
    return valor is None or isinstance(valor, (str, int, float, bool))


# --- Sin base de datos ------------------------------------------------------------------

def test_sin_base_no_disponible(estado):
    assert portal.vista() == {"pantalla": "no_disponible"}
    accion("entrar", {"usuario": "alguien", "clave": "x" * 12})
    assert "funcionario" not in estado
    assert portal.vista() == {"pantalla": "no_disponible"}


def test_errores_de_base_no_se_escapan(estado, monkeypatch, caplog):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nadie@127.0.0.1:1/nada")

    def caida(*_):
        raise psycopg.OperationalError("detalle interno")

    def agotada(*_):
        raise PoolTimeout("sin conexiones")

    estado.update(funcionario="alguien", actividad=10**12, region_vista="nacional")
    monkeypatch.setattr(auth, "vigente", caida)
    assert portal.vista() == {"pantalla": "error_base", "mensaje": portal.ERROR_BASE}
    accion("filtrar", {"departamento": "11"})
    assert estado.pop("web_aviso")["texto"] == portal.ERROR_BASE

    clave = secrets.token_urlsafe(16)
    monkeypatch.setattr(auth, "entrar", agotada)
    with caplog.at_level(logging.DEBUG):
        accion("entrar", {"usuario": "alguien", "clave": clave})
    assert estado["web_aviso"]["texto"] == portal.ERROR_BASE
    assert clave not in caplog.text and "detalle interno" not in caplog.text


def test_salir_borra_sesion_y_filtros(estado):
    estado.update(funcionario="alguien", actividad=1.0, region_vista="11",
                  portal_departamento="11", portal_municipio="11001")
    accion("salir", {})
    assert not {"funcionario", "actividad", "region_vista", "portal_departamento",
                "portal_municipio"} & set(estado)


def test_porcentaje_con_espacio():
    assert portal.porcentaje_texto(0.18) == "18 %"
    assert portal.porcentaje_texto(None) == "Muy pocos casos"
    assert portal.miles(1500) == "1.500"


# --- Con base de datos (la vacían: solo contra una base en este equipo) ------------------

es_local = "@127.0.0.1" in os.environ.get("TEST_DATABASE_URL", "")
con_base = pytest.mark.skipif(not es_local, reason="sin TEST_DATABASE_URL local")
CLAVE = secrets.token_urlsafe(18)
NACIONAL = f"portal_pais_{uuid.uuid4().hex[:6]}"
REGIONAL = f"portal_bogota_{uuid.uuid4().hex[:6]}"


def cargar(cantidad: int) -> None:
    with db.conexion() as c:
        c.execute("truncate registros_anonimos, funcionarios, accesos_panel")
        with c.cursor() as cur, cur.copy(
            f"copy registros_anonimos ({', '.join(simular_registros.COLUMNAS)}) from stdin"
        ) as copia:
            for fila in simular_registros.generar(cantidad, date.today()):
                copia.write_row(fila)
    auth.crear(NACIONAL, "Ana Nacional", "Ministerio de prueba", auth.NACIONAL, CLAVE)
    auth.crear(REGIONAL, "Beto Bogotá", "Entidad de prueba", "11", CLAVE)


@pytest.fixture
def base(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    db.crear_tablas()
    cargar(1500)


def accesos() -> list[tuple[str, str]]:
    with db.conexion() as c:
        filas = c.execute(
            "select usuario, region from accesos_panel order by fecha_hora, ctid"
        ).fetchall()
    return [(f["usuario"], f["region"]) for f in filas]


def entrar(usuario: str) -> dict:
    accion("entrar", {"usuario": usuario.upper() + " ", "clave": CLAVE})
    return portal.vista()


def valores_mostrados(v: dict) -> list[int]:
    """Todos los conteos visibles de una vista de panel."""
    salida = []
    for b in v["bloques"]:
        if b["tipo"] == "barras":
            salida += [f["valor"] for f in b["filas"]]
        elif b["tipo"] == "tabla":
            salida += [f[-1] for f in b["filas"]]
        else:
            salida += [p["valor"] for p in b["puntos"]]
    if v["cifras"]:
        salida.append(int(v["cifras"][0]["valor"].replace(".", "")))
    return salida


@con_base
def test_acceso_incorrecto_avisa(base, estado, caplog):
    assert portal.vista() == {"pantalla": "acceso", "mensaje": None}
    mala = secrets.token_urlsafe(16)
    with caplog.at_level(logging.DEBUG):
        accion("entrar", {"usuario": NACIONAL, "clave": mala})
    aviso = estado.pop("web_aviso")
    assert aviso == {"tipo": "error", "texto": portal.ERROR_ACCESO}
    assert f"{auth.MAX_INTENTOS} intentos" in aviso["texto"]
    assert f"{auth.MINUTOS_BLOQUEO} minutos" in aviso["texto"]
    assert mala not in caplog.text and CLAVE not in caplog.text
    assert portal.vista() == {"pantalla": "acceso", "mensaje": None}
    accion("entrar", {"usuario": None, "clave": 123})  # tipos raros: tampoco entra
    assert estado.pop("web_aviso")["texto"] == portal.ERROR_ACCESO
    assert "funcionario" not in estado and accesos() == []


@con_base
def test_entrar_muestra_panel(base, estado):
    v = entrar(NACIONAL)
    json.dumps(v)
    assert v["pantalla"] == "panel" and v["suficientes"] and v["simulados"]
    assert v["funcionario"] == {"nombre": "Ana Nacional", "entidad": "Ministerio de prueba",
                                "region": "Nacional"}
    assert v["minimo"] == panel.MINIMO == 10
    assert [c["titulo"] for c in v["cifras"]] == [
        "Consultas que aceptaron estadísticas", "Remitidas a una persona"]
    assert v["cifras"][0]["valor"] == "1.500"
    assert re.fullmatch(r"\d+ %|Muy pocos casos", v["cifras"][1]["valor"])
    assert [b["titulo"] for b in v["bloques"]] == TITULOS
    linea = v["bloques"][0]
    assert linea["tipo"] == "linea" and linea["puntos"] and linea["vacia"] is None
    assert linea["nota"] == "El último periodo (semana) puede estar incompleto."
    assert re.fullmatch(r"\d\d/\d\d/\d{4}", linea["puntos"][0]["fecha"])
    assert linea["puntos"][0]["etiqueta"] == linea["puntos"][0]["fecha"][:5]
    sugerencias = next(b for b in v["bloques"] if b["id"] == "sugerencias")
    assert sugerencias["tono"] == "sugerencia" and "💡" not in sugerencias["nota"]
    assert v["filtros"]["departamento"] is None and v["filtros"]["departamento_fijo"] is None
    assert {"valor": "11", "nombre": "Bogotá D.C."} in v["filtros"]["departamentos"]
    assert v["pie"] == "Datos anónimos. Los grupos con menos de 10 casos se juntan con otros."
    assert estado["funcionario"] == NACIONAL and estado["region_vista"] == auth.NACIONAL
    assert accesos() == [(NACIONAL, auth.NACIONAL)]

    accion("salir", {})
    assert portal.vista() == {"pantalla": "acceso", "mensaje": None}


@con_base
@pytest.mark.parametrize("cantidad", [1500, 90])
def test_ningun_valor_menor_a_10(base, estado, cantidad):
    if cantidad != 1500:
        cargar(cantidad)
    todos = panel.consultar(auth.NACIONAL)
    por_departamento = Counter(r["departamento"] for r in todos)
    por_municipio = Counter(r["municipio"] for r in todos)
    vistas = []

    def revisar(v: dict) -> None:
        json.dumps(v)
        f = v["filtros"]
        for d in f["departamentos"] or []:
            assert por_departamento[d["valor"]] >= 10
        for m in f["municipios"]:
            assert por_municipio[m["valor"]] >= 10
        assert all(n >= 10 for n in valores_mostrados(v)), v["bloques"]
        vistas.append(v)

    for usuario in (NACIONAL, REGIONAL):
        accion("salir", {})
        v = entrar(usuario)
        revisar(v)
        for d in [None, *[d["valor"] for d in v["filtros"]["departamentos"] or []]]:
            accion("filtrar", {"departamento": d, "municipio": None})
            con_departamento = portal.vista()
            revisar(con_departamento)
            for m in con_departamento["filtros"]["municipios"]:
                accion("filtrar", {"municipio": m["valor"]})
                revisar(portal.vista())
    assert any(v["suficientes"] for v in vistas)
    if cantidad != 1500:  # con pocos datos los grupos pequeños se juntan
        assert any(fila["etiqueta"] == panel.OTROS
                   for v in vistas for b in v["bloques"] if b["tipo"] == "barras"
                   for fila in b["filas"])


@con_base
def test_regional_no_puede_cambiar_departamento(base, estado):
    v = entrar(REGIONAL)
    assert v["funcionario"]["region"] == "Bogotá D.C."
    accion("filtrar", {"departamento": "05", "municipio": "05001"})
    v = portal.vista()
    assert estado.get("portal_departamento") is None and estado.get("portal_municipio") is None
    f = v["filtros"]
    assert f["departamentos"] is None
    assert (f["departamento"], f["departamento_fijo"]) == ("11", "Bogotá D.C.")
    assert f["municipios"] and all(m["valor"].startswith("11") for m in f["municipios"])
    assert v["cifras"][0]["valor"] == portal.miles(len(panel.consultar("11")))
    assert accesos() == [(REGIONAL, "11")]

    accion("filtrar", {"municipio": "11001"})
    assert portal.vista()["filtros"]["municipio"] == "11001"
    accion("filtrar", {"departamento": None})
    assert estado["portal_municipio"] == "11001"  # nada cambió: sigue en su departamento


@con_base
def test_filtrar_registra_acceso(base, estado):
    entrar(NACIONAL)
    accion("filtrar", {"departamento": "05", "municipio": None})
    accion("filtrar", {"municipio": "05001"})
    v = portal.vista()
    assert (v["filtros"]["departamento"], v["filtros"]["municipio"]) == ("05", "05001")
    assert all(m["valor"].startswith("05") for m in v["filtros"]["municipios"])
    assert accesos() == [(NACIONAL, "nacional"), (NACIONAL, "05")]

    accion("filtrar", {"departamento": "05"})  # mismo departamento: no se registra otra vez
    accion("filtrar", {"departamento": "99", "municipio": "99999"})  # fuera de las opciones
    accion("filtrar", {"departamento": {"x": 1}})
    assert (estado["portal_departamento"], estado["portal_municipio"]) == ("05", "05001")
    assert len(accesos()) == 2

    accion("filtrar", {"departamento": "11", "municipio": "05001"})  # cambia: borra el municipio
    assert (estado["portal_departamento"], estado["portal_municipio"]) == ("11", None)
    accion("filtrar", {"departamento": None})
    assert estado["portal_departamento"] is None
    assert accesos()[2:] == [(NACIONAL, "11"), (NACIONAL, "nacional")]


@con_base
def test_sesion_vencida_vuelve_a_acceso_con_mensaje_una_vez(base, estado):
    entrar(NACIONAL)
    accion("filtrar", {"departamento": "11"})
    estado["actividad"] -= (portal.MINUTOS_SESION + 1) * 60
    assert portal.vista() == {"pantalla": "acceso", "mensaje": "Tu sesión terminó. Vuelve a entrar."}
    assert portal.vista() == {"pantalla": "acceso", "mensaje": None}
    assert not {"funcionario", "portal_departamento", "portal_municipio"} & set(estado)

    entrar(NACIONAL)
    with db.conexion() as c:  # si lo desactivan, pierde el acceso de inmediato
        c.execute("update funcionarios set activo = false")
    accion("filtrar", {"departamento": "11"})
    assert portal.vista()["mensaje"] == portal.SESION_TERMINADA
    assert portal.vista()["mensaje"] is None


@con_base
def test_vista_panel_es_json(base, estado):
    for usuario in (NACIONAL, REGIONAL):
        accion("salir", {})
        entrar(usuario)
        accion("filtrar", {"municipio": "11001"})
        estado["web_seccion"] = "portal"
        completa = puente.armar_vista()
        assert completa["seccion"] == "portal" and completa["aviso"] is None
        v = completa["datos"]
        assert v["pantalla"] == "panel" and v["filtros"]["municipio"] == "11001"
        assert solo_json(completa)
        json.loads(json.dumps(completa))
        assert all(isinstance(c["valor"], str) for c in v["cifras"])
        assert all(re.fullmatch(r"\d\d/\d\d/\d{4}", p["fecha"])
                   for b in v["bloques"] if b["tipo"] == "linea" for p in b["puntos"])


@con_base
def test_pocos_casos_no_muestra_cifras(base, estado):
    cargar(0)
    with db.conexion() as c:
        c.execute(
            """insert into registros_anonimos (fecha, municipio, departamento, categoria, remitido,
                   riesgo, canal, simulado)
               select current_date, '11001', '11', 'deuda', false, false, 'web', false
               from generate_series(1, 9)"""
        )
    v = entrar(NACIONAL)
    assert v["pantalla"] == "panel" and not v["suficientes"] and not v["simulados"]
    assert v["cifras"] == [] and v["bloques"] == []
    assert v["filtros"]["departamentos"] == [] and v["filtros"]["municipios"] == []
    assert divipola.departamentos()["11"] == "Bogotá D.C."


@con_base
def test_abierto_muestra_el_pais_sin_usuario_ni_registro(base, estado, monkeypatch):
    monkeypatch.setattr(portal, "ABIERTO", True)
    v = portal.vista()
    assert v["pantalla"] == "panel" and v["abierto"] and v["suficientes"]
    assert v["funcionario"]["region"] == "Nacional" and v["filtros"]["departamento_fijo"] is None
    assert min(valores_mostrados(v)) >= panel.MINIMO
    accion("filtrar", {"departamento": "11"})
    v = portal.vista()
    assert v["filtros"]["departamento"] == "11" and v["cifras"][0]["valor"] != "1.500"
    assert accesos() == [] and "funcionario" not in estado

    v = entrar(NACIONAL)  # un funcionario que entra sigue con su usuario y su registro
    assert v["pantalla"] == "panel" and not v["abierto"]
    assert accesos()[0][0] == NACIONAL


@con_base
def test_cuenta_demo_entra_y_no_se_puede_bloquear(base, estado, monkeypatch):
    monkeypatch.setattr(portal, "cuenta_demo", CUENTA_DEMO)
    monkeypatch.setenv("DEMO_CORREO", "Demo@Prueba.test")
    monkeypatch.setenv("DEMO_CLAVE", CLAVE)
    v = portal.vista()
    assert v["pantalla"] == "acceso" and v["demo"] == {"correo": "demo@prueba.test", "clave": CLAVE}

    for _ in range(auth.MAX_INTENTOS):  # alguien la bloquea a propósito
        accion("entrar", {"usuario": "demo@prueba.test", "clave": "otra-clave-cualquiera"})
    accion("entrar", {"usuario": " DEMO@prueba.test", "clave": CLAVE})
    v = portal.vista()
    assert v["pantalla"] == "panel" and not v["abierto"]
    assert v["funcionario"]["region"] == "Nacional" and estado["funcionario"] == "demo@prueba.test"

    monkeypatch.setenv("DEMO_CORREO", "no")
    accion("salir", {})
    assert portal.vista() == {"pantalla": "acceso", "mensaje": None}


def test_etiquetas_con_tildes():
    from web import portal as modulo
    assert modulo.etiqueta("danos") == "Daños"
    assert modulo.etiqueta("restitucion_otras_causales") == "Restitución otras causales"
    assert modulo.etiqueta("no_se") == modulo.SIN_CATEGORIA
