"""Códigos DIVIPOLA de municipios y departamentos (data/divipola.json)."""
from core.rutas import cargar
from core.texto import normalizar

# Localidades de Bogotá cuyo nombre no se confunde con el de otro municipio.
_LOCALIDADES = (
    "antonio narino", "barrios unidos", "bosa", "chapinero", "engativa", "fontibon", "kennedy",
    "los martires", "puente aranda", "rafael uribe uribe", "suba", "teusaquillo", "tunjuelito",
    "usaquen", "usme",
)
_ALIAS = {
    **{f"{nombre}{fin}": "11001" for nombre in _LOCALIDADES for fin in ("", " bogota", " bogota dc")},
    "bogota": "11001",
    "cartagena de indias": "13001",
    "san jose de cucuta": "54001",
    "santiago de cali": "76001",
}


def _clave(nombre: str) -> str:
    return " ".join(normalizar(nombre).replace(".", "").replace(",", " ").split())


def municipios() -> dict[str, str]:
    return cargar("divipola")["municipios"]


def departamentos() -> dict[str, str]:
    return cargar("divipola")["departamentos"]


def codigo_municipio(nombre: str | None) -> str | None:
    """Código del municipio, o None si no está en la lista o el nombre es ambiguo."""
    clave = _clave(nombre or "")
    if clave in _ALIAS:
        return _ALIAS[clave]
    exactos, con_departamento = [], []
    for codigo, municipio in municipios().items():
        m = _clave(municipio)
        if clave == m:
            exactos.append(codigo)
        elif clave == f"{m} {_clave(departamentos()[codigo[:2]])}":
            con_departamento.append(codigo)
    hallados = exactos or con_departamento
    return hallados[0] if len(hallados) == 1 else None
