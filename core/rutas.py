"""Carga de tablas y buscador determinista. Aquí nunca interviene un LLM."""
import json
from dataclasses import dataclass
from functools import lru_cache

from core.config import RAIZ
from core.texto import normalizar

NINGUNA = "ninguna"
DESCONOCIDO = "desconocido"
OTRO = "otro"


@lru_cache
def cargar(nombre: str):
    return json.loads((RAIZ / "data" / f"{nombre}.json").read_text(encoding="utf-8"))


def rutas() -> list[dict]:
    return cargar("rutas")


def categorias() -> list[str]:
    return sorted({f["categoria"] for f in rutas()})


def subcategorias(categoria: str | None = None) -> list[str]:
    return sorted({f["subcategoria"] for f in rutas() if categoria in (None, f["categoria"])})


def valores_de_condiciones() -> dict[str, list[str]]:
    """Claves de condiciones de la tabla y sus valores posibles (sin municipio, que es libre)."""
    claves: dict[str, set[str]] = {}
    for fila in rutas():
        for clave, valor in fila["condiciones"].items():
            if clave != "municipio":
                claves.setdefault(clave, set()).add(valor)
    for valores in claves.values():
        # "otro" permite decir que el caso no es ninguno de los de la tabla.
        valores |= {"si", "no"} if valores <= {"si", "no"} else {OTRO}
    return {clave: sorted(valores) for clave, valores in sorted(claves.items())}


def en_revision() -> bool:
    """True si hay datos de prueba o filas que los abogados no han aprobado."""
    prueba = "PRUEBA" in json.dumps([rutas(), cargar("remision")], ensure_ascii=False)
    return prueba or not all(f.get("aprobada") for f in rutas())


@dataclass
class Busqueda:
    fila: dict | None = None
    falta: str | None = None  # dato que hay que preguntar
    motivo: str | None = None  # motivo de remisión


def _misma_ruta(filas: list[dict]) -> bool:
    return len({(f["autoridad"], f["requisito_previo"], f["norma"]) for f in filas}) == 1


def buscar(categoria: str, subcategoria: str, datos: dict[str, str]) -> Busqueda:
    de_categoria = [f for f in rutas() if f["categoria"] == categoria]
    if not de_categoria:
        return Busqueda(motivo="sin_categoria")

    if subcategoria == NINGUNA:
        if len({f["subcategoria"] for f in de_categoria}) > 1 and not _misma_ruta(de_categoria):
            return Busqueda(falta="subcategoria", motivo="varias_rutas")
        filas = de_categoria
    else:
        filas = [f for f in de_categoria if f["subcategoria"] == subcategoria]

    posibles, completas, faltantes = [], [], []
    for fila in filas:
        dato = {c: datos.get(c) or DESCONOCIDO for c in fila["condiciones"]}
        if any(
            dato[c] != DESCONOCIDO and normalizar(dato[c]) != normalizar(v)
            for c, v in fila["condiciones"].items()
        ):
            continue
        posibles.append(fila)
        sin_saber = [c for c in dato if dato[c] == DESCONOCIDO]
        if sin_saber:
            faltantes += sin_saber
        else:
            completas.append(fila)

    if not posibles:
        return Busqueda(motivo="sin_categoria")
    if completas and _misma_ruta(posibles):
        return Busqueda(fila=completas[0])
    if faltantes:
        return Busqueda(falta=faltantes[0], motivo="datos_insuficientes")
    return Busqueda(motivo="varias_rutas")
