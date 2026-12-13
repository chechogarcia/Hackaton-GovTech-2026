"""Días hábiles en Colombia, con código y sin servicios externos.

Festivos según la Ley 51 de 1983 (art. 1): fijos, trasladables al lunes y los que dependen
de la Pascua. Las normas y sus fuentes están en data/peticion.json.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

_FIJOS = ((1, 1), (5, 1), (7, 20), (8, 7), (12, 8), (12, 25))
_AL_LUNES = ((1, 6), (3, 19), (6, 29), (8, 15), (10, 12), (11, 1), (11, 11))
# Días después del domingo de Pascua: Ascensión (+39), Corpus (+60) y Sagrado Corazón (+68)
# se trasladan al lunes siguiente; jueves y viernes santos no se trasladan.
_PASCUA_FIJOS = (-3, -2)
_PASCUA_AL_LUNES = (39, 60, 68)


def pascua(anio: int) -> date:
    """Domingo de Pascua (algoritmo anónimo gregoriano)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(anio, mes, dia)


def _lunes(d: date) -> date:
    """El mismo día si es lunes; si no, el lunes siguiente."""
    return d + timedelta(days=(7 - d.weekday()) % 7)


@lru_cache(maxsize=32)
def festivos(anio: int) -> frozenset[date]:
    p = pascua(anio)
    dias = {date(anio, m, d) for m, d in _FIJOS}
    dias |= {_lunes(date(anio, m, d)) for m, d in _AL_LUNES}
    dias |= {p + timedelta(days=n) for n in _PASCUA_FIJOS}
    dias |= {_lunes(p + timedelta(days=n)) for n in _PASCUA_AL_LUNES}
    return frozenset(dias)


def es_habil(d: date) -> bool:
    return d.weekday() < 5 and d not in festivos(d.year)


def sumar_habiles(desde: date, dias: int) -> date:
    """El día hábil número `dias` contado desde el día siguiente a `desde`."""
    if dias < 1:
        raise ValueError("dias debe ser al menos 1")
    d, contados = desde, 0
    while contados < dias:
        d += timedelta(days=1)
        if es_habil(d):
            contados += 1
    return d


def habiles_entre(desde: date, hasta: date) -> int:
    """Días hábiles después de `desde` y hasta `hasta`, incluido. Negativo si ya pasó."""
    if hasta < desde:
        return -habiles_entre(hasta, desde)
    n, d = 0, desde
    while d < hasta:
        d += timedelta(days=1)
        n += es_habil(d)
    return n


MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def fecha_larga(d: date) -> str:
    """«martes 5 de enero de 2027»."""
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"
