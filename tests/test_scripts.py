import pytest

from core import flujo
from core.interprete import Clasificacion
from scripts import evaluar, hoja_a_json


def hoja(**cambios):
    base = {c: "x" for c in hoja_a_json.COLUMNAS}
    return {
        **base, "id": "a1", "categoria": "Arriendo", "subcategoria": "Depósito no devuelto",
        "tipo_responsabilidad": "no aplica", "ejemplos": "uno; dos;", "condiciones": "",
        "requisito_previo": "Ninguno.", "canal_alternativo": "", "llevar": "cédula; contrato", "aprobada": "Sí",
        **cambios,
    }


def test_convierte_y_normaliza():
    filas, errores, avisos = hoja_a_json.convertir([hoja(condiciones="hay_menores = Sí")])
    f = filas[0]
    assert not errores and not avisos
    assert (f["categoria"], f["subcategoria"]) == ("arriendo", "deposito_no_devuelto")
    assert (f["tipo_responsabilidad"], f["condiciones"]) == ("no_aplica", {"hay_menores": "si"})
    assert (f["ejemplos"], f["llevar"]) == (["uno", "dos"], ["cédula", "contrato"])
    assert (f["requisito_previo"], f["canal_alternativo"]) == ("ninguno", "ninguno")


@pytest.mark.parametrize("cambio,error", [
    ({"norma": ""}, "falta norma"),
    ({"norma": "no verificado"}, "NO VERIFICADO"),
    ({"tipo_responsabilidad": "penal"}, "no válido"),
    ({"condiciones": "hay_menores"}, "clave=valor"),
    ({"categoria": "inventada"}, "no tiene descripción"),
])
def test_errores(cambio, error):
    assert any(error in e for e in hoja_a_json.convertir([hoja(**cambio)])[1])


def test_aprobada_es_opcional():
    sin_columna = hoja()
    del sin_columna["aprobada"]
    filas, errores, avisos = hoja_a_json.convertir([sin_columna, hoja(id="a2")])
    assert [f["aprobada"] for f in filas] == [False, True] and not errores
    assert any("1 de 2" in a for a in avisos)


def test_id_repetido_y_columna_faltante():
    assert any("repetido" in e for e in hoja_a_json.convertir([hoja(), hoja()])[1])
    incompleta = hoja()
    del incompleta["fuente"]
    assert "fuente" in hoja_a_json.convertir([incompleta])[1][0]


def test_avisa_si_dos_filas_chocan():
    def avisos(a, b):
        return hoja_a_json.convertir([
            hoja(condiciones=a), hoja(id="a2", autoridad="otra", condiciones=b)
        ])[2]

    assert avisos("", "hay_menores=si")
    assert not avisos("hay_menores=no", "hay_menores=si")


@pytest.mark.parametrize("separador,codificacion", [(",", "utf-8-sig"), (";", "cp1252")])
def test_lee_google_sheets_y_excel(tmp_path, separador, codificacion):
    archivo = tmp_path / "t.csv"
    valores = ["cédula" if c == "llevar" else "x" for c in hoja_a_json.COLUMNAS]
    texto = separador.join(hoja_a_json.COLUMNAS) + "\r\n" + separador.join(valores) + "\r\n"
    archivo.write_bytes(texto.encode(codificacion))
    assert hoja_a_json.leer_csv(archivo)[0]["llevar"] == "cédula"


def test_calificar():
    c = Clasificacion("cuota_alimentos", "incumplimiento", "alta", False, {})
    pregunta = flujo.Resultado(
        "pregunta", False, c, pregunta=flujo.Pregunta("hay_menores", "", {})
    )

    def ruta_bien(esperada, r, categoria="cuota_alimentos"):
        caso = {"id": "1", "relato": "", "categoria_esperada": categoria, "ruta_esperada": esperada}
        return evaluar.calificar(caso, r).acierta_ruta

    from core import rutas
    for f in rutas.rutas():
        if f["categoria"] == "cuota_alimentos" and f["subcategoria"] == "incumplimiento":
            assert ruta_bien(f["id"], pregunta)
    assert not ruta_bien("otra_fila", pregunta)
    assert not ruta_bien("remitir", pregunta)
    remision = flujo.Resultado("remision", True, c, motivo="varias_rutas")
    assert ruta_bien("remitir", remision) and ruta_bien("emergencia", remision, "riesgo")
    error = flujo.Resultado("remision", False, motivo="error_tecnico")
    assert not ruta_bien("remitir", error)
