"""Enlaces "Cómo llegar" de Google Maps, sin API key ni GPS. Sirven en web y en WhatsApp."""
from urllib.parse import quote

from core import divipola, monto, rutas
from core.rutas import DESCONOCIDO


def como_llegar(lugar: str, municipio: str = "", direccion: str = "") -> str:
    """Con dirección abre la ruta en transporte público; sin ella, busca el lugar en el mapa."""
    partes = [direccion or lugar]
    if municipio.strip() and municipio != DESCONOCIDO:
        partes.append(municipio.strip())
    destino = quote(", ".join([*partes, "Colombia"]), safe="")
    if direccion:
        return f"https://www.google.com/maps/dir/?api=1&destination={destino}&travelmode=transit"
    return f"https://www.google.com/maps/search/?api=1&query={destino}"


def lugar(fila: dict) -> str:
    """Entidad que se puede buscar en el mapa; vacío si es una línea telefónica."""
    return fila.get("acudir_a", fila["autoridad"])


def directorio(lugar: str) -> dict | None:
    """Directorio oficial de esa entidad: {nombre, url}."""
    return rutas.cargar("directorios").get(lugar)


def _limites(sede: dict, salarios: float | None) -> str:
    tope = sede.get("si_supera")
    return tope["texto"] if tope and (salarios or 0) > tope["salarios"] else sede["limites"]


def sedes(fila: dict, municipio: str, datos: dict[str, str] | None = None) -> list[dict]:
    """Sedes con dirección confirmada para esta ruta, en el municipio y por el monto del caso."""
    todas = rutas.cargar("sedes")
    codigo, salarios = divipola.codigo_municipio(municipio), monto.en_salarios(datos or {})
    return [
        {**s, "limites": _limites(s, salarios)}
        for s in (todas[i] for i in fila.get("sedes", []))
        if codigo
        and codigo == divipola.codigo_municipio(s["municipio"])
        and (salarios or 0) <= s.get("tope_salarios", float("inf"))
    ]
