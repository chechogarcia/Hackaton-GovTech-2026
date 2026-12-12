# ¿A qué puerta toco? — Contexto del proyecto

Este archivo explica el proyecto a Claude Code. Léelo completo antes de escribir código.

## 1. Contexto

- **Evento:** Hackathon GovTech 2026 (Bogotá, 12–13 de diciembre), reto de Justicia propuesto por **MinJusticia**.
- **Plazo:** 24 horas. La entrega cierra el **domingo 13 de diciembre a las 09:50**. Se entrega un repositorio público y un video de pitch de máximo 3 minutos.
- **Equipo:** 3 abogados y **1 solo desarrollador**. El tiempo de desarrollo es el recurso más escaso: prioriza siempre lo simple y funcional sobre lo elegante.
- **Regla del evento:** solo cuenta lo construido durante el evento. Todo el código se escribe ahora.

## 2. El reto

Una persona con un conflicto cotidiano (un arriendo, una deuda, la cuota de alimentos, un problema de convivencia) no sabe a qué autoridad acudir. Para averiguarlo tendría que traducir su problema a categorías jurídicas que no conoce. Termina en la entidad equivocada, le inadmiten la demanda por no conciliar antes, o abandona su reclamo.

**Pregunta del reto:** ¿cómo lograr que una persona, contando su problema con sus propias palabras, sepa a qué autoridad acudir?

**Qué evalúa el jurado:**
1. Acierta la autoridad competente en los casos que prueba el jurado.
2. Explica por qué sugiere esa ruta, cita la norma en que se basa y remite a una persona cuando no tiene certeza.
3. La persona llega a la respuesta en menos de 2 minutos y en lenguaje claro. Orienta; no da asesoría jurídica.

## 3. Principio central: el modelo no decide la autoridad

Para minimizar alucinaciones:

- **El LLM solo clasifica** el relato en una categoría de una lista cerrada y extrae datos clave.
- **La autoridad, la norma y el requisito previo salen de una tabla de rutas** (`data/rutas.json`) escrita y verificada por los abogados del equipo.
- **El LLM redacta la explicación final usando únicamente la fila de la tabla** que eligió el código.
- **Si no hay certeza** (categoría `no_se`, confianza baja, o ninguna fila coincide), la app **no adivina**: remite a una persona (consultorio jurídico, Casa de Justicia o la línea de atención de MinJusticia; los datos de contacto también vienen de la tabla).

**Nunca escribas contenido jurídico (autoridades, normas, requisitos) en el código ni en los prompts.** Ese contenido solo vive en `data/rutas.json`. Si necesitas datos de prueba, márcalos claramente como `"PRUEBA"`.

## 4. Flujo de usuario

1. La persona cuenta su problema con sus palabras (texto; voz si hay tiempo).
2. **Clasificación (LLM):** categoría + confianza + datos extraídos + datos faltantes.
3. **Aclaración:** si faltan datos que cambian la ruta, se hacen como máximo 1–2 preguntas sencillas.
4. **Selección de ruta (código determinista):** se busca en `rutas.json` la fila cuya categoría y condiciones coinciden.
5. **Explicación (LLM):** en lenguaje claro, con la autoridad, por qué, la norma citada, el requisito previo (p. ej. conciliar antes), qué llevar y el siguiente paso.
6. **Validación (código):** toda norma mencionada en la respuesta debe estar en la fila elegida. Si no, se descarta y se muestra la información de la fila sin redacción del LLM.
7. **Verificación (LLM verificador):** una llamada independiente recibe la fila de la tabla y la explicación redactada, y responde si la explicación es consistente con la fila (misma autoridad, misma norma, mismo requisito previo, nada agregado). Si responde "no consistente" o la llamada falla, se muestra la información de la fila sin redacción del LLM.
8. **Antes de ir y cómo llegar:** se muestra un bloque "Antes de ir" con dirección, horario y teléfono de la entidad (si están disponibles), los documentos a llevar (columna `llevar`) y si el trámite se puede hacer en línea o por teléfono, para que la persona no gaste un viaje innecesario. Debajo, un botón "Cómo llegar" que abre Google Maps con la ruta en transporte público.
9. Siempre se muestra el aviso: "Esto es orientación, no asesoría jurídica".

### Roles de los componentes

| Rol | Tipo | Responsabilidad |
| --- | --- | --- |
| Intérprete | LLM | Clasifica el relato en una categoría cerrada y extrae datos. |
| Buscador | Código | Selecciona la ruta en `rutas.json`. Nunca es un LLM. |
| Redactor | LLM | Explica la ruta en lenguaje claro usando solo la fila elegida. |
| Validador | Código | Verifica que toda norma citada esté en la fila. |
| Verificador | LLM | Revisa que la explicación sea consistente con la fila. |

Ningún componente LLM tiene herramientas de búsqueda libre: cada uno recibe exactamente lo que necesita.

## 5. Stack

- **Python 3.12+**, **Streamlit** (interfaz y despliegue en Streamlit Community Cloud).
- **Claude API** (SDK `anthropic`), con créditos del patrocinador redimidos en Claude Console. Dos modelos configurables por secreto, para cumplir la meta de menos de 2 minutos:
  - `CLAUDE_MODEL_RAPIDO` (sugerido: `claude-haiku-5-5`) para el intérprete y el verificador.
  - `CLAUDE_MODEL` (sugerido: `claude-sonnet-5-5`) para el redactor.
  - Material de referencia del taller del patrocinador: https://github.com/pachocamacho1990/build-day-govtech-renta (revisarlo solo como ejemplo de patrones Claude + Croma; no copiar código sin entenderlo).
  - Clasificación: usar **tool use / salida estructurada** con un `enum` de categorías generado desde `rutas.json`, temperatura 0.
  - Explicación: temperatura baja; el prompt de sistema prohíbe citar normas que no estén en la ruta entregada.
  - Verificación: llamada separada, temperatura 0, salida estructurada `{"consistente": true|false, "motivo": "..."}`. El verificador no ve el relato del usuario, solo la fila y la explicación, para que juzgue únicamente la fidelidad a la ruta.
- **Croma API** (opcional, al final del flujo): consulta de Trámites SUIT para puntos de atención por municipio. Base: `https://api.croma.run`, autenticación `Authorization: Bearer $CROMA_API_KEY`, peticiones POST con JSON. **No inventes rutas de endpoints**: consulta la documentación en https://docs.usecroma.com (guía de SUIT: https://docs.usecroma.com/es/guides/colombia/suit). El equipo tiene el plan Hobby de Croma durante el evento (20.000 créditos; una consulta en vivo cuesta 10 y una a datasets 1), así que se puede consultar en vivo por cada usuario. Aun así: cachea resultados por (entidad, municipio) para ganar velocidad, y no llames a Croma en bucles ni en las pruebas automáticas.
- **Cómo llegar (Google Maps por enlace, sin API key):**
  - El municipio (y en ciudades grandes la localidad o el barrio) se pide en la aclaración si no se conoce.
  - La dirección exacta de la entidad se busca con Croma (Trámites SUIT, puntos de atención por municipio) y se cachea.
  - Con dirección: `https://www.google.com/maps/dir/?api=1&destination=<dirección codificada>&travelmode=transit`. Sin origen: Maps usa la ubicación del teléfono por su cuenta.
  - Sin dirección: `https://www.google.com/maps/search/?api=1&query=<autoridad + municipio codificados>`.
  - Codificar con `urllib.parse.quote` y mostrar con `st.link_button`.
  - La app no pide ni guarda la ubicación GPS de la persona.
- **Patrocinadores opcionales (solo si sobra tiempo y sin volverlos dependencia):**
  - **TypeSafe AI** (decisiones tipadas con confianza calibrada): alternativa para el intérprete. Integrarlo detrás de la misma interfaz que el intérprete de Claude y quedarse con el que tenga más aciertos en `scripts/evaluar.py`. Si su API toma más de 30 minutos en funcionar, descartarlo.
  - **Firecrawl:** respaldo para "Antes de ir" cuando Croma no traiga dirección u horario, extrayendo la página oficial de la entidad.
  - MotherDuck y ClickHouse no se usan en este proyecto.
- **Voz (solo si sobra tiempo):** `st.audio_input` + Whisper vía Groq (`https://api.groq.com/openai/v1`, modelo `whisper-large-v3-turbo`, cliente `openai`), y `gTTS` para leer la respuesta.

## 6. Secretos

En `.streamlit/secrets.toml` (local) y en los Secrets de Streamlit Cloud:

```toml
ANTHROPIC_API_KEY = "..."
CLAUDE_MODEL = "claude-sonnet-5-5"
CLAUDE_MODEL_RAPIDO = "claude-haiku-5-5"
CROMA_API_KEY = "..."
GROQ_API_KEY = "..."      # opcional, solo para voz
TYPESAFE_API_KEY = "..."  # opcional
FIRECRAWL_API_KEY = "..." # opcional
```

`.streamlit/secrets.toml` debe estar en `.gitignore`. El repositorio es público: nunca escribas claves en el código.

## 7. Formato de la tabla de rutas (`data/rutas.json`)

Los abogados llenan este archivo. Las columnas son fijas:

```json
[
  {
    "id": "alimentos_menores_01",
    "categoria": "cuota_alimentos",
    "descripcion_corta": "Cuota de alimentos para hijos menores sin acuerdo previo",
    "condiciones": { "hay_menores": "si" },
    "autoridad": "...",
    "requisito_previo": "...",
    "norma": "Ley X de AAAA, art. N",
    "texto_norma": "...",
    "si_falla": "...",
    "llevar": ["...", "..."],
    "fuente": "..."
  }
]
```

Además, `data/remision.json` contiene a quién remitir cuando no hay certeza (nombre, cómo contactar, fuente).

Reglas de coincidencia (mantenerlas simples):
- Una fila coincide si su `categoria` es la clasificada y todas sus `condiciones` coinciden con los datos extraídos.
- Las claves posibles de `condiciones` se derivan automáticamente de la tabla; el clasificador debe extraer exactamente esas claves (valor `"desconocido"` si no se sabe).
- Si una condición necesaria es `"desconocido"` → hacer una pregunta de aclaración.
- Si ninguna fila coincide o coinciden varias con rutas distintas → remitir a una persona.

Categorías iniciales: `arriendo`, `deuda`, `cuota_alimentos`, `convivencia`, más `no_se`. La lista real se lee de la tabla.

## 8. Casos de prueba (`data/casos.csv`)

Un abogado escribe casos como los contaría una persona común, con la respuesta correcta:

```csv
id,relato,categoria_esperada,ruta_esperada
1,"Mi vecino pone música hasta las 3 de la mañana",convivencia,convivencia_ruido_01
```

`scripts/evaluar.py` corre todos los casos (sin llamar a Croma ni a la voz) y reporta: aciertos de categoría, aciertos de ruta, casos remitidos a persona y la lista de fallos. El porcentaje de aciertos se usará en el pitch.

## 9. Estructura sugerida

```
app.py                 # interfaz Streamlit
core/clasificador.py   # llamada a Claude con enum de categorías
core/rutas.py          # carga de la tabla y selección determinista
core/explicador.py     # redacción en lenguaje claro + validación de normas
core/verificador.py    # LLM verificador de consistencia con la fila
core/croma.py          # cliente Croma con caché (opcional)
core/ubicacion.py      # "Antes de ir" + enlaces de Google Maps
core/voz.py            # Whisper + gTTS (opcional)
data/rutas.json
data/remision.json
data/casos.csv
scripts/evaluar.py
requirements.txt
README.md
```

## 10. Prioridades (en orden)

1. **Antes de las 17:00:** flujo completo de punta a punta con texto y una tabla de prueba de 2–3 filas: relato → clasificación → aclaración → ruta → explicación con norma → remisión. Desplegado en Streamlit Cloud.
2. Script de evaluación con `casos.csv`.
3. Conectar la tabla real de los abogados y corregir según los resultados de la evaluación.
4. "Antes de ir" + botón "Cómo llegar" con búsqueda en Google Maps por autoridad y municipio (sin Croma todavía).
5. Interfaz clara para celular: un solo campo grande, respuestas cortas, la norma visible, botón de "volver a empezar".
6. Verificador LLM. Incluir en `scripts/evaluar.py` cuántas explicaciones marcó como no consistentes.
7. Consulta de Croma SUIT por municipio (con caché) para dirección, horario y teléfono exactos; el botón "Cómo llegar" pasa a usar la dirección exacta.
8. Voz de entrada y salida.
9. README en español con: problema, cómo funciona, roles de los componentes, por qué no alucina, resultados de la evaluación y cómo correrlo.

**A partir de las 02:00 no se agregan funciones**: solo se corrigen errores.

## 11. Fuera de alcance

- Apps nativas, WhatsApp, sistemas multiagente, cuentas de usuario.
- Mapas embebidos en la app, geocodificación de direcciones y uso del GPS del usuario.
- Guardar datos personales: no se persiste ningún relato.
- Dar asesoría jurídica o predecir resultados de procesos.

## 12. Cómo trabajar

- Haz cambios pequeños y que funcionen; propone commits frecuentes.
- Interfaz y textos para el usuario en **español claro, sin términos jurídicos innecesarios**.
- Si algo del contenido jurídico no está claro, pregúntale al desarrollador en vez de suponer.
- Antes de agregar una dependencia o complejidad, pregúntate si ayuda a ganar puntos en los tres criterios del jurado.
