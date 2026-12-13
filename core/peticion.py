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
    hechos: str = ""
    nombre: str = ""
    cedula: str = ""
    direccion: str = ""
    correo: str = ""
    telefono: str = ""
    anexos: list[str] = field(default_factory=list)


# --- Qué falta preguntar -----------------------------------------------------------------

# Orden de las preguntas: una por pantalla. La ley pide autoridad, nombre, documento,
# dirección, objeto y razones (los textos de las preguntas no son contenido jurídico).
PREGUNTAS = (
    ("entidad", "¿A qué entidad le quieres escribir?"),
    ("pedidos", "¿Qué le quieres pedir?"),
    ("hechos", "Cuéntanos por qué lo pides"),
    ("nombre", "¿Cuál es tu nombre completo?"),
    ("cedula", "¿Cuál es tu número de documento?"),
    ("contacto", "¿Dónde quieres recibir la respuesta?"),
    ("ciudad", "¿En qué ciudad o municipio estás?"),
)


def faltantes(p: Peticion) -> list[str]:
    """Campos que faltan, en el orden en que se preguntan."""
    vacios = []
    for campo, _ in PREGUNTAS:
        if campo == "pedidos":
            falta = not p.pedidos
        elif campo == "contacto":
            falta = not (p.direccion.strip() or p.correo.strip())
        else:
            falta = not getattr(p, campo).strip()
        if falta:
            vacios.append(campo)
    return vacios


def correo_valido(correo: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo.strip()))


def documento_valido(cedula: str) -> bool:
    return bool(re.fullmatch(r"[0-9]{5,12}", re.sub(r"[\s.]", "", cedula)))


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


# --- El escrito --------------------------------------------------------------------------


def _limpio(texto: str) -> str:
    return re.sub(r"[ \t]+", " ", texto.strip())[:MAX_TEXTO]


def _contacto(p: Peticion) -> list[str]:
    lineas = []
    if p.direccion.strip():
        lineas.append(f"Dirección: {_limpio(p.direccion)}")
    if p.correo.strip():
        lineas.append(f"Correo electrónico: {_limpio(p.correo)}")
    if p.telefono.strip():
        lineas.append(f"Teléfono: {_limpio(p.telefono)}")
    return lineas


def formal(p: Peticion, hoy: date) -> str:
    """El escrito para la entidad. Sigue los requisitos que la plantilla toma de la ley."""
    d, t = datos(), tipos()
    pl = d["plantilla"]
    nombres_tipos = ", ".join(t[k]["asunto"] for k, _ in plazos_de(p))
    textos_plazos = "; ".join(t[k]["en_escrito"] for k, _ in plazos_de(p))
    partes = [
        pl["lugar_fecha"].format(ciudad=_limpio(p.ciudad), fecha=f"{hoy.day} de {plazos.MESES[hoy.month - 1]} de {hoy.year}"),
        pl["destinatario"].format(entidad=_limpio(p.entidad)),
        pl["asunto"].format(tipos=nombres_tipos),
        pl["introduccion"].format(nombre=_limpio(p.nombre), cedula=_limpio(p.cedula)),
        pl["titulo_hechos"],
        _limpio(p.hechos),
        pl["titulo_peticiones"],
        "\n".join(f"{i}. {_limpio(x.texto)}" for i, x in enumerate(p.pedidos, 1)),
        pl["titulo_fundamentos"],
        pl["fundamentos"].format(plazos=textos_plazos),
        pl["titulo_anexos"],
        "\n".join(f"{i}. {_limpio(a)}" for i, a in enumerate(p.anexos, 1)) or pl["sin_anexos"],
        pl["titulo_notificaciones"],
        "\n".join([pl["notificaciones"], *_contacto(p)]),
        pl["cierre"],
        f"\n\n______________________________\n{_limpio(p.nombre)}\nDocumento n.º {_limpio(p.cedula)}",
    ]
    return "\n\n".join(partes)


def sencillo(p: Peticion) -> str:
    """Lo mismo, contado de tú y en frases cortas, para que la persona lo apruebe."""
    s, t = datos()["sencillo"], tipos()
    contacto = " y ".join(x for x in (p.correo.strip(), p.direccion.strip()) if x) or "—"
    lineas = [
        s["a_quien"].format(entidad=_limpio(p.entidad)),
        s["pedidos"],
        *(f"{i}. {_limpio(x.texto)}" for i, x in enumerate(p.pedidos, 1)),
        s["por_que"],
        _limpio(p.hechos),
        *(s["plazo"].format(tipo=t[k]["etiqueta"], dias=n) for k, n in plazos_de(p)),
        s["respuesta"].format(contacto=contacto),
        s["gratis"],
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
    """El escrito en PDF, en memoria. Nunca se guarda."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    doc = FPDF(format="Letter")
    doc.set_title("Derecho de peticion")
    doc.set_margins(25, 22, 25)
    doc.set_auto_page_break(True, margin=22)
    doc.add_page()
    titulos = {v for k, v in datos()["plantilla"].items() if k.startswith("titulo_")}
    for parrafo in formal(p, hoy).split("\n\n"):
        doc.set_font("Times", "B" if parrafo in titulos else "", 12)
        doc.multi_cell(0, 6, _latin(parrafo), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        doc.ln(3)
    if not datos().get("aprobada"):
        doc.set_font("Times", "I", 8)
        doc.multi_cell(0, 4, "Formato en revision por los abogados del equipo CercanIA.")
    return bytes(doc.output())


def enlace_correo(p: Peticion, hoy: date, correo_entidad: str) -> str:
    """Abre el correo de la persona con el escrito listo. Abrir el enlace no prueba el envío."""
    asunto = datos()["plantilla"]["asunto"].format(tipos="").replace(" ()", "")
    cuerpo = formal(p, hoy)
    return f"mailto:{quote(correo_entidad.strip())}?subject={quote(asunto)}&body={quote(cuerpo)}"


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
