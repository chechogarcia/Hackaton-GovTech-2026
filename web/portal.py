"""Portal de entidades de la web nueva: datos anónimos y agregados, solo para funcionarios.

Reproduce la lógica de paginas/panel_entidades.py (acceso, sesión de 30 minutos, región
asignada, registro de accesos y las mismas gráficas en el mismo orden), pero en vez de pintar
con Streamlit devuelve una vista con solo textos, números y listas (ver web/DISENO.md).

Nada que salga de aquí describe a menos de panel.MINIMO casos: todos los conteos pasan por
panel.por_campo, panel.por_dos_campos, panel.tendencia o panel.porcentaje_remitidos.
"""
import functools
import hmac
import logging
import time
from typing import Callable

import psycopg
import streamlit as st
from psycopg_pool import PoolTimeout

from core import auth_funcionarios as auth
from core import config, db, divipola, panel, rutas
from core.interprete import NO_SE
from web import puente

log = logging.getLogger(__name__)

SIN_CATEGORIA = "Otros temas o relato poco claro"
MINUTOS_SESION = 30
MOTIVOS = {
    "sin_categoria": "No encaja en una categoría",
    "datos_insuficientes": "Faltaron datos",
    "varias_rutas": "Varias autoridades posibles",
    "riesgo": "Señales de peligro",
    "persona": "Pidió hablar con una persona",
    "recibi_demanda": "Recibió una demanda o notificación",
    "me_denunciaron": "Recibió una denuncia",
}

ERROR_ACCESO = (
    "No pudimos darte acceso. Revisa el correo y la contraseña. Después de "
    f"{auth.MAX_INTENTOS} intentos fallidos hay que esperar {auth.MINUTOS_BLOQUEO} minutos."
)
ERROR_BASE = "No pudimos conectarnos a la base de datos. Intenta de nuevo en unos minutos."
SESION_TERMINADA = "Tu sesión terminó. Vuelve a entrar."
NOTA_REMITIDAS = "Casos en los que la ruta no era clara y la app prefirió no adivinar."
NOTA_SUGERENCIA = (
    f"Sugerencia de la inteligencia artificial, sin confirmar, para los casos de «{SIN_CATEGORIA}». "
    "No cambia los conteos de las otras gráficas ni la orientación que recibió la persona."
)
SIN_DATOS = f"No hay suficientes casos para mostrarlo (mínimo {panel.MINIMO})."

# Claves de st.session_state. Las tres primeras son las mismas de la página anterior.
SESION = ("funcionario", "actividad", "region_vista")
DEPARTAMENTO = "portal_departamento"
MUNICIPIO = "portal_municipio"
TERMINADA = "portal_sesion_terminada"

# Con True el tablero se abre sin usuario ni contraseña, con todo el país (mismas reglas: solo datos
# anónimos y ningún grupo de menos de panel.MINIMO casos). Con False pide correo y contraseña.
ABIERTO = False
# Cuenta pública de demostración: la pantalla de acceso la muestra para que el jurado pueda entrar.
# Solo ve datos anónimos y agregados de todo el país. Se cambia con los secretos DEMO_CORREO y
# DEMO_CLAVE; con DEMO_CORREO = "no" no hay cuenta de demostración.
DEMO_CORREO = "demo@cercania.test"
DEMO_CLAVE = "cercania-demo-2026"
VISITANTE = {"usuario": None, "nombre": "Acceso abierto", "entidad": "Demostración", "region": auth.NACIONAL}


# --- Etiquetas (las mismas de la página anterior) ---------------------------------------

# Solo para mostrar: los ids de rutas.json no llevan tildes ni eñes.
TILDES = {
    "conyuge": "cónyuge", "conyuges": "cónyuges", "danos": "daños", "deposito": "depósito",
    "disminucion": "disminución", "exoneracion": "exoneración", "filtracion": "filtración",
    "garantia": "garantía", "impugnacion": "impugnación", "ocupacion": "ocupación",
    "perturbacion": "perturbación", "proteccion": "protección", "renovacion": "renovación",
    "restitucion": "restitución", "terminacion": "terminación", "titulos": "títulos",
}


def etiqueta(valor: str) -> str:
    if valor == NO_SE:
        return SIN_CATEGORIA
    return " ".join(TILDES.get(p, p) for p in valor.split("_")).capitalize()


def etiqueta_sugerida(valor: str | None, areas: dict | None = None) -> str:
    if not valor:
        return "Sin sugerencia"
    areas = rutas.cargar("areas") if areas is None else areas
    return areas.get(valor, {}).get("nombre") or etiqueta(valor)


def miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def porcentaje_texto(porcentaje: float | None) -> str:
    return f"{porcentaje:.0%}".replace("%", " %") if porcentaje is not None else "Muy pocos casos"


def con_nombres(r: dict, municipios: dict[str, str] | None = None, areas: dict | None = None) -> dict:
    municipios = divipola.municipios() if municipios is None else municipios
    return {
        **r,
        "categoria": etiqueta(r["categoria"]),
        "categoria_sugerida": etiqueta_sugerida(r["categoria_sugerida"], areas),
        "subcategoria": etiqueta(r["subcategoria"] or "sin detalle"),
        "tipo_responsabilidad": etiqueta(r["tipo_responsabilidad"] or "sin ruta"),
        "municipio": municipios.get(r["municipio"], "Sin municipio"),
        "motivo_remision": MOTIVOS.get(r["motivo_remision"], "Otro motivo"),
    }


def cuenta_demo() -> dict | None:
    correo = config.obtener("DEMO_CORREO", DEMO_CORREO).strip().lower()
    clave = config.obtener("DEMO_CLAVE", DEMO_CLAVE)
    if correo in ("", "no") or not auth.LARGO_MINIMO <= len(clave.encode()) <= 72:
        return None
    return {"correo": correo, "clave": clave}


def _es_demo(usuario: str, clave: str) -> bool:
    demo = cuenta_demo()
    return bool(demo) and usuario.strip().lower() == demo["correo"] and hmac.compare_digest(
        clave.encode(), demo["clave"].encode()
    )


# --- Sesión -----------------------------------------------------------------------------

def _borrar_sesion() -> None:
    for clave in (*SESION, DEPARTAMENTO, MUNICIPIO):
        st.session_state.pop(clave, None)


def sesion() -> dict | None:
    """El funcionario vigente, o None. Si la sesión venció, deja el aviso para la próxima vista."""
    usuario = st.session_state.get("funcionario")
    if not usuario:
        return None
    vencida = time.time() - st.session_state.get("actividad", 0) > MINUTOS_SESION * 60
    funcionario = None if vencida else auth.vigente(usuario)
    if funcionario is None:
        _borrar_sesion()
        st.session_state[TERMINADA] = True
        return None
    st.session_state["actividad"] = time.time()
    return funcionario


# --- Filtros ----------------------------------------------------------------------------

def _opciones_departamento(registros: list[dict]) -> list[str]:
    """Solo departamentos con 10 casos o más (por_campo junta los demás en «Otros»)."""
    nombres = divipola.departamentos()
    return [d for d in panel.por_campo(registros, "departamento") if d in nombres]


def _opciones_municipio(registros: list[dict]) -> list[str]:
    nombres = divipola.municipios()
    return [m for m in panel.por_campo(registros, "municipio") if m in nombres]


def _del_departamento(registros: list[dict], departamento: str | None) -> list[dict]:
    return [r for r in registros if departamento in (None, r["departamento"])]


def _validos(funcionario: dict, registros: list[dict], departamento, municipio) -> tuple:
    """Lo que no está entre las opciones permitidas se descarta. Un regional no elige departamento."""
    if funcionario["region"] != auth.NACIONAL or departamento not in _opciones_departamento(registros):
        departamento = None
    if municipio not in _opciones_municipio(_del_departamento(registros, departamento)):
        municipio = None
    return departamento, municipio


def _elegir(funcionario: dict, registros: list[dict], departamento, municipio) -> tuple:
    """Guarda la selección válida y registra el acceso si cambió la región consultada."""
    departamento, municipio = _validos(funcionario, registros, departamento, municipio)
    st.session_state[DEPARTAMENTO] = departamento
    st.session_state[MUNICIPIO] = municipio
    if funcionario["region"] == auth.NACIONAL and funcionario["usuario"]:  # el acceso abierto no tiene usuario
        region = departamento or auth.NACIONAL
        if region != st.session_state.get("region_vista"):
            auth.registrar_acceso(funcionario["usuario"], region)
            st.session_state["region_vista"] = region
    return departamento, municipio


# --- Acciones ---------------------------------------------------------------------------

def _con_base(funcion: Callable[[dict], None]) -> Callable[[dict], None]:
    """Sin base no hace nada; un error de base se avisa sin datos de la persona."""

    @functools.wraps(funcion)
    def envuelta(datos: dict) -> None:
        if not db.disponible():
            return
        try:
            funcion(datos)
        except (psycopg.Error, PoolTimeout) as e:
            log.error("Error de base de datos en el portal (%s)", type(e).__name__)
            puente.avisar(ERROR_BASE)

    return envuelta


@_con_base
def _entrar(datos: dict) -> None:
    usuario, clave = datos.get("usuario"), datos.get("clave")
    usuario = usuario if isinstance(usuario, str) else ""
    clave = clave if isinstance(clave, str) else ""
    if _es_demo(usuario, clave):
        # Se crea la primera vez y, como la clave es pública, nadie puede dejarla bloqueada.
        demo = cuenta_demo()
        auth.crear(demo["correo"], "Cuenta de demostración", "Entidad de demostración", auth.NACIONAL,
                   demo["clave"])
    funcionario = auth.entrar(usuario, clave)
    if funcionario is None:
        puente.avisar(ERROR_ACCESO)
        return
    _borrar_sesion()
    st.session_state.pop(TERMINADA, None)
    st.session_state["funcionario"] = funcionario["usuario"]
    st.session_state["region_vista"] = funcionario["region"]  # auth.entrar ya registró el acceso
    st.session_state["actividad"] = time.time()


def _salir(datos: dict) -> None:
    _borrar_sesion()
    st.session_state.pop(TERMINADA, None)


@_con_base
def _filtrar(datos: dict) -> None:
    """Una clave que no llega no cambia nada; None es «Todos»."""
    funcionario = sesion() or (VISITANTE if ABIERTO else None)
    if funcionario is None:
        return
    registros = panel.consultar(funcionario["region"])
    actual, municipio = _validos(
        funcionario, registros,
        st.session_state.get(DEPARTAMENTO), st.session_state.get(MUNICIPIO),
    )
    departamento = actual
    if funcionario["region"] == auth.NACIONAL and "departamento" in datos:
        pedido = datos["departamento"]
        if pedido is None or pedido in _opciones_departamento(registros):
            departamento = pedido
    if departamento != actual:
        municipio = None
    elif "municipio" in datos:
        pedido = datos["municipio"]
        if pedido is None or pedido in _opciones_municipio(_del_departamento(registros, departamento)):
            municipio = pedido
    _elegir(funcionario, registros, departamento, municipio)


ACCIONES: dict[str, Callable[[dict], None]] = {
    "entrar": _entrar,
    "salir": _salir,
    "filtrar": _filtrar,
}


# --- Vista ------------------------------------------------------------------------------

def _barras(id_: str, titulo: str, conteos: dict[str, int], columna: str,
            tono: str = "normal", nota: str | None = None) -> dict:
    return {
        "tipo": "barras", "id": id_, "titulo": titulo, "columna": columna, "tono": tono,
        "nota": nota,
        "filas": [{"etiqueta": k, "valor": n} for k, n in conteos.items()],
        "vacia": None if conteos else SIN_DATOS,
    }


def _tabla(id_: str, titulo: str, registros: list[dict], mayor: str, menor: str,
           nombres: list[str]) -> dict:
    return {
        "tipo": "tabla", "id": id_, "titulo": titulo, "columnas": [*nombres, "Casos"],
        "filas": [[a, b, n] for a, b, n in panel.por_dos_campos(registros, mayor, menor)],
    }


def _tendencia(registros: list[dict]) -> dict:
    periodo, serie = panel.tendencia(registros)
    return {
        "tipo": "linea", "id": "tendencia",
        "titulo": f"Casos por {periodo}" if periodo else "Casos en el tiempo",
        "puntos": [
            {"etiqueta": f"{d:%d/%m}", "fecha": f"{d:%d/%m/%Y}", "valor": n} for d, n in serie.items()
        ],
        "nota": f"El último periodo ({periodo}) puede estar incompleto." if serie else None,
        "vacia": None if serie else (
            f"No hay suficientes casos para mostrarlo (mínimo {panel.MINIMO} por periodo)."
        ),
    }


def _bloques(registros: list[dict]) -> list[dict]:
    """Las mismas gráficas, títulos y notas de mostrar_panel, en el mismo orden."""
    remitidos = [r for r in registros if r["remitido"]]
    bloques = [
        _tendencia(registros),
        _barras("categorias", "Conflictos más frecuentes",
                panel.por_campo(registros, "categoria"), "Categoría"),
        _tabla("detalle_tipo", "Detalle por tipo de conflicto", registros,
               "categoria", "subcategoria", ["Categoría", "Subcategoría"]),
    ]
    sin_categoria = [r for r in registros if r["categoria"] == SIN_CATEGORIA]
    if len(sin_categoria) >= panel.MINIMO:
        bloques.append(_barras(
            "sugerencias", "De qué podrían tratarse los otros temas",
            panel.por_campo(sin_categoria, "categoria_sugerida"), "Categoría posible",
            "sugerencia", NOTA_SUGERENCIA,
        ))
    if len({r["municipio"] for r in registros}) > 1:
        bloques.append(_tabla("por_municipio", "Conflictos por municipio", registros,
                              "municipio", "categoria", ["Municipio", "Categoría"]))
    bloques += [
        _barras("motivos_remision", "Por qué se remite a una persona",
                panel.por_campo(remitidos, "motivo_remision"), "Motivo"),
        _barras("remitidos_categoria", "Qué conflictos se remiten más",
                panel.por_campo(remitidos, "categoria"), "Categoría"),
        _barras("responsabilidad", "Tipo de responsabilidad",
                panel.por_campo(registros, "tipo_responsabilidad"), "Tipo"),
    ]
    return bloques


def _vista_panel(funcionario: dict) -> dict:
    region = funcionario["region"]
    nacional = region == auth.NACIONAL
    departamentos = divipola.departamentos()
    municipios = divipola.municipios()

    registros = panel.consultar(region)
    simulados = any(r["simulado"] for r in registros)
    departamento, municipio = _elegir(
        funcionario, registros, st.session_state.get(DEPARTAMENTO), st.session_state.get(MUNICIPIO)
    )
    del_departamento = _del_departamento(registros, departamento)
    filtros = {
        "departamentos": (
            [{"valor": d, "nombre": departamentos[d]} for d in _opciones_departamento(registros)]
            if nacional else None
        ),
        "departamento": departamento if nacional else region,
        "departamento_fijo": None if nacional else departamentos.get(region, region),
        "municipios": [
            {"valor": m, "nombre": municipios[m]} for m in _opciones_municipio(del_departamento)
        ],
        "municipio": municipio,
    }

    areas = rutas.cargar("areas")
    registros = [
        con_nombres(r, municipios, areas)
        for r in del_departamento if municipio in (None, r["municipio"])
    ]
    suficientes = len(registros) >= panel.MINIMO
    cifras, bloques = [], []
    if suficientes:
        cifras = [
            {"titulo": "Consultas que aceptaron estadísticas", "valor": miles(len(registros)),
             "nota": None},
            {"titulo": "Remitidas a una persona",
             "valor": porcentaje_texto(panel.porcentaje_remitidos(registros)),
             "nota": NOTA_REMITIDAS},
        ]
        bloques = _bloques(registros)

    return {
        "pantalla": "panel",
        "abierto": funcionario["usuario"] is None,
        "funcionario": {
            "nombre": funcionario["nombre"],
            "entidad": funcionario["entidad"],
            "region": "Nacional" if nacional else departamentos.get(region, region),
        },
        "simulados": simulados,
        "minimo": panel.MINIMO,
        "filtros": filtros,
        "suficientes": suficientes,
        "cifras": cifras,
        "bloques": bloques,
        "pie": f"Datos anónimos. Los grupos con menos de {panel.MINIMO} casos se juntan con otros.",
    }


def vista() -> dict:
    if not db.disponible():
        return {"pantalla": "no_disponible"}
    try:
        funcionario = sesion()
        if funcionario is None:
            terminada = st.session_state.pop(TERMINADA, False)
            if ABIERTO:
                return _vista_panel(VISITANTE)
            acceso = {"pantalla": "acceso", "mensaje": SESION_TERMINADA if terminada else None}
            demo = cuenta_demo()
            if demo:
                acceso["demo"] = demo
            return acceso
        return _vista_panel(funcionario)
    except (psycopg.Error, PoolTimeout) as e:
        log.error("Error de base de datos en el portal (%s)", type(e).__name__)
        return {"pantalla": "error_base", "mensaje": ERROR_BASE}
