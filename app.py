"""Orientación (web): cuenta tu problema y te decimos a qué puerta tocar."""
import streamlit as st

from core import flujo, rutas, ubicacion

MAX_CARACTERES = 2000
MENSAJES_REMISION = {
    "sin_categoria": "Tu caso no encaja con claridad en los que sabemos orientar.",
    "datos_insuficientes": "Nos falta información para decirte con seguridad a dónde ir.",
    "varias_rutas": "Hay más de una autoridad posible para tu caso.",
    "error_tecnico": "Tuvimos un problema técnico y no pudimos analizar tu caso.",
}

st.set_page_config(page_title="¿A qué puerta toco?", page_icon="🚪", layout="centered")


def volver_a_empezar() -> None:
    st.session_state.pop("resultado", None)


def responder(valor: str) -> None:
    st.session_state.resultado = flujo.responder(st.session_state.resultado, valor)


def mostrar_consentimiento() -> None:
    st.write("Cuéntanos tu problema y te decimos a qué autoridad puedes acudir.")
    with st.container(border=True):
        st.markdown("**Antes de empezar**")
        st.write(rutas.cargar("textos_legales")["aviso_uso"])
    if st.button("Acepto y quiero empezar", type="primary", width="stretch"):
        st.session_state.acepto_aviso = True
        st.rerun()


def mostrar_formulario() -> None:
    with st.form("relato", border=False):
        relato = st.text_area(
            "¿Qué te pasó?",
            height=180,
            max_chars=MAX_CARACTERES,
            placeholder="Cuéntalo con tus palabras, como se lo dirías a un amigo.",
        )
        enviado = st.form_submit_button("¿A dónde voy?", type="primary", width="stretch")
    if not enviado:
        return
    if len(relato.split()) < 3:
        st.warning("Cuéntanos un poco más para poder orientarte.")
        return
    with st.spinner("Buscando a qué puerta tocar…"):
        st.session_state.resultado = flujo.iniciar(relato)
    st.rerun()


def mostrar_emergencia() -> None:
    contactos = rutas.cargar("remision")["emergencia"]
    lineas = "\n".join(f"- **{c['telefono']}**: {c['nombre']}" for c in contactos)
    st.error(f"**Si tú o alguien más está en peligro, pide ayuda ahora:**\n\n{lineas}")


def mostrar_pregunta(r: flujo.Resultado) -> None:
    p = r.pregunta
    st.subheader(p.texto)
    if p.opciones:
        for valor, etiqueta in p.opciones.items():
            st.button(
                etiqueta,
                key=f"{p.clave}_{valor}",
                on_click=responder,
                args=(valor,),
                width="stretch",
            )
        return
    with st.form("aclaracion", border=False):
        valor = st.text_input(p.texto, label_visibility="collapsed")
        if st.form_submit_button("Continuar", type="primary", width="stretch"):
            responder(valor)
            st.rerun()


def pedir_municipio(r: flujo.Resultado) -> str:
    conocido = r.clasificacion.datos.get("municipio", "") if r.clasificacion else ""
    return st.text_input(
        "¿En qué municipio estás? (opcional)",
        value="" if conocido == rutas.DESCONOCIDO else conocido,
        max_chars=60,
    )


def mostrar_ruta(r: flujo.Resultado) -> None:
    fila, texto = r.fila, r.explicacion or {}
    st.caption(f"Entendimos: {fila['descripcion_corta']}")
    with st.container(border=True):
        st.markdown("Puedes acudir a")
        st.subheader(f"🚪 {fila['autoridad']}")

    st.markdown("**¿Por qué?**")
    if "por_que" in texto:
        st.write(texto["por_que"])
    st.info(f"**Norma:** {fila['norma']}")
    with st.expander("Leer el texto de la norma"):
        st.write(fila["texto_norma"])

    st.markdown("**Antes de ir**")
    if "antes" in texto:
        st.write(texto["antes"])
    elif fila["requisito_previo"] == "ninguno":
        st.write("No tienes que hacer ningún trámite previo.")
    else:
        st.write(fila["requisito_previo"])

    if fila["llevar"]:
        st.markdown("**Qué llevar**\n\n" + "\n".join(f"- {d}" for d in fila["llevar"]))
    if fila["canal_alternativo"] != "ninguno":
        st.markdown("**Sin salir de casa**")
        st.write(fila["canal_alternativo"])

    st.markdown("**Cómo llegar**")
    municipio = pedir_municipio(r)
    st.link_button(
        "🗺️ Buscar en Google Maps",
        ubicacion.como_llegar(fila["autoridad"], municipio),
        width="stretch",
    )
    st.caption("Confirma la dirección y el horario antes de ir.")
    if "siguiente_paso" in texto:
        st.success(f"**Tu siguiente paso:** {texto['siguiente_paso']}")
    if fila["si_falla"]:
        st.markdown("**Si eso no funciona**")
        st.write(fila["si_falla"])


def mostrar_remision(r: flujo.Resultado) -> None:
    st.subheader("Es mejor que hables con una persona")
    st.write(f"{MENSAJES_REMISION[r.motivo]} Preferimos no adivinar. Aquí te pueden ayudar:")
    municipio = pedir_municipio(r)
    for p in rutas.cargar("remision")["personas"]:
        with st.container(border=True):
            st.markdown(f"**{p['nombre']}**")
            st.write(p["contacto"])
            st.link_button(
                "🗺️ Buscar en Google Maps",
                ubicacion.como_llegar(p["nombre"], municipio),
                width="stretch",
            )


st.title("¿A qué puerta toco?")
if rutas.hay_datos_de_prueba():
    st.warning("Versión en construcción: usa datos de PRUEBA. No la uses para un caso real.")

if not st.session_state.get("acepto_aviso"):
    mostrar_consentimiento()
    st.stop()

resultado = st.session_state.get("resultado")
if resultado is None:
    mostrar_formulario()
else:
    if resultado.riesgo:
        mostrar_emergencia()
    {"pregunta": mostrar_pregunta, "ruta": mostrar_ruta, "remision": mostrar_remision}[
        resultado.tipo
    ](resultado)
    st.button("Volver a empezar", on_click=volver_a_empezar, width="stretch")

st.caption("Esto es orientación, no asesoría jurídica.")
