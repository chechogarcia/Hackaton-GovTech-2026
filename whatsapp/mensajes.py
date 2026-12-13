"""Textos del bot. El contenido jurídico sale de la fila y de los archivos de data/."""
from core import monto, rutas, ubicacion
from core.flujo import TEMA_SIN_RUTA, Pregunta, Resultado, mensaje_remision, tema

PIE = "_Esto es orientación, no asesoría jurídica._"
PEDIR_RELATO = (
    "Cuéntame en un solo mensaje qué te pasó, con tus palabras, como se lo dirías a un amigo."
)
OTRA = "Escribe *NUEVO* para contar otro problema."
NO_ENTENDI = "Responde *SÍ* o *NO*."
SOLO_TEXTO = "Por ahora solo puedo leer mensajes de texto. Escríbeme, por favor."
ERROR = "Tuvimos un problema técnico. Intenta de nuevo en unos minutos."
ADIOS = "Está bien, no analizaremos ningún mensaje. Si cambias de idea, escríbenos de nuevo."
BORRAR = (
    "¿Quieres borrar tu pasaporte? Se eliminan tu número, tu historial y tus radicados, y no se "
    "puede deshacer. " + NO_ENTENDI
)


def botones(texto: str) -> tuple[str, ...]:
    """Botones para las preguntas de sí o no. También se puede responder escribiendo."""
    return ("Sí", "No") if "*SÍ*" in texto else ()


def aviso() -> str:
    partes = ["🚪 *¿A qué puerta toco?*", "Cuéntanos tu problema y te decimos a qué autoridad puedes acudir."]
    if rutas.en_revision():
        partes.append(
            "⚠️ Versión en construcción: nuestros abogados todavía están revisando la información. "
            "No la uses para un caso real."
        )
    partes += [
        rutas.cargar("textos_legales")["aviso_uso"],
        "Todavía no hemos analizado tu mensaje. Si estás de acuerdo, responde *SÍ* para empezar.",
    ]
    return "\n\n".join(partes)


def emergencia() -> str:
    remision = rutas.cargar("remision")
    lineas = "\n".join(f"• *{c['telefono']}*: {c['nombre']}" for c in remision["emergencia"])
    return (
        f"🚨 *Si tú o alguien más está en peligro, pide ayuda ahora:*\n\n{lineas}\n\n"
        + remision["emergencia_consejo"]
    )


def pregunta(p: Pregunta) -> str:
    texto = f"{p.texto}\n{p.ayuda}" if p.ayuda else p.texto
    if not p.opciones:
        return f"{texto}\n\nTambién puedes responder *NO SÉ* o *HABLAR CON ALGUIEN*."
    opciones = "\n".join(f"*{i}.* {e}" for i, e in enumerate(p.opciones.values(), 1))
    return f"{texto}\n\n{opciones}\n\nResponde con el número."


def resultado(r: Resultado) -> str:
    municipio = r.clasificacion.datos.get("municipio", "") if r.clasificacion else ""
    return _ruta(r, municipio) if r.tipo == "ruta" else _remision(r, municipio)


def _ruta(r: Resultado, municipio: str) -> str:
    fila, texto, datos = r.fila, r.explicacion or {}, r.clasificacion.datos
    abogado = monto.abogado(fila, datos)
    antes = texto.get("antes") or (
        "No tienes que hacer ningún trámite previo."
        if fila["requisito_previo"] == "ninguno"
        else fila["requisito_previo"]
    )
    acuerdo, lugar = rutas.primero_acuerdo(fila), ubicacion.lugar(fila)
    directorio, encuentro = ubicacion.directorio(lugar), rutas.encuentro(fila)
    sedes = "\n\n".join(
        f"📍 *{s['nombre']}*\n{s['direccion']}\n🕒 {s['horario']}\n📞 {s['telefono']}\n"
        + ubicacion.como_llegar(s["nombre"], s["municipio"], s["direccion"])
        + f"\nPágina oficial: {s['fuente']}"
        for s in ubicacion.sedes(fila, municipio, datos)
    )
    competente, apoyo = rutas.competente(fila), fila.get("apoyo")
    puerta = "Si no funciona, acude a" if acuerdo else "Empieza por" if competente else "Puedes acudir a"
    resuelve = f"⚖️ *Autoridad competente* (quien resuelve el asunto):\n{competente}" if competente else ""
    partes = [
        f"Entendimos: {fila['descripcion_corta']}",
        f"🚨 *Activa también: {apoyo['autoridad']}*\n{apoyo['requisito_previo']}" if apoyo else "",
        f"🛡️ *Primero tu seguridad*\n{fila['seguridad']}" if fila.get("seguridad") else "",
        resuelve if not r.riesgo else "",
        f"🤝 *Primero intenta:*\n{fila['autoridad']}" if acuerdo else "",
        f"🚪 *{puerta}:*\n{fila['acudir_a'] if acuerdo else fila['autoridad']}",
        f"⚠️ *{encuentro['pregunta']}*\n{encuentro['si_no']}" if encuentro else "",
        resuelve if r.riesgo else "",  # con peligro, primero la acción urgente
        "⏰ *Puede haber un plazo corto.* Pide ayuda hoy."
        if fila.get("prioridad") == "plazo"
        else "",
        f"*¿Por qué?*\n{texto['por_que']}" if "por_que" in texto else "",
        f"*Norma:* {fila.get('fundamento') or fila['norma']}",
        f"*{'Qué hacer primero' if acuerdo else 'Antes de ir'}*\n{antes}",
        "*Qué llevar*\n" + "\n".join(f"• {d}" for d in fila["llevar"]) if fila["llevar"] else "",
        f"*Sin salir de casa*\n{fila['canal_alternativo']}"
        if fila["canal_alternativo"] != "ninguno"
        else "",
        sedes,
        f"*Cómo llegar: {lugar}*\n{ubicacion.como_llegar(lugar, municipio)}\n"
        + (f"{directorio['nombre']}: {directorio['url']}\n" if directorio else "")
        + "Confirma la dirección y el horario antes de ir."
        if lugar
        else "",
        f"✅ *Tu siguiente paso:* {texto['siguiente_paso']}" if "siguiente_paso" in texto else "",
        f"*Si eso no funciona*\n{fila['si_falla']}" if fila["si_falla"] else "",
        f"*¿Necesitas abogado?*\n{abogado}" if abogado else "",
        PIE,
    ]
    return "\n\n".join(p for p in partes if p)


def _tema(t: dict) -> list[str]:
    partes = [
        TEMA_SIN_RUTA,
        f"*Entendimos:* {t['nombre']}",
        f"⚖️ *Quién lo resuelve:* {t['resuelve']}",
        f"*Para empezar:* {t['primer_paso']}" if t["primer_paso"] else "",
        f"*Ayuda gratis:* {t['ayuda']}",
        f"*{t['enlace']['nombre']}:*\n{t['enlace']['url']}",
        f"*Norma:* {t['norma'].replace(' | ', '; ')}",
        "" if t["aprobada"] else "_Información en revisión por los abogados del equipo._",
        "*También te pueden ayudar*",
    ]
    return [p for p in partes if p]


def _remision(r: Resultado, municipio: str) -> str:
    personas = [
        f"*{p['nombre']}*\n{p['contacto']}\n{ubicacion.como_llegar(p['nombre'], municipio)}"
        for p in rutas.cargar("remision")["personas"]
    ]
    return "\n\n".join(
        [
            "*Es mejor que hables con una persona*",
            *(_tema(t) if (t := tema(r)) else [mensaje_remision(r.motivo)]),
            *personas,
            PIE,
        ]
    )


def oferta(tipo: str) -> str:
    titulos = {
        "estadisticas": "📊 *Estadísticas anónimas (opcional)*",
        "pasaporte": "🪪 *Mi pasaporte (opcional)*",
    }
    return f"{titulos[tipo]}\n{rutas.cargar('textos_legales')[tipo]}\n\n{NO_ENTENDI}"
