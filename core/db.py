"""Acceso a PostgreSQL (Supabase)."""
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from core import config


def disponible() -> bool:
    return bool(config.obtener("DATABASE_URL"))


@lru_cache(maxsize=1)
def _pool(url: str) -> ConnectionPool:
    return ConnectionPool(
        url,
        min_size=0,
        max_size=4,
        timeout=10,
        open=True,
        check=ConnectionPool.check_connection,
        # Sin sentencias preparadas: el pooler de Supabase puede no admitirlas.
        kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 8},
    )


@contextmanager
def conexion():
    """Una transacción: confirma al salir y revierte si hay un error."""
    with _pool(config.obtener("DATABASE_URL")).connection() as c:
        yield c


def crear_tablas() -> None:
    with conexion() as c:
        c.execute((Path(__file__).parent / "esquema.sql").read_text(encoding="utf-8"))
