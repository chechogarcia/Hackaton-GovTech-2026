"""Los dos documentos que la persona se lleva: sus pasos y el resumen para quien la atiende.

Se arman con código a partir de la fila elegida; aquí no se llama a ningún LLM.
Los PDF se crean en memoria y nunca se guardan ni se registran.
"""
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from itertools import count

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from core import flujo, monto, rutas, ubicacion

AZUL, ROJO, GRIS, NEGRO = (31, 95, 191), (179, 38, 30), (95, 99, 104), (25, 25, 25)
COLOMBIA = timezone(timedelta(hours=-5))
MAX_HECHOS = 2000
_CAMBIOS = str.maketrans({"–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "…": "...", "•": "-",
                          "​": "", "\t": " ", "\r": None})


def se_puede(r: flujo.Resultado) -> bool:
    """Solo con una ruta clara. Si la persona habla de hacerse daño, no se ofrece."""
    return r.tipo == "ruta" and not r.clasificacion.autolesion


def nombres(r: flujo.Resultado) -> tuple[str, str]:
    """Con riesgo, el nombre del archivo no dice de qué se trata."""
    return ("documento_1.pdf", "documento_2.pdf") if r.riesgo else ("mis_pasos.pdf", "resumen_del_caso.pdf")


def _limpio(texto: str) -> str:
    """Las fuentes básicas del PDF cubren el español, pero no los emojis."""
    texto = unicodedata.normalize("NFC", str(texto)).translate(_CAMBIOS)
    return texto.encode("latin-1", "ignore").decode("latin-1").strip()


def _frase(texto: str) -> str:
    """Mayúscula inicial y punto final."""
    texto = texto.strip()
    return f"{texto[:1].upper()}{texto[1:].rstrip('.')}." if texto else ""


class _Pdf(FPDF):
    def __init__(self, titulo: str, pie: str, tamano: float):
        super().__init__(format="Letter")
        self.pie, self.tamano = _limpio(pie), tamano
        self.set_title(_limpio(titulo))
        self.set_lang("es")
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=22)
        self.add_page()
        self.texto(titulo, tamano + 9, AZUL, "B")

    def footer(self):
        self.set_y(-17)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(*GRIS)
        self.multi_cell(0, 4, f"{self.pie} Página {self.page_no()} de {{nb}}.", align="L")

    def texto(self, texto: str, tamano: float | None = None, color=NEGRO, estilo="", sangria: float = 0,
              justo=False) -> None:
        texto, tamano = _limpio(texto), tamano or self.tamano
        if not texto:
            return
        self.set_font("Helvetica", estilo, tamano)
        self.set_text_color(*color)
        self.set_x(self.l_margin + sangria)
        self.multi_cell(0, tamano * 0.48, texto, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if not justo:
            self.ln(1.2)

    def seccion(self, titulo: str) -> None:
        if self.will_page_break(24):  # un título nunca queda solo al final de la página
            self.add_page()
        self.ln(2)
        self.texto(titulo, self.tamano + 2, AZUL, "B")

    def dato(self, nombre: str, valor: str) -> None:
        """«Nombre: valor», en un solo párrafo."""
        if not (valor := _limpio(valor)):
            return
        alto = self.tamano * 0.48
        if self.will_page_break(alto):
            self.add_page()
        self.set_text_color(*NEGRO)
        self.set_font("Helvetica", "B", self.tamano)
        self.write(alto, f"{_limpio(nombre)}: ")
        self.set_font("Helvetica", "", self.tamano)
        self.write(alto, valor)
        self.ln(alto + 1.2)

    def casilla(self, texto: str, detalle: str = "") -> None:
        if self.will_page_break(self.tamano * 1.3):
            self.add_page()
        self.set_draw_color(*GRIS)
        self.rect(self.l_margin + 1, self.get_y() + 0.8, 3.6, 3.6)
        self.texto(texto, estilo="B" if detalle else "", sangria=7, justo=bool(detalle))
        self.texto(detalle, sangria=7)

    def recuadro(self, texto: str, color=GRIS, estilo="") -> None:
        self.set_font("Helvetica", estilo, self.tamano)
        self.set_text_color(*(NEGRO if color == GRIS else color))
        self.set_draw_color(*color)
        self.multi_cell(0, self.tamano * 0.48, _limpio(texto), border=1, align="L", padding=2.5,
                        new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2.5)

    def renglones(self, cuantos: int) -> None:
        self.set_draw_color(190, 190, 190)
        for _ in range(cuantos):
            if self.will_page_break(8):
                self.add_page()
            self.ln(8)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)

    def bytes(self) -> bytes:
        return bytes(self.output())


def _pie(aviso: str) -> str:
    t = rutas.cargar("documentos")
    hoy = datetime.now(COLOMBIA).strftime("%d/%m/%Y")
    return f"CercanIA, {hoy}. {aviso}" + ("" if t["aprobada"] else f" {t['en_revision']}")


def _sede(pdf: _Pdf, sede: dict | None) -> None:
    if not sede:
        return
    pdf.texto(sede["nombre"], estilo="B", justo=True)
    pdf.texto(f"{sede['direccion'] or 'Dirección sin publicar'} ({sede['municipio']})", justo=True)
    pdf.texto(f"Horario: {sede['horario'] or 'sin publicar. Llama antes de ir.'}", justo=True)
    pdf.texto(f"Teléfono: {sede['telefono']}" if sede["telefono"] else "")
    pdf.ln(1)


def ciudadano(r: flujo.Resultado, sede: dict | None = None, abogado: str = "") -> bytes:
    """Los pasos de la persona, con el mismo contenido que ya vio en pantalla."""
    fila, texto, guia = r.fila, r.explicacion or {}, flujo.guia(r)
    t, remision = rutas.cargar("documentos")["ciudadano"], rutas.cargar("remision")
    acuerdo, competente = rutas.primero_acuerdo(fila), rutas.competente(fila)
    pdf = _Pdf(t["titulo"], _pie(t["aviso"]), 12)
    pdf.texto(f"Tu caso: {fila['descripcion_corta']}", color=GRIS)
    if r.riesgo:
        lineas = "\n".join(f"{c['telefono']}: {c['nombre']}" for c in remision["emergencia"])
        pdf.recuadro(f"Si hay peligro, pide ayuda ahora:\n{lineas}\n{remision['emergencia_consejo']}", ROJO, "B")
    if fila.get("apoyo"):
        pdf.recuadro(f"Activa también: {fila['apoyo']['autoridad']}. {fila['apoyo']['requisito_previo']}", ROJO)
    if fila.get("seguridad"):
        pdf.recuadro(f"Primero tu seguridad. {fila['seguridad']}", ROJO)
    if fila.get("prioridad") == "plazo":
        pdf.recuadro("Puede haber un plazo corto. Pide ayuda hoy.", ROJO, "B")

    if texto.get("siguiente_paso"):
        pdf.recuadro(f"Tu siguiente paso: {texto['siguiente_paso']}", AZUL, "B")

    pdf.seccion("1. Primero intenta" if acuerdo else "1. A dónde ir")
    pdf.texto(fila["autoridad"], 15, estilo="B")
    if not acuerdo:
        _sede(pdf, sede)
    if encuentro := rutas.encuentro(fila):
        pdf.texto(f"{encuentro['pregunta']} {encuentro['si_no']}", color=ROJO)

    pdf.seccion("2. Qué hacer primero")
    previo = fila["requisito_previo"]
    pdf.texto(texto.get("antes") or (
        "No tienes que hacer ningún trámite previo." if previo == "ninguno" else previo))
    if guia and guia["frase"]:
        pdf.texto("Puedes escribirle algo así, si es seguro:" if guia["a_la_otra_persona"]
                  else "Al pedir ayuda, puedes decir:", estilo="B", justo=True)
        pdf.texto(f"«{guia['frase']}»", sangria=4)

    pdf.seccion("3. Qué llevar")
    if guia:
        if guia["papeles_opcionales"]:
            pdf.texto(_frase("; ".join(d.rstrip(".") for d in fila["llevar"])))
        pdf.texto(guia["como_llevarlos"])
        for d in guia["documentos"]:
            pdf.casilla(d["documento"], d["para_que"])
        if fila["llevar"] and not guia["papeles_opcionales"]:
            pdf.texto(f"También pueden pedirte: {'; '.join(fila['llevar'])}.", color=GRIS)
        pdf.texto(guia["si_no_sabe"])
    elif fila.get("prioridad") == "proteccion":  # no es una lista para reunir antes de pedir ayuda
        pdf.texto(_frase("; ".join(d.rstrip(".") for d in fila["llevar"])))
    else:
        for papel in fila["llevar"]:
            pdf.casilla(_frase(papel))

    if acuerdo or fila["si_falla"]:
        pdf.seccion("4. Si eso no funciona")
        if acuerdo:
            pdf.texto(f"Acude a: {fila['acudir_a']}", estilo="B")
            _sede(pdf, sede)
        pdf.texto(fila["si_falla"])

    pdf.seccion("Para que lo sepas")
    if competente:
        pdf.dato("Quién resuelve este asunto", competente)
    pdf.texto(texto.get("por_que", ""))
    pdf.dato("Norma", fila.get("fundamento") or fila["norma"])
    if fila["canal_alternativo"] != "ninguno":
        pdf.dato("Sin salir de casa", fila["canal_alternativo"])
    if abogado:
        pdf.texto("¿Necesitas abogado?", estilo="B", justo=True)
        pdf.texto(abogado)
    return pdf.bytes()


def _datos(r: flujo.Resultado, municipio: str) -> list[tuple[str, str]]:
    """Lo que indicó la persona. Una señal en «no» solo significa que no lo contó: no se muestra."""
    datos = {**r.clasificacion.datos, "municipio": municipio}
    senales, filas = rutas.senales(), []
    for clave, nombre in rutas.cargar("documentos")["datos"].items():
        valor = datos.get(clave) or rutas.DESCONOCIDO
        if clave == "monto":
            pesos, salarios = monto.leer(valor), monto.en_salarios(datos)
            if pesos:
                valor = f"${pesos:,.0f}".replace(",", ".") + f" ({salarios:.1f} salarios mínimos)".replace(".", ",")
        if valor in (rutas.DESCONOCIDO, "") or (clave in senales and valor != "si"):
            continue
        filas.append((nombre, {"si": "Sí", "no": "No"}.get(valor, valor)))
    return filas


def _legible(valor: str) -> str:
    return rutas.cargar("documentos")["etiquetas"].get(valor) or valor.replace("_", " ").capitalize()


def _consta(clave: str, r: flujo.Resultado, hechos: str, lugar: str) -> str:
    """Qué se sabe de un requisito. Ante la duda, «No consta»: nunca se da por cumplido."""
    textos, datos = rutas.cargar("requisitos")["textos"]["consta"], r.clasificacion.datos
    if clave in ("hechos", "hechos_por_confirmar"):
        return textos[f"{clave}_{'si' if hechos.strip() else 'no'}"]
    if clave == "monto":
        pesos = monto.leer(datos.get("monto") or "")
        return f"${pesos:,.0f}".replace(",", ".") + ", según la persona" if pesos else textos["sin_dato"]
    if clave == "entidad":
        return f"Sugerido: {lugar}" if lugar else textos["sin_dato"]
    if clave in ("cuota", "horas"):
        dato = datos.get({"cuota": "cuota_fijada", "horas": "ultimas_48_horas"}[clave])
        return textos.get(f"{clave}_{dato}", textos["sin_dato"])
    return textos.get(clave, textos["sin_dato"])


def _requisitos(pdf: _Pdf, seccion, r: flujo.Resultado, hechos: str, lugar: str) -> None:
    """Lo que pide el trámite frente a lo que se sabe. Informa; no dice cómo actuar."""
    tabla = rutas.cargar("requisitos")
    ruta, textos = tabla["rutas"].get(r.fila["id"]), tabla["textos"]
    if not ruta:
        return
    tramite = tabla["tramites"].get(ruta["tramite"])
    # Con peligro no se sugiere un encuentro con la otra parte.
    if tramite and not (tramite["con_la_otra_parte"] and r.riesgo and not r.clasificacion.solo_corte):
        seccion(f"{textos['seccion']}: {tramite['titulo'].lower().replace('icbf', 'ICBF')}")
        pdf.texto(" ".join(x for x in (
            textos["alcance"], tramite["nota"], "" if tabla["aprobada"] else textos["en_revision"]) if x), color=GRIS)
        for q in tramite["requisitos"]:
            pdf.casilla(f"{q['requisito']}: {_consta(q['consta'], r, hechos, lugar)}".rstrip(".") + ".", q["fuente"])
    seccion(textos["faltan"])
    if not tabla["aprobada"]:
        pdf.texto(textos["en_revision"], color=GRIS)
    for dato in ruta["faltan"]:
        pdf.casilla(_frase(dato))


def entidad(r: flujo.Resultado, municipio: str = "", hechos: str = "") -> bytes:
    """Resumen para quien atiende, con los datos completos de la ficha de los abogados."""
    c, t = r.clasificacion, rutas.cargar("documentos")["entidad"]
    # La fila de la pantalla no muestra los topes del monto; quien atiende sí los necesita.
    original = next((f for f in rutas.rutas() if f["id"] == r.fila["id"]), r.fila)
    fila = rutas.tras_intento(original, c.datos)
    pdf = _Pdf(t["titulo"], _pie("Documento informativo, no oficial."), 10)
    pdf.recuadro(t["aviso"])
    if r.riesgo:
        pdf.recuadro(t["riesgo"], ROJO, "B")

    pdf.dato("Asunto", fila["descripcion_corta"])
    numero = count(1)

    def seccion(titulo: str) -> None:
        pdf.seccion(f"{next(numero)}. {titulo}")

    if lugar := ubicacion.lugar(fila):
        pdf.dato("Entidad sugerida para acudir", lugar)
    pdf.dato("Autoridad competente sugerida", fila.get("autoridad_competente") or fila["autoridad"])

    seccion("Datos de la persona (para llenar a mano)")
    for campo in ("Nombre", "Documento", "Teléfono o correo"):
        pdf.ln(1.5)
        pdf.texto(f"{campo}:", justo=True)
        pdf.set_draw_color(190, 190, 190)
        pdf.line(pdf.l_margin + 35, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2)

    seccion("Hechos, en palabras de la persona")
    if hechos.strip():
        pdf.texto(re.sub(r"\n{3,}", "\n\n", hechos.strip()[:MAX_HECHOS]))
    else:
        pdf.renglones(5)

    seccion("Información que dio la persona, sin verificar")
    for nombre, valor in _datos(r, municipio):
        pdf.dato(nombre, valor)
    pdf.dato("Clasificación", "elegida por la persona en una lista" if c.sin_ia
             else f"automática, con confianza {c.confianza}")

    seccion("Competencia y ruta sugerida")
    pdf.dato("Categoría", _legible(fila["categoria"]))
    pdf.dato("Tipo de responsabilidad", _legible(fila["tipo_responsabilidad"]))
    if fila.get("prioridad"):
        pdf.dato("Prioridad", _legible(fila["prioridad"]))
    pdf.dato("Alcance de la competencia", fila.get("alcance", ""))
    pdf.dato("Fundamento de la competencia", fila.get("fundamento", ""))
    pdf.dato("Primer paso", fila["autoridad"])
    previo = fila["requisito_previo"]
    pdf.dato("Requisito previo", "Ninguno" if previo == "ninguno" else previo)
    pdf.dato("Si no funciona", fila["si_falla"])
    if apoyo := r.fila.get("apoyo"):
        pdf.dato("Ruta que se activa a la vez", f"{apoyo['autoridad']}. {apoyo['norma']}")
    if fila.get("metodos") and not r.riesgo:
        mecanismos = [rutas.cargar("mecanismos")[m] for m in fila["metodos"]]
        pdf.dato("Mecanismos posibles", "; ".join(f"{m['nombre']} ({m['fundamento']})" for m in mecanismos))

    _requisitos(pdf, seccion, r, hechos, lugar)

    seccion("Normas de la ruta")
    for norma in fila["norma"].split(" | "):
        pdf.texto(f"- {norma}")
    pdf.texto("Texto de referencia:", estilo="B", justo=True)
    pdf.texto(f"«{fila['texto_norma']}»", 9.5, GRIS, sangria=4)

    if fila.get("prioridad") == "proteccion":
        seccion("Soportes")
        pdf.texto(_frase("; ".join(d.rstrip(".") for d in fila["llevar"])))
    elif fila["llevar"]:
        seccion("Soportes (marque los que trae la persona)")
        for papel in fila["llevar"]:
            pdf.casilla(_frase(papel))

    seccion("Observaciones de quien atiende")
    pdf.renglones(4)

    enlaces = list(dict.fromkeys(re.findall(r"https?://[^\s|]+", fila["fuente"])))
    if enlaces:
        pdf.texto("Fuentes consultadas por los abogados del equipo", 8.5, GRIS, "B", justo=True)
        for enlace in enlaces:
            pdf.texto(enlace, 7.5, GRIS, justo=True)
        pdf.ln(1)
    pdf.texto(f"Ficha: {fila['id']}", 8.5, GRIS)
    return pdf.bytes()


def lectura_facil(clave: str, hojas: list) -> bytes:
    """Solo frases del catálogo y referencias temporales, nunca el archivo recibido."""
    from core import defensa

    d = rutas.cargar("defensa")
    ficha = d["rutas"][clave]
    pdf = _Pdf("Mi documento en palabras sencillas", "CercanIA | Orientación, no asesoría jurídica", 12)
    if not d["aprobada"]:
        pdf.texto(d["aviso"], color=ROJO)
    pdf.texto(ficha["calma"])
    pdf.texto(d["urgente"], estilo="B")
    pdf.texto(d["lectura"]["aviso"])
    for i, hoja in enumerate(hojas, 1):
        pdf.seccion(f"Hoja {i}")
        if hoja.resumen:
            pdf.texto(hoja.resumen, estilo="B")
        elif not hoja.explicaciones:
            pdf.texto("No pude identificar el contenido de esta hoja. Revísala con un abogado.")
        for titulo, nota in hoja.explicaciones:
            pdf.dato(titulo, nota)
        if hoja.marcas:
            pdf.dato("Referencias de tiempo para verificar, sin calcular vencimientos", " / ".join(hoja.marcas))
    pdf.seccion("Qué hacer hoy")
    for i, paso in enumerate(d["pasos"], 1):
        pdf.texto(f"{i}. {paso}")
    pdf.texto(d["ayuda"])
    pdf.texto(ficha["pedir"])
    contacto = defensa.contacto()
    pdf.dato(contacto["nombre"], contacto["contacto"])
    pdf.dato("Puedes decir", ficha["frase"])
    for norma in ficha["fuentes"]:
        pdf.texto(norma, 10, GRIS)
    return pdf.bytes()
