"""Carga datos simulados para la demo del panel, marcados con simulado = true.

Uso: python scripts/simular_registros.py [--cantidad 1500]   reemplaza los simulados anteriores
     python scripts/simular_registros.py --borrar            solo los elimina

Los registros reales nunca se tocan.
"""
import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import db, divipola, rutas  # noqa: E402

SEMANAS = 12
SIN_CATEGORIA = 0.05  # suposición para la demo, no una medición
PESOS = {
    "11001": 30, "05001": 14, "76001": 12, "08001": 8, "13001": 6, "25754": 6, "68001": 5,
    "54001": 4, "66001": 4, "73001": 3, "50001": 3, "17001": 2, "41001": 2, "52001": 2,
}
COLUMNAS = (
    "fecha", "municipio", "departamento", "categoria", "subcategoria", "tipo_responsabilidad",
    "ruta_id", "remitido", "motivo_remision", "categoria_sugerida", "riesgo", "canal", "simulado",
)


def generar(cantidad: int, hoy: date, semilla: int = 2026) -> list[tuple]:
    azar = random.Random(semilla)
    municipios = [m for m in divipola.municipios() if m in PESOS or m.endswith("001")]
    pesos = [PESOS.get(m, 0.3) for m in municipios]
    inicio = hoy - timedelta(days=hoy.weekday() + 7 * (SEMANAS - 1))
    dias = (hoy - inicio).days + 1
    filas = []
    for _ in range(cantidad):
        municipio = azar.choices(municipios, pesos)[0]
        comunes = (inicio + timedelta(days=azar.randrange(dias)), municipio, municipio[:2])
        canal = azar.choices(["whatsapp", "web"], [7, 3])[0]
        riesgo = azar.random() < 0.06
        suerte = azar.random()
        f = azar.choice(rutas.rutas())
        sugerida = None
        if suerte < SIN_CATEGORIA:
            detalle = ("no_se", None, None, None, True, "sin_categoria")
            sugerida = azar.choice([*rutas.cargar("areas"), None])
        elif suerte < SIN_CATEGORIA + 0.08:
            motivo = azar.choice(["datos_insuficientes", "varias_rutas"])
            detalle = (f["categoria"], f["subcategoria"], None, None, True, motivo)
        else:
            detalle = (
                f["categoria"], f["subcategoria"], f["tipo_responsabilidad"], f["id"], False, None,
            )
        filas.append((*comunes, *detalle, sugerida, riesgo, canal, True))
    return filas


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cantidad", type=int, default=1500)
    parser.add_argument("--borrar", action="store_true")
    args = parser.parse_args()

    db.crear_tablas()
    with db.conexion() as c:
        borrados = c.execute("delete from registros_anonimos where simulado").rowcount
        print(f"{borrados} registros simulados anteriores eliminados")
        if args.borrar:
            return
        with c.cursor() as cursor:
            with cursor.copy(f"copy registros_anonimos ({', '.join(COLUMNAS)}) from stdin") as copia:
                for fila in generar(args.cantidad, date.today()):
                    copia.write_row(fila)
    print(f"{args.cantidad} registros simulados cargados")


if __name__ == "__main__":
    main()
