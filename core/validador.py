"""Validador (código): toda norma citada en la explicación debe estar en la fila."""
import re

from core import rutas
from core.texto import normalizar

_NORMA = re.compile(
    r"\b(ley|decreto|resolucion|acuerdo|circular|sentencia)(?:\s+ley)?\s+"
    r"(?:numero\s+|no?\.?\s*|n[°º]\s*)?([a-z]{0,3}-?\d[\d.\-]*)"
    r"(?:\s*(?:de|del|/)\s*(?:ano\s+)?(\d{4}))?"
)
_ARTICULOS = re.compile(r"\b(?:articulos?|arts?\.?)\s*(\d+(?:\s*(?:,|y|e|a|al)\s*\d+)*)")
_CODIGO = re.compile(r"\bcodigo\s+(?:de\s+la\s+|de\s+los\s+|del\s+|de\s+|nacional\s+de\s+)?([a-z]+)")


def _normas(texto: str) -> set[tuple[str, str, str]]:
    return {
        (tipo, re.sub(r"\D", "", numero), anio)
        for tipo, numero, anio in _NORMA.findall(normalizar(texto))
    }


def _articulos(texto: str) -> set[str]:
    return {n for grupo in _ARTICULOS.findall(normalizar(texto)) for n in re.findall(r"\d+", grupo)}


def _codigos(texto: str) -> set[str]:
    return set(_CODIGO.findall(normalizar(texto)))


def es_valida(explicacion: dict[str, str], fila: dict) -> bool:
    texto = " ".join(explicacion.values())
    fuente = " ".join(
        " ".join(v) if isinstance(v, list) else str(v)
        for c, v in fila.items()
        if c not in ("id", "condiciones", "metodos")
    )

    en_fila = _normas(fuente)
    for tipo, numero, anio in _normas(texto):
        if not any(t == tipo and n == numero and (not anio or a == anio) for t, n, a in en_fila):
            return False
    if not _articulos(texto) <= _articulos(fuente):
        return False
    if not _codigos(texto) <= _codigos(fuente):
        return False
    if "constitucion" in normalizar(texto) and "constitucion" not in normalizar(fuente):
        return False

    # Tampoco puede nombrar la autoridad de otra fila de la tabla.
    texto_n, fuente_n = normalizar(texto), normalizar(fuente)
    return not any(
        normalizar(f["autoridad"]) in texto_n and normalizar(f["autoridad"]) not in fuente_n
        for f in rutas.rutas()
    )
