"""Enlaces "Cómo llegar" de Google Maps, sin API key ni GPS. Sirven en web y en WhatsApp."""
from urllib.parse import quote

from core import rutas
from core.rutas import DESCONOCIDO
from core.texto import normalizar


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


def sedes(fila: dict, municipio: str) -> list[dict]:
    """Sedes con dirección confirmada para esta ruta en el municipio de la persona."""
    todas = rutas.cargar("sedes")
    buscado = normalizar(municipio).split(",")[0].replace("d.c.", "").replace(" dc", "").strip()
    return [
        todas[s] for s in fila.get("sedes", []) if normalizar(todas[s]["municipio"]) == buscado
    ]
