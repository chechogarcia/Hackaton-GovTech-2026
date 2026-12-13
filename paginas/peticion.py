"""Pedir algo a una entidad con un derecho de petición, aprobarlo y seguir su plazo.

El escrito se arma con código (core/peticion.py), sin IA. Nombre, documento y contacto
viven solo en esta sesión: no se guardan ni se envían a ningún servicio.
"""
import logging
from datetime import date

import psycopg
import streamlit as st
from psycopg_pool import PoolTimeout
from streamlit.errors import StreamlitAPIException

from core import db, peticion, plazos, seguimiento, ubicacion
from core.peticion import Pedido, Peticion

log = logging.getLogger(__name__)
TIPOS = peticion.tipos()


def estado() -> Peticion:
    return st.session_state.setdefault("pet", Peticion())


def ir(paso: str) -> None:
    st.session_state.pet_paso = paso


def empezar_de_nuevo() -> None:
    for clave in ("pet", "pet_paso", "pet_aprobada", "pet_entregada", "pet_guardada", "pet_pista"):
        st.session_state.pop(clave, None)


def hoy() -> date:
    return seguimiento.hoy()


def siguiente() -> None:
    """Va a la primera pregunta sin responder, o a la revisión."""
    falta = peticion.faltantes(estado())
    ir(falta[0] if falta else "revisar")


def boton_volver(paso: str) -> None:
    st.button("← Volver", on_click=ir, args=(paso,), key=f"volver_{paso}")


# --- Preguntas: una por pantalla ---------------------------------------------------------


def preguntar_entidad(p: Peticion) -> None:
    st.subheader("¿A qué entidad le quieres escribir?")
    st.write("Es la entidad que tiene el papel o la información, o la que debe resolver lo que pides.")
    resultado = st.session_state.get("resultado")
    fila = getattr(resultado, "fila", None)
    # El lugar al que enviamos, no el primer paso («Propuesta de pago…»). Vacío si es una línea telefónica.
    sugerida = ubicacion.lugar(fila) if fila and not resultado.riesgo else ""
    if pista := st.session_state.get("pet_pista"):  # viene de «Pedir este papel»: lo tiene otra entidad
        st.info(f"**Quién tiene el papel:** {pista}")
        sugerida = ""
    if sugerida and not p.entidad:
        st.button(f"Usar: {sugerida}", on_click=lambda: setattr(p, "entidad", sugerida) or siguiente(),
                  width="stretch")
    with st.form("entidad"):
        p.entidad = st.text_input("Nombre de la entidad", value=p.entidad, max_chars=120,
                                  placeholder="Por ejemplo: Comisaría de Familia de Bosa")
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if p.entidad.strip():
                siguiente()
                st.rerun()
            st.warning("Escribe el nombre de la entidad.")


def agregar_pedido(p: Peticion, texto: str, tipo: str) -> None:
    texto = texto.strip()
    if texto and len(p.pedidos) < peticion.MAX_PEDIDOS and texto not in {x.texto for x in p.pedidos}:
        p.pedidos.append(Pedido(texto, tipo))
        st.session_state.pop("pet_aprobada", None)


def preguntar_pedidos(p: Peticion) -> None:
    st.subheader("¿Qué le quieres pedir?")
    for i, x in enumerate(p.pedidos):
        c1, c2 = st.columns([5, 1])
        c1.write(f"{i + 1}. {x.texto}  \n_{TIPOS[x.tipo]['etiqueta']}_")
        if c2.button("Quitar", key=f"quitar_pedido_{i}"):
            p.pedidos.pop(i)
            st.session_state.pop("pet_aprobada", None)
            st.rerun()
    if len(p.pedidos) >= peticion.MAX_PEDIDOS:
        st.info(f"Puedes pedir hasta {peticion.MAX_PEDIDOS} cosas en una petición.")
    else:
        st.markdown("**Ideas de cosas que puedes pedir**")
        for s in peticion.datos()["sugerencias"]:
            if s["pedido"] not in {x.texto for x in p.pedidos}:
                st.button(f"➕ {s['dato']}", key=f"sug_{s['id']}", width="stretch",
                          on_click=agregar_pedido, args=(p, s["pedido"], s["tipo"]))
        with st.form("pedido", clear_on_submit=True):
            texto = st.text_area("O escríbelo con tus palabras", max_chars=500,
                                 placeholder="Que me entreguen copia de…")
            tipo = st.radio(
                "¿Qué es?", list(TIPOS), format_func=lambda k: f"{TIPOS[k]['etiqueta']}: {TIPOS[k]['ayuda']}",
            )
            if st.form_submit_button("Agregar", width="stretch"):
                agregar_pedido(p, texto, tipo)
                st.rerun()
    if p.pedidos and st.button("Seguir", type="primary", width="stretch"):
        siguiente()
        st.rerun()
    boton_volver("entidad")


def preguntar_texto(p: Peticion, campo: str, titulo: str, ayuda: str, ejemplo: str, largo=False,
                    validar=None, error="") -> None:
    st.subheader(titulo)
    st.write(ayuda)
    with st.form(campo):
        entrada = st.text_area if largo else st.text_input
        valor = entrada("Respuesta", value=getattr(p, campo), placeholder=ejemplo,
                        max_chars=peticion.MAX_TEXTO if largo else 120, label_visibility="collapsed")
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if not valor.strip() or (validar and not validar(valor)):
                st.warning(error or "Escribe tu respuesta para seguir.")
            else:
                setattr(p, campo, valor.strip())
                st.session_state.pop("pet_aprobada", None)
                siguiente()
                st.rerun()


def preguntar_contacto(p: Peticion) -> None:
    st.subheader("¿Dónde quieres recibir la respuesta?")
    st.write("Escribe al menos un correo o una dirección. La entidad te responderá ahí.")
    with st.form("contacto"):
        correo = st.text_input("Correo electrónico", value=p.correo, max_chars=120)
        direccion = st.text_input("Dirección", value=p.direccion, max_chars=120)
        telefono = st.text_input("Teléfono (opcional)", value=p.telefono, max_chars=20)
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if not (correo.strip() or direccion.strip()):
                st.warning("Escribe un correo o una dirección.")
            elif correo.strip() and not peticion.correo_valido(correo):
                st.warning("Revisa el correo. Debe verse así: nombre@correo.com")
            else:
                p.correo, p.direccion, p.telefono = correo.strip(), direccion.strip(), telefono.strip()
                st.session_state.pop("pet_aprobada", None)
                siguiente()
                st.rerun()


# --- Revisión en lenguaje claro ----------------------------------------------------------


def revisar(p: Peticion) -> None:
    s = peticion.datos()["sencillo"]
    st.subheader(s["titulo"])
    st.write("Léelo con calma. Puedes quitar, cambiar o agregar lo que quieras.")
    st.markdown(f"**{s['a_quien'].format(entidad=p.entidad)}**")
    st.markdown(f"**{s['pedidos']}**")
    for i, x in enumerate(p.pedidos):
        with st.container(border=True):
            nuevo = st.text_area(f"Pedido {i + 1}", value=x.texto, key=f"rev_{i}_{len(p.pedidos)}",
                                 max_chars=500)
            st.caption(f"{TIPOS[x.tipo]['etiqueta']}: tienen {TIPOS[x.tipo]['dias']} días hábiles para responder.")
            c1, c2 = st.columns(2)
            if nuevo.strip() and nuevo.strip() != x.texto and c1.button("Guardar cambio", key=f"cambio_{i}"):
                x.texto = nuevo.strip()
                st.session_state.pop("pet_aprobada", None)
                st.rerun()
            if c2.button("No quiero pedir esto", key=f"no_{i}"):
                p.pedidos.pop(i)
                st.session_state.pop("pet_aprobada", None)
                siguiente() if not p.pedidos else None
                st.rerun()
    st.button("➕ Quiero pedir también otra cosa", on_click=ir, args=("pedidos",), width="stretch")
    st.markdown(f"**{s['por_que']}**")
    st.write(p.hechos)
    st.button("Cambiar lo que cuento", on_click=ir, args=("hechos",), width="stretch")
    contacto = " y ".join(x for x in (p.correo, p.direccion) if x)
    st.write(s["respuesta"].format(contacto=contacto))
    st.button("Cambiar mis datos", on_click=ir, args=("nombre",), width="stretch")
    st.info(s["gratis"])
    with st.expander("Ver el escrito completo que recibirá la entidad"):
        st.text(peticion.formal(p, hoy()))
    st.divider()
    if st.button("👍 Me gusta, está listo", type="primary", width="stretch"):
        st.session_state.pet_aprobada = peticion.huella(p, hoy())
        ir("enviar")
        st.rerun()
    with st.expander("No sé qué pedir o no estoy seguro"):
        ayuda = peticion.datos()["tutela"]
        st.write(f"Te pueden ayudar gratis a escribirla: {ayuda['ayuda']}.")
        st.caption(ayuda["ayuda_norma"])


# --- Entrega y seguimiento ---------------------------------------------------------------


def enviar(p: Peticion) -> None:
    if st.session_state.get("pet_aprobada") != peticion.huella(p, hoy()):
        st.warning("Cambiaste algo. Revisa otra vez y dale tu visto bueno.")
        st.button("Revisar", on_click=ir, args=("revisar",), type="primary", width="stretch")
        return
    st.subheader("Tu petición está lista para entregar")
    st.write("Todavía no podemos entregarla nosotros directamente a la entidad. Elige cómo hacerlo:")
    nombre_archivo = "peticion.pdf"
    st.download_button("📄 Descargar en PDF para imprimir o adjuntar", peticion.pdf(p, hoy()),
                       file_name=nombre_archivo, mime="application/pdf", width="stretch")
    with st.container(border=True):
        st.markdown("**Por correo**")
        st.write("Busca el correo de atención al ciudadano en la página oficial de la entidad y escríbelo aquí.")
        correo = st.text_input("Correo de la entidad", max_chars=120, key="pet_correo_entidad")
        if correo and peticion.correo_valido(correo):
            st.link_button("✉️ Abrir mi correo con la petición lista",
                           peticion.enlace_correo(p, hoy(), correo), width="stretch")
            st.caption("Abrir el correo no es enviarlo. Cuando lo envíes, guarda la respuesta automática.")
    with st.container(border=True):
        st.markdown("**En persona o en la página de la entidad**")
        st.write("Lleva el PDF impreso o pégalo en el formulario de PQRS de su página. "
                 "Pide siempre el número de radicado.")
    st.divider()
    registrar_entrega(p)


def registrar_entrega(p: Peticion) -> None:
    st.subheader("¿Ya la entregaste?")
    if not st.session_state.get("pet_guardada"):  # ya guardada, la fecha se corrige en Mi pasaporte
        st.write("Dinos cuándo y te decimos hasta qué día tienen para responderte.")
        with st.form("entrega"):
            fecha = st.date_input("Fecha en que la entregaste", value=hoy(), max_value=hoy(), format="DD/MM/YYYY")
            radicado = st.text_input("Número de radicado (si te lo dieron)", max_chars=60)
            listo = st.form_submit_button("Ya la entregué", type="primary", width="stretch")
        if listo:
            st.session_state.pet_entregada = {"fecha": fecha, "radicado": radicado.strip()}
    entrega = st.session_state.get("pet_entregada")
    if not entrega:
        return
    mostrar_plazos(p, entrega["fecha"])
    ofrecer_seguimiento(p, entrega["fecha"], entrega["radicado"])


def mostrar_plazos(p: Peticion, fecha: date) -> None:
    for tipo, dias in peticion.plazos_de(p):
        limite = plazos.sumar_habiles(fecha, dias)
        with st.container(border=True):
            st.markdown(f"**{TIPOS[tipo]['etiqueta']}**")
            st.success(peticion.mensaje_radicada(p.entidad, fecha, dias))
            st.caption(f"{TIPOS[tipo]['norma']}. {peticion.datos()['computo']['nota']}")
            if limite < hoy():
                st.error(peticion.mensaje("vencida", entidad=p.entidad, fecha_limite=plazos.fecha_larga(limite),
                                          ayuda=peticion.datos()["tutela"]["ayuda"]))
    with st.expander("¿Y si me piden más tiempo o me dicen que no son ellos?"):
        st.write(peticion.datos()["prorroga"]["explicacion"])
        st.write(peticion.datos()["traslado"]["explicacion"])
        st.write(peticion.datos()["tutela"]["explicacion"])


def ofrecer_seguimiento(p: Peticion, fecha: date, radicado: str) -> None:
    pasaporte_id = st.session_state.get("pasaporte")
    if not pasaporte_id or not db.disponible():
        st.info("Anota la fecha. Si quieres guardarla para verla después, entra a **Mi pasaporte** y vuelve aquí.")
        try:
            st.page_link("paginas/mi_pasaporte.py", label="Ir a Mi pasaporte", icon="🪪")
        except StreamlitAPIException:  # página abierta fuera del menú (pruebas)
            pass
        return
    if st.session_state.get("pet_guardada"):
        st.success("Guardada en Mi pasaporte. Entra ese día para ver qué puedes hacer si no te respondieron. "
                   "Si la fecha de entrega quedó mal, quítala de Mi pasaporte y empieza otra vez.")
        return
    st.caption("Solo guardamos la entidad, el radicado y las fechas. No guardamos el escrito ni tus datos.")
    if st.button("📌 Guardar la fecha en Mi pasaporte", type="primary", width="stretch"):
        try:
            seguimiento.registrar(pasaporte_id, p.entidad, fecha, peticion.plazos_de(p), radicado)
        except seguimiento.NoPermitido as e:
            st.warning(str(e))
        except (psycopg.Error, PoolTimeout) as e:
            log.error("No se pudo guardar una petición: %s", type(e).__name__)
            st.error("No pudimos guardarla. Anota la fecha e intenta más tarde.")
        else:
            st.session_state.pet_guardada = True
            st.rerun()


# --- Página ------------------------------------------------------------------------------


def pagina() -> None:
    st.title("Pedir algo a una entidad")
    if not peticion.datos().get("aprobada"):
        st.warning("Versión en construcción: los abogados del equipo están revisando este formato. "
                   "No la uses para un caso real.")
    p = estado()
    paso = st.session_state.setdefault("pet_paso", "inicio")
    if paso == "inicio":
        st.write("Si te falta un papel o una información que tiene una entidad, puedes pedírsela por escrito. "
                 "Se llama **derecho de petición**. Es gratis, no necesitas abogado y la entidad debe responderte.")
        st.write("Te hacemos unas preguntas, armamos el escrito, te lo explicamos y tú decides si lo envías.")
        st.button("Empezar", type="primary", width="stretch", on_click=siguiente)
        return
    preguntas = {
        "entidad": lambda: preguntar_entidad(p),
        "pedidos": lambda: preguntar_pedidos(p),
        "hechos": lambda: preguntar_texto(
            p, "hechos", "Cuéntanos por qué lo pides",
            "En pocas frases: qué pasó y para qué lo necesitas. No hace falta usar palabras jurídicas.",
            "Firmé un acuerdo en marzo y no me dieron copia. La necesito para…", largo=True),
        "nombre": lambda: preguntar_texto(
            p, "nombre", "¿Cuál es tu nombre completo?",
            "La ley pide que la petición diga quién la hace. Este dato no se guarda.", "Nombres y apellidos"),
        "cedula": lambda: preguntar_texto(
            p, "cedula", "¿Cuál es tu número de documento?", "Solo números. Este dato no se guarda.",
            "1000000000", validar=peticion.documento_valido, error="Escribe solo los números del documento."),
        "contacto": lambda: preguntar_contacto(p),
        "ciudad": lambda: preguntar_texto(
            p, "ciudad", "¿En qué ciudad o municipio estás?", "Va al comienzo del escrito.", "Bogotá"),
        "revisar": lambda: revisar(p),
        "enviar": lambda: enviar(p),
    }
    preguntas.get(paso, lambda: ir("inicio"))()
    st.divider()
    st.button("Empezar otra petición", on_click=empezar_de_nuevo, width="stretch")
    st.caption("Esto es orientación, no asesoría jurídica.")


pagina()
