"""Redactor (LLM): explica en lenguaje claro la fila elegida. No ve el relato."""
import json

from core import llm

CAMPOS = (
    "descripcion_corta",
    "autoridad_competente",
    "alcance",
    "fundamento",
    "autoridad",
    "acudir_a",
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
- "autoridad_competente" es quien resuelve el asunto y "fundamento" es la norma que lo dice.
  "autoridad" es la puerta por donde conviene empezar. Si son distintas, di cuál resuelve el
  caso y por cuál empieza, sin mandar a la persona directamente a un juzgado.
- A veces "autoridad" no es una entidad sino un primer paso que la persona da por su cuenta
  (por ejemplo, un acuerdo o una solicitud escrita). En ese caso "acudir_a" es la entidad a la
  que va si ese paso no funciona: explica los dos en ese orden y no digas que el primero es
  obligatorio si la ficha no lo dice.
- Si la ficha no dice algo, no lo menciones.
- La persona no sabe que existe la ficha: no la nombres. Di las cosas directamente.
- Nombra la norma sin explicar qué dice cada artículo, salvo lo que esté en texto_norma.
- No hables de salarios mínimos.
- No copies el texto de la norma: la persona ya lo ve aparte. Di con palabras sencillas qué
  significa para su caso.
- Háblale de "tú", con frases cortas y palabras de todos los días. Si un término jurídico
  es inevitable, explícalo en pocas palabras.
- Orientas, no asesoras: no prometas resultados ni digas quién tiene la razón.
- Escribe texto corrido, sin títulos, listas ni formato.

Campos de la respuesta:
- por_que: quién resuelve este asunto, con la norma de la ficha, y por qué empezar por esa
  puerta o ese paso (máximo 2 frases).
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
    return json.dumps({c: fila[c] for c in CAMPOS if c in fila}, ensure_ascii=False, indent=2)


def redactar(fila: dict) -> dict[str, str]:
    return llm.pedir_json(
        llm.modelo_redactor(), SISTEMA, f"<ficha>\n{ficha(fila)}\n</ficha>", ESQUEMA
    )
