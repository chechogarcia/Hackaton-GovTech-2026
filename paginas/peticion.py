"""Pedir algo a una entidad con un derecho de petición, aprobarlo, enviarlo y seguir su plazo.

El escrito se arma con código (core/peticion.py) sobre el modelo del equipo, sin IA.
Nombre, documento y contacto viven solo en esta sesión: no se guardan en la base de datos.
"""
import logging
from datetime import date

import psycopg
import streamlit as st
from psycopg_pool import PoolTimeout
from streamlit.errors import StreamlitAPIException

from core import correo, db, peticion, plazos, pqr, seguimiento, ubicacion
from core.peticion import Pedido, Peticion
from web import marca

log = logging.getLogger(__name__)
TIPOS = peticion.tipos()
DOCUMENTOS = peticion.datos()["tipos_documento"]


def estado() -> Peticion:
    return st.session_state.setdefault("pet", Peticion())


def ir(paso: str) -> None:
    st.session_state.pet_paso = paso


def cambio() -> None:
    """Cualquier cambio anula el visto bueno."""
    st.session_state.pop("pet_aprobada", None)


def empezar_de_nuevo() -> None:
    for clave in (
        "pet", "pet_paso", "pet_aprobada", "pet_entregada", "pet_guardada", "pet_grupo",
        "pet_pista", "pet_enviada", "pet_enviando", "pet_entidad_sugerida",
    ):
        st.session_state.pop(clave, None)


def hoy() -> date:
    return seguimiento.hoy()


def siguiente() -> None:
    """Va a la primera pregunta sin responder, o a la revisión."""
    falta = peticion.faltantes(estado())
    ir(falta[0] if falta else "revisar")


def boton_volver(paso: str) -> None:
    st.button("← Volver", on_click=ir, args=(paso,), key=f"volver_{paso}")


def enlace(pagina: str, texto: str, icono: str) -> None:
    try:
        st.page_link(pagina, label=texto, icon=icono)
    except StreamlitAPIException:  # página abierta fuera del menú (pruebas)
        pass


def orientacion_previa():
    """La ruta de la orientación, si hubo una y no hay riesgo."""
    r = st.session_state.get("resultado")
    if r is not None and getattr(r, "tipo", "") == "ruta" and not r.riesgo:
        return r
    return None


def usar_orientacion() -> None:
    r = orientacion_previa()
    st.session_state.pet = peticion.desde_orientacion(
        r.fila, r.clasificacion.datos if r.clasificacion else {}, st.session_state.get("relato_peticion", "")
    )
    if r.fila:
        st.session_state.pet.entidad = ubicacion.lugar(r.fila)
    st.session_state.pet_entidad_sugerida = True
    cambio()
    ir("entidad")  # la ruta nombra un tipo de entidad: la persona confirma la sede exacta


# --- Preguntas: una por pantalla ---------------------------------------------------------


def preguntar_entidad(p: Peticion) -> None:
    st.subheader("¿A qué entidad le quieres escribir?")
    st.write("Escribe el nombre de la entidad o empresa que debe atender tu PQR.")
    if st.session_state.get("pet_entidad_sugerida"):
        st.info("Te sugerimos esta entidad por lo que nos contaste. Escribe el nombre exacto de la oficina, "
                "por ejemplo con tu localidad o municipio.")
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
        valor = st.text_input("Nombre de la entidad", value=p.entidad, max_chars=120,
                              placeholder="Por ejemplo, Nueva EPS, Enel o la Alcaldía de Cali")
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if valor.strip():
                nueva = valor.strip()
                cambio_entidad = p.entidad != nueva
                if cambio_entidad:
                    st.session_state.pop("pet_grupo", None)
                p.entidad = nueva
                cambio()
                if cambio_entidad and p.pedidos:
                    ir("pedidos")
                else:
                    siguiente()
                st.rerun()
            st.warning("Escribe el nombre de la entidad.")


def agregar_pedido(p: Peticion, texto: str, tipo: str) -> None:
    texto = texto.strip()
    if texto and len(p.pedidos) < peticion.MAX_PEDIDOS and texto not in {x.texto for x in p.pedidos}:
        p.pedidos.append(Pedido(texto, tipo))
        cambio()


def preguntar_pedidos(p: Peticion) -> None:
    st.subheader("¿Qué le quieres pedir?")
    st.text(f"Para {p.entidad}")
    grupos = sorted(pqr.GRUPOS)
    actual = st.session_state.get("pet_grupo", pqr.detectar(p.entidad))
    grupo = st.selectbox(
        "Tipo de entidad o servicio", grupos, index=grupos.index(actual), key="pqr_selector",
        help="Si las opciones no encajan, cambia el tipo. El nombre que escribiste se conserva.",
    )
    if grupo == pqr.OTRA:
        st.caption("Puedes elegir arriba el servicio que necesitas, por ejemplo EPS o aseguradora.")
    st.session_state.pet_grupo = grupo
    if p.pedidos:
        st.caption("Revisa que lo que elegiste corresponda a esta entidad. Puedes quitar lo que no aplique.")
    for i, x in enumerate(p.pedidos):
        c1, c2 = st.columns([5, 1])
        c1.write(f"{i + 1}. {x.texto}  \n_{TIPOS[x.tipo]['etiqueta']}_")
        if c2.button("Quitar", key=f"quitar_pedido_{i}"):
            p.pedidos.pop(i)
            cambio()
            st.rerun()
    if len(p.pedidos) >= peticion.MAX_PEDIDOS:
        st.info(f"Puedes pedir hasta {peticion.MAX_PEDIDOS} cosas en una petición.")
    else:
        st.markdown("**Elige lo que te pasó o escribe tu solicitud abajo.**")
        elegidos = {x.texto for x in p.pedidos}
        for s in pqr.opciones(grupo):
            if s["pedido"] not in elegidos:
                st.button(s["dato"], icon=":material/add:", key=f"sug_{grupo}_{s['dato']}", width="stretch",
                          on_click=agregar_pedido, args=(p, s["pedido"], s["tipo"]))
        with st.form("pedido", clear_on_submit=True):
            texto = st.text_area("O escríbelo con tus palabras", max_chars=500,
                                 placeholder="Quiero que revisen…")
            tipo = st.radio(
                "¿Qué es?", list(TIPOS), index=list(TIPOS).index("general"), format_func=lambda k: f"{TIPOS[k]['etiqueta']}: {TIPOS[k]['ayuda']}",
            )
            if st.form_submit_button("Agregar", width="stretch"):
                agregar_pedido(p, texto, tipo)
                st.rerun()
    if p.pedidos and st.button("Seguir", type="primary", width="stretch", key="seguir_pedidos"):
        siguiente()
        st.rerun()
    boton_volver("entidad")


def preguntar_hechos(p: Peticion) -> None:
    st.subheader("¿Qué pasó?")
    st.write("Cuéntalo en frases cortas, una cosa a la vez. Así quedan numeradas en tu petición.")
    for x in p.pedidos:
        if pregunta := pqr.PREGUNTAS.get(x.texto):
            st.write(pregunta)
    for i, h in enumerate(p.hechos):
        with st.container(border=True):
            nuevo = st.text_area(f"{i + 1}.", value=h, key=f"hecho_{i}_{len(p.hechos)}", max_chars=500)
            c1, c2 = st.columns(2)
            if nuevo.strip() and nuevo.strip() != h and c1.button("Guardar cambio", key=f"guardar_hecho_{i}"):
                p.hechos[i] = nuevo.strip()
                cambio()
                st.rerun()
            if c2.button("Quitar", key=f"quitar_hecho_{i}"):
                p.hechos.pop(i)
                cambio()
                st.rerun()
    if len(p.hechos) < peticion.MAX_HECHOS:
        with st.form("hecho", clear_on_submit=True):
            texto = st.text_area("Agregar algo que pasó", max_chars=500,
                                 placeholder="Cuenta cuándo pasó y qué te respondieron.")
            if st.form_submit_button("Agregar", width="stretch"):
                p.hechos += peticion.dividir_hechos(texto) or ([texto.strip()] if texto.strip() else [])
                p.hechos = p.hechos[: peticion.MAX_HECHOS]
                cambio()
                st.rerun()
    if p.hechos and st.button("Seguir", type="primary", width="stretch", key="seguir_hechos"):
        siguiente()
        st.rerun()
    boton_volver("pedidos")


def preguntar_texto(p: Peticion, campo: str, titulo: str, ayuda: str, ejemplo: str) -> None:
    st.subheader(titulo)
    st.write(ayuda)
    with st.form(campo):
        valor = st.text_input("Respuesta", value=getattr(p, campo), placeholder=ejemplo, max_chars=120,
                              label_visibility="collapsed")
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if not valor.strip():
                st.warning("Escribe tu respuesta para seguir.")
            else:
                setattr(p, campo, valor.strip())
                cambio()
                siguiente()
                st.rerun()


def preguntar_documento(p: Peticion) -> None:
    st.subheader("¿Cuál es tu documento?")
    st.write("La ley pide que la petición diga quién la hace. Este dato no se guarda.")
    with st.form("cedula"):
        tipo = st.selectbox("Tipo de documento", list(DOCUMENTOS), format_func=DOCUMENTOS.get,
                            index=list(DOCUMENTOS).index(p.tipo_documento))
        numero = st.text_input("Número", value=p.cedula, max_chars=20, placeholder="1000000000")
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if not peticion.documento_valido(numero):
                st.warning("Revisa el número del documento.")
            else:
                p.tipo_documento, p.cedula = tipo, numero.strip()
                cambio()
                siguiente()
                st.rerun()


def preguntar_contacto(p: Peticion) -> None:
    st.subheader("¿Dónde quieres recibir la respuesta?")
    st.write("Con tu correo, te llega una copia y la entidad te responde ahí. Si no tienes correo, "
             "escribe una dirección.")
    with st.form("contacto"):
        correo_persona = st.text_input("Correo electrónico", value=p.correo, max_chars=120)
        celular = st.text_input("Celular", value=p.celular, max_chars=20)
        direccion = st.text_input("Dirección (opcional si tienes correo)", value=p.direccion, max_chars=120)
        if st.form_submit_button("Seguir", type="primary", width="stretch"):
            if not (correo_persona.strip() or direccion.strip()):
                st.warning("Escribe un correo o una dirección.")
            elif correo_persona.strip() and not peticion.correo_valido(correo_persona):
                st.warning("Revisa el correo. Debe verse así: nombre@correo.com")
            elif not peticion.celular_valido(celular):
                st.warning("Revisa el celular. Escribe solo números.")
            else:
                p.correo, p.celular, p.direccion = correo_persona.strip(), celular.strip(), direccion.strip()
                cambio()
                siguiente()
                st.rerun()


# --- Revisión en lenguaje claro ----------------------------------------------------------


def revisar(p: Peticion) -> None:
    s = peticion.datos()["sencillo"]
    st.subheader(s["titulo"])
    st.write(s["empatia"])
    with st.container(border=True):
        st.markdown(f"**{s['a_quien'].format(entidad=p.entidad)}**")
        st.button("Cambiar la entidad", on_click=ir, args=("entidad",), key="cambiar_entidad")
    st.markdown(f"**{s['pedidos']}**")
    for i, x in enumerate(p.pedidos):
        with st.container(border=True):
            nuevo = st.text_area(f"Pedido {i + 1}", value=x.texto, key=f"rev_{i}_{len(p.pedidos)}",
                                 max_chars=500)
            st.caption(s["plazo"].format(tipo=TIPOS[x.tipo]["etiqueta"], dias=TIPOS[x.tipo]["dias"]))
            c1, c2 = st.columns(2)
            if nuevo.strip() and nuevo.strip() != x.texto and c1.button("Me gusta así", key=f"cambio_{i}"):
                x.texto = nuevo.strip()
                cambio()
                st.rerun()
            if c2.button("No quiero pedir esto", key=f"no_{i}"):
                p.pedidos.pop(i)
                cambio()
                if not p.pedidos:
                    ir("pedidos")
                st.rerun()
    st.button("Quiero pedir también otra cosa", icon=":material/add:", on_click=ir, args=("pedidos",), width="stretch")
    st.markdown(f"**{s['por_que']}**")
    for h in p.hechos:
        st.write(f"- {h}")
    st.button("Cambiar lo que cuento", on_click=ir, args=("hechos",), width="stretch")
    st.write(s["por_que_ley"])
    contacto = " y ".join(x for x in (p.correo, p.direccion) if x)
    st.write(s["respuesta"].format(contacto=contacto))
    st.button("Cambiar mis datos", on_click=ir, args=("nombre",), width="stretch")
    st.info(s["frase"])
    with st.expander("Ver el escrito completo que recibirá la entidad"):
        st.text(peticion.formal(p, hoy()))
    st.divider()
    if st.button("Está bien, quiero enviarla", type="primary", width="stretch"):
        st.session_state.pet_aprobada = peticion.huella(p, hoy())
        ir("enviar")
        st.rerun()
    with st.expander("No estoy seguro o no se puede pedir eso"):
        ayuda = peticion.datos()["tutela"]
        st.write(f"Te pueden ayudar gratis a revisarla: {ayuda['ayuda']}.")
        st.caption(ayuda["ayuda_norma"])


# --- Envío y seguimiento -----------------------------------------------------------------


def enviar(p: Peticion) -> None:
    if st.session_state.get("pet_aprobada") != peticion.huella(p, hoy()):
        st.warning("Cambiaste algo. Revisa otra vez y dale tu visto bueno.")
        st.button("Revisar", on_click=ir, args=("revisar",), type="primary", width="stretch")
        return
    enviada = st.session_state.get("pet_enviada")
    if enviada:
        mostrar_envio(p, enviada)
        return
    st.subheader("Envía tu petición")
    st.download_button("Descargar en PDF", peticion.pdf(p, hoy()), file_name="derecho_de_peticion.pdf",
                       mime="application/pdf", width="stretch")
    e = peticion.datos()["envio"]
    with st.container(border=True):
        st.markdown("**Enviarla por correo a la entidad**")
        st.write("Busca el correo de atención al ciudadano (PQRS) en la página oficial de la entidad.")
        destino = st.text_input("Correo de la entidad", max_chars=120, key="pet_correo_entidad")
        valido = bool(destino) and peticion.correo_valido(destino)
        if destino and not valido:
            st.warning("Revisa el correo de la entidad.")
        if correo.disponible() and p.correo:
            st.caption(e["explica"])
            if st.button("Enviar ahora", type="primary", width="stretch", disabled=not valido):
                enviar_por_correo(p, destino.strip())
        else:
            if not correo.disponible():
                st.caption(e["sin_servicio"])
            if valido:
                st.link_button("Abrir mi correo con la petición lista",
                               peticion.enlace_correo(p, hoy(), destino), width="stretch")
                st.caption("Adjunta el PDF. Abrir el correo no es enviarlo.")
    with st.container(border=True):
        st.markdown("**En persona o en el formulario de la página de la entidad**")
        st.write("Lleva el PDF impreso o copia el texto en su formulario de PQRS. Pide siempre el número de radicado.")
    st.divider()
    registrar_entrega(p)


def enviar_por_correo(p: Peticion, destino: str) -> None:
    """Un solo envío por versión aprobada: un doble toque no manda dos correos."""
    huella = st.session_state.pet_aprobada
    if st.session_state.get("pet_enviando") == huella:
        return
    st.session_state.pet_enviando = huella
    e = peticion.datos()["envio"]
    sigla = "C.C." if p.tipo_documento == "CC" else peticion.nombre_documento(p)
    mensaje = correo.armar(
        destino, p.correo, e["asunto_correo"].format(nombre=p.nombre),
        e["cuerpo_correo"].format(entidad=p.entidad, nombre=p.nombre, sigla=sigla, documento=p.cedula,
                                  correo=p.correo, escrito=peticion.formal(p, hoy())),
        peticion.pdf(p, hoy()), "derecho_de_peticion.pdf",
    )
    try:
        with st.spinner("Enviando…"):
            correo.enviar(mensaje)
    except correo.ErrorCorreo as err:
        log.warning("No se pudo enviar una petición por correo: %s", err)
        st.session_state.pop("pet_enviando", None)
        st.error("No pudimos enviarla. Descarga el PDF y envíala desde tu correo o llévala impresa.")
        return
    st.session_state.pet_enviada = {"destino": destino, "fecha": hoy()}
    st.rerun()


def mostrar_envio(p: Peticion, enviada: dict) -> None:
    e = peticion.datos()["envio"]
    st.success(e["enviada"].format(correo_entidad=enviada["destino"], fecha=plazos.fecha_larga(enviada["fecha"]),
                                   correo=p.correo))
    mostrar_plazos(p, enviada["fecha"])
    ofrecer_seguimiento(p, enviada["fecha"], "")


def registrar_entrega(p: Peticion) -> None:
    st.subheader("¿Ya la entregaste por tu cuenta?")
    if not st.session_state.get("pet_guardada"):  # ya guardada, la fecha se corrige en Mi pasaporte
        st.write("Dinos cuándo y te decimos hasta qué día tienen para responderte.")
        with st.form("entrega"):
            fecha = st.date_input("Fecha en que la entregaste", value=hoy(), max_value=hoy(), format="DD/MM/YYYY")
            radicado = st.text_input("Número de radicado (si te lo dieron)", max_chars=60)
            listo = st.form_submit_button("Ya la entregué", type="primary", width="stretch")
        if listo:
            st.session_state.pet_entregada = {"fecha": fecha, "radicado": radicado.strip()}
    entrega = st.session_state.get("pet_entregada")
    if entrega:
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
        enlace("paginas/mi_pasaporte.py", "Ir a Mi pasaporte", ":material/badge:")
        return
    if st.session_state.get("pet_guardada"):
        st.success("Guardada en Mi pasaporte. Entra ese día para ver qué puedes hacer si no te respondieron. "
                   "Si la fecha de entrega quedó mal, quítala de Mi pasaporte y empieza otra vez.")
        return
    st.caption("Solo guardamos la entidad, el radicado y las fechas. No guardamos el escrito ni tus datos.")
    if st.button("Guardar la fecha en Mi pasaporte", type="primary", width="stretch"):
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


def inicio() -> None:
    st.write("Puedes hacer una petición, presentar una queja o poner un reclamo (PQR). "
             "Se llama **derecho de petición**. Es gratis, no necesitas abogado y la entidad debe responderte.")
    st.write("Te hacemos unas preguntas, armamos el escrito, te lo explicamos y tú decides si lo envías.")
    if orientacion_previa():
        st.button("Empezar con lo que ya me contaste", type="primary", width="stretch", on_click=usar_orientacion)
        st.button("Empezar desde cero", width="stretch", on_click=siguiente)
    else:
        st.button("Empezar", type="primary", width="stretch", on_click=siguiente)


def pagina() -> None:
    marca.titulo("Pedir algo a una entidad", imagen="documentos")
    if not peticion.datos().get("aprobada"):
        st.warning("Versión en construcción: los abogados del equipo están revisando este formato. "
                   "No la uses para un caso real.")
    p = estado()
    paso = st.session_state.setdefault("pet_paso", "inicio")
    pantallas = {
        "inicio": inicio,
        "entidad": lambda: preguntar_entidad(p),
        "pedidos": lambda: preguntar_pedidos(p),
        "hechos": lambda: preguntar_hechos(p),
        "nombre": lambda: preguntar_texto(
            p, "nombre", "¿Cuál es tu nombre completo?",
            "La ley pide que la petición diga quién la hace. Este dato no se guarda.", "Nombres y apellidos"),
        "cedula": lambda: preguntar_documento(p),
        "contacto": lambda: preguntar_contacto(p),
        "ciudad": lambda: preguntar_texto(
            p, "ciudad", "¿En qué ciudad o municipio estás?", "Va al comienzo del escrito.", "Bogotá"),
        "revisar": lambda: revisar(p),
        "enviar": lambda: enviar(p),
    }
    pantallas.get(paso, inicio)()
    if paso != "inicio":
        st.divider()
        st.button("Empezar otra petición", on_click=empezar_de_nuevo, width="stretch")
    st.caption("Esto es orientación, no asesoría jurídica.")


pagina()
