"""Derecho de petición: armar el escrito, explicarlo en lenguaje claro y calcular sus plazos.

Todo con código y sin LLM: el escrito sale de la plantilla de data/peticion.json y de lo que la
persona escribió. Las normas y los plazos viven en ese archivo, no aquí.
Nada de esto se guarda: el escrito y el PDF existen solo en la sesión de la persona.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from core import plazos

MAX_PEDIDOS = 6
MAX_TEXTO = 1500


@lru_cache(maxsize=1)
def datos() -> dict:
    """Normas, plazos, plantilla y mensajes (data/peticion.json). Solo lectura."""
    archivo = Path(__file__).resolve().parent.parent / "data" / "peticion.json"
    return json.loads(archivo.read_text(encoding="utf-8"))


def tipos() -> dict:
    return datos()["tipos"]


@dataclass
class Pedido:
    texto: str
    tipo: str  # clave de data/peticion.json → tipos


@dataclass
class Peticion:
    entidad: str = ""
    ciudad: str = ""
    pedidos: list[Pedido] = field(default_factory=list)
    hechos: list[str] = field(default_factory=list)
    nombre: str = ""
    tipo_documento: str = "CC"  # clave de data/peticion.json → tipos_documento
    cedula: str = ""
    celular: str = ""
    correo: str = ""
    direccion: str = ""
    anexos: list[str] = field(default_factory=list)
    # Desde la orientación: la situación y la norma salen de la fila firmada por los abogados.
    situacion: str = ""
    norma: str = ""


MAX_HECHOS = 10


# --- Datos que ya dio la persona ---------------------------------------------------------


def dividir_hechos(texto: str) -> list[str]:
    """Parte el relato en frases para numerarlas (PRIMERO, SEGUNDO…). La persona las corrige."""
    frases = [f.strip(" -•\n\t") for f in re.split(r"(?<=[.!?])\s+|\n+", texto or "")]
    hechos = [f"{f[:1].upper()}{f[1:]}" for f in frases if len(f.split()) >= 2]
    return [h if h.endswith((".", "!", "?")) else f"{h}." for h in hechos][:MAX_HECHOS]


def desde_orientacion(fila: dict | None, datos_extraidos: dict | None, relato: str = "") -> Peticion:
    """Llena lo que la persona ya contó en la orientación. Nada se envía sin su revisión."""
    p = Peticion()
    if fila:
        p.entidad = fila.get("autoridad", "")
        p.situacion = fila.get("descripcion_corta", "")
        p.norma = fila.get("fundamento") or fila.get("norma", "")
    municipio = (datos_extraidos or {}).get("municipio", "")
    if municipio and municipio != "desconocido":
        p.ciudad = municipio
    p.hechos = dividir_hechos(relato)
    return p


# --- Qué falta preguntar -----------------------------------------------------------------

# Orden de las preguntas: una por pantalla. La ley pide autoridad, nombre, documento,
# dirección, objeto y razones (los textos de las preguntas no son contenido jurídico).
PREGUNTAS = ("entidad", "pedidos", "hechos", "nombre", "cedula", "contacto", "ciudad")


def faltantes(p: Peticion) -> list[str]:
    """Campos que faltan, en el orden en que se preguntan."""
    vacios = {
        "entidad": not p.entidad.strip(),
        "pedidos": not p.pedidos,
        "hechos": not p.hechos,
        "nombre": not p.nombre.strip(),
        "cedula": not p.cedula.strip(),
        "contacto": not (p.correo.strip() or p.direccion.strip()),
        "ciudad": not p.ciudad.strip(),
    }
    return [c for c in PREGUNTAS if vacios[c]]


def correo_valido(correo: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo.strip()))


def documento_valido(cedula: str) -> bool:
    return bool(re.fullmatch(r"[0-9A-Za-z]{5,15}", re.sub(r"[\s.-]", "", cedula)))


def celular_valido(celular: str) -> bool:
    return not celular.strip() or bool(re.fullmatch(r"\+?[0-9]{7,15}", re.sub(r"[\s()-]", "", celular)))


# --- Plazos ------------------------------------------------------------------------------


def plazos_de(p: Peticion) -> list[tuple[str, int]]:
    """(tipo, días) sin repetir, del más corto al más largo."""
    t = tipos()
    usados = {x.tipo for x in p.pedidos if x.tipo in t}
    return sorted(((k, t[k]["dias"]) for k in usados), key=lambda x: x[1])


def vencimientos(radicacion: date, dias: list[int]) -> list[date]:
    return sorted({plazos.sumar_habiles(radicacion, d) for d in dias})


def prorroga_valida(radicacion: date, dias: int, nueva: date) -> bool:
    """La prórroga no puede pasar del doble del plazo inicial."""
    tope = plazos.sumar_habiles(radicacion, dias * datos()["prorroga"]["factor_maximo"])
    return radicacion < nueva <= tope


# --- El escrito, según el modelo del equipo ----------------------------------------------


def _limpio(texto: str) -> str:
    return re.sub(r"\s+", " ", (texto or "").strip())[:MAX_TEXTO]


def _ordinal(i: int, genero: str) -> str:
    lista = datos()["ordinales"][genero]
    return lista[i] if i < len(lista) else f"{i + 1}."


def _romano(n: int) -> str:
    return ("I", "II", "III", "IV", "V", "VI")[n - 1]


def nombre_documento(p: Peticion) -> str:
    return datos()["tipos_documento"].get(p.tipo_documento, datos()["tipos_documento"]["CC"])


def bloques(p: Peticion, hoy: date) -> list[tuple[str, str]]:
    """El escrito como (estilo, texto). Estilos: normal, negrita, titulo, item, espacio."""
    pl, t = datos()["plantilla"], tipos()
    fecha = f"{hoy.day} de {plazos.MESES[hoy.month - 1]} de {hoy.year}"
    doc = _limpio(p.cedula)
    b: list[tuple[str, str]] = [
        ("normal", pl["lugar_fecha"].format(ciudad=_limpio(p.ciudad), fecha=fecha)),
        ("espacio", ""),
        ("normal", pl["saludo"]),
        ("negrita", _limpio(p.entidad)),
        ("negrita", pl["esd"]),
        ("espacio", ""),
        ("asunto", pl["asunto"]),
        ("espacio", ""),
        ("normal", pl["introduccion"].format(nombre=_limpio(p.nombre), tipo_documento=nombre_documento(p),
                                             documento=doc)),
        ("titulo", pl["titulo_hechos"]),
        *(("item", f"{_ordinal(i, 'masculino')}. {_limpio(h)}") for i, h in enumerate(p.hechos)),
        ("titulo", pl["titulo_consideraciones"]),
    ]
    if p.situacion:
        b.append(("normal", pl["consideraciones_ruta"].format(situacion=_limpio(p.situacion).rstrip("."),
                                                              norma=_limpio(p.norma).rstrip("."))))
    b.append(("normal", pl["consideraciones_base"].format(plazos="; ".join(t[k]["en_escrito"] for k, _ in plazos_de(p)))))
    b.append(("titulo", pl["titulo_peticion"]))
    b += [("item", f"{_ordinal(i, 'femenino')}. {_limpio(x.texto)}") for i, x in enumerate(p.pedidos)]
    seccion = 4
    if p.anexos:
        b.append(("titulo", pl["titulo_anexos"]))
        b += [("item", f"{i}. {_limpio(a)}") for i, a in enumerate(p.anexos, 1)]
        seccion = 5
    b.append(("titulo", pl["titulo_notificaciones"].format(numero=_romano(seccion))))
    b.append(("normal", _limpio(p.nombre)))
    if p.celular.strip():
        b.append(("normal", pl["celular"].format(celular=_limpio(p.celular))))
    if p.correo.strip():
        b.append(("normal", pl["correo"].format(correo=_limpio(p.correo))))
    if p.direccion.strip():
        b.append(("normal", pl["direccion"].format(direccion=_limpio(p.direccion))))
    sigla = "C.C." if p.tipo_documento == "CC" else nombre_documento(p)
    b += [
        ("espacio", ""),
        ("normal", pl["cierre"]),
        ("espacio", ""),
        ("espacio", ""),
        ("normal", pl["firma"]),
        ("normal", _limpio(p.nombre)),
        ("normal", pl["documento_firma"].format(sigla=sigla, documento=doc)),
    ]
    return b


def formal(p: Peticion, hoy: date) -> str:
    """El escrito para la entidad en texto plano (correo y pantalla)."""
    lineas = []
    for estilo, texto in bloques(p, hoy):
        if estilo == "titulo":
            lineas += ["", texto, ""]
        else:
            lineas.append(texto)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)).strip()


def sencillo(p: Peticion) -> str:
    """Lo mismo, contado de tú y en frases cortas, para que la persona lo apruebe."""
    s, t = datos()["sencillo"], tipos()
    contacto = " y ".join(x for x in (p.correo.strip(), p.direccion.strip()) if x) or "—"
    lineas = [
        s["empatia"],
        s["a_quien"].format(entidad=_limpio(p.entidad)),
        s["pedidos"],
        *(f"{i}. {_limpio(x.texto)}" for i, x in enumerate(p.pedidos, 1)),
        s["por_que"],
        *(f"- {_limpio(h)}" for h in p.hechos),
        s["por_que_ley"],
        *(s["plazo"].format(tipo=t[k]["etiqueta"], dias=n) for k, n in plazos_de(p)),
        s["respuesta"].format(contacto=contacto),
        s["frase"],
    ]
    return "\n\n".join(lineas)


def huella(p: Peticion, hoy: date) -> str:
    """Identifica la versión aprobada: si algo cambia, el visto bueno deja de valer."""
    return hashlib.sha256(formal(p, hoy).encode("utf-8")).hexdigest()[:16]


def _latin(texto: str) -> str:
    """Las fuentes básicas del PDF cubren el español, pero no emojis ni comillas tipográficas."""
    cambios = str.maketrans({"–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "…": "...", "\t": " "})
    return texto.translate(cambios).encode("latin-1", "ignore").decode("latin-1")


def pdf(p: Peticion, hoy: date) -> bytes:
    """El escrito en PDF con la forma del modelo, en memoria. Nunca se guarda."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    doc = FPDF(format="Letter")
    doc.set_title("Derecho de peticion")
    doc.set_margins(30, 25, 30)
    doc.set_auto_page_break(True, margin=25)
    doc.add_page()
    siguiente = {"new_x": XPos.LMARGIN, "new_y": YPos.NEXT}
    for estilo, texto in bloques(p, hoy):
        texto = _latin(texto)
        if estilo == "espacio":
            doc.ln(5)
        elif estilo == "titulo":
            doc.ln(5)
            doc.set_font("Helvetica", "B", 11)
            doc.multi_cell(0, 6, texto, align="C", **siguiente)
            doc.ln(3)
        elif estilo == "asunto":
            doc.set_font("Helvetica", "", 11)
            doc.set_x(doc.l_margin + 15)
            doc.multi_cell(0, 6, f"**ASUNTO:** {texto.split(':', 1)[1].strip()}", markdown=True, **siguiente)
        elif estilo == "item":
            etiqueta, resto = texto.split(" ", 1)
            doc.set_font("Helvetica", "", 11)
            doc.multi_cell(0, 6, f"**{etiqueta}** {resto}", markdown=True, align="J", **siguiente)
            doc.ln(1)
        else:
            doc.set_font("Helvetica", "B" if estilo == "negrita" else "", 11)
            doc.multi_cell(0, 6, texto, align="J", **siguiente)
            doc.ln(1)
    if not datos().get("aprobada"):
        doc.ln(4)
        doc.set_font("Helvetica", "I", 7)
        doc.multi_cell(0, 4, "Formato en revision por los abogados del equipo CercanIA.")
    return bytes(doc.output())


def enlace_correo(p: Peticion, hoy: date, correo_entidad: str) -> str:
    """Abre el correo de la persona con el escrito listo. Abrir el enlace no prueba el envío."""
    asunto = datos()["envio"]["asunto_correo"].format(nombre=_limpio(p.nombre))
    return f"mailto:{quote(correo_entidad.strip())}?subject={quote(asunto)}&body={quote(formal(p, hoy))}"


# --- Seguimiento -------------------------------------------------------------------------


def mensaje(clave: str, **valores) -> str:
    return datos()["mensajes"][clave].format(**valores)


def mensaje_radicada(entidad: str, radicacion: date, dias: int, con_aviso: bool = False) -> str:
    """Solo promete el aviso si la petición quedó guardada para seguimiento."""
    limite = plazos.sumar_habiles(radicacion, dias)
    texto = mensaje(
        "radicada", entidad=entidad, fecha_radicacion=plazos.fecha_larga(radicacion),
        dias=dias, fecha_limite=plazos.fecha_larga(limite),
    )
    return f"{texto} {mensaje('te_avisamos')}" if con_aviso else texto


def aviso_del_dia(fila: dict, hoy: date) -> tuple[str, str] | None:
    """Qué aviso toca hoy para una petición guardada, o None.

    `fila` trae entidad, fecha_limite, estado, aviso_hoy y aviso_vencida. Devuelve
    (clave, texto). Solo avisa una vez por etapa y nunca si ya respondieron.
    """
    if fila["estado"] != "esperando":
        return None
    limite = fila["fecha_limite"]
    valores = {"entidad": fila["entidad"], "fecha_limite": plazos.fecha_larga(limite)}
    if hoy == limite and not fila["aviso_hoy"]:
        return "vence_hoy", mensaje("vence_hoy", **valores)
    if hoy > limite and plazos.habiles_entre(limite, hoy) >= 1 and not fila["aviso_vencida"]:
        return "vencida", mensaje("vencida", ayuda=datos()["tutela"]["ayuda"], **valores)
    return None


def estado_en_palabras(fila: dict, hoy: date) -> str:
    """Una frase para Mi pasaporte."""
    if fila["estado"] == "respondida":
        return "Ya te respondieron."
    limite = fila["fecha_limite"]
    if hoy < limite:
        n = plazos.habiles_entre(hoy, limite)
        return f"Faltan {n} días hábiles. Tienen hasta el {plazos.fecha_larga(limite)}."
    if hoy == limite:
        return "Hoy es el último día para que te respondan."
    return f"El plazo se venció el {plazos.fecha_larga(limite)}."
