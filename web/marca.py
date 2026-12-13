"""Marca cercanIA en las páginas de Streamlit: logo, estilos e ilustraciones.

Solo cambia la apariencia. Los colores base están en .streamlit/config.toml.
"""
import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

IMAGENES = Path(__file__).resolve().parent / "marca_img"
LOGO = str(IMAGENES / "logo.png")

CSS = """<style>
:root {
  --crema: #F6F0E4; --papel: #FFFDF8; --profundo: #063D2A; --bosque: #075638; --salvia: #A9BDA8;
  --niebla: #DCE8DC; --arcilla: #C8795B; --tinta: #20251F; --suave: #4E6355; --linea: rgba(6, 61, 42, .16);
}

/* Barra superior */
header[data-testid="stHeader"] { background: var(--crema); border-bottom: 1px solid var(--linea); }
[data-testid="stHeaderLogo"], [data-testid="stSidebarLogo"], [data-testid="stLogo"] { height: 2.9rem; max-width: none; }
[data-testid="stTopNavLink"] { border-radius: 0; background: transparent !important; border-bottom: 2px solid transparent; }
[data-testid="stTopNavLink"]:hover { border-bottom-color: var(--salvia); }
[data-testid="stTopNavLink"][aria-current="page"] { border-bottom-color: var(--arcilla); }
[data-testid="stTopNavLink"] span, [data-testid="stTopNavLink"] p { color: var(--profundo); }
[data-testid="stSidebar"] { background: var(--niebla); }

[data-testid="stMainBlockContainer"] { max-width: 54rem; padding-top: 5.5rem; padding-bottom: 4rem; }

/* Encabezados con ilustración */
.marca-hero { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); align-items: end; gap: 1.5rem;
  border-bottom: 3px solid var(--arcilla); margin-bottom: .75rem; }
.marca-hero > div { align-self: center; padding: 1rem 0 1.5rem; }
.marca-hero img { width: 100%; max-width: 24rem; justify-self: end; display: block; }
.marca-hero h1, .marca-titulo h1 { font-family: Lora, Georgia, serif; font-weight: 500; color: var(--profundo);
  letter-spacing: -.02em; margin: 0; padding: 0; text-wrap: balance; }
.marca-hero h1 { font-size: clamp(2.3rem, 6vw, 3.5rem); line-height: 1.06; }
.marca-hero h1 em { font-style: italic; color: var(--bosque); text-decoration: underline;
  text-decoration-color: var(--arcilla); text-decoration-thickness: 3px; text-underline-offset: .16em; }
.marca-hero p, .marca-titulo p { color: var(--tinta); font-size: 1.1rem; line-height: 1.5; margin: 1.1rem 0 0; }
.marca-titulo { display: flex; align-items: center; justify-content: space-between; gap: 1.5rem; margin-bottom: .5rem; }
.marca-titulo h1 { font-size: clamp(1.9rem, 5vw, 2.6rem); line-height: 1.14; }
.marca-titulo p { margin-top: .6rem; }
.marca-titulo img { width: clamp(6rem, 20vw, 9.5rem); flex: none; }

/* Títulos dentro de la página */
[data-testid="stHeading"] h1, [data-testid="stHeading"] h2, [data-testid="stHeading"] h3 { color: var(--profundo); letter-spacing: -.01em; }

/* Botones */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
  background: var(--bosque); border: 1px solid var(--bosque); min-height: 3.1rem; }
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {
  background: var(--profundo); border-color: var(--profundo); }
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"],
[data-testid="stBaseLinkButton-secondary"] {
  background: var(--papel); border: 1px solid rgba(7, 86, 56, .45); color: var(--profundo); min-height: 2.9rem; }
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover,
[data-testid="stBaseLinkButton-secondary"]:hover { background: var(--niebla); border-color: var(--bosque); color: var(--profundo); }
[data-testid="stMain"] button p, [data-testid="stMain"] a p { font-weight: 600; }
[data-testid="stMain"] button:focus-visible, [data-testid="stMain"] a:focus-visible,
[data-testid="stMain"] summary:focus-visible { outline: 3px solid var(--arcilla); outline-offset: 2px; box-shadow: none; }

/* Tarjetas, desplegables y campos sobre papel */
.st-key-tarjeta_paso, .st-key-tarjeta_aviso { background: var(--papel); }
.st-key-tarjeta_autoridad { background: var(--profundo); border-color: var(--profundo) !important; }
.st-key-tarjeta_autoridad :is(p, h3, [data-testid="stCaptionContainer"]) { color: var(--crema) !important; }
[data-testid="stExpander"] details { background: var(--papel); border-color: var(--linea); }
[data-testid="stExpander"] summary:hover { color: var(--bosque); }
[data-testid="stAudioInput"] > div { border: 1px solid var(--linea); }
[data-testid="stMain"] blockquote { border-left: 3px solid var(--arcilla); color: var(--profundo); }
[data-testid="stCaptionContainer"] { color: var(--suave); opacity: 1; }

@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding-top: 4.6rem; }
  .marca-hero { grid-template-columns: 1fr; gap: 0; }
  .marca-hero > div { padding: .25rem 0 .5rem; }
  .marca-hero img { max-width: 13rem; justify-self: center; }
  .marca-titulo { gap: 1rem; }
  .marca-titulo img { width: 5.4rem; }
}
</style>"""


@lru_cache
def _imagen(nombre: str) -> str:
    datos = base64.b64encode((IMAGENES / f"{nombre}.webp").read_bytes()).decode("ascii")
    return f'<img src="data:image/webp;base64,{datos}" alt="">'


def aplicar() -> None:
    st.html(CSS)
    st.logo(LOGO, size="large")


def portada(texto: str) -> None:
    st.html(
        f'<div class="marca-hero"><div><h1>Tu derecho, <em>más cerca.</em></h1><p>{escape(texto)}</p></div>'
        f'{_imagen("conversacion")}</div>'
    )


def titulo(nombre: str, texto: str = "", imagen: str = "") -> None:
    bajada = f"<p>{escape(texto)}</p>" if texto else ""
    st.html(
        f'<div class="marca-titulo"><div><h1>{escape(nombre)}</h1>{bajada}</div>'
        f'{_imagen(imagen) if imagen else ""}</div>'
    )
