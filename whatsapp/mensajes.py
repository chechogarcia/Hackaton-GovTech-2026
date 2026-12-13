"""Textos del bot. El contenido jurídico sale de la fila y de los archivos de data/."""
import logging
import re

from core import defensa, documentos, monto, rutas, ubicacion, voz
from core.flujo import (
    AUTOLESION, OPCIONAL, TEMA_SIN_RUTA, Pregunta, Resultado, abogado, guia, mensaje_remision, tema,
)
from core.interprete import dice_autolesion

log = logging.getLogger(__name__)

WEB = "https://cercania-justicia.streamlit.app"
PIE = "_Esto es orientación, no asesoría jurídica._"
OTRA = "Escribe *NUEVO* para contar otro problema."
NO_ENTENDI = "Responde *SÍ* o *NO*."
SIN_LUGAR = "Si prefieres no decirlo, escribe *SALTAR*."
LUGAR_DESCONOCIDO = (
    "No encontré ese lugar. Escribe solo el nombre del municipio y el departamento "
    "(por ejemplo, «Barbosa, Santander») o tu localidad de Bogotá. " + SIN_LUGAR
)
NO_SE_OYE = "No pude entender tu nota de voz. Inténtalo otra vez o escríbeme."
AUDIO_SIN_ACEPTAR = (
    "Todavía no hemos escuchado tu nota de voz. Para poder escucharla, acepta primero el aviso. "
    "Toca un botón, o escribe *SÍ* o *NO*."
)
ERROR = "Tuvimos un problema técnico. Intenta de nuevo en unos minutos."
ADIOS = (
    "Está bien, no analizaremos ningún mensaje. En nuestra página puedes elegir tu problema de una "
    f"lista, sin inteligencia artificial:\n{WEB}\n\nSi cambias de idea, escríbenos de nuevo."
)
BORRAR = (
    "¿Quieres borrar tu pasaporte? Se eliminan tu número, tu historial y tus radicados, y no se "
    "puede deshacer. " + NO_ENTENDI
)


def botones(texto: str) -> tuple[str, ...]:
    """Botones para las preguntas opcionales. También se puede responder escribiendo."""
    if "*SALTAR*" in texto:
        return ("Saltar",)
    return ("Sí", "No") if "*SÍ*" in texto else ()


class ConVoz(str):
    """Un mensaje largo con su versión corta para escuchar."""

    voz: str

    def __new__(cls, texto: str, voz: str):
        mensaje = super().__new__(cls, texto)
        mensaje.voz = voz
        return mensaje


class Archivo(ConVoz):
    """Un PDF para enviar. El texto es lo que acompaña al archivo; el audio no lo lee."""

    pdf: bytes
    nombre: str

    def __new__(cls, texto: str, pdf: bytes, nombre: str):
        mensaje = super().__new__(cls, texto, "")
        mensaje.pdf, mensaje.nombre = pdf, nombre
        return mensaje


def hablado(respuestas: list[str]) -> str:
    """Lo que dice el audio: sin enlaces, emojis ni asteriscos."""
    texto = "\n".join(getattr(r, "voz", r) for r in respuestas)
    texto = re.sub(r"https?://\S+", "", texto)
    texto = re.sub(r"[^\w\s.,;:¿?¡!()%$/-]|_", "", texto)
    lineas = [linea.strip() for linea in texto.splitlines() if linea.strip()]
    return " ".join(x if x[-1] in ".,;:?!" else f"{x}." for x in lineas)


def pedir_relato() -> str:
    return (
        f"Cuéntame en {'un solo mensaje o nota de voz' if voz.disponible() else 'un solo mensaje'} "
        "qué te pasó, con tus palabras, como se lo dirías a un amigo."
    )


def solo_texto() -> str:
    if voz.disponible():
        return "Por ahora solo puedo leer textos y escuchar notas de voz."
    return "Por ahora solo puedo leer mensajes de texto. Escríbeme, por favor."


def aviso() -> str:
    partes = ["🚪 *CercanIA*", "Cuéntanos tu problema y te decimos a qué autoridad puedes acudir."]
    if rutas.en_revision():
        partes.append(
            "⚠️ Versión en construcción: nuestros abogados todavía están revisando la información. "
            "No la uses para un caso real."
        )
    partes += [
        rutas.cargar("textos_legales")["aviso_uso"],
        *([f"🎙️ {rutas.cargar('textos_legales')['voz']}"] if voz.disponible() else []),
        f"🔒 Más sobre tus datos: {WEB}/tus_datos",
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


def autolesion() -> str:
    apoyo = rutas.cargar("remision")["autolesion"]
    return f"💙 *{apoyo['texto']}*\n\n{apoyo['alcance']}\n\n{apoyo['enlace']['nombre']}:\n{apoyo['enlace']['url']}"


def ayuda_urgente(texto: str) -> str:
    """Qué contactos mostrar cuando las frases de alerta aparecen en un mensaje."""
    return autolesion() if dice_autolesion(texto) else emergencia()


def pregunta(p: Pregunta) -> str:
    texto = f"{p.texto}\n{p.ayuda}" if p.ayuda else p.texto
    if not p.opciones:
        return f"{texto}\n\nTambién puedes responder *NO SÉ* o *HABLAR CON ALGUIEN*."
    opciones = "\n".join(f"*{i}.* {e}" for i, e in enumerate(p.opciones.values(), 1))
    opcional = f"\n\n{OPCIONAL}" if rutas.DESCONOCIDO in p.opciones else ""
    return f"{texto}\n\n{opciones}{opcional}\n\nResponde con el número."


def resultado(r: Resultado) -> str:
    if r.motivo == AUTOLESION:
        return autolesion()
    municipio = r.clasificacion.datos.get("municipio", "") if r.clasificacion else ""
    if r.tipo == "ruta":
        return ConVoz(_ruta(r, municipio), _ruta_hablada(r))
    d = rutas.cargar("defensa")
    if ficha := d["rutas"].get(r.motivo):
        contacto = defensa.contacto()
        voz_guia = [ficha["calma"], d["urgente"], d["ayuda"], ficha["pedir"], contacto["contacto"]]
        if not d["aprobada"]:
            voz_guia.insert(0, d["aviso"])
        partes = [*voz_guia, contacto["enlace"], ficha["orientacion"], *d["pasos"], ficha["frase"]]
        for sede in ubicacion.mejores(ficha["entidad"], municipio, r.clasificacion.datos, maximo=1):
            partes.extend([sede["nombre"], sede["motivo"], *ubicacion.detalles(sede), ubicacion.llegar_a(sede)])
        partes.extend(ficha["fuentes"])
        partes.extend([f"No envíes fotos aquí. Para leer el documento, elige «{ficha['nombre']}» en {WEB}", PIE])
        return ConVoz("\n\n".join(filter(None, partes)), " ".join(voz_guia))
    return ConVoz(_remision(r, municipio), _remision_hablada(r))


def _antes(r: Resultado) -> str:
    return (r.explicacion or {}).get("antes") or (
        "No tienes que hacer ningún trámite previo."
        if r.fila["requisito_previo"] == "ninguno"
        else r.fila["requisito_previo"]
    )


def _frase(g: dict | None) -> str:
    if not g or not g["frase"]:
        return ""
    titulo = "Puedes escribirle algo así, si es seguro" if g["a_la_otra_persona"] else "Al pedir ayuda, puedes decir"
    return f"💬 *{titulo}:*\n«{g['frase']}»"


def _papeles(g: dict | None, de_la_ficha: list[str]) -> str:
    if not g:
        return "*Qué llevar*\n" + "\n".join(f"• {d}" for d in de_la_ficha) if de_la_ficha else ""
    lineas = ["*Qué llevar*"]
    if g["papeles_opcionales"] and de_la_ficha:
        lineas.append(f"{'; '.join(d.rstrip('.') for d in de_la_ficha)}.")
    lineas += [g["como_llevarlos"], *(f"• {d['documento']}" for d in g["documentos"])]
    if de_la_ficha and not g["papeles_opcionales"]:
        lineas.append(f"Según tu caso, también pueden pedirte: {'; '.join(de_la_ficha)}.")
    return "\n".join(lineas)


def _guia(g: dict | None) -> list[str]:
    """La guía completa, cuando no hay una ruta de la tabla."""
    if not g:
        return []
    return [_frase(g), _papeles(g, []), f"*¿Necesitas abogado?*\n{g['abogado']}"]


def _ruta_hablada(r: Resultado) -> str:
    """Lo esencial en un minuto, con todos los avisos de seguridad. Lo demás queda escrito."""
    fila, texto = r.fila, r.explicacion or {}
    acuerdo, competente = rutas.primero_acuerdo(fila), rutas.competente(fila)
    encuentro, apoyo, g = rutas.encuentro(fila), fila.get("apoyo"), guia(r)
    partes = [
        g["empatia"] if g else "",
        f"Entendimos: {fila['descripcion_corta']}",
        f"Activa también: {apoyo['autoridad']}. {apoyo['requisito_previo']}" if apoyo else "",
        f"Primero tu seguridad. {fila['seguridad']}" if fila.get("seguridad") else "",
        f"Primero intenta: {fila['autoridad']}" if acuerdo else "",
        f"Si no funciona, acude a: {fila['acudir_a']}" if acuerdo else f"Acude a: {fila['autoridad']}",
        f"{encuentro['pregunta']} {encuentro['si_no']}" if encuentro else "",
        f"La autoridad que resuelve el asunto es: {competente}" if competente else "",
        "Puede haber un plazo corto. Pide ayuda hoy." if fila.get("prioridad") == "plazo" else "",
        f"{'Qué hacer primero' if acuerdo else 'Antes de ir'}: {_antes(r)}",
        f"Tu siguiente paso: {texto['siguiente_paso']}" if "siguiente_paso" in texto else "",
        _frase(g),
        "En el mensaje escrito están la norma, qué llevar y cómo llegar",
        PIE,
    ]
    return "\n".join(p for p in partes if p)


def _remision_hablada(r: Resultado) -> str:
    t = tema(r)
    partes = ["Es mejor que hables con una persona"]
    if t:
        partes += [TEMA_SIN_RUTA, f"Entendimos: {t['nombre']}", f"Quién lo resuelve: {t['resuelve']}",
                   f"Para empezar: {t['primer_paso']}" if t["primer_paso"] else "",
                   f"Ayuda gratis: {t['ayuda']}"]
    else:
        partes.append(mensaje_remision(r.motivo))
    partes += [f"{p['nombre']}: {p['contacto']}" for p in rutas.cargar("remision")["personas"]]
    return "\n".join(p for p in [*partes, PIE] if p)


def sedes(entidad: str, municipio: str, datos: dict) -> str:
    """La sede que más conviene, completa, y las otras en una línea."""
    elegidas = ubicacion.mejores(entidad, municipio, datos)
    if not elegidas:
        return ""
    mejor, *otras = elegidas
    partes = [
        "⭐ *La opción que más te conviene*",
        f"*{mejor['nombre']}*",
        f"{mejor['motivo']}." if mejor["motivo"] else "",
        *ubicacion.detalles(mejor),
        *(f"{t.rstrip('.')}." for t in (mejor["servicio"], mejor["limites"], mejor["nota"]) if t),
        ubicacion.llegar_a(mejor),
        f"Página oficial: {mejor['enlace']}" if mejor.get("enlace") else f"Fuente: {mejor['fuente']}",
        "\n*Otras opciones*" if otras else "",
        *(
            f"• *{s['nombre']}*: {'. '.join(x[2:] for x in ubicacion.detalles(s))}"
            + (f". {s['motivo']}" if s.get("km") else "")
            for s in otras
        ),
    ]
    return "\n".join(p for p in partes if p)


def pedir_lugar(r: Resultado) -> str:
    """Invita a decir el municipio o la localidad cuando hace falta para elegir la sede."""
    if r.tipo != "ruta" or not r.clasificacion:
        return ""
    datos = r.clasificacion.datos
    falta = ubicacion.falta_lugar(ubicacion.lugar(r.fila), datos.get("municipio", ""), datos)
    if falta == "localidad":
        return (
            "📍 ¿En qué *localidad* de Bogotá estás? Escríbela y te digo cuál sede te queda más "
            f"cerca.\n\n{SIN_LUGAR}"
        )
    if falta == "municipio":
        return (
            "📍 ¿En qué *municipio* estás? Si estás en Bogotá, escribe tu *localidad*. "
            f"Te digo cuál sede te conviene más.\n\n{SIN_LUGAR}"
        )
    return ""


def _ruta(r: Resultado, municipio: str) -> str:
    fila, texto, datos = r.fila, r.explicacion or {}, r.clasificacion.datos
    g = guia(r)
    necesita = monto.abogado(fila, datos)
    acuerdo, lugar = rutas.primero_acuerdo(fila), ubicacion.lugar(fila)
    directorio, encuentro = ubicacion.directorio(lugar), rutas.encuentro(fila)
    competente, apoyo = rutas.competente(fila), fila.get("apoyo")
    puerta = "Si no funciona, acude a" if acuerdo else "Empieza por" if competente else "Puedes acudir a"
    resuelve = f"⚖️ *Autoridad competente* (quien resuelve el asunto):\n{competente}" if competente else ""
    partes = [
        g["empatia"] if g else "",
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
        _frase(g),
        f"*¿Por qué?*\n{texto['por_que']}" if "por_que" in texto else "",
        f"*Norma:* {fila.get('fundamento') or fila['norma']}",
        f"*{'Qué hacer primero' if acuerdo else 'Antes de ir'}*\n{_antes(r)}",
        _papeles(g, fila["llevar"]),
        f"*Sin salir de casa*\n{fila['canal_alternativo']}"
        if fila["canal_alternativo"] != "ninguno"
        else "",
        sedes(lugar, municipio, datos),
        f"*Cómo llegar: {lugar}*\n{ubicacion.como_llegar(lugar, municipio)}\n"
        + (f"{directorio['nombre']}: {directorio['url']}\n" if directorio else "")
        + "Confirma la dirección y el horario antes de ir."
        if lugar
        else "",
        f"✅ *Tu siguiente paso:* {texto['siguiente_paso']}" if "siguiente_paso" in texto else "",
        f"*Si eso no funciona*\n{fila['si_falla']}" if fila["si_falla"] else "",
        f"*¿Necesitas abogado?*\n{abogado(fila, necesita, g)}" if necesita else "",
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
        f"*Norma:* {t['norma'].replace(' | ', '; ')}" if t["norma"] else "",
        "" if t["aprobada"] else "_Información en revisión por los abogados del equipo._",
    ]
    return [p for p in partes if p]


def _remision(r: Resultado, municipio: str) -> str:
    personas = [
        f"*{p['nombre']}*\n{p['contacto']}\n{ubicacion.como_llegar(p['nombre'], municipio)}"
        for p in rutas.cargar("remision")["personas"]
    ]
    t, g = tema(r), guia(r)
    partes = [
        "*Es mejor que hables con una persona*",
        g["empatia"] if g else "",
        *([*_tema(t), *_guia(g), "*También te pueden ayudar*"] if t else [mensaje_remision(r.motivo)]),
        *personas,
        *([] if t else _guia(g)),
        PIE,
    ]
    return "\n\n".join(p for p in partes if p)


def ofrecer_documentos(r: Resultado) -> str:
    """Va junto a la respuesta o a la sede. Con riesgo, advierte antes de enviar nada."""
    t = rutas.cargar("documentos")["whatsapp"]
    partes = [t["oferta"], t["riesgo"] if r.riesgo else "", NO_ENTENDI]
    return ConVoz("\n\n".join(p for p in partes if p), t["voz"])


def documentos_pdf(r: Resultado, hechos: str) -> list[str]:
    """Los mismos dos PDF de la web, en memoria. Si algo falla, la conversación sigue."""
    t, datos = rutas.cargar("documentos")["whatsapp"], r.clasificacion.datos
    municipio = datos.get("municipio", "")
    try:
        elegidas = ubicacion.mejores(ubicacion.lugar(r.fila), municipio, datos)
        necesita = monto.abogado(r.fila, datos)
        pdfs = (
            documentos.ciudadano(
                r, elegidas[0] if elegidas else None, abogado(r.fila, necesita, guia(r)) if necesita else ""
            ),
            documentos.entidad(r, municipio, hechos),
        )
    except Exception as e:  # noqa: BLE001
        log.error("No se pudieron crear los documentos (%s)", type(e).__name__)
        return [t["error"]]
    textos = (t["ciudadano"], t["entidad"])
    return [Archivo(*x) for x in zip(textos, pdfs, documentos.nombres(r))]


def oferta(tipo: str) -> str:
    titulos = {
        "estadisticas": "📊 *Estadísticas anónimas (opcional)*",
        "pasaporte": "🪪 *Mi pasaporte (opcional)*",
    }
    texto = f"{titulos[tipo]}\n{rutas.cargar('textos_legales')[tipo]}\n\n{NO_ENTENDI}"
    if tipo == "estadisticas":  # va junto a la respuesta: el audio ya es largo
        return ConVoz(texto, "Al final te dejamos escrita una pregunta opcional")
    return texto
