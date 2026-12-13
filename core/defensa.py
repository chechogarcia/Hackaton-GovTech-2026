"""Remisiones de defensa independientes de las fichas de quien reclama."""
import re

from core import rutas
from core.texto import normalizar


def opciones() -> dict[str, str]:
    return {k: v["nombre"] for k, v in rutas.cargar("defensa")["rutas"].items()}


def contacto() -> dict:
    nombre = rutas.cargar("defensa")["contacto"]
    return next(p for p in rutas.cargar("remision")["personas"] if p["nombre"] == nombre)


# Frases en las que la persona dice, sin duda, que la demandaron o la denunciaron.
_SEGUROS = {
    "me_denunciaron": re.compile(
        r"\b(?:me (?:denunciaron|denuncio|(?:han|habian) denunciado|acaban de denunciar|imputaron|acusan de un delito)"
        r"|(?:denuncia|querella|investigacion penal) (?:penal )?(?:en mi contra|contra mi)"
        r"|me (?:pusieron|puso|colocaron|presentaron) (?:una |la )?denuncia"
        r"|(?:soy|estoy|fui|como) (?:el |la )?(?:indiciad[oa]|imputad[oa]|denunciad[oa]))\b"
    ),
    "recibi_demanda": re.compile(
        r"\b(?:me (?:demandaron|demando|(?:han|habian) demandado|acaban de demandar)"
        r"|(?:recibi|me llego|me enviaron|me mandaron|me entregaron|me pusieron) "
        r"(?:(?:una?|la|el) )?(?:copia de (?:una |la )?)?(?:demanda|mandamiento de pago)"
        r"|demanda (?:en mi contra|contra mi)|(?:soy|fui|estoy) (?:la parte |el |la )?demandad[oa])\b"
    ),
}
# Un aviso o una citación pueden ser de un arrendador, una empresa o un centro de conciliación.
# Solo se usan si el intérprete no está disponible; si lo está, decide él.
_POSIBLES = {
    "recibi_demanda": re.compile(
        r"\b(?:me (?:(?:han|habian) notificado|acaban de notificar|notificaron|notifico)"
        r"|(?:recibi|me llego|me enviaron|me mandaron|me entregaron|tengo) "
        r"(?:(?:una?|la|el) )?(?:demanda|notificacion|citacion|aviso judicial)"
        r"|(?:soy|fui|estoy) (?:la parte |el |la )?notificad[oa]"
        r"|(?:contestar|responder) (?:a )?(?:una|la) demanda"
        r"|me citaron (?:a|del|de|en) (?:una |un |la |el )?(?:audiencia|juzgado|fiscalia))\b"
    ),
}


def detectar(relato: str, *, seguro: bool = False) -> str:
    """Opción de defensa que nombra el relato. Con `seguro`, solo frases sin ambigüedad."""
    texto = normalizar(relato)
    for patrones in (_SEGUROS,) if seguro else (_SEGUROS, _POSIBLES):
        for clave, patron in patrones.items():
            for coincidencia in patron.finditer(texto):
                if not re.search(r"\b(?:no|nunca|tampoco) (?:me )?$", texto[:coincidencia.start()]):
                    return clave
    return ""
