"""Envío del derecho de petición por correo: a la entidad, con copia a la persona.

Usa SMTP de la biblioteca estándar. Se activa con los secretos SMTP_HOST, SMTP_PORT,
SMTP_USUARIO, SMTP_CLAVE y SMTP_REMITENTE. Sin ellos, la página ofrece el correo propio
de la persona o el PDF impreso. Nunca registra direcciones ni contenido.
"""
from __future__ import annotations

import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from core import config


class ErrorCorreo(Exception):
    """No se pudo enviar. El texto nunca incluye direcciones ni contenido."""


def disponible() -> bool:
    return all(config.obtener(c) for c in ("SMTP_HOST", "SMTP_REMITENTE"))


def armar(entidad: str, copia: str, asunto: str, cuerpo: str, pdf: bytes, archivo: str) -> EmailMessage:
    m = EmailMessage()
    m["From"] = config.obtener("SMTP_REMITENTE")
    m["To"] = entidad
    m["Cc"] = copia
    m["Reply-To"] = copia  # la entidad responde directamente a la persona
    m["Subject"] = asunto
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid(domain="cercania")
    m.set_content(cuerpo)
    m.add_attachment(pdf, maintype="application", subtype="pdf", filename=archivo)
    return m


def enviar(mensaje: EmailMessage) -> datetime:
    """Envía y devuelve la hora. La fecha del envío es la de radicación (Ley 1755, art. 15, par. 1)."""
    if not disponible():
        raise ErrorCorreo("El envío por correo no está configurado")
    host, puerto = config.obtener("SMTP_HOST"), int(config.obtener("SMTP_PORT", "587"))
    usuario, clave = config.obtener("SMTP_USUARIO"), config.obtener("SMTP_CLAVE")
    try:
        if puerto == 465:
            servidor = smtplib.SMTP_SSL(host, puerto, timeout=20, context=ssl.create_default_context())
        else:
            servidor = smtplib.SMTP(host, puerto, timeout=20)
        with servidor:
            if puerto != 465 and config.obtener("SMTP_TLS", "true").lower() == "true":
                servidor.starttls(context=ssl.create_default_context())
            if usuario:
                servidor.login(usuario, clave)
            rechazados = servidor.send_message(mensaje)
    except (smtplib.SMTPException, OSError) as e:
        raise ErrorCorreo(type(e).__name__) from None
    if rechazados:
        raise ErrorCorreo("El servidor rechazó una de las direcciones")
    return datetime.now()
