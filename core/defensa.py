"""Remisiones de defensa independientes de las fichas de quien reclama."""
import re

from core import rutas
from core.texto import normalizar


def opciones() -> dict[str, str]:
    return {k: v["nombre"] for k, v in rutas.cargar("defensa")["rutas"].items()}


def contacto() -> dict:
    nombre = rutas.cargar("defensa")["contacto"]
    return next(p for p in rutas.cargar("remision")["personas"] if p["nombre"] == nombre)


# Respaldo si el intérprete falla o confunde la posición de las partes.
_PATRONES = {
    "me_denunciaron": re.compile(
        r"\b(?:me (?:denunciaron|denuncio|(?:han|habian) denunciado|acaban de denunciar|imputaron|acusan de un delito)"
        r"|(?:denuncia|querella|investigacion penal) (?:penal )?(?:en mi contra|contra mi)"
        r"|me (?:pusieron|puso|colocaron|presentaron) (?:una |la )?denuncia"
        r"|(?:soy|estoy|fui|como) (?:el |la )?(?:indiciad[oa]|imputad[oa]|denunciad[oa]))\b"
    ),
    "recibi_demanda": re.compile(
        r"\b(?:me (?:demandaron|demando|(?:han|habian) (?:demandado|notificado)|acaban de (?:demandar|notificar)|notificaron|notifico)"
        r"|(?:recibi|me llego|me enviaron|me mandaron|me entregaron|me pusieron|tengo) "
        r"(?:(?:una?|la|el) )?(?:copia de (?:una |la )?)?(?:demanda|notificacion|citacion|mandamiento de pago|aviso judicial)"
        r"|demanda (?:en mi contra|contra mi)|(?:soy|fui|estoy) (?:la parte |el |la )?(?:demandad[oa]|notificad[oa])"
        r"|(?:contestar|responder) (?:a )?(?:una|la) demanda|me citaron (?:a|del|de|en) (?:una |un |la |el )?(?:audiencia|juzgado|fiscalia))\b"
    ),
}


def detectar(relato: str) -> str:
    texto = normalizar(relato)
    for clave, patron in _PATRONES.items():
        for coincidencia in patron.finditer(texto):
            if not re.search(r"\b(?:no|nunca|tampoco) (?:me )?$", texto[:coincidencia.start()]):
                return clave
    return ""
