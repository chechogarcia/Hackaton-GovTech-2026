"""A qué sede ir y enlaces "Cómo llegar" de Google Maps, sin API key ni GPS.

La sede la elige el código con data/directorio.json; nunca un LLM.
"""
import math
import re
from functools import lru_cache
from urllib.parse import quote

from core import divipola, monto, rutas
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


def _limites(sede: dict, salarios: float | None) -> str:
    tope = sede.get("si_supera")
    return tope["texto"] if tope and (salarios or 0) > tope["salarios"] else sede.get("limites", "")


# --- La mejor sede -----------------------------------------------------------------------

CERCA_KM = 30  # hasta aquí conviene ir al municipio vecino antes que a una entidad de respaldo


@lru_cache
def _lugares() -> dict[str, list[dict]]:
    """Directorio por tipo. Las sedes confirmadas por los abogados reemplazan a las del CSV."""
    confirmadas = rutas.cargar("sedes").values()
    fuera = {i for s in confirmadas for i in s["reemplaza"]}
    por_id = {x["id"]: x for x in rutas.cargar("directorio")}
    tipos: dict[str, list[dict]] = {}
    for x in por_id.values():
        if x["id"] not in fuera:
            tipos.setdefault(x["tipo"], []).append(x)
    for s in confirmadas:
        punto = next((por_id[i]["punto"] for i in s["reemplaza"]), s.get("punto"))
        for tipo in s["tipos"]:
            tipos.setdefault(tipo, []).append(
                {**s, "tipo": tipo, "municipio": divipola.codigo_municipio(s["municipio"]),
                 "punto": punto, "nota": "", "enlace": s["fuente"], "fuente": "Página oficial"}
            )
    return tipos


def _km(a: list[float], b: list[float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2
    h += math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _nombra(lugar: dict, localidad: str) -> bool:
    """«Casa de justicia Bogotá Suba la Campiña» nombra a Suba; «Santafe» y «Santa Fe» son iguales."""
    corta = re.sub(r"^(la|los) | uribe$", "", normalizar(localidad)).replace(" ", "")
    return corta in normalizar(lugar["nombre"]).replace(" ", "")


@lru_cache
def _punto_localidad(localidad: str) -> list[float] | None:
    """Centro aproximado: el promedio de las sedes públicas que llevan el nombre de la localidad."""
    puntos = [
        x["punto"]
        for tipo in ("casa_justicia", "comisaria_familia", "icbf_centro_zonal")
        for x in _lugares()[tipo]
        if x["municipio"] == divipola.BOGOTA and x["punto"] and _nombra(x, localidad)
    ]
    return [sum(p[i] for p in puntos) / len(puntos) for i in (0, 1)] if puntos else None


@lru_cache
def _punto_municipio(codigo: str) -> list[float] | None:
    return next((x["punto"] for x in _lugares()["alcaldia"] if x["municipio"] == codigo), None)


def _atencion(lugar: dict) -> int:
    """Qué tan fácil es que la persona encuentre abierto, según el horario publicado."""
    horario = normalizar(lugar["horario"])
    if not horario:
        return 0
    if "24 horas" in horario:
        return 3
    extendido = "sabado" in horario or "semi" in horario
    toda_la_semana = re.search(r"lunes a (viernes|sabado|domingo)|l ?- ?[vsd]", horario)
    return 2 if extendido and toda_la_semana else 1


def _motivo(lugar: dict, localidad: str | None, cerca: bool) -> str:
    partes = []
    if localidad and _nombra(lugar, localidad):
        partes.append(f"Queda en {localidad}")
    elif cerca:
        partes.append(f"Es de las más cercanas a {localidad}")
    horario = normalizar(lugar["horario"])
    if "24 horas" in horario:
        partes.append("Atiende las 24 horas")
    elif "sabado" in horario:
        partes.append("También atiende los sábados")
    return ". ".join(partes)


def mejores(
    entidad: str, municipio: str, datos: dict[str, str] | None = None, maximo: int = 3
) -> list[dict]:
    """Las sedes más convenientes para esa entidad, de mejor a peor, cada una con su motivo.

    Orden: tipo de lugar que pide la ruta, que tenga dirección, cercanía (por localidad en
    Bogotá) y horario más amplio. Si el municipio no tiene ninguna, la más cercana de otro
    municipio y una entidad local que también orienta.
    """
    config, datos = rutas.cargar("entidades"), datos or {}
    entidad_config, codigo = config["entidades"].get(entidad), divipola.codigo_municipio(municipio)
    if not entidad_config or not codigo:
        return []
    salarios = monto.en_salarios(datos)
    localidad = None
    if codigo == divipola.BOGOTA:
        localidad = divipola.localidad(municipio) or divipola.localidad(datos.get("localidad"))
    origen = _punto_localidad(localidad) if localidad else None

    def de(tipos: list[str]) -> list[dict]:
        topes = config["topes_salarios"]
        return [
            {**x, "orden": i}
            for i, t in enumerate(tipos)
            if (salarios or 0) <= topes.get(t, math.inf)
            for x in _lugares().get(t, [])
        ]

    def cercania(x: dict) -> int:
        if not origen or _nombra(x, localidad):
            return 0
        return 1 + int(_km(origen, x["punto"]) / 2) if x["punto"] else 99

    def locales(tipos: list[str]) -> list[dict]:
        aqui = [x for x in de(tipos) if x["municipio"] == codigo]
        aqui.sort(key=lambda x: (
            x["orden"], not x["direccion"], cercania(x), -_atencion(x), not x["telefono"], x["nombre"]
        ))
        unicos = {normalizar(x["direccion"]) or x["nombre"]: x for x in reversed(aqui)}
        return [
            {**x, "motivo": _motivo(x, localidad, bool(origen) and cercania(x) < 99)}
            for x in reversed(unicos.values())
        ]

    elegidas = locales(entidad_config["tipos"])
    if not elegidas:
        respaldo = locales(entidad_config["respaldo"])[:1]
        por_valor = bool(salarios) and not de(entidad_config["tipos"])
        for x in respaldo:
            x["motivo"] = (
                "Por el valor de tu caso, aquí también te orientan gratis" if por_valor
                else f"En tu municipio no encontramos: {entidad}. Aquí te pueden orientar"
            )
        cercanas, aqui = [], _punto_municipio(codigo)
        if aqui:
            otras = [(_km(aqui, x["punto"]), x) for x in de(entidad_config["tipos"]) if x["punto"]]
            otras.sort(key=lambda o: (round(o[0]), o[1]["orden"], not o[1]["direccion"]))
            cercanas = [
                {**x, "km": round(km), "motivo": f"Es la más cercana que encontramos en otro municipio: "
                 f"a unos {max(1, round(km))} km en línea recta"}
                for km, x in otras[:1]
            ]
        dudoso = any(x["tipo"].endswith("_por_confirmar") for x in respaldo)
        primero_cercana = cercanas and (dudoso or cercanas[0]["km"] <= CERCA_KM)
        elegidas = [*cercanas, *respaldo] if primero_cercana else [*respaldo, *cercanas]
    nombres = divipola.municipios()
    return [
        {**x, "municipio": nombres[x["municipio"]],
         "departamento": divipola.departamentos()[x["municipio"][:2]], "limites": _limites(x, salarios),
         "servicio": x.get("servicio") or config["servicios"][x["tipo"]]}
        for x in elegidas[:maximo]
    ]


def falta_lugar(entidad: str, municipio: str, datos: dict[str, str] | None = None) -> str:
    """Qué dato falta para elegir la sede: «municipio», «localidad» (en Bogotá) o nada."""
    if entidad not in rutas.cargar("entidades")["entidades"]:
        return ""
    codigo = divipola.codigo_municipio(municipio)
    if not codigo:
        return "municipio"
    if codigo != divipola.BOGOTA or divipola.localidad(municipio):
        return ""
    return "" if divipola.localidad((datos or {}).get("localidad")) else "localidad"


def llegar_a(sede: dict) -> str:
    return como_llegar(
        sede["nombre"], f"{sede['municipio']}, {sede['departamento']}"
        if sede["municipio"] != sede["departamento"] else sede["municipio"], sede["direccion"],
    )


def detalles(sede: dict) -> list[str]:
    """Dirección, horario y teléfono. Lo que no está publicado se dice, no se inventa."""
    ciudad = sede["municipio"]
    if ciudad != sede["departamento"]:
        ciudad += f", {sede['departamento']}"
    return [
        f"{'Dirección: ' + sede['direccion'] if sede['direccion'] else 'Dirección sin publicar'} ({ciudad})",
        f"Horario: {sede['horario']}" if sede["horario"] else "Horario sin publicar: llama antes de ir",
        *([f"Teléfono: {sede['telefono']}"] if sede["telefono"] else []),
    ]
