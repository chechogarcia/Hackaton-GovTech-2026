"""Panel para entidades: datos anónimos y agregados, solo para funcionarios autorizados."""
import logging
import time

import altair as alt
import pandas as pd
import psycopg
import streamlit as st
from psycopg_pool import PoolTimeout

from core import auth_funcionarios as auth
from core import db, divipola, panel, rutas
from core.interprete import NO_SE

log = logging.getLogger(__name__)

AZUL = "#1F5FBF"
GRIS = "#6B7A90"  # sugerencias sin confirmar: no se confunden con los datos
SIN_CATEGORIA = "Otros temas o relato poco claro"
MINUTOS_SESION = 30
TODOS = "Todos"
MOTIVOS = {
    "sin_categoria": "No encaja en una categoría",
    "datos_insuficientes": "Faltaron datos",
    "varias_rutas": "Varias autoridades posibles",
    "riesgo": "Señales de peligro",
    "persona": "Pidió hablar con una persona",
}


def etiqueta(valor: str) -> str:
    return SIN_CATEGORIA if valor == NO_SE else valor.replace("_", " ").capitalize()


def etiqueta_sugerida(valor: str | None) -> str:
    if not valor:
        return "Sin sugerencia"
    return rutas.cargar("areas").get(valor, {}).get("nombre") or etiqueta(valor)


def miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def salir() -> None:
    for clave in ("funcionario", "actividad", "region_vista"):
        st.session_state.pop(clave, None)


def pedir_acceso() -> None:
    st.write("Solo para funcionarios autorizados. Si necesitas acceso, habla con el equipo.")
    with st.form("acceso"):
        usuario = st.text_input("Usuario")
        clave = st.text_input("Contraseña", type="password")
        if not st.form_submit_button("Entrar", type="primary", width="stretch"):
            return
    funcionario = auth.entrar(usuario, clave)
    if funcionario is None:
        st.error(
            "No pudimos darte acceso. Revisa el usuario y la contraseña. Después de "
            f"{auth.MAX_INTENTOS} intentos fallidos hay que esperar {auth.MINUTOS_BLOQUEO} minutos."
        )
        return
    st.session_state.funcionario = funcionario["usuario"]
    st.session_state.region_vista = funcionario["region"]
    st.session_state.actividad = time.time()
    st.rerun()


def sesion() -> dict | None:
    usuario = st.session_state.get("funcionario")
    if not usuario:
        return None
    vencida = time.time() - st.session_state.actividad > MINUTOS_SESION * 60
    funcionario = None if vencida else auth.vigente(usuario)
    if funcionario is None:
        salir()
        st.info("Tu sesión terminó. Vuelve a entrar.")
        return None
    st.session_state.actividad = time.time()
    return funcionario


def tabla(datos: pd.DataFrame) -> None:
    with st.expander("Ver como tabla"):
        st.dataframe(datos, hide_index=True, width="stretch")


def barras(
    titulo: str, conteos: dict[str, int], columna: str, color: str = AZUL, nota: str = ""
) -> None:
    st.subheader(titulo)
    if nota:
        st.caption(nota)
    if not conteos:
        st.caption(f"No hay suficientes casos para mostrarlo (mínimo {panel.MINIMO}).")
        return
    datos = pd.DataFrame({columna: list(conteos), "Casos": list(conteos.values())})
    base = alt.Chart(datos.assign(Total=datos["Casos"].map(miles))).encode(
        x=alt.X("Casos:Q", axis=None, scale=alt.Scale(domainMax=max(conteos.values()) * 1.15)),
        y=alt.Y(
            f"{columna}:N", sort=list(conteos), title=None,
            axis=alt.Axis(labelLimit=220, ticks=False, domain=False),
        ),
        tooltip=[f"{columna}:N", alt.Tooltip("Total:N", title="Casos")],
    )
    grafica = base.mark_bar(color=color, size=18, cornerRadiusEnd=4) + base.mark_text(
        align="left", dx=6
    ).encode(text="Total:N")
    st.altair_chart(grafica.properties(height=34 * len(datos) + 10), width="stretch")
    tabla(datos)


def mostrar_tendencia(registros: list[dict]) -> None:
    periodo, serie = panel.tendencia(registros)
    st.subheader(f"Casos por {periodo}" if periodo else "Casos en el tiempo")
    if not serie:
        st.caption(f"No hay suficientes casos para mostrarlo (mínimo {panel.MINIMO} por periodo).")
        return
    datos = pd.DataFrame(
        {"Desde": [f"{d:%d/%m/%Y}" for d in serie], "Casos": list(serie.values())}
    )
    grafica = alt.Chart(datos).mark_line(
        color=AZUL, strokeWidth=2, point=alt.OverlayMarkDef(size=64, color=AZUL)
    ).encode(
        x=alt.X(
            "Desde:O", sort=None, title=None,
            axis=alt.Axis(labelExpr="slice(datum.label, 0, 5)", labelAngle=0, labelOverlap=True),
        ),
        y=alt.Y("Casos:Q", title=None, scale=alt.Scale(zero=True), axis=alt.Axis(tickCount=4)),
        tooltip=["Desde:O", "Casos:Q"],
    )
    st.altair_chart(grafica.properties(height=240), width="stretch")
    st.caption(f"El último periodo ({periodo}) puede estar incompleto.")
    tabla(datos)


def filtrar(funcionario: dict, registros: list[dict]) -> list[dict]:
    """Solo ofrece lugares con 10 casos o más."""
    nombres = divipola.departamentos()
    columnas = st.columns(2)
    if funcionario["region"] == auth.NACIONAL:
        opciones = [d for d in panel.por_campo(registros, "departamento") if d in nombres]
        departamento = columnas[0].selectbox(
            "Departamento", [None, *opciones], format_func=lambda d: nombres.get(d, TODOS)
        )
        region = departamento or auth.NACIONAL
        if region != st.session_state.region_vista:
            auth.registrar_acceso(funcionario["usuario"], region)
            st.session_state.region_vista = region
        registros = [r for r in registros if departamento in (None, r["departamento"])]
    else:
        departamento = funcionario["region"]
        columnas[0].selectbox("Departamento", [nombres[departamento]], disabled=True)

    nombres = divipola.municipios()
    opciones = [m for m in panel.por_campo(registros, "municipio") if m in nombres]
    municipio = columnas[1].selectbox(
        "Municipio", [None, *opciones], key=f"municipio_{departamento}",
        format_func=lambda m: nombres.get(m, TODOS),
    )
    return [r for r in registros if municipio in (None, r["municipio"])]


def con_nombres(r: dict) -> dict:
    return {
        **r,
        "categoria": etiqueta(r["categoria"]),
        "categoria_sugerida": etiqueta_sugerida(r["categoria_sugerida"]),
        "subcategoria": etiqueta(r["subcategoria"] or "sin detalle"),
        "tipo_responsabilidad": etiqueta(r["tipo_responsabilidad"] or "sin ruta"),
        "municipio": divipola.municipios().get(r["municipio"], "Sin municipio"),
        "motivo_remision": MOTIVOS.get(r["motivo_remision"], "Otro motivo"),
    }


def detalle(titulo: str, registros: list[dict], mayor: str, menor: str, nombres: list[str]) -> None:
    st.subheader(titulo)
    datos = pd.DataFrame(panel.por_dos_campos(registros, mayor, menor), columns=[*nombres, "Casos"])
    st.dataframe(datos, hide_index=True, width="stretch")


def mostrar_panel(funcionario: dict) -> None:
    encabezado, boton = st.columns([4, 1])
    encabezado.write(f"**{funcionario['nombre']}** · {funcionario['entidad']}")
    boton.button("Salir", on_click=salir, width="stretch")

    registros = panel.consultar(funcionario["region"])
    if any(r["simulado"] for r in registros):
        st.warning("**Datos simulados para la demostración.** No describen casos reales.")
    registros = [con_nombres(r) for r in filtrar(funcionario, registros)]
    if len(registros) < panel.MINIMO:
        st.info(f"Todavía no hay suficientes casos para mostrar (mínimo {panel.MINIMO}).")
        return

    remitidos = [r for r in registros if r["remitido"]]
    porcentaje = panel.porcentaje_remitidos(registros)
    uno, dos = st.columns(2)
    uno.metric("Consultas que aceptaron estadísticas", miles(len(registros)))
    dos.metric(
        "Remitidas a una persona",
        f"{porcentaje:.0%}" if porcentaje is not None else "Muy pocos casos",
        help="Casos en los que la ruta no era clara y la app prefirió no adivinar.",
    )

    mostrar_tendencia(registros)
    barras("Conflictos más frecuentes", panel.por_campo(registros, "categoria"), "Categoría")
    detalle("Detalle por tipo de conflicto", registros, "categoria", "subcategoria",
            ["Categoría", "Subcategoría"])
    sin_categoria = [r for r in registros if r["categoria"] == SIN_CATEGORIA]
    if len(sin_categoria) >= panel.MINIMO:
        barras(
            "De qué podrían tratarse los otros temas",
            panel.por_campo(sin_categoria, "categoria_sugerida"), "Categoría posible", GRIS,
            f"💡 Sugerencia de la inteligencia artificial, sin confirmar, para los casos de «{SIN_CATEGORIA}». "
            "No cambia los conteos de las otras gráficas ni la orientación que recibió la persona.",
        )
    if len({r["municipio"] for r in registros}) > 1:
        detalle("Conflictos por municipio", registros, "municipio", "categoria",
                ["Municipio", "Categoría"])
    barras("Por qué se remite a una persona", panel.por_campo(remitidos, "motivo_remision"), "Motivo")
    barras("Qué conflictos se remiten más", panel.por_campo(remitidos, "categoria"), "Categoría")
    barras("Tipo de responsabilidad", panel.por_campo(registros, "tipo_responsabilidad"), "Tipo")
    st.caption(f"Datos anónimos. Los grupos con menos de {panel.MINIMO} casos se juntan con otros.")


st.title("Panel para entidades")
if not db.disponible():
    st.info("El panel no está disponible en este momento.")
    st.stop()
try:
    actual = sesion()
    if actual:
        mostrar_panel(actual)
    else:
        pedir_acceso()
except (psycopg.Error, PoolTimeout) as e:
    log.error("Error de base de datos en el panel: %s", type(e).__name__)
    st.error("No pudimos conectarnos a la base de datos. Intenta de nuevo en unos minutos.")
