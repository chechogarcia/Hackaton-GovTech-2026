"""Verificador (LLM): revisa que la explicación sea consistente con la fila. No ve el relato."""
import json

from core import llm
from core.redactor import ficha

SISTEMA = """Revisas explicaciones antes de mostrarlas a una persona en Colombia.
Recibes una ficha y una explicación corta escrita a partir de ella. La persona también ve la
ficha completa, así que la explicación es un resumen: no tiene que decirlo todo.

Busca una frase de la explicación que tenga uno de estos problemas:
- contradice: dice lo contrario de la ficha, o cambia la autoridad, la norma, un plazo, un
  monto o el requisito previo; presenta como opcional algo obligatorio, o al revés.
- agrega: nombra una autoridad, norma, plazo, costo, monto, teléfono, documento o trámite que
  no aparece en ninguna parte de la ficha.
- promete: asegura un resultado o dice quién tiene la razón.

Esto NO es un problema:
- omitir o resumir datos, excepciones, montos, canales o alternativas de la ficha;
- usar palabras más sencillas o explicar un término;
- decir "hoy" o "hoy mismo" al sugerir el primer paso, o sugerir pedir una cita, averiguar o
  reunir documentos para hacer lo que dice la ficha;
- nombrar la autoridad_competente de la ficha además de la puerta por donde se empieza;
- decir que puede ir directamente si la ficha no pide nada antes.

Compara únicamente con la ficha: no uses lo que sepas de derecho ni evalúes si es correcta.

Campos de la respuesta:
- frase: copia exacta de la frase con el problema, o "ninguna". Si lo único que notas es que
  falta algo, escribe "ninguna".
- problema: "contradice", "agrega", "promete" o "ninguno".
- motivo: en una frase corta, qué dice la ficha distinto, o "ninguno".
- consistente: true solo si problema es "ninguno"."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "frase": {"type": "string"},
        "problema": {"type": "string", "enum": ["ninguno", "contradice", "agrega", "promete"]},
        "motivo": {"type": "string"},
        "consistente": {"type": "boolean"},
    },
    "required": ["frase", "problema", "motivo", "consistente"],
    "additionalProperties": False,
}


def verificar(explicacion: dict[str, str], fila: dict) -> tuple[bool, str]:
    texto = json.dumps(explicacion, ensure_ascii=False, indent=2)
    r = llm.pedir_json(
        llm.modelo_rapido(),
        SISTEMA,
        f"<ficha>\n{ficha(fila)}\n</ficha>\n\n<explicacion>\n{texto}\n</explicacion>",
        ESQUEMA,
    )
    return r["consistente"], r["motivo"]
