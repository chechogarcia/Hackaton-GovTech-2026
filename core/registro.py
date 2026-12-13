"""Registro anónimo de consultas. Solo se usa si la persona aceptó las estadísticas."""
import logging
from threading import Thread

from core import db, divipola, rutas
from core.flujo import AUTOLESION, Resultado
from core.interprete import NO_SE, Clasificacion

log = logging.getLogger(__name__)


def sugerida(c: Clasificacion) -> str | None:
    """Categoría posible de un caso sin ruta clara. Es una sugerencia: no cuenta como categoría."""
    posible = c.categoria if c.categoria != NO_SE else c.categoria_posible
    return posible if posible and posible != rutas.NINGUNA else None


def a_fila(r: Resultado, canal: str, municipio_elegido: str | None = None) -> dict | None:
    """Fila para registros_anonimos, o None si la orientación no terminó."""
    c = r.clasificacion
    if c is None or r.tipo == "pregunta" or r.motivo == AUTOLESION:
        return None
    municipio = divipola.codigo_municipio(c.datos.get("municipio")) or municipio_elegido
    sin_categoria = r.motivo == "sin_categoria"
    subcategoria = None if sin_categoria or c.subcategoria == rutas.NINGUNA else c.subcategoria
    return {
        "municipio": municipio,
        "departamento": municipio[:2] if municipio else None,
        "categoria": NO_SE if sin_categoria else c.categoria,
        "categoria_sugerida": sugerida(c) if sin_categoria else None,
        "subcategoria": r.fila["subcategoria"] if r.fila else subcategoria,
        "tipo_responsabilidad": r.fila["tipo_responsabilidad"] if r.fila else None,
        "ruta_id": r.fila["id"] if r.fila else None,
        "remitido": r.tipo == "remision",
        "motivo_remision": r.motivo,
        "riesgo": r.riesgo,
        "canal": canal,
    }


def insertar(fila: dict) -> None:
    columnas = list(fila)
    with db.conexion() as c:
        c.execute(
            f"insert into registros_anonimos ({', '.join(columnas)}) "
            f"values ({', '.join(f'%({k})s' for k in columnas)})",
            fila,
        )


def guardar(r: Resultado, canal: str, municipio_elegido: str | None = None) -> None:
    """Guarda en segundo plano: un fallo de la base nunca afecta la orientación."""
    fila = a_fila(r, canal, municipio_elegido)
    if fila and db.disponible():
        Thread(target=_sin_fallar, args=(fila,), daemon=True).start()


def _sin_fallar(fila: dict) -> None:
    try:
        insertar(fila)
    except Exception as e:  # noqa: BLE001
        log.warning("No se pudo guardar el registro anónimo (%s)", type(e).__name__)
