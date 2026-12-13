"""Los dos PDF que se lleva la persona, con los datos reales de data/ y sin llamar al LLM."""
import json
from pathlib import Path

import pytest

from core import documentos, flujo, llm, rutas
from core.interprete import Clasificacion

DATA = Path(__file__).resolve().parent.parent / "data"
IDS = [f["id"] for f in json.loads((DATA / "rutas.json").read_text(encoding="utf-8"))]


@pytest.fixture(autouse=True)
def datos_reales(monkeypatch):
    monkeypatch.setattr(rutas, "cargar", lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8")))
    monkeypatch.setattr(llm, "pedir_json", lambda *a: pytest.fail("no debe llamar al LLM"))


@pytest.fixture
def escrito(monkeypatch):
    """Todo el texto que entra a los PDF."""
    partes, original = [], documentos._limpio

    def espiar(texto):
        partes.append(original(texto))
        return partes[-1]

    monkeypatch.setattr(documentos, "_limpio", espiar)
    return lambda: " ".join(partes)


def ruta(id_, riesgo=False, **datos):
    fila = next(f for f in rutas.rutas() if f["id"] == id_)
    c = Clasificacion(fila["categoria"], fila["subcategoria"], "alta", riesgo, {"municipio": "desconocido", **datos})
    return flujo.Resultado("ruta", riesgo, c, fila=flujo.sin_topes(rutas.tras_intento(fila, c.datos), c.datos))


@pytest.mark.parametrize("id_", IDS)
@pytest.mark.parametrize("riesgo", [False, True])
def test_todas_las_rutas_tienen_sus_dos_documentos(id_, riesgo, escrito):
    r = ruta(id_, riesgo)
    original = next(f for f in rutas.rutas() if f["id"] == id_)
    assert documentos.ciudadano(r).startswith(b"%PDF")
    assert documentos._limpio(r.fila["autoridad"]) in escrito()
    assert documentos.entidad(r).startswith(b"%PDF")
    for campo in ("autoridad_competente", "fundamento", "texto_norma", "alcance"):
        assert documentos._limpio(original[campo]) in escrito(), campo
    assert "No es una remisión oficial" in escrito()


def test_los_hechos_solo_van_al_documento_de_quien_atiende(escrito):
    r = ruta("civ_deu_005", monto="3000000", hasta_40_salarios="si")
    documentos.ciudadano(r)
    assert "Me debe" not in escrito()
    documentos.entidad(r, "Cali", "Me debe plata 😀 “desde” enero")
    assert 'Me debe plata  "desde" enero' in escrito()
    assert "$3.000.000" in escrito() and "Cali" in escrito()


def test_un_texto_raro_o_muy_largo_no_rompe_el_pdf():
    r = ruta("civ_deu_005")
    for hechos in ("a" * 5000, "😀", "\n" * 50, "línea\n" * 400, "**x** <b>y</b> {nb}"):
        assert documentos.entidad(r, "", hechos).startswith(b"%PDF")


def test_una_senal_que_no_se_menciono_no_aparece_como_no():
    r = ruta("civ_deu_005", violencia_familiar="no", acuerdo_fallido="si")
    datos = dict(documentos._datos(r, ""))
    assert not any("violencia" in d for d in datos) and "Sí" in datos.values()


def test_cada_dato_de_la_tabla_tiene_un_nombre_para_el_documento():
    nombres = rutas.cargar("documentos")["datos"]
    claves = {c for c in rutas.valores_de_condiciones() if not c.startswith("hasta_")} | set(rutas.senales())
    assert claves <= set(nombres)


def test_con_peligro_el_archivo_tiene_nombre_neutro_y_van_las_emergencias(escrito):
    r = ruta("fam_con_003", riesgo=True)
    assert documentos.nombres(r) == ("documento_1.pdf", "documento_2.pdf")
    documentos.ciudadano(r)
    assert "123: Emergencias" in escrito()


def test_si_habla_de_hacerse_dano_no_se_ofrecen():
    r = ruta("fam_con_003", riesgo=True)
    assert documentos.se_puede(r)
    r.clasificacion.autolesion = True
    assert not documentos.se_puede(r)
    assert not documentos.se_puede(flujo.Resultado("remision", False, motivo="sin_categoria"))


def test_los_codigos_de_la_tabla_se_muestran_con_tildes():
    etiquetas = rutas.cargar("documentos")["etiquetas"]
    for f in rutas.rutas():
        assert {f["categoria"], f["tipo_responsabilidad"], f["prioridad"]} <= set(etiquetas), f["id"]
