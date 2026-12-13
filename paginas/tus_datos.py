"""Política de datos: describe lo que la app hace de verdad (data/politica_datos.md)."""
import streamlit as st

from core import rutas
from core.config import RAIZ
from web import marca

PENDIENTE = (
    "CercanIA es un prototipo creado en la Hackathon GovTech 2026. Todavía no tiene una entidad "
    "responsable de los datos ni un correo de contacto. Antes de abrirse al público, la entidad que "
    "lo adopte debe publicarlos aquí."
)


def responsable() -> str:
    r = rutas.cargar("responsable")["responsable"]
    if not all(r.values()):
        return ""
    return (
        "### Quién cuida tus datos\n\n"
        f"**{r['razon_social']}**, {r['tipo_documento']} {r['numero_documento']}. "
        f"{r['direccion']}, {r['domicilio']}. Correo: {r['correo_datos']}. Teléfono: {r['telefono']}."
    )


marca.titulo("Tus datos", imagen="cuidado")
antes, despues = (RAIZ / "data" / "politica_datos.md").read_text(encoding="utf-8").split("<!-- responsable -->")
st.markdown(antes)
if quien := responsable():
    st.markdown(quien)
else:
    st.markdown("### Quién cuida tus datos")
    st.warning(PENDIENTE)
st.markdown(despues)
