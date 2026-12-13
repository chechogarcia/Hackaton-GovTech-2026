# CercanIA — Contexto del proyecto

Este archivo explica el proyecto a Claude Code. Léelo completo antes de escribir código. Si ya lo habías leído, vuelve a leerlo: cambió.

## 1. Contexto

- **Evento:** Hackathon GovTech 2026 (Bogotá, 12–13 de diciembre), reto de Justicia propuesto por **MinJusticia**.
- **Plazo:** 24 horas. La entrega cierra el **domingo 13 de diciembre a las 13:00** (ampliada; antes era a las 09:50). Se entrega un repositorio público y un video de pitch de máximo 3 minutos.
- **Equipo:** 3 abogados y **1 solo desarrollador**. El tiempo de desarrollo es el recurso más escaso: prioriza siempre lo simple y funcional sobre lo elegante, y respeta el orden de prioridades de la sección 15.
- **Regla del evento:** solo cuenta lo construido durante el evento. Todo el código se escribe ahora.

## 2. El reto

Una persona con un conflicto cotidiano (un arriendo, una deuda, la cuota de alimentos, un problema de convivencia) no sabe a qué autoridad acudir. Para averiguarlo tendría que traducir su problema a categorías jurídicas que no conoce. Termina en la entidad equivocada, le inadmiten la demanda por no conciliar antes, o abandona su reclamo.

**Pregunta del reto:** ¿cómo lograr que una persona, contando su problema con sus propias palabras, sepa a qué autoridad acudir?

**Qué evalúa el jurado:**
1. Acierta la autoridad competente en los casos que prueba el jurado.
2. Explica por qué sugiere esa ruta, cita la norma en que se basa y remite a una persona cuando no tiene certeza.
3. La persona llega a la respuesta en menos de 2 minutos y en lenguaje claro. Orienta; no da asesoría jurídica.

Todo lo que no ayude directamente a estos tres criterios es secundario.

## 3. Principio central: el modelo no decide la autoridad

Para minimizar alucinaciones:

- **El LLM solo clasifica** el relato en una categoría y subcategoría de listas cerradas y extrae datos clave.
- **La autoridad, la norma y el requisito previo salen de una tabla de rutas** (`data/rutas.json`) escrita y verificada por los abogados del equipo.
- **El LLM redacta la explicación final usando únicamente la fila de la tabla** que eligió el código.
- **Si no hay certeza** (categoría `no_se`, confianza baja, o ninguna fila coincide), la app **no adivina**: remite a una persona (datos en `data/remision.json`).

**Nunca escribas contenido jurídico (autoridades, normas, requisitos) en el código ni en los prompts.** Ese contenido solo vive en `data/rutas.json` y `data/remision.json`. Si necesitas datos de prueba, márcalos claramente como `"PRUEBA"`.

### Roles de los componentes

| Rol | Tipo | Responsabilidad |
| --- | --- | --- |
| Intérprete | LLM | Clasifica el relato en categoría y subcategoría cerradas, extrae datos y detecta riesgo. |
| Buscador | Código | Selecciona la ruta en `rutas.json`. Nunca es un LLM. |
| Redactor | LLM | Explica la ruta en lenguaje claro usando solo la fila elegida. |
| Validador | Código | Verifica que toda norma citada esté en la fila. |
| Verificador | LLM | Revisa que la explicación sea consistente con la fila. |

Ningún componente LLM tiene herramientas de búsqueda libre: cada uno recibe exactamente lo que necesita.

## 4. Canales y módulos

| Módulo | Dónde | Quién lo usa |
| --- | --- | --- |
| **Orientación** | WhatsApp (canal principal) y página web (respaldo y demo) | Ciudadanía |
| **Mi pasaporte** | Página web | Ciudadanos que crearon su pasaporte |
| **Panel para entidades** | Página web, pestaña con login | Solo funcionarios autorizados |

Toda la lógica de orientación vive en `core/` y la usan los dos canales. El canal web debe funcionar siempre, aunque WhatsApp no esté listo: es el que el jurado puede probar con seguridad.

## 5. Flujo de orientación

1. **Consentimiento** (sección 7). Sin aceptar el aviso de uso no se procesa el relato; las estadísticas y el pasaporte son opcionales y van aparte.
2. La persona cuenta su problema con sus palabras (texto, o voz/nota de voz si hay tiempo).
3. **Intérprete (LLM):** categoría, subcategoría, confianza, datos extraídos, datos faltantes y `riesgo` (sí/no).
4. **Riesgo:** si el intérprete marca riesgo **o** el relato contiene palabras de alerta de una lista en `data/alertas.json` (doble control), se muestran **primero** los contactos de emergencia de `data/remision.json` (los abogados los validan), y después el flujo continúa.
5. **Aclaración:** si faltan datos que cambian la ruta (incluido el municipio), se hacen como máximo 1–2 preguntas sencillas.
6. **Buscador (código):** se busca la fila de `rutas.json` cuya categoría y condiciones coinciden.
7. **Redactor (LLM):** en lenguaje claro, con la autoridad, por qué, la norma citada, el requisito previo (p. ej. conciliar antes), qué llevar y el siguiente paso.
8. **Validador (código):** toda norma mencionada debe estar en la fila elegida. Si no, se muestra la fila sin redacción del LLM.
9. **Verificador (LLM):** recibe la fila y la explicación (no el relato) y responde si son consistentes. Si no lo son o la llamada falla, se muestra la fila sin redacción del LLM.
10. **Antes de ir y cómo llegar:** dirección, horario y teléfono (si están disponibles), documentos a llevar, y si hay canal alternativo (en línea o por teléfono) para evitar un viaje innecesario. Botón "Cómo llegar" a Google Maps en transporte público.
11. **Registro anónimo** (solo si la persona aceptó estadísticas) y, si tiene pasaporte, se agrega la consulta a su pasaporte.
12. Siempre se muestra: "Esto es orientación, no asesoría jurídica".

## 6. Categorías de conflicto

Categorías base (las del reto; deben acertarse siempre):

| Categoría | Qué incluye |
| --- | --- |
| `arriendo` | Depósitos, cánones atrasados, desalojos, daños al inmueble. Una deuda de arriendo va aquí, no en `deuda`. |
| `deuda` | Préstamos entre personas, letras o pagarés, deudas con empresas. |
| `cuota_alimentos` | Fijar cuota, incumplimiento, aumento o rebaja. |
| `convivencia` | Ruido, mascotas, conjuntos residenciales, daños entre vecinos. |

Categorías especiales:

- `no_se`: no encaja o es ambiguo → remitir a una persona.
- `riesgo`: violencia, amenazas o peligro → contactos de emergencia primero (paso 4).

Ampliaciones solo si los abogados las completan y verifican, en este orden:

1. `danos`: daños causados por un hecho puntual, sin contrato de por medio (choques y accidentes de tránsito, algo que otra persona rompió o dañó). Subcategorías sugeridas: `accidente_transito`, `danos_a_bienes`. Regla para no cruzarse con `convivencia`: si el daño es parte de un problema de convivencia entre vecinos, va en `convivencia`; si es un hecho puntual, va en `danos`.
2. `laboral`, `consumo`, `servicios_publicos`, `familia_otros`.

Reglas:
- La lista real de categorías y subcategorías se lee de `rutas.json`; no se escribe en el código.
- El intérprete recibe, por categoría, su descripción y 2–3 relatos de ejemplo (columna `ejemplos` de la tabla).
- Las variantes de un mismo conflicto se modelan con `condiciones`, no con categorías nuevas.
- **Tipo de responsabilidad:** cada fila tiene la columna `tipo_responsabilidad` (`contractual`, `extracontractual` o `no_aplica`), que llenan los abogados. **El LLM nunca la elige ni la infiere**: se copia de la fila elegida, igual que la subcategoría. No es un nivel de clasificación (la persona no habla en esos términos y no decide la autoridad); sirve para que los abogados revisen la tabla y para el panel para entidades.

## 7. Consentimiento y privacidad

Hay **tres consentimientos separados**, en lenguaje claro. Los textos finales los redactan los abogados (en `data/textos_legales.json`), considerando la Ley 1581 de 2012:

1. **Aviso de uso (obligatorio para usar el servicio):** es orientación, no asesoría jurídica; el relato se procesa con un servicio de IA externo y no se guarda; no incluir nombres ni números de documento.
2. **Estadísticas anónimas (opcional, desmarcado por defecto):** se guarda el tipo de problema y el municipio, sin identificar a nadie.
3. **Pasaporte (opcional, desmarcado por defecto):** se guarda el número de WhatsApp, el historial de orientaciones (sin relatos) y los radicados que la persona registre, para que pueda consultarlos.

Rechazar 2 o 3 **no impide** recibir orientación.

Reglas de privacidad (obligatorias):
- **Nunca se guarda el relato**, ni en la base de datos ni en logs.
- **El registro anónimo no tiene ningún vínculo con el pasaporte**: no guarda teléfono, id de usuario ni nada que permita unirlos.
- El pasaporte tiene un botón **"Borrar mi pasaporte"** que elimina todos sus datos.
- En el panel nunca se muestra un grupo con **menos de 10 casos**; si una combinación no llega a 10, se agrega al nivel superior (categoría o departamento).
- El panel muestra solo datos anónimos agregados. **Los funcionarios nunca ven pasaportes.**
- Con voz: botón para escuchar el aviso de uso (gTTS).

En web: pantalla inicial con los avisos y un botón "Empezar"; usar `st.session_state` y `st.stop()` hasta que la persona acepte. En WhatsApp: el primer mensaje del bot presenta el aviso y pide responder "SÍ"; después ofrece por separado las estadísticas y el pasaporte.

## 8. Mi pasaporte (ciudadanía)

- **Creación:** en la primera interacción por WhatsApp, si la persona acepta el consentimiento 3. El identificador es su número de WhatsApp (formato E.164).
- **Acceso web sin contraseña:** la persona escribe su número y recibe por WhatsApp un **código de 6 dígitos** válido por 10 minutos y de un solo uso. Máximo 5 intentos fallidos; luego bloqueo de 15 minutos.
  - Mientras WhatsApp no esté listo: con el secreto `DEMO_MODE = true`, el código se muestra en pantalla con un aviso visible de "Modo demostración". Nunca activo en el despliegue de la entrega salvo que no haya alternativa, y en ese caso debe decirse en el README.
- **Contenido:**
  - Historial de orientaciones: fecha, categoría, ruta recomendada y autoridad (sin relato).
  - **Mis procesos:** la persona agrega radicados; la app consulta su estado con Croma (Rama Judicial por radicado), cachea la respuesta y muestra las actuaciones. Una explicación en lenguaje claro de las actuaciones es opcional y debe basarse **solo** en los datos devueltos por Croma, con el mismo esquema de validación y verificación.
  - Botón "Borrar mi pasaporte".

## 9. Panel para entidades (funcionarios)

- Pestaña aparte en la web, **solo con usuario y contraseña**.
- **No hay registro público:** cada funcionario lo crea el equipo con `scripts/crear_funcionario.py` (usuario, nombre, entidad, región asignada, contraseña). Las contraseñas se guardan con **hash bcrypt**, nunca en texto plano ni en el repositorio.
- Cada funcionario tiene una **región asignada** (código DIVIPOLA de departamento, o `nacional`) y solo ve datos de esa región.
- Máximo 5 intentos fallidos de login; luego bloqueo de 15 minutos. Cada acceso al panel se registra (usuario, fecha y hora, región consultada).
- Contenido del panel:
  - conflictos más frecuentes por municipio, categoría y subcategoría;
  - distribución por tipo de responsabilidad (contractual / extracontractual / no aplica);
  - tendencia en el tiempo;
  - porcentaje de casos remitidos y su motivo (dónde la oferta de justicia no es clara);
  - número de consultas que aceptaron estadísticas (transparencia);
  - opcional: cruce con indicadores de TerriData (DNP) por municipio vía Croma.
- Para la demo se cargan **datos simulados** con `scripts/simular_registros.py`, y el panel muestra un aviso visible "Datos simulados para la demostración" mientras existan.
- Funcionarios de demo (por ejemplo, uno de Bogotá y uno nacional): sus contraseñas se definen en los secretos, nunca en el repo.

## 10. Stack y arquitectura

- **Python 3.12+**.
- **Web: Streamlit multipágina** (`app.py` + `paginas/`), desplegada en Streamlit Community Cloud: Orientación, Mi pasaporte, Panel para entidades.
- **WhatsApp:** Sandbox de **Kapso** (no la API oficial de Meta, que requiere verificación de empresa). Se descartó Twilio porque su cuenta gratis solo admite 5 números y 100 mensajes. Requiere un webhook público, que Streamlit no puede recibir:
  - `whatsapp/bot.py`: servicio **FastAPI** con el webhook, desplegado en **Render** (plan gratis) e importando `core/`. Dirección: https://a-que-puerta-toco-whatsapp.onrender.com (`/salud` para despertarlo).
  - Kapso espera el 200 máximo 10 segundos y, si no llega, reintenta: responder de inmediato, procesar en segundo plano, enviar la respuesta con su API (`core/kapso.py`) e ignorar mensajes repetidos.
  - Cada celular se registra a mano en Kapso y se activa con un código que vence en 15 minutos: el jurado prueba la web, no WhatsApp.
  - Kapso conserva los mensajes en su plataforma: el aviso de uso debe decirlo.
  - El servicio gratis de Render se duerme: despertarlo antes de la demo.
  - Mantener el estado de la conversación (paso del flujo, consentimientos) en la base de datos, por número, con expiración de 1 hora; ese estado temporal **no incluye el relato** una vez clasificado.
- **Base de datos:** una sola **PostgreSQL en Supabase** (plan gratis) para todo. Streamlit Cloud y Render no conservan archivos locales.
- **Claude API** (SDK `anthropic`), con créditos del patrocinador redimidos en Claude Console. Dos modelos configurables:
  - `CLAUDE_MODEL_RAPIDO` (sugerido: `claude-haiku-5-5`) para intérprete y verificador.
  - `CLAUDE_MODEL` (sugerido: `claude-sonnet-5-5`) para el redactor.
  - **No enviar `temperature`, `top_p` ni `top_k`**: Haiku 5.5 y Sonnet 5.5 responden error 400. Tampoco forzar `tool_choice` en Sonnet 5.5. El comportamiento se controla con el prompt, `effort` y salidas estructuradas (`output_config.format`).
  - Intérprete: salida estructurada con `enum` generado desde `rutas.json`.
  - Redactor: salida estructurada; el prompt de sistema prohíbe citar normas fuera de la ruta entregada.
  - Verificador: salida estructurada `{"consistente": true|false, "motivo": "..."}`; no ve el relato.
  - Material de referencia del taller: https://github.com/pachocamacho1990/build-day-govtech-renta (solo como ejemplo de patrones Claude + Croma).
- **Croma API:** base `https://api.croma.run`, `Authorization: Bearer $CROMA_API_KEY`, POST con JSON. **No inventes rutas de endpoints**: consulta https://docs.usecroma.com (SUIT: https://docs.usecroma.com/es/guides/colombia/suit; Rama Judicial: https://docs.usecroma.com/es/guides/colombia/rama-judicial; TerriData: https://docs.usecroma.com/es/guides/colombia/terridata). Plan Hobby durante el evento (20.000 créditos; consulta en vivo = 10, datasets = 1). Cachear por (entidad, municipio) y por radicado; no llamar a Croma en bucles ni en pruebas automáticas.
- **Cómo llegar:** enlaces de Google Maps, sin API key ni GPS:
  - con dirección: `https://www.google.com/maps/dir/?api=1&destination=<dirección>&travelmode=transit`;
  - sin dirección: `https://www.google.com/maps/search/?api=1&query=<autoridad + municipio>`;
  - codificar con `urllib.parse.quote`; en web `st.link_button`, en WhatsApp el enlace en el mensaje.
- **Voz (si sobra tiempo):** web con `st.audio_input`; WhatsApp con notas de voz. Transcripción con Whisper vía Groq (`https://api.groq.com/openai/v1`, `whisper-large-v3-turbo`, cliente `openai`); lectura con `gTTS`.
- **Patrocinadores opcionales (sin volverlos dependencia):** TypeSafe AI como intérprete alternativo, solo si gana en `scripts/evaluar.py` y su integración toma menos de 30 minutos; Firecrawl como respaldo para dirección u horario de una entidad.

## 11. Secretos

En `.streamlit/secrets.toml` (local), en los Secrets de Streamlit Cloud y en las variables de entorno de Render:

```toml
ANTHROPIC_API_KEY = "..."
CLAUDE_MODEL = "claude-sonnet-5-5"
CLAUDE_MODEL_RAPIDO = "claude-haiku-5-5"
CROMA_API_KEY = "..."
DATABASE_URL = "postgresql://..."      # Supabase
KAPSO_API_KEY = "..."
KAPSO_PHONE_NUMBER_ID = "..."
KAPSO_WEBHOOK_SECRET = "..."           # solo en Render; la misma del webhook en Kapso
DEMO_MODE = false
GROQ_API_KEY = "..."      # opcional, voz
TYPESAFE_API_KEY = "..."  # opcional
FIRECRAWL_API_KEY = "..." # opcional
```

Los secretos nunca van en el código ni en el repositorio (que es público). `.streamlit/secrets.toml` y `.env` deben estar en `.gitignore`. Validar la firma de Kapso en el webhook (`X-Webhook-Signature`, HMAC-SHA256 del cuerpo).

## 12. Datos

### 12.1 Tabla de rutas (`data/rutas.json`, la llenan los abogados)

Los abogados trabajan en una hoja compartida; un script (`scripts/hoja_a_json.py`) convierte el CSV exportado a JSON. Las columnas son fijas:

| Columna | Contenido |
| --- | --- |
| `id` | Nombre corto, sin espacios |
| `categoria` | De la lista cerrada |
| `subcategoria` | Valor fijo definido por los abogados (p. ej. `deposito_no_devuelto`) |
| `tipo_responsabilidad` | `contractual`, `extracontractual` o `no_aplica`; la definen los abogados, nunca el LLM |
| `descripcion_corta` | El caso en una frase sencilla |
| `ejemplos` | 2–3 relatos de ejemplo, separados por `;` |
| `condiciones` | `clave=valor`, separadas por `;` (p. ej. `hay_menores=si`) |
| `autoridad` | A dónde ir |
| `requisito_previo` | Lo que debe hacer antes, o `ninguno` |
| `norma` | Ley o decreto y artículo |
| `texto_norma` | Texto exacto del artículo |
| `si_falla` | A dónde ir si lo anterior no funciona |
| `llevar` | Documentos, separados por `;` |
| `canal_alternativo` | Si se puede hacer en línea o por teléfono, y cómo; o `ninguno` |
| `fuente` | De dónde salió (fuente de Croma) |

Columnas opcionales, agregadas por los abogados: `autoridad_competente` (quien resuelve el asunto), `alcance`, `fundamento` (norma de esa competencia), `acudir_a` (a dónde ir si el primer paso no funciona), `estrategia`, `prioridad`, `metodos`, `activa_con`, `abogado` (si necesita abogado y cómo conseguirlo gratis), `abogado_por_monto` (`si` cuando el texto depende del valor del caso; `arriendo` cuando depende del valor del contrato; tramos en `data/valores.json`), `seguridad` (aviso propio de las rutas de protección), `sedes` (ids de `data/sedes.json`, solo direcciones confirmadas en su página oficial) y `aval_profesional`. La persona nunca ve "salarios mínimos": dice cuánto dinero es y `core/monto.py` hace la cuenta. Cuando hay `autoridad_competente`, `autoridad` es la puerta por donde empezar. La app muestra "Versión en construcción" mientras alguna fila no tenga `aprobada=si` y la firma de un abogado en `aval_profesional`.

Reglas de coincidencia:
- Una fila coincide si su `categoria` es la clasificada y todas sus `condiciones` coinciden con los datos extraídos.
- Las claves de `condiciones` se derivan de la tabla; el intérprete extrae exactamente esas claves (`"desconocido"` si no se sabe).
- Condición necesaria en `"desconocido"` → pregunta de aclaración.
- Ninguna fila o varias filas con rutas distintas → remitir a una persona.

**Guías:** `data/guias.json` acompaña a 23 rutas, 5 temas y 2 remisiones con una frase para pedir ayuda, para qué sirve cada papel y una explicación corta. Sale del paquete de 30 casos de los abogados (pendiente de aprobación). Nunca cambia la autoridad: si la guía y la tabla firmada difieren, manda la tabla.

**Corte de agua o luz:** si es la única alerta, se muestran los contactos de emergencia y también la ruta (grupo `corte_de_servicios` de `data/alertas.json`). Con cualquier otra señal de peligro se remite a una persona.

**Sin IA:** `flujo.sin_ia()` deja elegir el problema de una lista (`data/botones.json`) sin llamar al LLM. `core/privacidad.py` quita identificadores del relato antes de enviarlo. `data/politica_datos.md` debe describir solo lo que la app hace de verdad.

**Documentos para llevar:** `core/documentos.py` arma dos PDF (pasos para la persona y resumen para quien atiende) con código, sin LLM, en la web y en WhatsApp, y solo con ruta clara. Se crean en memoria y nunca se guardan en nuestro sistema. En WhatsApp se ofrecen antes de las estadísticas, y los hechos que escribe la persona van directo al PDF, nunca al estado de la conversación. Los requisitos del trámite y los datos que faltan salen de `data/requisitos.json` (de las fichas de los abogados, pendiente de aprobación): lo que no se sabe dice «No consta» y nunca se piden datos personales. Sus textos están en `data/documentos.json`; mientras `aprobada` sea false, el PDF dice que el formato está en revisión.

**Derecho de petición:** `paginas/peticion.py` y `core/peticion.py` arman el escrito con código, sin LLM, desde `data/peticion.json` (mientras `aprobada` sea false, la página lo dice). El nombre, el documento y el contacto viven solo en la sesión: nunca se guardan ni van a la IA. La persona entrega el escrito. No se prometen avisos por WhatsApp: exigen una plantilla aprobada por Meta.

**Papeles que faltan:** `core/papeles.py` compara lo que la persona marca con los papeles de su ruta y dice cómo conseguir los demás desde `data/papeles.json` (pendiente de aprobación). Solo ofrece la petición cuando una entidad tiene el papel (`tipo` = `peticion`). Si cambia el nombre de un papel en la tabla o en las guías, hay que agregarlo ahí: una prueba lo revisa. Nunca aparece con riesgo.

Otros archivos: `data/remision.json` (a quién remitir y contactos de emergencia), `data/temas.json` (orientación breve para temas sin ruta completa, copiada de las fichas de los abogados), `data/alertas.json` (palabras de alerta para riesgo), `data/textos_legales.json` (textos de consentimiento). Todos los redactan o validan los abogados.

**Sedes:** `core/ubicacion.py` (`mejores`) elige la sede con código, nunca con un LLM, desde `data/directorio.json` (lo genera `scripts/directorio_a_json.py` a partir del CSV de los abogados; no editarlo a mano). `data/entidades.json` dice qué tipos de lugar sirven para cada entidad de la tabla y `data/sedes.json` corrige con sedes confirmadas en su página oficial. La columna `sedes` de la tabla ya no decide qué se muestra.

### 12.2 Base de datos (Supabase)

```
registros_anonimos   fecha (día), municipio (DIVIPOLA), departamento, categoria, subcategoria,
                     tipo_responsabilidad (copiado de la fila; null si no hubo ruta),
                     ruta_id, remitido, motivo_remision, riesgo, canal (web/whatsapp), simulado,
                     categoria_sugerida (solo si no hubo categoría clara; sugerencia del intérprete
                     con áreas de data/areas.json; nunca decide la ruta)
                     -- sin teléfono, sin id de usuario, sin relato

pasaportes           id, telefono (E.164), creado, consentimiento_fecha
orientaciones        id, pasaporte_id, fecha, categoria, ruta_id, autoridad
radicados            id, pasaporte_id, radicado, alias, ultima_consulta, cache_json
codigos_acceso       telefono, codigo_hash, expira, usado, intentos

conversaciones       telefono, paso, datos_temporales, consentimientos, expira   -- WhatsApp, 1 hora

peticiones           id, pasaporte_id, entidad, tipo, radicado, fecha_radicacion, fecha_limite, estado
                     -- sin el escrito, sin nombre ni documento

funcionarios         usuario, nombre, entidad, region, password_hash, activo, intentos, bloqueado_hasta
accesos_panel        usuario, fecha_hora, region
```

`motivo_remision`: `sin_categoria` | `datos_insuficientes` | `varias_rutas` | `verificador_rechazo`.

## 13. Casos de prueba (`data/casos.csv`)

```csv
id,relato,categoria_esperada,ruta_esperada
1,"Mi vecino pone música hasta las 3 de la mañana",convivencia,convivencia_ruido_01
2,"Me despidieron y no me pagaron lo que me deben",no_se,remitir
```

`scripts/evaluar.py` corre todos los casos con el flujo de `core/` (sin Croma, sin voz, sin base de datos) y reporta: aciertos de categoría, aciertos de ruta, casos remitidos, riesgos detectados, explicaciones rechazadas por el verificador y la lista de fallos. El porcentaje de aciertos se usará en el pitch.

## 14. Estructura sugerida

```
app.py                      # Orientación (web)
paginas/mi_pasaporte.py
paginas/panel_entidades.py
core/interprete.py          # LLM: categoría, subcategoría, datos, riesgo
core/rutas.py               # carga de tablas y buscador determinista
core/redactor.py            # explicación en lenguaje claro
core/validador.py           # normas citadas ⊂ fila
core/verificador.py         # LLM verificador
core/flujo.py               # orquesta el flujo, independiente del canal
core/ubicacion.py           # "Antes de ir" + enlaces de Google Maps
core/croma.py               # cliente Croma con caché
core/db.py                  # acceso a Supabase
core/pasaporte.py           # pasaporte, códigos de acceso, radicados
core/auth_funcionarios.py   # login con bcrypt, bloqueo, registro de accesos
core/voz.py                 # opcional
core/kapso.py               # envío de mensajes de WhatsApp
whatsapp/bot.py             # FastAPI + Kapso (Render)
data/rutas.json  data/remision.json  data/alertas.json  data/textos_legales.json  data/casos.csv
scripts/evaluar.py  scripts/hoja_a_json.py  scripts/crear_funcionario.py  scripts/simular_registros.py
requirements.txt  README.md
```

## 15. Prioridades (en orden)

Cada punto debe quedar funcionando y desplegado antes de pasar al siguiente.

1. **Antes de las 17:00 (checkpoint 2):** orientación web de punta a punta con una tabla de prueba de 2–3 filas: relato → intérprete → aclaración → buscador → redactor → validador → remisión. Desplegado en Streamlit Cloud.
2. `scripts/evaluar.py` con `casos.csv`.
3. Tabla real de los abogados (con `hoja_a_json.py`) y correcciones según la evaluación.
4. Consentimiento (aviso de uso y casillas), categoría `riesgo` con doble control, "Antes de ir" y "Cómo llegar".
5. Interfaz clara para celular: un solo campo grande, respuestas cortas, norma visible, botón "volver a empezar".
6. Verificador LLM (y su conteo en la evaluación).
7. Supabase + registro anónimo + **panel para entidades con login** de funcionarios y datos simulados marcados.
8. **Mi pasaporte** en web: acceso con código (en `DEMO_MODE` mientras no haya WhatsApp), historial, radicados con Croma y "Borrar mi pasaporte".
9. **WhatsApp** con el Sandbox de Kapso en Render: mismo flujo de `core/`, consentimientos, creación de pasaporte y envío de los códigos de acceso (con esto, `DEMO_MODE` pasa a `false`).
10. Dirección, horario y teléfono exactos con Croma SUIT.
11. Voz (web y notas de voz de WhatsApp).
12. README en español: problema, cómo funciona, roles de los componentes, por qué no alucina, privacidad, resultados de la evaluación, qué es simulado y cómo correrlo.

**A partir de las 02:00 no se agregan funciones**: solo se corrigen errores. Si un punto no alcanza a terminarse, se deja desactivado y documentado en el README, nunca a medias en la demo.

## 16. Fuera de alcance

- API oficial de WhatsApp Business (se usa el Sandbox de Kapso), apps nativas, sistemas multiagente con búsqueda libre.
- Contraseñas para ciudadanos (usan código por WhatsApp).
- Guardar relatos o datos demográficos (edad, género, etnia).
- Mapas embebidos, geocodificación y uso del GPS del usuario.
- Dar asesoría jurídica o predecir resultados de procesos.

## 17. Cómo trabajar

- Cambios pequeños que funcionen; propone commits frecuentes.
- Interfaz y mensajes en **español claro, sin términos jurídicos innecesarios**.
- Si algo del contenido jurídico o legal (consentimientos, rutas, remisiones) no está claro, pregunta al desarrollador en vez de suponer.
- Antes de agregar una dependencia o complejidad, pregúntate si ayuda a ganar puntos en los tres criterios del jurado.
