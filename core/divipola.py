"""Códigos DIVIPOLA de municipios y departamentos (data/divipola.json)."""
import re

from core.rutas import cargar
from core.texto import normalizar

BOGOTA = "11001"
LOCALIDADES = (
    "Antonio Nariño", "Barrios Unidos", "Bosa", "Chapinero", "Ciudad Bolívar", "Engativá",
    "Fontibón", "Kennedy", "La Candelaria", "Los Mártires", "Puente Aranda", "Rafael Uribe Uribe",
    "San Cristóbal", "Santa Fe", "Suba", "Sumapaz", "Teusaquillo", "Tunjuelito", "Usaquén", "Usme",
)


def _clave(nombre: str) -> str:
    return " ".join(normalizar(nombre).replace(".", "").replace(",", " ").split())


# «Ciudad Bolívar» y «San Cristóbal» también son municipios pequeños: para ellos hay que decir
# el departamento. Sin él se entiende la localidad de Bogotá.
_ALIAS = {
    **{f"{_clave(x)}{fin}": BOGOTA for x in LOCALIDADES for fin in ("", " bogota", " bogota dc")},
    "bogota": BOGOTA,
    "cartagena de indias": "13001",
    "san jose de cucuta": "54001",
    "santiago de cali": "76001",
}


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
    if len(hallados) > 1:  # «Armenia»: se prefiere la capital o el municipio más grande
        hallados = [m for m in hallados if m in cargar("divipola")["principales"]]
    return hallados[0] if len(hallados) == 1 else None


def localidad(nombre: str | None) -> str | None:
    """Localidad de Bogotá, si el texto es solo su nombre: «Suba», «Bosa, Bogotá»."""
    clave = re.sub(r"^localidad (de )?|( bogota)?( dc| d c)?$", "", _clave(nombre or ""))
    return next((x for x in LOCALIDADES if clave and clave in (_clave(x), re.sub("^(la|los) ", "", _clave(x)))), None)


def localidad_en(relato: str) -> str | None:
    """Localidad que la persona menciona como lugar: «vivo en Suba», pero no «que me suba»."""
    texto = _clave(relato)
    halladas = {
        x for x in LOCALIDADES
        if re.search(rf"\b(en|de|por|localidad|barrio) (la localidad de )?{_clave(x)}\b", texto)
    }
    return halladas.pop() if len(halladas) == 1 else None
