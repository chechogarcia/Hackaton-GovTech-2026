"""Verificador (LLM): revisa que la explicación sea consistente con la fila. No ve el relato."""
import json

from core import llm
from core.redactor import ficha

SISTEMA = """Revisas explicaciones antes de mostrarlas a una persona en Colombia.
Recibes una ficha verificada por abogados y una explicación escrita a partir de ella.
Decide si la explicación es consistente con la ficha.

NO es consistente si la explicación:
- dice algo que contradice la ficha, o cambia la autoridad, la norma o el requisito previo;
- agrega una autoridad, norma, plazo, costo, monto, teléfono, documento o trámite que no está
  en la ficha;
- presenta como opcional algo obligatorio en la ficha, o al revés;
- promete un resultado o dice quién tiene la razón.

SÍ es consistente si solo usa palabras más sencillas, resume, omite detalles, explica un
término o sugiere reunir los documentos de la ficha.

Compara únicamente con la ficha: no uses lo que sepas de derecho y no evalúes si la ficha es
correcta. La ficha puede tener datos marcados como PRUEBA; trátalos como datos normales.

motivo: una frase corta con la diferencia encontrada, o "ninguna"."""

ESQUEMA = {
    "type": "object",
    "properties": {"consistente": {"type": "boolean"}, "motivo": {"type": "string"}},
    "required": ["consistente", "motivo"],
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
