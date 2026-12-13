"""Orientación (web): cuenta tu problema y te decimos a qué puerta tocar."""
import logging

import psycopg
import streamlit as st
from psycopg_pool import PoolTimeout

from core import db, divipola, documentos, flujo, kapso, monto, papeles, pasaporte, registro, rutas, ubicacion, voz
from web import marca, puente

log = logging.getLogger(__name__)

MAX_CARACTERES = 2000

st.set_page_config(page_title="CercanIA", page_icon=marca.LOGO, layout="centered")


def volver_a_empezar() -> None:
    st.session_state.pop("relato_peticion", None)
    st.session_state.pop("resultado", None)
    st.session_state.pop("aviso_voz", None)
    st.session_state.pop("hechos_documento", None)
    st.session_state.pop("papeles_que_tiene", None)


def guardar_resultado(r: flujo.Resultado) -> None:
    st.session_state.resultado = r
    if st.session_state.get("acepto_estadisticas"):
        registro.guardar(r, "web", st.session_state.get("municipio_elegido"))
    st.session_state.resultado_guardado = guardar_en_pasaporte(r)


def guardar_en_pasaporte(r: flujo.Resultado) -> bool:
    """Si la persona tiene abierto su pasaporte, agrega la consulta a su historial."""
    pasaporte_id = st.session_state.get("pasaporte")
    if not (pasaporte_id and pasaporte.se_puede_guardar(r)):
        return False
    try:
        if not pasaporte.existe(pasaporte_id):
            return False
        pasaporte.agregar_orientacion(pasaporte_id, r)
    except (psycopg.Error, PoolTimeout) as e:
        log.warning("No se pudo guardar en el pasaporte (%s)", type(e).__name__)
        return False
    return True


def ofrecer_pasaporte(r: flujo.Resultado) -> None:
    if not pasaporte.se_puede_guardar(r):
        return
    if st.session_state.get("resultado_guardado"):
        st.caption("Guardamos esta orientación en tu pasaporte.")
    elif db.disponible() and (pasaporte.es_demo() or kapso.disponible()):
        st.page_link("paginas/mi_pasaporte.py", label="Guardar en Mi pasaporte", icon="🪪")


def responder(valor: str) -> None:
    guardar_resultado(flujo.responder(st.session_state.resultado, valor))


@st.cache_data(show_spinner=False)
def audio_de(texto: str) -> bytes:
    return voz.leer(texto)


def ofrecer_escuchar(texto: str) -> None:
    if not st.button("🔊 Escuchar este aviso", width="stretch"):
        return
    try:
        with st.spinner("Preparando el audio…"):
            audio = audio_de(texto)
    except voz.ErrorVoz as e:
        log.warning("No se pudo leer el aviso (%s)", e)
        st.caption("No pudimos preparar el audio. Puedes leer el aviso aquí arriba.")
        return
    st.audio(audio, format="audio/mpeg", autoplay=True)


def mostrar_consentimiento() -> None:
    with st.container(border=True, key="tarjeta_aviso"):
        st.markdown("**Antes de empezar**")
        aviso = rutas.cargar("textos_legales")["aviso_uso"]
        st.write(aviso)
        ofrecer_escuchar(aviso)
        st.page_link("paginas/tus_datos.py", label="Leer cómo cuidamos tus datos", icon="🔒")
    estadisticas, municipio = False, None
    if db.disponible():
        st.write(rutas.cargar("textos_legales")["estadisticas"])
        estadisticas = st.checkbox("Sí, acepto (opcional)")
        if estadisticas:
            nombres = divipola.municipios()
            municipio = st.selectbox(
                "¿En qué municipio estás? (opcional)",
                sorted(nombres, key=nombres.get),
                index=None,
                format_func=lambda m: f"{nombres[m]} ({divipola.departamentos()[m[:2]]})",
                placeholder="Elige tu municipio",
            )
    acepta = st.button("Acepto y quiero empezar", type="primary", width="stretch")
    sin_ia = st.button("Elegir de una lista, sin inteligencia artificial", width="stretch")
    if acepta or sin_ia:
        st.session_state.acepto_aviso = acepta  # sin aceptar no se puede escribir un relato
        if sin_ia:
            st.session_state.resultado = flujo.sin_ia()
        st.session_state.acepto_estadisticas = estadisticas
        st.session_state.municipio_elegido = municipio
        st.rerun()


def agregar_grabacion(audio: bytes) -> str:
    """Suma lo grabado al cuadro de texto. Devuelve el mensaje para la persona."""
    escrito = st.session_state.get("relato", "")
    st.session_state.relato = escrito  # si la grabación falla, no se pierde lo escrito
    try:
        dicho = voz.transcribir(audio)
    except voz.ErrorVoz as e:
        log.warning("No se pudo pasar la voz a texto (%s)", e)
        return "No pudimos pasar tu voz a texto. Inténtalo otra vez o escríbelo."
    if len(dicho.split()) < 2:  # en silencio, Whisper inventa una palabra, como «Gracias.»
        return "No te escuchamos bien. Inténtalo otra vez o escríbelo."
    texto = f"{escrito} {dicho}".strip()
    st.session_state.relato = texto[:MAX_CARACTERES]
    if len(texto) > MAX_CARACTERES:
        return "Tu relato es muy largo y solo quedó la primera parte. Revísalo y deja lo más importante."
    return "Esto fue lo que entendimos. Revísalo y corrígelo si hace falta."


def pedir_grabacion() -> None:
    turno = st.session_state.setdefault("turno_audio", 0)
    audio = st.audio_input(
        "**¿Qué te pasó?** Toca el micrófono y cuéntalo. Tócalo otra vez al terminar.",
        key=f"audio_{turno}",
    )
    st.caption(rutas.cargar("textos_legales")["voz"])
    if audio:
        with st.spinner("Pasando tu voz a texto…"):
            st.session_state.aviso_voz = agregar_grabacion(audio.getvalue())
        # Una clave nueva borra el audio de la memoria y deja el micrófono listo.
        st.session_state.turno_audio = turno + 1
        st.rerun()
    # Se queda fijo: si desapareciera al corregir el texto, movería el botón de enviar.
    if aviso := st.session_state.get("aviso_voz"):
        st.info(aviso)


def mostrar_formulario() -> None:
    from core import defensa

    con_voz = voz.disponible()
    if con_voz:
        pedir_grabacion()
    # Sin st.form: dentro de un formulario, grabar borraría lo que la persona ya escribió.
    relato = st.text_area(
        "O escríbelo aquí" if con_voz else "¿Qué te pasó?",
        key="relato",
        height=180,
        max_chars=MAX_CARACTERES,
        placeholder="Cuéntalo con tus palabras, como se lo dirías a un amigo.",
    )
    enviar = st.button("¿A dónde voy?", type="primary", width="stretch")
    st.caption("También puedes elegir una opción sin contar tu historia.")
    for clave, nombre in defensa.opciones().items():
        if st.button(nombre, width="stretch"):
            resultado = flujo.iniciar(relato, seleccion=clave) if relato.strip() else flujo.recibir(clave)
            guardar_resultado(resultado)
            st.rerun()
    if not enviar:
        return
    if len(relato.split()) < 3 and not defensa.detectar(relato):
        st.warning("Cuéntanos un poco más para poder orientarte.")
        return
    # Solo en la memoria de esta sesión, para llenar los hechos si pide un derecho de petición.
    with st.spinner("Buscando a qué puerta tocar…"):
        resultado = flujo.iniciar(relato)
        if resultado.tipo == "ruta" or resultado.tipo == "pregunta":
            st.session_state.relato_peticion = relato
        guardar_resultado(resultado)
    st.rerun()


def mostrar_emergencia() -> None:
    remision = rutas.cargar("remision")
    lineas = "\n".join(f"- **{c['telefono']}**: {c['nombre']}" for c in remision["emergencia"])
    st.error(
        f"**Si tú o alguien más está en peligro, pide ayuda ahora:**\n\n{lineas}\n\n"
        f"{remision['emergencia_consejo']}"
    )


def salida_rapida() -> None:
    """Cambia esta pestaña por otra página. La sesión se cierra y no queda nada en pantalla."""
    st.html(
        '<a href="https://www.google.com" target="_top" rel="noreferrer" style="display:block;'
        "text-align:center;padding:.6rem;border-radius:.5rem;background:#B3261E;color:#fff;"
        'font-weight:600;text-decoration:none">✖ Salir rápido de esta página</a>'
    )


def mostrar_pregunta(r: flujo.Resultado) -> None:
    p = r.pregunta
    st.subheader(p.texto)
    if p.ayuda:
        st.caption(p.ayuda)
    if rutas.DESCONOCIDO in p.opciones:
        st.caption(flujo.OPCIONAL)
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
    for etiqueta, valor in (("No sé", rutas.DESCONOCIDO), ("Hablar con alguien", flujo.PERSONA)):
        st.button(etiqueta, key=valor, on_click=responder, args=(valor,), width="stretch")


def pedir_localidad(entidad: str, municipio: str, datos: dict[str, str]) -> dict[str, str]:
    """En Bogotá, la localidad permite elegir la sede más cercana."""
    if ubicacion.falta_lugar(entidad, municipio, datos) != "localidad":
        return datos
    elegida = st.selectbox(
        "¿En qué localidad de Bogotá estás? (opcional)", divipola.LOCALIDADES,
        index=None, placeholder="Elige tu localidad", key="localidad",
    )
    return {**datos, "localidad": elegida} if elegida else datos


def mostrar_sedes(entidad: str, municipio: str, datos: dict[str, str]) -> dict | None:
    """Devuelve la mejor sede, para ponerla también en el documento."""
    sedes = ubicacion.mejores(entidad, municipio, pedir_localidad(entidad, municipio, datos))
    if not sedes:
        return None
    st.markdown("⭐ **La opción que más te conviene**")
    mostrar_sede(sedes[0])
    if sedes[1:]:
        with st.expander(f"Ver otras opciones ({len(sedes) - 1})"):
            for sede in sedes[1:]:
                mostrar_sede(sede)
    return sedes[0]


def pedir_municipio(r: flujo.Resultado) -> str:
    conocido = r.clasificacion.datos.get("municipio", "") if r.clasificacion else ""
    elegido = st.session_state.get("municipio_elegido")
    if conocido in ("", rutas.DESCONOCIDO) and elegido:
        conocido = divipola.municipios()[elegido]
    return st.text_input(
        "¿En qué municipio estás? (opcional)",
        value="" if conocido == rutas.DESCONOCIDO else conocido,
        max_chars=60,
    )


def mostrar_competente(nombre: str) -> None:
    with st.container(border=True, key="tarjeta_autoridad"):
        st.markdown("Autoridad competente")
        st.subheader(f"⚖️ {nombre}")
        st.caption("Es quien resuelve este asunto. Empieza por el paso que te mostramos.")


def mostrar_sede(sede: dict) -> None:
    with st.container(border=True):
        st.markdown(f"**{sede['nombre']}**")
        if sede["motivo"]:
            st.write(f"{sede['motivo']}.")
        st.write("  \n".join(ubicacion.detalles(sede)))
        st.caption(" ".join(f"{t.rstrip('.')}." for t in (sede["servicio"], sede["limites"], sede["nota"]) if t))
        como_llegar, pagina = st.columns(2) if sede.get("enlace") else (st, None)
        como_llegar.link_button("🚌 Cómo llegar", ubicacion.llegar_a(sede), width="stretch")
        if pagina:
            pagina.link_button("📋 Página oficial", sede["enlace"], width="stretch")
        else:
            st.caption(f"Fuente: {sede['fuente']}")


def calcular_abogado_arriendo() -> str:
    """En los arriendos depende del valor del contrato: dos preguntas y la cuenta la hace el código."""
    plazos = rutas.cargar("valores")["plazos_contrato"]["opciones"]
    canon = st.text_input(
        "¿Cuánto es el arriendo al mes?", placeholder="Por ejemplo: 900 mil o 1.200.000", max_chars=60
    )
    if canon and monto.leer(canon) is None:
        st.caption("No entendí el valor. Escríbelo en números. Por ejemplo: 900000.")
    plazo = st.radio("¿Por cuánto tiempo firmaron el contrato?", [p["nombre"] for p in plazos], index=None)
    texto = (
        monto.abogado_por_contrato(canon, plazo) if canon and plazo
        else rutas.cargar("valores")["abogado_no_sabe"]
    )
    st.write(texto)
    return texto


def mostrar_abogado(r: flujo.Resultado) -> str:
    datos = r.clasificacion.datos
    st.markdown("**¿Necesitas abogado?**")
    if r.fila.get("abogado_por_monto") == "arriendo":
        return calcular_abogado_arriendo()
    if r.fila.get("abogado_por_monto") and monto.en_salarios(datos) is None:
        valor = st.text_input(
            "¿Cuánto dinero es? Dinos el valor y te decimos si necesitas abogado.",
            placeholder="Por ejemplo: 3 millones, 800 mil o 2.500.000",
            max_chars=60,
        )
        datos = {**datos, "monto": valor}
        if valor and monto.leer(valor) is None:
            st.caption("No entendí el valor. Escríbelo en números. Por ejemplo: 3000000.")
    texto = flujo.abogado(r.fila, monto.abogado(r.fila, datos), flujo.guia(r))
    st.write(texto)
    return texto


def mostrar_frase(g: dict | None) -> None:
    if not g or not g["frase"]:
        return
    titulo = "Puedes escribirle algo así, si es seguro" if g["a_la_otra_persona"] else "Al pedir ayuda, puedes decir"
    st.markdown(f"**💬 {titulo}**\n\n> «{g['frase']}»")


def mostrar_papeles(g: dict | None, de_la_ficha: list[str]) -> None:
    """Primero la lista en lenguaje claro; los papeles de la ficha firmada nunca se pierden."""
    if not g:
        if de_la_ficha:
            st.markdown("**Qué llevar**\n\n" + "\n".join(f"- {d}" for d in de_la_ficha))
        return
    st.markdown("**Qué llevar**")
    if g["papeles_opcionales"] and de_la_ficha:
        st.write(f"{'; '.join(d.rstrip('.') for d in de_la_ficha)}.")
    st.write(g["como_llevarlos"])
    st.markdown("\n".join(f"- **{d['documento']}.** {d['para_que']}" for d in g["documentos"]))
    if de_la_ficha and not g["papeles_opcionales"]:
        st.caption(f"Según tu caso, también pueden pedirte: {'; '.join(de_la_ficha)}.")
    st.caption(g["si_no_sabe"])


def pedir_papel(papel: dict) -> None:
    """Abre la petición con el papel ya escrito. La persona dice qué entidad lo tiene."""
    s = st.session_state
    s.pet, s.pet_paso, s.pet_pista = papeles.empezar_peticion(papel, s.get("pet")), "entidad", papel["quien"]
    for clave in (
        "pet_aprobada", "pet_entregada", "pet_guardada", "pet_enviada", "pet_enviando",
        "pet_entidad_sugerida", "pet_grupo",
    ):
        s.pop(clave, None)
    st.switch_page("paginas/peticion.py")


def revisar_papeles(r: flujo.Resultado) -> None:
    nombres = papeles.lista(r)
    if not nombres:
        return
    d = papeles.datos()
    t, tiene = d["textos"], st.session_state.get("papeles_que_tiene")
    with st.expander(t["titulo"], expanded=tiene is not None):
        st.write(t["explica"])
        with st.form("papeles", border=False):
            marcados = {n for n in nombres if st.checkbox(n[:1].upper() + n[1:], value=n in (tiene or ()), key=f"papel_{n}")}
            if st.form_submit_button(t["boton"], width="stretch"):
                st.session_state.papeles_que_tiene = tiene = marcados
        if tiene is None:
            return
        faltan = papeles.faltantes(nombres, tiene)
        if not faltan:
            st.success(t["completo"])
            return
        st.markdown(f"**{t['falta' if len(faltan) == 1 else 'faltan']} {len(faltan)} de {len(nombres)}**")
        for i, p in enumerate(faltan):
            with st.container(border=True):
                st.markdown(f"**{p['nombre']}**  \n_{p['etiqueta']}_")
                if p["quien"]:
                    st.write(f"**{t['quien']}:** {p['quien']}")
                st.write(p["como"])
                if p["pedido"] and st.button(f"✉️ {t['pedir']}", key=f"pedir_papel_{i}", width="stretch"):
                    pedir_papel(p)
        st.info(t["no_esperes"])
        if not d["aprobada"]:
            st.caption(t["revision"])


def mostrar_entender(g: dict | None) -> None:
    if g and g["entender"]:
        with st.expander("💡 Entender mejor"):
            st.write(g["entender"])


def mostrar_ruta(r: flujo.Resultado) -> None:
    fila, texto, guia = r.fila, r.explicacion or {}, flujo.guia(r)
    if guia and guia["empatia"]:
        st.write(guia["empatia"])
    st.caption(f"Entendimos: {fila['descripcion_corta']}")
    acuerdo, competente = rutas.primero_acuerdo(fila), rutas.competente(fila)
    if fila.get("apoyo"):
        st.error(f"**Activa también: {fila['apoyo']['autoridad']}.** {fila['apoyo']['requisito_previo']}")
    if fila.get("seguridad"):
        st.error(f"**Primero tu seguridad.** {fila['seguridad']}")
    if competente and not r.riesgo:
        mostrar_competente(competente)
    with st.container(border=True, key="tarjeta_paso"):
        st.markdown("Primero intenta" if acuerdo else "Empieza por" if competente else "Puedes acudir a")
        st.subheader(f"{'🤝' if acuerdo else '🚪'} {fila['autoridad']}")
        if acuerdo:
            st.markdown("Si no funciona, acude a")
            st.subheader(f"🚪 {fila['acudir_a']}")
    if encuentro := rutas.encuentro(fila):
        aviso = st.warning if r.riesgo else st.caption
        aviso(f"**{encuentro['pregunta']}** {encuentro['si_no']}")
    if competente and r.riesgo:  # con peligro, primero la acción urgente
        mostrar_competente(competente)
    if fila.get("prioridad") == "plazo":
        st.warning("**Puede haber un plazo corto.** Pide ayuda hoy.")

    mostrar_frase(guia)
    st.markdown("**¿Por qué?**")
    if "por_que" in texto:
        st.write(texto["por_que"])
    st.info(f"**Norma:** {fila.get('fundamento') or fila['norma']}")
    with st.expander("Ver todas las normas y leer el texto"):
        st.caption(fila["norma"])
        st.write(fila["texto_norma"])
    mostrar_entender(guia)

    st.markdown("**Qué hacer primero**" if acuerdo else "**Antes de ir**")
    if "antes" in texto:
        st.write(texto["antes"])
    elif fila["requisito_previo"] == "ninguno":
        st.write("No tienes que hacer ningún trámite previo.")
    else:
        st.write(fila["requisito_previo"])

    mostrar_papeles(guia, fila["llevar"])
    revisar_papeles(r)
    if fila["canal_alternativo"] != "ninguno":
        st.markdown("**Sin salir de casa**")
        st.write(fila["canal_alternativo"])

    lugar = ubicacion.lugar(fila)
    municipio, sede, texto_abogado = r.clasificacion.datos.get("municipio", ""), None, ""
    if lugar:
        st.markdown(f"**Cómo llegar:** {lugar}")
        municipio = pedir_municipio(r)
        sede = mostrar_sedes(lugar, municipio, r.clasificacion.datos)
        st.link_button(
            "🗺️ Buscar en Google Maps", ubicacion.como_llegar(lugar, municipio), width="stretch"
        )
        if directorio := ubicacion.directorio(lugar):
            st.link_button(f"📋 {directorio['nombre']}", directorio["url"], width="stretch")
        st.caption("Confirma la dirección y el horario antes de ir.")
    if "siguiente_paso" in texto:
        st.success(f"**Tu siguiente paso:** {texto['siguiente_paso']}")
    if fila["si_falla"]:
        st.markdown("**Si eso no funciona**")
        st.write(fila["si_falla"])
    if fila.get("abogado"):
        texto_abogado = mostrar_abogado(r)
    if fila.get("metodos") and not r.riesgo:
        with st.expander("Formas de resolverlo sin ir a juicio"):
            for metodo in fila["metodos"]:
                m = rutas.cargar("mecanismos")[metodo]
                st.markdown(f"**{m['nombre']}.** {m['uso']} {m['limite']}")
                st.caption(m["fundamento"])
    ofrecer_documentos(r, municipio, sede, texto_abogado)
    if not r.riesgo:
        st.markdown("**¿Te falta un papel o una información que tiene una entidad?**")
        st.page_link("paginas/peticion.py", label="Pídelo con un derecho de petición", icon="✉️")


def ofrecer_documentos(r: flujo.Resultado, municipio: str, sede: dict | None, abogado: str) -> None:
    """Los PDF se crean al pedirlos, en memoria. Lo que la persona escribe aquí no va a la IA."""
    if not documentos.se_puede(r):
        return
    t = rutas.cargar("documentos")["web"]
    with st.expander(t["titulo"]):
        st.write(t["explica"])
        if r.riesgo:
            st.warning(t["riesgo"])
        with st.form("documentos", border=False):
            hechos = ""
            if r.clasificacion.sin_ia:  # no aceptó el aviso de uso: no se le pide ningún relato
                st.caption(t["sin_hechos"])
            else:
                hechos = st.text_area(
                    t["hechos"], max_chars=documentos.MAX_HECHOS, placeholder=t["hechos_ejemplo"]
                )
                st.caption(t["hechos_privacidad"])
            if st.form_submit_button(t["preparar"], width="stretch"):
                st.session_state.hechos_documento = hechos
        if "hechos_documento" not in st.session_state:
            return
        try:
            archivos = (
                documentos.ciudadano(r, sede, abogado),
                documentos.entidad(r, municipio, st.session_state.hechos_documento),
            )
        except Exception as e:  # la orientación nunca debe caerse por un PDF
            log.warning("No se pudieron crear los documentos (%s)", type(e).__name__)
            st.caption(t["error"])
            return
        etiquetas = (t["ciudadano"], t["entidad"])
        for etiqueta, archivo, nombre in zip(etiquetas, archivos, documentos.nombres(r)):
            st.download_button(
                etiqueta, archivo, nombre, "application/pdf", on_click="ignore", width="stretch"
            )


def mostrar_tema(tema: dict, guia: dict | None) -> None:
    if guia and guia["empatia"]:
        st.write(guia["empatia"])
    st.write(flujo.TEMA_SIN_RUTA)
    with st.container(border=True):
        st.markdown(f"**Entendimos:** {tema['nombre']}")
        st.markdown(f"**Quién lo resuelve:** {tema['resuelve']}")
        if tema["primer_paso"]:
            st.markdown(f"**Para empezar:** {tema['primer_paso']}")
        st.markdown(f"**Ayuda gratis:** {tema['ayuda']}")
        if tema["norma"]:
            st.caption(f"Norma: {tema['norma'].replace(' | ', '; ')}")
        if not tema["aprobada"]:
            st.caption("Información en revisión por los abogados del equipo.")
        st.link_button(f"📋 {tema['enlace']['nombre']}", tema["enlace"]["url"], width="stretch")
    mostrar_guia(guia)


def mostrar_guia(guia: dict | None) -> None:
    """La guía completa, cuando no hay una ruta de la tabla."""
    if not guia:
        return
    mostrar_frase(guia)
    mostrar_entender(guia)
    mostrar_papeles(guia, [])
    st.markdown("**¿Necesitas abogado?**")
    st.write(guia["abogado"])


def mostrar_autolesion() -> None:
    apoyo = rutas.cargar("remision")["autolesion"]
    st.error(f"**{apoyo['texto']}**\n\n{apoyo['alcance']}")
    st.link_button(f"📋 {apoyo['enlace']['nombre']}", apoyo["enlace"]["url"], width="stretch")


def mostrar_defensa(r: flujo.Resultado) -> None:
    from core import defensa
    from paginas import lector_defensa

    d = rutas.cargar("defensa")
    ficha = d["rutas"][r.motivo]
    st.subheader(ficha["nombre"])
    st.write(ficha["calma"])
    st.info(d["urgente"])
    if not d["aprobada"]:
        st.warning(d["aviso"])
    st.write(ficha["orientacion"])
    st.subheader("Dónde pedir ayuda gratis")
    st.write(d["ayuda"])
    st.write(ficha["pedir"])
    contacto = defensa.contacto()
    with st.container(border=True):
        st.markdown(f"**{contacto['nombre']}**")
        st.write(contacto["contacto"])
        st.link_button("Pedir orientación gratuita", contacto["enlace"], width="stretch")
        st.caption("Cuando te atiendan, puedes decir")
        st.write(ficha["frase"])
    with st.expander("Buscar una sede cerca de mí"):
        municipio = pedir_municipio(r)
        if municipio and not mostrar_sedes(ficha["entidad"], municipio, r.clasificacion.datos):
            st.info("No encontramos una sede. Puedes usar la línea gratuita de arriba.")
        if directorio := ubicacion.directorio(ficha["entidad"]):
            st.link_button(directorio["nombre"], directorio["url"])
    lector_defensa.mostrar(r.motivo)
    st.subheader("Qué hacer hoy")
    for i, paso in enumerate(d["pasos"], 1):
        st.write(f"{i}. {paso}")
    with st.expander("¿De dónde sale esta información?"):
        for nombre, url in ficha["fuentes"].items():
            st.link_button(nombre, url)
    for clave, nombre in defensa.opciones().items():
        if clave != r.motivo and st.button(f"Ver otra opción · {nombre}"):
            st.session_state.resultado = flujo.recibir(clave, r.riesgo, r.clasificacion.datos)
            st.rerun()


def mostrar_remision(r: flujo.Resultado) -> None:
    if r.motivo in rutas.cargar("defensa")["rutas"]:
        mostrar_defensa(r)
        return
    st.subheader("Es mejor que hables con una persona")
    guia = flujo.guia(r)
    if tema := flujo.tema(r):
        mostrar_tema(tema, guia)
        st.markdown("**También te pueden ayudar**")
    else:
        if guia and guia["empatia"]:
            st.write(guia["empatia"])
        st.write(flujo.mensaje_remision(r.motivo))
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
            if p.get("enlace"):
                st.link_button("📋 Página oficial", p["enlace"], width="stretch")
    if not flujo.tema(r):
        mostrar_guia(guia)


def mostrar_encabezado(r: flujo.Resultado | None) -> None:
    if r is None and not st.session_state.get("acepto_aviso"):
        marca.portada("Cuéntanos tu problema y te decimos a qué autoridad puedes acudir.")
    elif r is None:
        marca.titulo("Cuéntanos qué pasó", "Puedes corregir el texto antes de continuar.", "escribir")
    elif r.riesgo or r.motivo == flujo.AUTOLESION:
        return  # con peligro, lo primero en pantalla es la ayuda urgente
    elif r.tipo == "pregunta":
        marca.titulo("Ayúdanos a entender", "Tu respuesta nos ayuda a saber a dónde puedes acudir.", "pregunta")
    elif r.tipo == "ruta":
        marca.titulo("Tus próximos pasos", imagen="conversacion")
    else:
        marca.titulo("Busquemos ayuda", imagen="cuidado")


def orientacion() -> None:
    mostrar_encabezado(st.session_state.get("resultado"))
    if rutas.en_revision():
        st.warning(
            "Versión en construcción: nuestros abogados todavía están revisando la información. "
            "No la uses para un caso real."
        )

    resultado = st.session_state.get("resultado")
    if not st.session_state.get("acepto_aviso") and resultado is None:
        mostrar_consentimiento()
        return

    if resultado is None:
        mostrar_formulario()
    elif resultado.motivo == flujo.AUTOLESION:
        mostrar_autolesion()
        st.button("Volver a empezar", on_click=volver_a_empezar, width="stretch")
        return
    else:
        if resultado.clasificacion and resultado.clasificacion.autolesion:
            mostrar_autolesion()
        if resultado.riesgo:
            salida_rapida()
            mostrar_emergencia()
        {"pregunta": mostrar_pregunta, "ruta": mostrar_ruta, "remision": mostrar_remision}[
            resultado.tipo
        ](resultado)
        ofrecer_pasaporte(resultado)
        st.button("Volver a empezar", on_click=volver_a_empezar, width="stretch")

    st.caption("Esto es orientación, no asesoría jurídica.")


inicio = st.Page(orientacion, title="Orientación", default=True)


def portal_entidades() -> None:
    puente.mostrar_portal(inicio)


marca.aplicar()
st.navigation(
    [
        inicio,
        st.Page("paginas/mi_pasaporte.py", title="Mi pasaporte"),
        st.Page("paginas/peticion.py", title="Pedir a una entidad"),
        st.Page("paginas/tus_datos.py", title="Tus datos"),
        # La web nueva (web/): el panel se rehízo desde cero. El anterior sigue en paginas/.
        st.Page(portal_entidades, title="Panel para entidades", url_path="panel_entidades"),
    ],
    position="top",
).run()
