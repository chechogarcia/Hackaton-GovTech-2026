"""Entiende cuánto dinero dice la persona y hace la cuenta en salarios mínimos. Sin LLM.

La persona nunca ve salarios mínimos: dice el valor y aquí se compara con los topes de la tabla.
"""
import re

from core import rutas
from core.texto import normalizar

_PALABRAS = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13,
    "catorce": 14, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "doscientos": 200,
    "trescientos": 300, "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600,
    "setecientos": 700, "ochocientos": 800, "novecientos": 900, "ciento": 100,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
    **{f"veinti{u}": 20 + n for n, u in enumerate(
        ("un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve"), 1)},
}
_UNIDADES = {"millon": 1e6, "millones": 1e6, "palo": 1e6, "palos": 1e6, "melon": 1e6,
             "melones": 1e6, "mil": 1e3, "k": 1e3}
_NUMERO = re.compile(
    r"(\d[\d.,']*)\s*(?:(millones|millon|palos|palo|melones|melon|mil|k)\b)?(\s+y\s+medio)?"
)
_SALARIOS = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:salarios|smmlv|smlmv)")
MINIMO = 10_000  # «3» o «300» no dicen si son miles o millones: se vuelve a preguntar


def salario_minimo() -> int:
    return rutas.cargar("valores")["salario_minimo"]["pesos"]


def leer(texto: str) -> int | None:
    """Pesos que dice el texto («3 millones», «800 mil», «un millón y medio»), o None."""
    t = normalizar(texto)
    t = re.sub(r"\$|\bpesos\b|\bcop\b", " ", t)
    t = re.sub(r"\bmedio (millon|palo)\b", "0.5 millones", t)
    t = re.sub(r"\b[a-z]+\b", lambda m: str(_PALABRAS.get(m[0], m[0])), t)
    t = re.sub(r"\b([3-9]0) y ([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), t)  # treinta y dos
    t = re.sub(r"\b([1-9]00) ([1-9]\d?)\b(?![.,]\d)", lambda m: str(int(m[1]) + int(m[2])), t)
    if m := _SALARIOS.search(t):
        return round(float(m[1].replace(",", ".")) * salario_minimo())
    total = 0.0
    for numero, unidad, medio in _NUMERO.findall(t):
        numero = numero.rstrip(".,'")
        if re.fullmatch(r"\d{1,3}([.,']\d{3})+", numero):
            valor = float(re.sub(r"[.,']", "", numero))
        else:
            try:
                valor = float(numero.replace("'", "").replace(",", "."))
            except ValueError:
                continue
        if not unidad and valor < MINIMO:  # un año, un número de cuotas…
            continue
        factor = _UNIDADES.get(unidad, 1)
        total += valor * factor + (factor / 2 if medio else 0)
    return round(total) if total >= MINIMO else None


def en_salarios(datos: dict[str, str]) -> float | None:
    """Monto del caso en salarios mínimos, si se conoce."""
    pesos = leer(datos.get("monto", ""))
    return pesos / salario_minimo() if pesos else None


def completar(datos: dict[str, str]) -> dict[str, str]:
    """Calcula las condiciones de la tabla que dependen del monto (`hasta_N_salarios`)."""
    pesos = leer(datos.get("monto", ""))
    # Solo se conserva el número, nunca el texto que escribió la persona.
    datos = {**datos, "monto": str(pesos) if pesos else rutas.DESCONOCIDO}
    if not pesos:
        return datos
    salarios = pesos / salario_minimo()
    topes = {
        clave: int(m[1])
        for clave in rutas.valores_de_condiciones()
        if (m := re.fullmatch(r"hasta_(\d+)_salarios", clave))
    }
    return {**datos, **{c: "si" if salarios <= tope else "no" for c, tope in topes.items()}}


def sin_topes(texto: str, salarios: float | None = None) -> str:
    """Quita los topes de la ficha: el valor ya se comparó aquí y la persona no los necesita."""
    for f in rutas.cargar("valores")["sin_topes"]["frases"]:
        if "supera" in f and (salarios or 0) <= f["supera"]:
            texto = texto.replace(f["si_no"], "")
        texto = texto.replace(f["dice"], f["mostrar"])
    return texto


def abogado(fila: dict, datos: dict[str, str]) -> str:
    """Si la persona necesita abogado, según el valor del caso cuando la ficha lo pide."""
    salarios = en_salarios(datos)
    # En los arriendos el valor es el del contrato, no lo que debe la persona.
    if fila.get("abogado_por_monto") != "si" or salarios is None:
        return fila.get("abogado", "")
    return _por_valor(salarios)


def abogado_por_contrato(canon: str, plazo: str) -> str:
    """Igual que `abogado`, con el valor del contrato: arriendo mensual por el plazo pactado."""
    valores = rutas.cargar("valores")
    opcion = next(p for p in valores["plazos_contrato"]["opciones"] if p["nombre"] == plazo)
    pesos = leer(canon)
    if not (pesos and opcion["meses"]):
        return valores["abogado_no_sabe"]
    salarios = pesos * opcion["meses"] / salario_minimo()
    # «Más de 1 año» solo da un mínimo: sirve si ya pasa del último tope.
    if opcion.get("minimo") and salarios <= valores["abogado_por_monto"][-2]["hasta"]:
        return valores["abogado_no_sabe"]
    return _por_valor(salarios)


def _por_valor(salarios: float) -> str:
    tramos = rutas.cargar("valores")["abogado_por_monto"]
    return next(t["texto"] for t in tramos if t["hasta"] is None or salarios <= t["hasta"])
