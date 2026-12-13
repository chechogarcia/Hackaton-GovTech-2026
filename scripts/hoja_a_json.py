"""Convierte el CSV de la hoja de los abogados en data/rutas.json, si no tiene errores.

Uso: python scripts/hoja_a_json.py tabla.csv [--revisar]
"""
import argparse
import csv
import io
import json
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import rutas  # noqa: E402
from core.texto import normalizar  # noqa: E402

COLUMNAS = [
    "id", "categoria", "subcategoria", "tipo_responsabilidad", "descripcion_corta", "ejemplos",
    "condiciones", "autoridad", "requisito_previo", "norma", "texto_norma", "si_falla", "llevar",
    "canal_alternativo", "fuente",
]
PUEDEN_IR_VACIAS = {"condiciones", "si_falla", "llevar", "canal_alternativo"}
# Opcionales: si la hoja no las trae, la app funciona sin ellas.
TEXTOS_OPCIONALES = ["autoridad_competente", "alcance", "fundamento", "acudir_a", "abogado", "seguridad"]
OPCIONALES = [*TEXTOS_OPCIONALES, "estrategia", "prioridad", "metodos", "activa_con", "sedes", "abogado_por_monto"]
CODIGOS = ("id", "categoria", "subcategoria", "tipo_responsabilidad")
TIPOS = {"contractual", "extracontractual", "no_aplica"}


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    datos = ruta.read_bytes()
    try:
        texto = datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = datos.decode("cp1252")  # Excel en español
    encabezado = texto.split("\n", 1)[0]
    separador = ";" if encabezado.count(";") > encabezado.count(",") else ","
    filas = csv.DictReader(io.StringIO(texto, newline=""), delimiter=separador)
    return [
        {(c or "").strip(): (v or "").strip() for c, v in fila.items() if isinstance(v, str | None)}
        for fila in filas
    ]


def _lista(texto: str) -> list[str]:
    return [p.strip() for p in texto.split(";") if p.strip()]


def _codigo(texto: str) -> str:
    return normalizar(texto).replace(" ", "_")


def convertir(hoja: list[dict[str, str]]) -> tuple[list[dict], list[str], list[str]]:
    """Devuelve (filas, errores, avisos). Con errores no se debe escribir la tabla."""
    filas, errores, avisos = [], [], []
    if not hoja:
        return [], ["La hoja no tiene filas."], []
    faltan = [c for c in COLUMNAS if c not in hoja[0]]
    if faltan:
        return [], [f"Faltan columnas: {', '.join(faltan)}"], []

    for numero, original in enumerate(hoja, start=2):
        if not any(original.values()):
            continue
        fila = {c: original[c] for c in COLUMNAS}
        lugar = f"Fila {numero} ({fila['id'] or 'sin id'})"
        for c in COLUMNAS:
            if not fila[c] and c not in PUEDEN_IR_VACIAS:
                errores.append(f"{lugar}: falta {c}")
            if "no verificado" in normalizar(fila[c]):
                errores.append(f"{lugar}: {c} dice NO VERIFICADO")
        for c in CODIGOS:
            fila[c] = _codigo(fila[c])
        for c in ("requisito_previo", "canal_alternativo"):
            if normalizar(fila[c]).strip(".") in ("", "ninguno", "ninguna", "no"):
                fila[c] = "ninguno"
        if fila["tipo_responsabilidad"] and fila["tipo_responsabilidad"] not in TIPOS:
            errores.append(f"{lugar}: tipo_responsabilidad no válido: {fila['tipo_responsabilidad']}")

        condiciones = {}
        for parte in _lista(fila["condiciones"]):
            clave, igual, valor = parte.partition("=")
            if not (igual and clave.strip() and valor.strip()):
                errores.append(f"{lugar}: la condición «{parte}» no tiene la forma clave=valor")
                continue
            clave = _codigo(clave)
            condiciones[clave] = valor.strip() if clave == "municipio" else _codigo(valor)
        fila["condiciones"] = condiciones
        # Columna opcional: mientras falte una aprobación, la app avisa que está en revisión.
        # «Sin firma» en aval_profesional significa que falta el visto bueno de un abogado.
        firmada = normalizar(original.get("aval_profesional", "")) != "sin firma"
        fila["aprobada"] = normalizar(original.get("aprobada", "")) == "si" and firmada
        for c in OPCIONALES:
            valor = original.get(c, "")
            fila[c] = valor if c in TEXTOS_OPCIONALES else _codigo(valor)
        fila["metodos"] = [_codigo(m) for m in _lista(original.get("metodos", ""))]
        for m in set(fila["metodos"]) - set(rutas.cargar("mecanismos")):
            errores.append(f"{lugar}: el método {m} no está en data/mecanismos.json")
        if fila["abogado_por_monto"] not in ("", "si", "arriendo"):
            errores.append(f"{lugar}: abogado_por_monto debe ser «si», «arriendo» o vacío")
        fila["sedes"] = _lista(original.get("sedes", ""))
        for s in set(fila["sedes"]) - set(rutas.cargar("sedes")):
            errores.append(f"{lugar}: la sede {s} no está en data/sedes.json")
        if fila["estrategia"] in rutas.PRIMERO_ACUERDO and not fila["acudir_a"]:
            avisos.append(f"{lugar}: falta acudir_a, la entidad a la que se va si no hay acuerdo")
        fila["ejemplos"], fila["llevar"] = _lista(fila["ejemplos"]), _lista(fila["llevar"])
        filas.append(fila)

    pendientes = sum(not f["aprobada"] for f in filas)
    if pendientes:
        avisos.append(f"{pendientes} de {len(filas)} filas sin «si» en aprobada o sin firma de un abogado")

    ids = [f["id"] for f in filas]
    errores += [f"El id {i} está repetido" for i in sorted({i for i in ids if i and ids.count(i) > 1})]

    descripciones, preguntas = rutas.cargar("categorias"), rutas.cargar("preguntas")
    for categoria in sorted({f["categoria"] for f in filas} - set(descripciones) - {""}):
        errores.append(f"La categoría {categoria} no tiene descripción en data/categorias.json")
    claves = {c for f in filas for c in [*f["condiciones"], f["activa_con"]] if c}
    for clave in sorted(claves - set(preguntas)):
        avisos.append(f"La condición {clave} no tiene pregunta en data/preguntas.json")

    for a, b in combinations(filas, 2):
        mismo_caso = all(a[c] == b[c] for c in ("categoria", "subcategoria"))
        se_distinguen = any(
            normalizar(a["condiciones"][c]) != normalizar(b["condiciones"][c])
            for c in a["condiciones"].keys() & b["condiciones"].keys()
        )
        misma_ruta = all(a[c] == b[c] for c in ("autoridad", "requisito_previo", "norma"))
        if mismo_caso and not se_distinguen and not misma_ruta:
            avisos.append(
                f"{a['id']} y {b['id']} pueden coincidir a la vez: esos casos se remitirán a una "
                "persona. Diferéncienlas con la misma condición y valores distintos"
            )
    return filas, errores, avisos


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", type=Path)
    parser.add_argument("--revisar", action="store_true", help="solo revisa, no escribe")
    args = parser.parse_args()

    filas, errores, avisos = convertir(leer_csv(args.csv))
    for titulo, mensajes in (("ERRORES", errores), ("AVISOS", avisos)):
        if mensajes:
            print(f"{titulo}:\n" + "\n".join(f"- {m}" for m in mensajes) + "\n")
    if errores:
        print("No se cambió data/rutas.json. Corrijan los errores y vuelvan a exportar.")
        sys.exit(1)
    if args.revisar:
        print(f"{len(filas)} filas sin errores. No se escribió nada (--revisar).")
        return
    destino = rutas.RAIZ / "data" / "rutas.json"
    texto = json.dumps(filas, ensure_ascii=False, indent=2) + "\n"
    destino.write_text(texto, encoding="utf-8", newline="\n")
    print(f"{len(filas)} filas escritas en data/rutas.json")


if __name__ == "__main__":
    main()
