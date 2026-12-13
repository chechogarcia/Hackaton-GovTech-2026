"""Quita del relato los datos que identifican a alguien, antes de enviarlo a la IA.

Es una ayuda, no una garantía: un nombre suelto puede pasar. Por eso el aviso pide no escribirlos.
Nunca quita la ciudad, la localidad ni los montos, que se necesitan para orientar.
"""
import re

_VIA = r"(?:calle|cll?|carrera|cra|kra?|avenida|av|diagonal|diag|transversal|tv|trans)"
_NOMBRE = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+"
_REGLAS = [
    (re.compile(r"\S+@\S+\.\w+"), "[correo]"),
    (re.compile(r"(?<!\d)\d{23}(?!\d)"), "[número de proceso]"),
    (re.compile(r"(?i)\b(c[ée]dula|c\.? ?c\.?|documento|tarjeta de identidad|pasaporte|nit)"
                r"((?: de ciudadan[ií]a)?(?: es| n[uú]mero| no\.?| n[°º]|:|#)*\s*)\d[\d. -]{4,}\d"), r"\1\2[número]"),
    # Celulares (3…) y cédulas nuevas (1…) de 10 cifras, salvo que sean plata.
    (re.compile(r"(?<![\d$.,])(?<!\$ )(?:\+?57 ?)?[13]\d{2}[ .-]?\d{3}[ .-]?\d{2}[ .-]?\d{2}(?![\d.,]*\d)(?! ?(?:pesos|millones|mil\b))"),
     "[número]"),
    (re.compile(r"(?<![\d$.,])(?<!\$ )1\.\d{3}\.\d{3}\.\d{3}(?![\d.,]*\d)(?! ?(?:pesos|millones))"), "[número]"),
    (re.compile(rf"(?i)\b{_VIA}\b\.?\s*\d+\s*[a-z]?(?:\s*bis)?(?:\s*(?:sur|este|norte))?\s*"
                r"(?:#|n[°º]|no\.?|n[uú]mero|con|-)\s*\d+\s*[a-z]?(?:\s*(?:-|–)\s*\d+)?"), "[dirección]"),
    (re.compile(r"\b[A-Z]{3}[ -]?\d{3}\b|\b[A-Z]{3}[ -]?\d{2}[A-Z]\b"), "[placa]"),
    (re.compile(rf"\b((?:[Mm]e llamo|[Mm]i nombre es|[Ss]e llama|[Ss]u nombre es) ){_NOMBRE}(?: {_NOMBRE}){{0,3}}"),
     r"\1[nombre]"),
    (re.compile(rf"\b((?:[Ss]e[ñn]ora?|[Dd]on|[Dd]o[ñn]a|[Dd]octora?) ){_NOMBRE}(?: {_NOMBRE}){{0,3}}"), r"\1[nombre]"),
]


def limpiar(relato: str) -> str:
    for patron, cambio in _REGLAS:
        relato = patron.sub(cambio, relato)
    return relato
