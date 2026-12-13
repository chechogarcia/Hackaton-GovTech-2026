"""Carga de tablas y buscador determinista. Aquí nunca interviene un LLM."""
import json
from dataclasses import dataclass
from functools import lru_cache

from core.config import RAIZ
from core.texto import normalizar

NINGUNA = "ninguna"
NINGUNO = "ninguno"
DESCONOCIDO = "desconocido"
OTRO = "otro"
INTENTO = "acuerdo_fallido"  # dato que dice si la persona ya intentó un acuerdo

# Señales de protección que el intérprete detecta en el relato.
FAMILIA, MENOR = "violencia_familiar", "menor_en_riesgo"
ADULTO, MENORES = "violencia_contra_adulto", "ninos_en_casa"
SEXUAL_MENOR, SEXUAL_FAMILIA = "violencia_sexual_menor", "sexual_en_familia"

# Estrategias de la tabla. Con las primeras, la ficha propone un paso propio antes de ir a una
# entidad; con las segundas, además hay que encontrarse con la otra persona.
PRIMERO_ACUERDO = {"acuerdo_voluntario", "autogestion"}
CON_LA_OTRA_PERSONA = PRIMERO_ACUERDO | {"conciliacion_derecho", "conciliacion_familia"}


@lru_cache
def cargar(nombre: str):
    return json.loads((RAIZ / "data" / f"{nombre}.json").read_text(encoding="utf-8"))


def rutas() -> list[dict]:
    return cargar("rutas")


def categorias() -> list[str]:
    return sorted({f["categoria"] for f in rutas()})


def subcategorias(categoria: str | None = None) -> list[str]:
    return sorted({f["subcategoria"] for f in rutas() if categoria in (None, f["categoria"])})


def valores_de_condiciones() -> dict[str, list[str]]:
    """Claves de condiciones de la tabla y sus valores posibles (sin municipio, que es libre)."""
    claves: dict[str, set[str]] = {}
    for fila in rutas():
        for clave, valor in fila["condiciones"].items():
            if clave != "municipio":
                claves.setdefault(clave, set()).add(valor)
    for valores in claves.values():
        # "otro" permite decir que el caso no es ninguno de los de la tabla.
        valores |= {"si", "no"} if valores <= {"si", "no"} else {OTRO}
    return {clave: sorted(valores) for clave, valores in sorted(claves.items())}


def senales() -> list[str]:
    """Datos que no se preguntan: señales de protección de la tabla e intento de acuerdo."""
    claves = {f["activa_con"] for f in rutas() if f.get("activa_con")}
    if claves:
        claves |= {ADULTO, MENORES, SEXUAL_MENOR, SEXUAL_FAMILIA}
    if any(primero_acuerdo(f) for f in rutas()):
        claves.add(INTENTO)
    return sorted(claves)


def de_proteccion(datos: dict[str, str]) -> dict | None:
    """Ruta de protección que va antes que cualquier otra (regla de los abogados).

    La violencia en la familia va a su ruta aunque haya menores. La violencia sexual contra un
    menor va a la ruta de menores, salvo que ocurra en la familia y también agredan a un adulto.
    `apoyo` es la otra ruta, cuando hay que activar las dos a la vez.
    """
    por_senal = {f["activa_con"]: f for f in rutas() if f.get("activa_con")}
    familia, menor = por_senal.get(FAMILIA), por_senal.get(MENOR)

    def si(clave: str) -> bool:
        return datos.get(clave) == "si"

    if si(SEXUAL_MENOR):
        principal = familia if si(ADULTO) and si(SEXUAL_FAMILIA) else menor
        apoyo = menor if principal is familia else (familia if si(ADULTO) else None)
    elif si(FAMILIA):
        principal, apoyo = familia, menor if si(MENOR) or si(MENORES) else None
    else:
        principal, apoyo = (menor if si(MENOR) else None), None
    if principal and apoyo:
        return {**principal, "apoyo": apoyo}
    return principal


def primero_acuerdo(fila: dict) -> bool:
    return fila.get("estrategia") in PRIMERO_ACUERDO and bool(fila.get("acudir_a"))


def tras_intento(fila: dict, datos: dict[str, str]) -> dict:
    """Si la persona ya intentó el acuerdo, la ficha empieza en el paso siguiente (`si_falla`)."""
    if not (primero_acuerdo(fila) and datos.get(INTENTO) == "si" and fila["si_falla"]):
        return fila
    return {
        **fila,
        "autoridad": fila["acudir_a"],
        "requisito_previo": fila["si_falla"],
        "si_falla": "",
        "estrategia": "orientacion",
    }


def competente(fila: dict) -> str:
    """Autoridad que resuelve el asunto, si es distinta de la puerta que ya se muestra."""
    nombre = fila.get("autoridad_competente", "")
    return "" if normalizar(nombre) == normalizar(fila["autoridad"]) else nombre


def apta_con_riesgo(fila: dict, solo_corte: bool = False) -> bool:
    """Con señales de peligro no se propone un encuentro con la otra persona.

    Si lo único que pasó es un corte de agua o luz, sí se admite pedir la audiencia a una entidad,
    pero nunca hablar directamente con quien la cortó.
    """
    return fila.get("estrategia") not in (PRIMERO_ACUERDO if solo_corte else CON_LA_OTRA_PERSONA)


def encuentro(fila: dict) -> dict | None:
    """Aviso de seguridad {pregunta, si_no} cuando la ficha propone hablar con la otra persona."""
    if fila.get("estrategia") in CON_LA_OTRA_PERSONA - {"autogestion"}:
        return cargar("remision")["encuentro"]
    return None


def tema(clave: str) -> dict | None:
    """Ficha breve de un tema que todavía no tiene ruta completa en la tabla."""
    return cargar("temas").get(clave)


def en_revision() -> bool:
    """True si hay datos de prueba o filas que los abogados no han aprobado."""
    prueba = "PRUEBA" in json.dumps([rutas(), cargar("remision")], ensure_ascii=False)
    return prueba or not all(f.get("aprobada") for f in rutas())


@dataclass
class Busqueda:
    fila: dict | None = None
    falta: str | None = None  # dato que hay que preguntar
    motivo: str | None = None  # motivo de remisión


def _misma_ruta(filas: list[dict]) -> bool:
    return len({(f["autoridad"], f["requisito_previo"], f["norma"]) for f in filas}) == 1


def buscar(categoria: str, subcategoria: str, datos: dict[str, str]) -> Busqueda:
    de_categoria = [f for f in rutas() if f["categoria"] == categoria]
    if not de_categoria:
        return Busqueda(motivo="sin_categoria")

    if subcategoria == NINGUNA:
        if len({f["subcategoria"] for f in de_categoria}) > 1 and not _misma_ruta(de_categoria):
            return Busqueda(falta="subcategoria", motivo="varias_rutas")
        filas = de_categoria
    else:
        filas = [f for f in de_categoria if f["subcategoria"] == subcategoria]

    posibles, completas, faltantes = [], [], []
    for fila in filas:
        dato = {c: datos.get(c) or DESCONOCIDO for c in fila["condiciones"]}
        if any(
            dato[c] != DESCONOCIDO and normalizar(dato[c]) != normalizar(v)
            for c, v in fila["condiciones"].items()
        ):
            continue
        posibles.append(fila)
        sin_saber = [c for c in dato if dato[c] == DESCONOCIDO]
        if sin_saber:
            faltantes += sin_saber
        else:
            completas.append(fila)

    if not posibles:
        return Busqueda(motivo="sin_categoria")
    if completas and _misma_ruta(posibles):
        return Busqueda(fila=completas[0])
    if faltantes:
        return Busqueda(falta=faltantes[0], motivo="datos_insuficientes")
    return Busqueda(motivo="varias_rutas")
