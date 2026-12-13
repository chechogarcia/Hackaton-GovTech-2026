"""Datos del panel para entidades. Nada que salga de aquí describe a menos de 10 casos."""
from collections import Counter
from datetime import date, timedelta

from core import db
from core.auth_funcionarios import NACIONAL

MINIMO = 10  # umbral pedido por los abogados del equipo
OTROS = "Otros (agrupados)"


def consultar(region: str) -> list[dict]:
    """Registros de la región. La región sale de la sesión del funcionario, nunca de la página."""
    with db.conexion() as c:
        return c.execute(
            """select fecha, municipio, departamento, categoria, categoria_sugerida, subcategoria,
                      tipo_responsabilidad, remitido, motivo_remision, simulado
               from registros_anonimos where %(r)s = %(n)s or departamento = %(r)s""",
            {"r": region, "n": NACIONAL},
        ).fetchall()


def proteger(conteos: dict[str, int], otros: str = OTROS) -> dict[str, int]:
    """Junta los grupos de menos de 10 en uno solo.

    Si juntos tampoco llegan a 10, absorben el grupo visible más pequeño; así tampoco se
    puede deducir el dato restando del total. Devuelve {} si no hay 10 casos en total.
    """
    visibles = dict(sorted(conteos.items(), key=lambda x: (-x[1], x[0])))
    ocultos = [k for k, n in visibles.items() if n < MINIMO]
    if not ocultos:
        return visibles
    suma = sum(visibles.pop(k) for k in ocultos)
    while suma < MINIMO and visibles:
        suma += visibles.popitem()[1]
    if suma < MINIMO:
        return {}
    return {**visibles, otros: suma}


def por_campo(registros: list[dict], campo: str, vacio: str = "Sin dato") -> dict[str, int]:
    return proteger(Counter(r[campo] or vacio for r in registros))


def por_dos_campos(
    registros: list[dict], mayor: str, menor: str, vacio: str = "Sin dato"
) -> list[tuple[str, str, int]]:
    """Filas (mayor, menor, casos); lo que no llega a 10 sube al nivel mayor."""
    salida = []
    for grupo, total in por_campo(registros, mayor, vacio).items():
        if grupo == OTROS:
            salida.append((OTROS, "Todos", total))
            continue
        de_grupo = [r for r in registros if (r[mayor] or vacio) == grupo]
        salida += [(grupo, k, n) for k, n in por_campo(de_grupo, menor, vacio).items()]
    return salida


def tendencia(registros: list[dict]) -> tuple[str, dict[date, int]]:
    """Casos por semana, o por mes si alguna semana no llega a 10. Vacío si tampoco alcanza."""
    for periodo, inicio, siguiente in (
        ("semana", lambda d: d - timedelta(days=d.weekday()), lambda d: d + timedelta(days=7)),
        ("mes", lambda d: d.replace(day=1), lambda d: (d + timedelta(days=32)).replace(day=1)),
    ):
        conteos = Counter(inicio(r["fecha"]) for r in registros)
        if not conteos:
            break
        d, serie = min(conteos), {}
        while d <= max(conteos):
            serie[d] = conteos[d]
            d = siguiente(d)
        if len(serie) > 1 and min(serie.values()) >= MINIMO:
            return periodo, serie
    return "", {}


def porcentaje_remitidos(registros: list[dict]) -> float | None:
    remitidos = sum(r["remitido"] for r in registros)
    if min(remitidos, len(registros) - remitidos) < MINIMO:
        return None
    return remitidos / len(registros)
