"""Convierte el directorio nacional de los abogados (CSV) en data/directorio.json.

Uso: python scripts/directorio_a_json.py directorio_nacional.csv

Deja solo los tipos de lugar que usa la app, limpia los datos que no sirven («NO INFORMA») y, en
Bogotá, estima la ubicación con la calle y la carrera: casi todas las filas traen la coordenada
del centro de la ciudad, que no permite saber cuál queda más cerca.
"""
import csv
import json
import math
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core.texto import normalizar  # noqa: E402

BOGOTA = "11001"
CENTRO = ("4.649251", "-74.106992")  # coordenada genérica de Bogotá en el CSV
TIPOS = {
    "alcaldia", "casa_justicia", "centro_conciliacion_consultorio", "centro_conciliacion_publico",
    "comisaria_familia", "comisaria_familia_por_confirmar", "consultorio_juridico",
    "consultorio_juridico_sede_universidad", "defensoria_casa_derechos", "defensoria_conciliacion",
    "defensoria_regional", "icbf_centro_zonal", "personeria",
}
# Los centros de superintendencias, tránsito o hacienda solo atienden sus propios asuntos.
PUBLICO_GENERAL = re.compile(r"personer|procurad|defensor|alcald|alcadia|municipio|policia nacional")
ESPECIALES = re.compile(r"moviles|caiva")  # no reciben público general en una sede
# PA00565: «Carrera 69 No 14-30»; el consultorio de la misma universidad dice «Calle 69 # 14-30».
CONTRADICTORIOS = {"PA00565"}
SIN_DATO = re.compile(r"no informa|no tiene|sin registrar|##|@|nodisponible", re.I)
HORA = re.compile(r"\d{1,2}\s*(:\d\d)?\s*(a|p)\.?\s*\.?m|\d:\d\d|24 horas|\b\d{1,2} a \d{1,2}\b", re.I)
NO_ES_HORARIO = re.compile(r"^(cra|cr|carrera|calle|cl|avenida|av)\b", re.I)
AVENIDAS = {"caracas": 14, "autopista norte": 45, "boyaca": 72, "ciudad de cali": 86}
CALLE = re.compile(r"\b(?:calle|clle|cll|cl|diagonal|diag|dg)\b\.?\s*(\d+)\D+(\d+)")
CARRERA = re.compile(r"\b(?:carrera|carera|cra|kra|kr|cr|transversal|transv|tr)\b\.?\s*(\d+)\D+(\d+)")
MENORES = {"de", "del", "la", "las", "los", "y", "e", "para", "a", "el", "en"}


def malla(direccion: str) -> tuple[int, int] | None:
    """(calle, carrera) de una dirección de Bogotá; el sur y el este son negativos."""
    s = re.sub("[º°]", "", normalizar(direccion))
    for nombre, carrera in AVENIDAS.items():
        s = re.sub(rf"(av\w*\.?\s*(carrera\.?\s*\d+\s*\(?)?)?{nombre}\)?", f"carrera {carrera}", s)
    calle, carrera = CALLE.search(s), CARRERA.search(s)
    if calle and (not carrera or calle.start() < carrera.start()):
        y, x = int(calle[1]), int(calle[2])
    elif carrera:
        y, x = int(carrera[2]), int(carrera[1])
    else:
        return None
    y = -y if "sur" in s else y
    x = -x if re.search(r"\beste\b", s) else x
    return (y, x) if abs(y) < 240 and abs(x) < 150 else None


def _terminos(p: tuple[int, int]) -> list[float]:
    y, x = p
    return [1, y, x, x * y, y * y]


def _ajustar(puntos: list, valores: list) -> list[float]:
    """Mínimos cuadrados por eliminación de Gauss, para no agregar una dependencia."""
    A = [_terminos(p) for p in puntos]
    n = len(A[0])
    M = [
        [sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * v for r, v in zip(A, valores))]
        for i in range(n)
    ]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                q = M[r][i] / M[i][i]
                M[r] = [a - q * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def ubicar_bogota(filas: list[dict]):
    """Aprende de las sedes con coordenada exacta a pasar de calle y carrera a coordenadas."""
    control = [
        (p, float(f["lat"]), float(f["lon"]))
        for f in filas
        if f["codigo_municipio"] == BOGOTA and f["lat"] and (f["lat"], f["lon"]) != CENTRO
        and (p := malla(f["direccion"]))
    ]

    def estimar(muestra, p):
        puntos = [m[0] for m in muestra]
        return [
            sum(a * t for a, t in zip(_ajustar(puntos, [m[i] for m in muestra]), _terminos(p)))
            for i in (1, 2)
        ]

    errores = []
    for i, (p, lat, lon) in enumerate(control):
        a, o = estimar(control[:i] + control[i + 1:], p)
        errores.append(math.hypot((a - lat) * 111, (o - lon) * 110.6))
    print(f"Bogotá: {len(control)} sedes de control, error típico {sorted(errores)[len(errores) // 2]:.1f} km")
    return lambda direccion: estimar(control, p) if (p := malla(direccion)) else None


def nombre_claro(nombre: str) -> str:
    nombre = re.sub(r"\s*\(?programa presencial\)?|\s*\(Bogotá D\.C\.\)", "", nombre).strip(" .")
    palabras = []
    for p in nombre.split():
        # Las siglas cortas con guion («-FUAC-») se dejan igual.
        if p.isupper() and p.lower() in MENORES and palabras:
            p = p.lower()
        elif p.isupper() and len(p) > 1 and not p.startswith(("-", "(")):
            p = p.capitalize()
        palabras.append(p)
    return re.sub(r"^Cz ", "Centro zonal del ICBF ", " ".join(palabras))


def limpiar(fila: dict, estimar) -> dict | None:
    tipo, clave = fila["tipo"], normalizar(fila["nombre"])
    if "San Andrés Isla" in fila["direccion"]:  # la fuente la registra en Providencia
        fila = {**fila, "codigo_municipio": "88001"}
    if tipo not in TIPOS or not fila["codigo_municipio"] or fila["id"] in CONTRADICTORIOS:
        return None
    if tipo == "centro_conciliacion_publico" and not PUBLICO_GENERAL.search(clave):
        return None
    if tipo == "comisaria_familia" and ESPECIALES.search(clave):
        return None
    if "dirección registrada está en" in fila["nota"]:
        return None  # la dirección es de otra ciudad: mejor el consultorio real más cercano
    direccion = "" if SIN_DATO.search(fila["direccion"]) else fila["direccion"].strip(' "')
    direccion = re.sub(r"\s+X$", "", direccion)
    telefono = "" if SIN_DATO.search(fila["telefono"]) else fila["telefono"].strip()
    if tipo == "comisaria_familia":  # extensiones internas: «67590-91-92 3045905412»
        telefono = re.sub(r"^\d{5}(-\d+)*-?(\s+|$)", "", telefono)
    if not direccion and not telefono and tipo not in ("alcaldia", "comisaria_familia_por_confirmar"):
        return None  # la alcaldía se conserva: da la ubicación del municipio
    horario = " ".join(fila["horario"].replace('"', "").split())
    if not HORA.search(horario) or NO_ES_HORARIO.search(horario):
        horario = ""
    nombre = nombre_claro(fila["nombre"])
    if tipo == "centro_conciliacion_consultorio" or tipo == "centro_conciliacion_publico":
        nombre = f"Centro de conciliación, {nombre}"
    punto = [float(fila["lat"]), float(fila["lon"])] if fila["lat"] and fila["lon"] else None
    if fila["codigo_municipio"] == BOGOTA and (fila["lat"], fila["lon"]) == CENTRO:
        punto = estimar(direccion)
    aviso = fila["nota"] if tipo.endswith(("_por_confirmar", "_sede_universidad")) else ""
    return {
        "id": fila["id"], "tipo": tipo, "nombre": nombre, "municipio": fila["codigo_municipio"],
        "direccion": direccion, "telefono": telefono, "horario": horario,
        "punto": [round(v, 4) for v in punto] if punto else None,
        "nota": re.sub(r"\s*Coordenada aproximada.*|\s*El teléfono es.*", "", aviso).strip(),
        "fuente": fila["fuente"],
    }


def completar_municipios(filas: list[dict]) -> None:
    """Agrega a data/divipola.json los municipios que faltan. Los que ya estaban son `principales`:
    si un nombre se repite («Armenia», «Rionegro»), gana el principal."""
    archivo = RAIZ / "data" / "divipola.json"
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    datos["principales"] = datos.get("principales") or sorted(datos["municipios"])
    for f in filas:
        if f["tipo"] == "alcaldia" and f["codigo_municipio"]:
            datos["municipios"].setdefault(f["codigo_municipio"], f["municipio"])
    datos["municipios"] = dict(sorted(datos["municipios"].items()))
    datos["nota"] = "Códigos DIVIPOLA tomados del Directorio de entidades públicas del MinTIC (datos.gov.co, kqut-4h4r)."
    archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(datos['municipios'])} municipios en data/divipola.json")


def main(ruta: str) -> None:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    completar_municipios(filas)
    estimar = ubicar_bogota(filas)
    vistos: dict[tuple, dict] = {}
    for fila in filas:
        lugar = limpiar(fila, estimar)
        if not lugar:
            continue
        huella = (lugar["tipo"], lugar["municipio"], normalizar(lugar["nombre"]), normalizar(lugar["direccion"]))
        if huella not in vistos or (lugar["horario"] and not vistos[huella]["horario"]):
            vistos[huella] = lugar
    lugares = list(vistos.values())
    texto = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in lugares)
    (RAIZ / "data" / "directorio.json").write_text(f"[\n{texto}\n]\n", encoding="utf-8", newline="\n")
    print(f"{len(lugares)} de {len(filas)} lugares escritos en data/directorio.json")


if __name__ == "__main__":
    main(sys.argv[1])
