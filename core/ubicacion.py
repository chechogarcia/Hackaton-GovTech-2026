"""Enlaces "Cómo llegar" de Google Maps, sin API key ni GPS. Sirven en web y en WhatsApp."""
from urllib.parse import quote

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
