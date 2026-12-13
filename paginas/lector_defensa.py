"""Lector opcional dentro de la remisión. Sin caché ni llamadas de IA."""
import streamlit as st

from core import documentos, lectura, rutas


def mostrar(clave: str) -> None:
    st.subheader("¿Quieres entender el documento?")
    st.write(("Puedes tomar una foto, subir hasta 6 fotos o un PDF, o copiar un fragmento. "
              if lectura.lee_archivos() else "Copia aquí la parte que no entiendes. ")
             + "Explicamos las palabras que reconocemos y señalamos fechas para revisar.")
    st.caption("Es opcional. Tapa nombres, firmas, direcciones, números de documento, códigos y datos de otras "
               "personas. El servidor lee el archivo en memoria. No lo enviamos a una IA ni al pasaporte.")
    if not st.checkbox("Quiero que CercanIA lea una copia sin datos personales"):
        return
    modos = ["Fotos o PDF", "Cámara", "Pegar texto"] if lectura.lee_archivos() else ["Pegar texto"]
    modo = st.radio("¿Cómo quieres compartirlo?", modos, horizontal=True)
    archivos, texto = [], ""
    with st.form("lector_defensa", clear_on_submit=True):
        if modo == "Fotos o PDF":
            archivos = st.file_uploader("Hasta 8 MB en total. Solo leemos las primeras 6 páginas.",
                                        type=["jpg", "jpeg", "png", "pdf"], accept_multiple_files=True)
        elif modo == "Cámara":
            foto = st.camera_input("Pon la hoja sobre una mesa con buena luz. Incluye las cuatro esquinas.")
            archivos = [foto] if foto else []
        else:
            texto = st.text_area("Copia la parte que no entiendes, sin datos personales.", max_chars=12000)
        if not st.form_submit_button("Explicármelo paso a paso", type="primary"):
            return
    if not archivos and not texto.strip():
        st.info("Agrega una hoja o un fragmento. También puedes pedir ayuda sin subir nada.")
        return
    if len(archivos) > lectura.MAX_PAGINAS or sum(a.size for a in archivos) > lectura.MAX_BYTES:
        st.warning("Elige hasta 6 fotos o un PDF. En total deben pesar 8 MB o menos.")
        return
    if len(archivos) > 1 and any(a.getvalue().startswith(b"%PDF-") for a in archivos):
        st.warning("Sube un solo PDF o varias fotos por separado.")
        return
    with st.spinner("Leyendo tus hojas…"):
        hojas = [lectura.explicar(texto)] if texto else [
            h for archivo in archivos for h in lectura.leer(archivo.getvalue())
        ]
    st.write(rutas.cargar("defensa")["lectura"]["aviso"])
    for i, hoja in enumerate(hojas, 1):
        st.markdown(f"**Hoja {i}**")
        if hoja.resumen:
            st.write(hoja.resumen)
        elif not hoja.explicaciones:
            st.warning("No pude identificar de qué trata esta hoja. Prueba con otra foto o pega el texto. "
                       "Lleva el original cuando pidas ayuda.")
        for titulo, nota in hoja.explicaciones:
            st.markdown(f"**{titulo}** · {nota}")
        if hoja.marcas:
            st.info("Revisa estas referencias de tiempo en el original. Pueden referirse a otra persona "
                    "o a un hecho pasado. " + " · ".join(hoja.marcas))
    if any(h.resumen or h.explicaciones or h.marcas for h in hojas):
        st.caption("Descarga tu guía antes de cambiar de opción. Si compartes este dispositivo, "
                   "recuerda que la descarga quedará allí.")
        st.download_button("Descargar mi guía en PDF", documentos.lectura_facil(clave, hojas),
                           "mi_guia.pdf", "application/pdf", on_click="ignore", width="stretch")
    st.button("Cerrar esta lectura")
