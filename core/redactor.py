"""Redactor (LLM): explica en lenguaje claro la fila elegida. No ve el relato."""
import json

from core import llm

CAMPOS = (
    "descripcion_corta",
    "autoridad",
    "requisito_previo",
    "norma",
    "texto_norma",
    "si_falla",
    "llevar",
    "canal_alternativo",
)

SISTEMA = """Explicas a una persona en Colombia a qué autoridad puede acudir.
Recibes una ficha verificada por abogados y la explicas en español claro.

Reglas:
- Usa únicamente la información de la ficha. No agregues autoridades, normas, plazos,
  costos, montos, teléfonos ni pasos que no estén en ella.
- No menciones ninguna ley, decreto, código o artículo distinto de los de la ficha.
- Si la ficha no dice algo, no lo menciones.
- La persona no sabe que existe la ficha: no la nombres. Di las cosas directamente.
- No copies el texto de la norma: la persona ya lo ve aparte. Di con palabras sencillas qué
  significa para su caso.
- Háblale de "tú", con frases cortas y palabras de todos los días. Si un término jurídico
  es inevitable, explícalo en pocas palabras.
- Orientas, no asesoras: no prometas resultados ni digas quién tiene la razón.
- Escribe texto corrido, sin títulos, listas ni formato.

Campos de la respuesta:
- por_que: por qué esa autoridad atiende este caso, con la norma de la ficha (máximo 2 frases).
- antes: qué debe hacer antes de ir, según requisito_previo (máximo 2 frases). Si es
  "ninguno", di que puede ir directamente.
- siguiente_paso: lo primero que puede hacer hoy (1 frase)."""

ESQUEMA = {
    "type": "object",
    "properties": {c: {"type": "string"} for c in ("por_que", "antes", "siguiente_paso")},
    "required": ["por_que", "antes", "siguiente_paso"],
    "additionalProperties": False,
}


def ficha(fila: dict) -> str:
    return json.dumps({c: fila[c] for c in CAMPOS}, ensure_ascii=False, indent=2)


def redactar(fila: dict) -> dict[str, str]:
    return llm.pedir_json(
        llm.modelo_redactor(), SISTEMA, f"<ficha>\n{ficha(fila)}\n</ficha>", ESQUEMA
    )
