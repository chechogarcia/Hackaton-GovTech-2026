"""Mi pasaporte: la persona consulta su historial y sus procesos con un código, sin contraseña."""
import json
import logging
import time
from datetime import timedelta, timezone

import psycopg
import streamlit as st
from psycopg_pool import PoolTimeout

from core import croma, db, kapso, pasaporte, peticion, plazos, rutas, seguimiento
from web import marca

log = logging.getLogger(__name__)

MINUTOS_SESION = 30
COLOMBIA = timezone(timedelta(hours=-5))


def salir() -> None:
    for clave in ("pasaporte", "pasaporte_actividad", "telefono", "telefono_verificado", "codigo_demo"):
        st.session_state.pop(clave, None)


def abrir(pasaporte_id: str) -> None:
    salir()
    st.session_state.pasaporte = pasaporte_id
    st.session_state.pasaporte_actividad = time.time()
    st.rerun()


def pedir_telefono() -> None:
    st.write("Entra con tu número de WhatsApp. No necesitas contraseña: te damos un código.")
    with st.form("telefono_form"):
        numero = st.text_input("Tu número de WhatsApp", placeholder="300 000 0000", max_chars=20)
        if not st.form_submit_button("Pedir código", type="primary", width="stretch"):
            return
    telefono = pasaporte.normalizar_telefono(numero)
    if telefono is None:
        st.warning("Revisa el número. Debe ser un celular de 10 dígitos.")
        return
    try:
        codigo = pasaporte.solicitar_codigo(telefono)
        if pasaporte.es_demo():
            st.session_state.codigo_demo = codigo
        else:
            kapso.enviar(
                telefono,
                f"Tu código para entrar a Mi pasaporte es *{codigo}*. Vence en "
                f"{pasaporte.MINUTOS_CODIGO} minutos. No lo compartas con nadie.",
            )
    except pasaporte.NoPermitido as e:
        st.warning(str(e))
        return
    except kapso.ErrorEnvio as e:
        log.error("No se pudo enviar un código de acceso: %s", e)
        st.error("No pudimos enviarte el código. Intenta de nuevo en unos minutos.")
        return
    st.session_state.telefono = telefono
    st.rerun()


def pedir_codigo(telefono: str) -> None:
    if pasaporte.es_demo():
        st.info(f"**Modo demostración.** Tu código es **{st.session_state.codigo_demo}**")
    else:
        st.info(
            "Te enviamos un código por WhatsApp. Si no te llega, escríbele primero a nuestro "
            "WhatsApp y pide otro código en un minuto."
        )
    with st.form("codigo_form"):
        codigo = st.text_input("Escribe el código de 6 números", max_chars=10)
        enviado = st.form_submit_button("Entrar", type="primary", width="stretch")
    st.button("Usar otro número", on_click=salir, width="stretch")
    if not enviado:
        return
    if not pasaporte.verificar_codigo(telefono, codigo):
        st.error(
            f"El código no es correcto o ya venció. Dura {pasaporte.MINUTOS_CODIGO} minutos y "
            f"después de {pasaporte.MAX_INTENTOS} errores debes esperar {pasaporte.MINUTOS_BLOQUEO}."
        )
        return
    pasaporte_id = pasaporte.buscar(telefono)
    if pasaporte_id:
        abrir(pasaporte_id)
    st.session_state.telefono_verificado = telefono
    st.rerun()


def ofrecer_creacion(telefono: str) -> None:
    st.subheader("Todavía no tienes pasaporte")
    st.write("Créalo para guardar tus orientaciones y seguir tus procesos judiciales.")
    st.write(rutas.cargar("textos_legales")["pasaporte"])
    acepta = st.checkbox("Sí, acepto")
    if st.button("Crear mi pasaporte", type="primary", disabled=not acepta, width="stretch"):
        abrir(pasaporte.crear(telefono))
    st.button("No, gracias", on_click=salir, width="stretch")


def sesion() -> str | None:
    pasaporte_id = st.session_state.get("pasaporte")
    if not pasaporte_id:
        return None
    vencida = time.time() - st.session_state.pasaporte_actividad > MINUTOS_SESION * 60
    if vencida or not pasaporte.existe(pasaporte_id):
        salir()
        st.info("Tu sesión terminó. Vuelve a entrar.")
        return None
    st.session_state.pasaporte_actividad = time.time()
    return pasaporte_id


def etiqueta(categoria: str) -> str:
    return "Otros temas" if categoria == "no_se" else categoria.replace("_", " ").capitalize()


def fecha_corta(iso: str | None) -> str:
    return "/".join(reversed((iso or "")[:10].split("-")))


def mostrar_historial(pasaporte_id: str) -> None:
    ultima = st.session_state.get("resultado")
    if pasaporte.se_puede_guardar(ultima) and not st.session_state.get("resultado_guardado"):
        st.write("Tienes una orientación sin guardar.")
        if st.button("Guardar mi última orientación", type="primary", width="stretch"):
            pasaporte.agregar_orientacion(pasaporte_id, ultima)
            st.session_state.resultado_guardado = True
            st.rerun()
    consultas = pasaporte.historial(pasaporte_id)
    if not consultas:
        st.caption("Aquí verás las orientaciones que recibas mientras tengas abierto tu pasaporte.")
    for o in consultas:
        with st.container(border=True):
            st.markdown(f"**{etiqueta(o['categoria'])}** · {o['fecha']:%d/%m/%Y}")
            st.write(o["autoridad"] or "Te sugerimos hablar con una persona")


def mostrar_proceso(pasaporte_id: str, fila: dict) -> None:
    datos = fila["cache_json"]
    with st.container(border=True):
        st.markdown(f"**{fila['alias'] or 'Proceso'}**")
        st.caption(f"Radicado {fila['radicado']}")
        if datos is None:
            st.write("Todavía no hemos podido consultar este proceso.")
        elif datos["privado"]:
            st.write("Este proceso es reservado. Pregunta directamente en el despacho.")
        elif not datos["encontrado"]:
            st.write("No encontramos un proceso público con ese radicado. Revisa el número.")
        else:
            st.write(f"**Despacho:** {datos['despacho'] or 'Sin dato'}")
            if datos["tipo"]:
                st.write(f"**Tipo de proceso:** {datos['tipo']}")
            if datos["actuaciones"]:
                st.markdown("**Últimos movimientos**")
            for i, a in enumerate(datos["actuaciones"]):
                # text: la nota viene de la fuente y no debe interpretarse como formato.
                st.text(f"{fecha_corta(a['fecha'])}  {a['tipo'] or 'Sin detalle'}")
                if a["nota"] and i < 3:
                    st.text(a["nota"])
        if fila["ultima_consulta"]:
            consulta = fila["ultima_consulta"].astimezone(COLOMBIA)
            st.caption(f"Consultado el {consulta:%d/%m/%Y a las %H:%M}. Fuente: Rama Judicial, vía Croma.")
        if croma.disponible() and fila["se_puede_actualizar"]:
            if st.button("Consultar ahora", key=f"consultar_{fila['id']}", width="stretch"):
                consultar(pasaporte_id, fila)
        if st.button("Quitar de mi lista", key=f"quitar_{fila['id']}", width="stretch"):
            pasaporte.quitar_radicado(pasaporte_id, fila["id"])
            st.rerun()


def consultar(pasaporte_id: str, fila: dict) -> None:
    try:
        with st.spinner("Consultando la Rama Judicial…"):
            pasaporte.consultar_radicado(pasaporte_id, fila)
    except croma.ErrorCroma as e:
        log.warning("No se pudo consultar un radicado: %s", e)
        st.warning("La Rama Judicial no respondió. Intenta de nuevo en unos minutos.")
        return
    st.rerun()


def mostrar_procesos(pasaporte_id: str) -> None:
    st.write("Agrega el radicado de tu proceso para ver en qué va.")
    # La clave cambia solo al agregar: si hay un error, la persona no vuelve a escribir todo.
    n = st.session_state.setdefault("radicados_agregados", 0)
    with st.form("radicado_form"):
        radicado = st.text_input("Radicado (23 números)", max_chars=40, key=f"radicado_{n}")
        alias = st.text_input(
            "Ponle un nombre (opcional)", placeholder="Mi caso de arriendo", max_chars=60, key=f"alias_{n}"
        )
        enviado = st.form_submit_button("Agregar", type="primary", width="stretch")
    if enviado:
        try:
            pasaporte.agregar_radicado(pasaporte_id, radicado, alias)
        except pasaporte.NoPermitido as e:
            st.warning(str(e))
        else:
            st.session_state.radicados_agregados += 1
            st.rerun()
    if not croma.disponible():
        st.info("La consulta a la Rama Judicial no está disponible en este momento.")
    for fila in pasaporte.radicados(pasaporte_id):
        mostrar_proceso(pasaporte_id, fila)


def mostrar_peticiones(pasaporte_id: str) -> None:
    """Derechos de petición entregados: hasta cuándo tienen para responder."""
    st.page_link("paginas/peticion.py", label="Pedir algo a una entidad", icon=":material/mail:")
    filas = seguimiento.listar(pasaporte_id)
    if not filas:
        st.caption("Cuando entregues una petición y guardes la fecha, la verás aquí.")
    tipos, hoy = peticion.tipos(), seguimiento.hoy()
    for f in filas:
        with st.container(border=True):
            st.markdown(f"**{f['entidad']}** · {tipos[f['tipo']]['etiqueta']}")
            if f["radicado"]:
                st.caption(f"Radicado {f['radicado']}")
            st.caption(f"Entregada el {plazos.fecha_larga(f['fecha_radicacion'])}.")
            frase = peticion.estado_en_palabras(f, hoy)
            vencida = f["estado"] == "esperando" and hoy > f["fecha_limite"]
            (st.error if vencida else st.success if f["estado"] == "respondida" else st.info)(frase)
            if vencida:
                t = peticion.datos()["tutela"]
                st.write(f"{t['explicacion']} Te ayudan gratis: {t['ayuda']}.")
                st.caption(f"{t['norma']}. {t['ayuda_norma']}.")
            if f["estado"] == "esperando":
                if st.button("Ya me respondieron", key=f"resp_{f['id']}", width="stretch"):
                    seguimiento.marcar_respondida(pasaporte_id, f["id"])
                    st.rerun()
                with st.expander("Me avisaron que necesitan más tiempo"):
                    st.write(peticion.datos()["prorroga"]["explicacion"])
                    nueva = st.date_input("¿Hasta qué fecha?", key=f"pro_{f['id']}", format="DD/MM/YYYY",
                                          min_value=f["fecha_radicacion"])
                    if st.button("Guardar nueva fecha", key=f"guardar_pro_{f['id']}", width="stretch"):
                        try:
                            seguimiento.registrar_prorroga(pasaporte_id, f, nueva)
                        except seguimiento.NoPermitido as e:
                            st.warning(str(e))
                        else:
                            st.rerun()
            elif st.button("Todavía no me han respondido", key=f"noresp_{f['id']}", width="stretch"):
                seguimiento.marcar_respondida(pasaporte_id, f["id"], False)
                st.rerun()
            if st.button("Quitar de mi lista", key=f"quitar_pet_{f['id']}", width="stretch"):
                seguimiento.quitar(pasaporte_id, f["id"])
                st.rerun()


def ofrecer_descarga(pasaporte_id: str) -> None:
    """Todo lo que guardamos de la persona, en un archivo."""
    procesos = [
        {k: f[k] for k in ("radicado", "alias", "ultima_consulta", "cache_json")}
        for f in pasaporte.radicados(pasaporte_id)
    ]
    peticiones = [{k: f[k] for k in ("entidad", "tipo", "radicado", "fecha_radicacion", "fecha_limite", "estado")}
                  for f in seguimiento.listar(pasaporte_id)]
    datos = {"orientaciones": pasaporte.historial(pasaporte_id), "procesos": procesos, "peticiones": peticiones}
    st.download_button(
        "Descargar mis datos", json.dumps(datos, ensure_ascii=False, indent=2, default=str),
        file_name="mis_datos_cercania.json", mime="application/json", width="stretch",
    )


def mostrar_borrado(pasaporte_id: str) -> None:
    with st.expander("Borrar mi pasaporte"):
        st.write("Se eliminan tu número, tu historial, tus peticiones y tus radicados. No se puede deshacer.")
        confirma = st.checkbox("Sí, quiero borrar todo")
        if st.button("Borrar mi pasaporte", disabled=not confirma, width="stretch"):
            pasaporte.borrar(pasaporte_id)
            salir()
            st.session_state.pasaporte_borrado = True
            st.rerun()


def mostrar_pagina() -> None:
    if st.session_state.pop("pasaporte_borrado", False):
        st.success("Borramos tu pasaporte y todos sus datos.")
    if not pasaporte.es_demo() and not kapso.disponible():
        st.info("Muy pronto podrás entrar con un código que te llegará por WhatsApp.")
        return
    if pasaporte.es_demo():
        st.warning(
            "**Modo demostración.** El código aparece en pantalla, así que cualquiera podría "
            "entrar. Usa un número inventado."
        )
    pasaporte_id = sesion()
    if pasaporte_id:
        orientaciones, peticiones, procesos = st.tabs(["Mis orientaciones", "Mis peticiones", "Mis procesos"])
        with orientaciones:
            mostrar_historial(pasaporte_id)
        with peticiones:
            mostrar_peticiones(pasaporte_id)
        with procesos:
            mostrar_procesos(pasaporte_id)
        ofrecer_descarga(pasaporte_id)
        st.button("Salir", on_click=salir, width="stretch")
        mostrar_borrado(pasaporte_id)
    elif st.session_state.get("telefono_verificado"):
        ofrecer_creacion(st.session_state.telefono_verificado)
    elif st.session_state.get("telefono"):
        pedir_codigo(st.session_state.telefono)
    else:
        pedir_telefono()


marca.titulo("Mi pasaporte", "Guarda tus casos y revisa lo que sigue.", "pasaporte")
if not db.disponible():
    st.info("El pasaporte no está disponible en este momento.")
    st.stop()
try:
    mostrar_pagina()
except (psycopg.Error, PoolTimeout) as e:
    log.error("Error de base de datos en el pasaporte: %s", type(e).__name__)
    st.error("No pudimos conectarnos a la base de datos. Intenta de nuevo en unos minutos.")
