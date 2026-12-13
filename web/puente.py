"""La web nueva: una sola pieza a pantalla completa que le habla a core/ por acciones.

El navegador manda {"n", "accion", "datos"}; aquí se atiende cada n una sola vez y se
responde con una vista que solo tiene textos, números y listas (ver web/DISENO.md).
"""
import base64
import logging
from pathlib import Path
from typing import Callable

import streamlit as st
import streamlit.components.v1 as components

from core import rutas, voz

log = logging.getLogger(__name__)

_componente = components.declare_component(
    "cercania", path=str(Path(__file__).resolve().parent / "front")
)

# Secciones de la web nueva y, para las que todavía no se rehicieron, la página anterior.
SECCIONES = {
    "orientacion": {"titulo": "Orientación", "url": "/"},
    "pasaporte": {"titulo": "Mi pasaporte", "url": "/mi_pasaporte"},
    "portal": {"titulo": "Portal de entidades", "url": None},
}

# Streamlit queda invisible: la pieza ocupa toda la ventana.
CSS = """<style>
header[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], footer {
  display: none !important;
}
.stApp { background: #F6F0E4; }
[data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: none !important; }
[data-stale="true"], [data-testid="stElementContainer"] { opacity: 1 !important; transition: none !important; }
iframe[title*="cercania"] {
  position: fixed; inset: 0; width: 100vw !important; height: 100vh !important;
  height: 100dvh !important; border: 0; z-index: 999990; background: #F6F0E4;
}
</style>"""

ERROR_GENERAL = "Algo falló de nuestro lado. Intenta de nuevo en un momento."


def avisar(texto: str, tipo: str = "error") -> None:
    """El aviso viaja con la próxima vista y se muestra una sola vez."""
    st.session_state["web_aviso"] = {"tipo": tipo, "texto": texto}


def poner_audio(mp3: bytes) -> None:
    n = st.session_state.get("web_audio_id", 0) + 1
    st.session_state["web_audio_id"] = n
    st.session_state["web_audio"] = {"id": n, "mp3": base64.b64encode(mp3).decode("ascii")}


def _ir(datos: dict) -> None:
    seccion = datos.get("seccion")
    if seccion in SECCIONES and SECCIONES[seccion]["url"] is None:
        st.session_state["web_seccion"] = seccion


def _inicio(datos: dict) -> None:
    """El marco de Streamlit bloquea los enlaces de la pieza: la vuelta la hace el servidor."""
    st.session_state["web_inicio"] = True


@st.cache_data(show_spinner=False, max_entries=200)
def _audio_de(texto: str) -> bytes:
    return voz.leer(texto)


def _leer(datos: dict) -> None:
    texto = " ".join(str(datos.get("texto", "")).split())[:3000]
    if not texto:
        return
    try:
        poner_audio(_audio_de(texto))
    except Exception as e:  # gTTS depende de un servicio externo
        log.warning("No se pudo preparar el audio (%s)", type(e).__name__)
        avisar("No pudimos preparar el audio. Puedes leer el texto en pantalla.")


GENERAL: dict[str, Callable[[dict], None]] = {"ir": _ir, "inicio": _inicio, "leer": _leer}


def _modulo(seccion: str):
    from web import orientacion, pasaporte, portal

    return {"orientacion": orientacion, "pasaporte": pasaporte, "portal": portal}[seccion]


def _acciones(modulo: str) -> dict[str, Callable[[dict], None]]:
    if modulo == "general":
        return GENERAL
    try:
        return _modulo(modulo).ACCIONES
    except KeyError:
        return {}


def atender(mensaje: dict | None) -> None:
    """Atiende una acción del navegador. Cada n se atiende una sola vez, aunque Streamlit repita."""
    if not isinstance(mensaje, dict):
        return
    n = mensaje.get("n")
    if not isinstance(n, int) or n == st.session_state.get("web_n"):
        return
    st.session_state["web_n"] = n
    accion = str(mensaje.get("accion", ""))
    modulo, _, nombre = accion.partition(".")
    funcion = _acciones(modulo).get(nombre)
    if funcion is None:
        log.warning("Acción desconocida: %s", accion[:60])
        avisar(ERROR_GENERAL)
        return
    datos = mensaje.get("datos")
    try:
        funcion(datos if isinstance(datos, dict) else {})
    except Exception as e:
        # Solo el tipo de error: los datos pueden traer información de la persona.
        log.error("Falló la acción %s (%s)", accion, type(e).__name__)
        avisar(ERROR_GENERAL)


def armar_vista() -> dict:
    seccion = st.session_state.get("web_seccion", "portal")
    rev = st.session_state.get("web_rev", 0) + 1
    st.session_state["web_rev"] = rev
    try:
        datos = _modulo(seccion).vista()
    except Exception as e:
        log.error("No se pudo armar la vista de %s (%s)", seccion, type(e).__name__)
        avisar(ERROR_GENERAL)
        datos = {"pantalla": "error"}
    return {
        "rev": rev,
        "respuesta_a": st.session_state.get("web_n"),
        "seccion": seccion,
        "secciones": SECCIONES,
        "en_revision": rutas.en_revision(),
        "aviso": st.session_state.pop("web_aviso", None),
        "audio": st.session_state.pop("web_audio", None),
        "datos": datos,
    }


def mostrar(seccion: str | None = None, inicio=None) -> None:
    """Página de Streamlit que monta la web nueva. `seccion` elige con qué parte abre; `inicio` es a dónde volver."""
    if seccion and "web_seccion" not in st.session_state:
        st.session_state["web_seccion"] = seccion
    st.html(CSS)
    atender(st.session_state.get("cercania"))
    if st.session_state.pop("web_inicio", False) and inicio is not None:
        st.switch_page(inicio)
    _componente(vista=armar_vista(), key="cercania", default=None)


def mostrar_portal(inicio=None) -> None:
    mostrar("portal", inicio)
