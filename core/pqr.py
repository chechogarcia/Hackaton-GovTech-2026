"""Sugerencias locales para PQR. Nunca cambian el destinatario escrito por la persona."""
import json
import re
import unicodedata
from pathlib import Path

CATALOGO = json.loads((Path(__file__).resolve().parents[1] / "data/pqr.json").read_text(encoding="utf-8"))
GRUPOS = CATALOGO["grupos"]
OTRA = "Otra entidad"


def normalizar(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in plano if not unicodedata.combining(c))))


ALIAS = [(normalizar(a), grupo) for grupo, datos in GRUPOS.items() for a in datos["alias"]]
PREGUNTAS = {s["pedido"]: s["pregunta"] for g in GRUPOS.values() for s in g["opciones"]}


def detectar(entidad: str) -> str:
    """Coincidencia por palabras completas. Ante empate entre sectores, dejar elegir."""
    nombre = f" {normalizar(entidad)} "
    candidatos = [(len(a.split()), grupo) for a, grupo in ALIAS if f" {a} " in nombre]
    mayor = max((n for n, _ in candidatos), default=0)
    grupos = {grupo for n, grupo in candidatos if n == mayor}
    return grupos.pop() if len(grupos) == 1 else OTRA


def opciones(grupo: str) -> list[dict]:
    propias = GRUPOS[grupo]["opciones"]
    return propias if grupo == OTRA else propias + GRUPOS[OTRA]["opciones"][:3]
