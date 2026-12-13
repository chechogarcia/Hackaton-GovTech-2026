"""Pruebas sin red: el LLM se reemplaza por respuestas fijas."""
import json
from pathlib import Path

import pytest

from core import config, flujo, interprete, llm, rutas, ubicacion, validador


def fila(id, categoria, subcategoria, condiciones=None, letra="A"):
    return {
        "id": id, "categoria": categoria, "subcategoria": subcategoria,
        "tipo_responsabilidad": "no_aplica", "descripcion_corta": f"Caso {id}", "ejemplos": ["x"],
        "condiciones": condiciones or {}, "autoridad": f"PRUEBA Autoridad {letra}",
        "requisito_previo": "ninguno", "norma": f"PRUEBA Ley {ord(letra)} de 1900, art. 7",
        "texto_norma": "PRUEBA", "si_falla": "", "llevar": [], "canal_alternativo": "ninguno",
        "fuente": "PRUEBA",
    }


TABLA = [
    fila("a1", "arriendo", "deposito", letra="A"),
    fila("a2", "arriendo", "desalojo", letra="B"),
    fila("c1", "cuota", "incumplimiento", {"hay_menores": "si"}, "C"),
    fila("c2", "cuota", "incumplimiento", {"hay_menores": "no"}, "D"),
    fila("m1", "ruido", "ruido", {"municipio": "Bogotá"}, "E"),
]
BUENA = {"por_que": "Porque sí.", "antes": "Ve directo.", "siguiente_paso": "Ve hoy."}


@pytest.fixture
def simular(monkeypatch):
    original = rutas.cargar
    monkeypatch.setattr(rutas, "cargar", lambda n: TABLA if n == "rutas" else original(n))

    def _simular(categoria="arriendo", subcategoria="deposito", explicacion=BUENA,
                 verificacion=(True, "ninguna"), **extra):
        datos = {"hay_menores": extra.pop("hay_menores", "desconocido")}
        clasificacion = {
            "categoria": categoria, "subcategoria": subcategoria, "confianza": "alta",
            "riesgo": False, "municipio": "desconocido", "datos": datos, **extra,
        }

        def pedir_json(modelo, sistema, mensaje, esquema):
            if "consistente" in esquema["properties"]:
                assert "RELATO" not in mensaje
                r = verificacion
                if not isinstance(r, Exception):
                    return dict(zip(("consistente", "motivo"), r))
            else:
                r = clasificacion if "categoria" in esquema["properties"] else explicacion
            if isinstance(r, Exception):
                raise r
            return r

        monkeypatch.setattr(llm, "pedir_json", pedir_json)

    return _simular


def test_ruta_directa(simular):
    simular()
    r = flujo.iniciar("no me devuelven el depósito")
    assert (r.tipo, r.fila["id"], r.explicacion, r.riesgo) == ("ruta", "a1", BUENA, False)


@pytest.mark.parametrize("extra", [{"categoria": "no_se"}, {"confianza": "baja"}])
def test_sin_certeza_remite(simular, extra):
    simular(**extra)
    r = flujo.iniciar("algo raro")
    assert (r.tipo, r.motivo) == ("remision", "sin_categoria")


@pytest.mark.parametrize("valor,esperada", [("si", "c1"), ("no", "c2")])
def test_pregunta_y_continua(simular, valor, esperada):
    simular("cuota", "incumplimiento")
    r = flujo.iniciar("no me pagan la cuota")
    assert (r.tipo, r.pregunta.clave) == ("pregunta", "hay_menores")
    assert flujo.responder(r, valor).fila["id"] == esperada


def test_no_sabe_remite_sin_repetir_la_pregunta(simular):
    simular("cuota", "incumplimiento")
    r = flujo.responder(flujo.iniciar("no me pagan la cuota"), "desconocido")
    assert (r.tipo, r.motivo) == ("remision", "datos_insuficientes")


def test_subcategoria_desconocida_se_pregunta(simular):
    simular(subcategoria="ninguna")
    r = flujo.iniciar("tengo un lío con el dueño")
    assert r.pregunta.clave == "subcategoria"
    assert flujo.responder(r, "desalojo").fila["id"] == "a2"
    r = flujo.iniciar("tengo un lío con el dueño")
    assert flujo.responder(r, "ninguna").tipo == "remision"


def test_subcategoria_de_otra_categoria_se_descarta(simular):
    simular(subcategoria="incumplimiento")
    assert flujo.iniciar("un lío con el dueño").pregunta.clave == "subcategoria"


def test_municipio_se_compara_sin_tildes(simular):
    simular("ruido", "ruido")
    r = flujo.iniciar("el vecino hace ruido")
    assert r.pregunta.clave == "municipio"
    assert flujo.responder(r, "bogota").fila["id"] == "m1"
    r = flujo.iniciar("el vecino hace ruido")
    assert flujo.responder(r, "Cali").tipo == "remision"


def test_filas_iguales_con_rutas_distintas_remiten(simular, monkeypatch):
    simular()
    monkeypatch.setattr(rutas, "rutas", lambda: [*TABLA, fila("a3", "arriendo", "deposito", letra="Z")])
    assert flujo.iniciar("no me devuelven el depósito").motivo == "varias_rutas"


def test_alerta_marca_riesgo_aunque_el_llm_no_lo_vea(simular):
    simular()
    assert flujo.iniciar("El dueño ME AMENAZO, y no devuelve el depósito").riesgo


def test_alerta_funciona_si_falla_el_llm(simular, monkeypatch):
    def falla(*_):
        raise llm.ErrorLLM("x")

    monkeypatch.setattr(llm, "pedir_json", falla)
    r = flujo.iniciar("mi pareja me pega")
    assert (r.tipo, r.motivo, r.riesgo) == ("remision", "error_tecnico", True)


def test_alerta_exige_palabras_completas():
    assert not interprete.hay_alerta("el perro come pegado a mi puerta")


def test_alerta_reconoce_todas_las_frases_de_los_abogados():
    frases = (Path(__file__).parent / "datos" / "frases_riesgo.txt").read_text(encoding="utf-8")
    assert [f for f in frases.splitlines() if not interprete.hay_alerta(f)] == []


@pytest.mark.parametrize("relato", [
    "La EPS no le pone la vacuna a mi bebé", "Me toca pagar un impuesto muy alto",
    "Quiero obligar a mi vecino a pintar la fachada", "El juez ordenó embargo y secuestro del carro",
    "Dejaron cortar el agua por no pagar", "Quiero tocar el tema del contrato con el dueño",
    "Puso un candado en el camino", "Viola el reglamento del conjunto", "Me pagaron con un cheque",
])
def test_alerta_no_se_activa_con_usos_normales(relato):
    assert not interprete.hay_alerta(relato)


@pytest.mark.parametrize("cambio,rechazo", [
    ({"explicacion": llm.ErrorLLM("x")}, "redactor_error"),
    ({"explicacion": {**BUENA, "por_que": "Lo dice la Ley 820 de 2003."}}, "validador"),
    ({"verificacion": (False, "inventa un plazo")}, "verificador"),
    ({"verificacion": llm.ErrorLLM("x")}, "verificador_error"),
])
def test_explicacion_mala_muestra_la_fila(simular, cambio, rechazo):
    simular(**cambio)
    r = flujo.iniciar("RELATO no me devuelven el depósito")
    assert (r.tipo, r.fila["id"], r.explicacion, r.rechazo) == ("ruta", "a1", None, rechazo)


def test_como_llegar():
    assert ubicacion.como_llegar("Casa & Justicia", "Bogotá").endswith(
        "search/?api=1&query=Casa%20%26%20Justicia%2C%20Bogot%C3%A1%2C%20Colombia")
    assert "desconocido" not in ubicacion.como_llegar("Casa", "desconocido")
    con_direccion = ubicacion.como_llegar("Casa", "Cali", "Calle 5 # 10-20")
    assert "dir/?api=1&destination=Calle%205%20%23%2010-20%2C%20Cali" in con_direccion
    assert con_direccion.endswith("&travelmode=transit")


@pytest.mark.parametrize("texto,valida", [
    ("Lo dice la Ley 65 de 1900, artículo 7.", True),
    ("Lo dice la Ley 65.", True),
    ("Lo dice la Ley 65 de 1991.", False),
    ("Lo dice el Decreto 65 de 1900.", False),
    ("Mira el artículo 8.", False),
    ("Mira los artículos 7 y 9.", False),
    ("Según el Código Civil.", False),
    ("Según la Constitución.", False),
    ("Ve a la PRUEBA Autoridad B.", False),
])
def test_validador(simular, texto, valida):
    simular()
    assert validador.es_valida({"por_que": texto}, TABLA[0]) is valida


def test_el_relato_no_queda_en_el_resultado(simular):
    simular("cuota", "incumplimiento")
    assert "SECRETO" not in repr(flujo.iniciar("SECRETO no me pagan la cuota"))


def test_tabla_real_bien_formada(monkeypatch):
    def cargar(nombre):
        return json.loads((config.RAIZ / "data" / f"{nombre}.json").read_text(encoding="utf-8"))

    monkeypatch.setattr(rutas, "cargar", cargar)
    filas = rutas.rutas()
    assert len({f["id"] for f in filas}) == len(filas)
    columnas = {*fila("x", "y", "z"), "aprobada"}
    preguntas = rutas.cargar("preguntas")
    for f in filas:
        assert set(f) == columnas, f["id"]
        assert f["tipo_responsabilidad"] in ("contractual", "extracontractual", "no_aplica")
        assert f["categoria"] in rutas.cargar("categorias")
        assert all(c in preguntas for c in f["condiciones"])
    json.dumps(interprete._esquema())
