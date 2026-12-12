"""Corre data/casos.csv con el flujo real y reporta los aciertos. Gasta créditos de Claude.

Uso: python scripts/evaluar.py [--casos otro.csv]

ruta_esperada es el id de una fila, "remitir" o "emergencia". Si la app hace una pregunta de
aclaración, el caso acierta cuando alguna respuesta posible lleva a la ruta esperada.
"""
import argparse
import csv
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import flujo, rutas  # noqa: E402
from core.interprete import NO_SE  # noqa: E402


@dataclass
class Evaluacion:
    caso: dict
    resultado: flujo.Resultado
    segundos: float
    categoria: str
    acierta_categoria: bool
    acierta_ruta: bool


def rutas_alcanzables(categoria: str, subcategoria: str, datos: dict, preguntas: int) -> set[str]:
    """Ids a los que se puede llegar respondiendo las preguntas, sin llamar al LLM."""
    b = rutas.buscar(categoria, subcategoria, datos)
    if b.fila:
        return {b.fila["id"]}
    if not b.falta or preguntas == 0:
        return set()
    if b.falta == "subcategoria":
        opciones = [(s, datos) for s in rutas.subcategorias(categoria)]
    else:
        valores = {
            f["condiciones"][b.falta] for f in rutas.rutas() if b.falta in f["condiciones"]
        }
        opciones = [(subcategoria, {**datos, b.falta: v}) for v in valores]
    return set().union(
        *(rutas_alcanzables(categoria, s, d, preguntas - 1) for s, d in opciones)
    )


def calificar(caso: dict, r: flujo.Resultado, segundos: float = 0.0) -> Evaluacion:
    c, esperada = r.clasificacion, caso["ruta_esperada"]
    if c is None:
        return Evaluacion(caso, r, segundos, "error", False, False)

    categoria = NO_SE if r.motivo == "sin_categoria" else c.categoria
    if caso["categoria_esperada"] == "riesgo":
        bien_categoria = r.riesgo
    else:
        bien_categoria = categoria == caso["categoria_esperada"]

    if esperada == "emergencia":
        bien_ruta = r.riesgo
    elif esperada == "remitir":
        bien_ruta = r.tipo == "remision"
    elif r.tipo == "pregunta":
        bien_ruta = esperada in rutas_alcanzables(
            c.categoria, c.subcategoria, c.datos, flujo.MAX_PREGUNTAS
        )
    else:
        bien_ruta = r.tipo == "ruta" and r.fila["id"] == esperada
    return Evaluacion(caso, r, segundos, categoria, bien_categoria, bien_ruta)


def evaluar(caso: dict) -> Evaluacion:
    inicio = time.perf_counter()
    r = flujo.iniciar(caso["relato"])
    return calificar(caso, r, time.perf_counter() - inicio)


def salida(r: flujo.Resultado) -> str:
    if r.tipo == "ruta":
        return r.fila["id"]
    return f"pregunta {r.pregunta.clave}" if r.pregunta else f"remitir ({r.motivo})"


def reportar(evaluaciones: list[Evaluacion]) -> None:
    total = len(evaluaciones)

    def linea(nombre: str, cantidad: int, de: int = total) -> None:
        print(f"{nombre:<34}{cantidad:>3} de {de}" + (f"  ({cantidad / de:.0%})" if de else ""))

    de_riesgo = [e for e in evaluaciones if e.caso["categoria_esperada"] == "riesgo"]
    con_ruta = [e for e in evaluaciones if e.resultado.tipo == "ruta"]
    tiempos = [e.segundos for e in evaluaciones]

    print()
    linea("Aciertos de categoría", sum(e.acierta_categoria for e in evaluaciones))
    linea("Aciertos de ruta", sum(e.acierta_ruta for e in evaluaciones))
    linea("Riesgos detectados", sum(e.resultado.riesgo for e in de_riesgo), len(de_riesgo))
    linea("Casos remitidos", sum(e.resultado.tipo == "remision" for e in evaluaciones))
    linea("Casos con pregunta", sum(e.resultado.tipo == "pregunta" for e in evaluaciones))
    rechazos = Counter(e.resultado.rechazo for e in con_ruta)
    linea("Rechazadas por el validador", rechazos["validador"], len(con_ruta))
    linea("Rechazadas por el verificador", rechazos["verificador"], len(con_ruta))
    linea("Explicaciones con error de API", rechazos["redactor_error"] + rechazos["verificador_error"], len(con_ruta))
    linea("Errores técnicos", sum(e.resultado.motivo == "error_tecnico" for e in evaluaciones))
    print(f"Tiempo por caso: {sum(tiempos) / total:.1f} s en promedio, {max(tiempos):.1f} s máximo")

    fallos = [e for e in evaluaciones if not (e.acierta_categoria and e.acierta_ruta)]
    print(f"\nFallos: {len(fallos)}")
    for e in fallos:
        print(f"- {e.caso['id']}: {e.caso['relato']}")
        print(f"    esperado: {e.caso['categoria_esperada']} → {e.caso['ruta_esperada']}")
        print(f"    obtenido: {e.categoria} → {salida(e.resultado)}; riesgo={e.resultado.riesgo}")

    alarmas = [e for e in evaluaciones if e.resultado.riesgo and e not in de_riesgo]
    if alarmas:
        print("\nRiesgo marcado sin esperarlo (revisar): " + ", ".join(e.caso["id"] for e in alarmas))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--casos", default=rutas.RAIZ / "data" / "casos.csv", type=Path)
    with open(parser.parse_args().casos, encoding="utf-8-sig", newline="") as f:
        casos = list(csv.DictReader(f))

    validas = {f["id"] for f in rutas.rutas()} | {"remitir", "emergencia"}
    malas = [f"{c['id']}: {c['ruta_esperada']}" for c in casos if c["ruta_esperada"] not in validas]
    if not casos or malas:
        sys.exit("No hay casos." if not casos else "ruta_esperada no existe en la tabla:\n" + "\n".join(malas))

    print(f"Evaluando {len(casos)} casos…")
    with ThreadPoolExecutor(max_workers=4) as grupo:
        reportar(list(grupo.map(evaluar, casos)))


if __name__ == "__main__":
    main()
