# CercanIA

**Cuenta tu problema con tus palabras y te decimos a qué autoridad acudir, por qué y qué hacer primero.**

Hackathon GovTech 2026 · Reto de Justicia propuesto por MinJusticia.

**Pruébala aquí:** https://cercania-justicia.streamlit.app/

> Esto es orientación, no asesoría jurídica.

## El problema

Una persona con un conflicto cotidiano (un arriendo, una deuda, la cuota de alimentos, un vecino ruidoso) no sabe a qué autoridad acudir. Para averiguarlo tendría que traducir su problema a categorías jurídicas que no conoce. Termina en la entidad equivocada, le devuelven la demanda por no conciliar antes, o abandona su reclamo.

## Qué hace

La persona escribe, o cuenta con su voz, por ejemplo: *"Mi vecino pone música hasta las 3 de la mañana"*. En unos segundos recibe:

- la **autoridad competente** para resolver el caso (aquí, la Inspección de Convivencia y Paz);
- el **paso para empezar** y a dónde acudir si no funciona;
- **por qué**, con la norma citada y su texto;
- qué hacer antes, qué llevar, si puede avanzar sin salir de casa y cómo llegar;
- si necesita abogado y cómo conseguirlo gratis;
- su siguiente paso;
- dos documentos PDF para llevar, en la web y en WhatsApp: sus pasos en lenguaje claro y un resumen para quien la atienda.

Si la app no tiene certeza, **no adivina**: remite a una persona. Si detecta violencia o peligro, muestra **primero** los contactos de emergencia.

| Módulo | Dónde | Para quién |
| --- | --- | --- |
| Orientación | Web y WhatsApp, con el mismo flujo | Ciudadanía |
| Pedir a una entidad | Web | Quien necesite un papel, una información o una respuesta de una entidad |
| Mi pasaporte | Web | Quien quiera guardar sus orientaciones y seguir sus procesos judiciales y sus peticiones |
| Panel para entidades | Web, con correo y contraseña | Funcionarios autorizados. Para el jurado hay una cuenta de demostración pública |

## Cómo evitamos las respuestas inventadas

**La inteligencia artificial no decide la autoridad.** Solo clasifica el relato en una lista cerrada y redacta en lenguaje claro. La autoridad, la norma y los requisitos salen de una tabla de 43 rutas preparada por los abogados del equipo, y es el código el que elige la fila.

```mermaid
flowchart TD
    A[Relato] --> B["Intérprete (IA): clasifica en listas cerradas"]
    A --> C["Palabras de alerta (código)"]
    B --> R{¿Hay riesgo?}
    C --> R
    R -- Sí --> E[Contactos de emergencia primero]
    E --> D
    R -- No --> D["Buscador (código): elige la fila de la tabla"]
    D -- Falta un dato --> P[Máximo 2 preguntas]
    P --> D
    D -- Sin certeza --> H[Remite a una persona]
    D -- Una fila --> F["Redactor (IA): solo ve esa fila"]
    F --> V["Validador (código): revisa las normas citadas"]
    V -- Pasa --> W["Verificador (IA): compara con la fila"]
    W -- Pasa --> X[Ruta explicada en lenguaje claro]
    V -- No pasa --> Y[Ruta sin el texto de la IA]
    W -- No pasa --> Y
```

| Componente | Tipo | Qué hace |
| --- | --- | --- |
| Intérprete | Claude Haiku 5.5 | Elige categoría y subcategoría, extrae datos y detecta riesgo. No puede inventar categorías. |
| Buscador | Código | Elige la ruta en [`data/rutas.json`](data/rutas.json). |
| Redactor | Claude Sonnet 5.5 | Explica la ruta. Solo recibe la fila elegida, no el relato. |
| Validador | Código | Rechaza la explicación si cita una norma, un artículo o una autoridad que no está en la fila. |
| Verificador | Claude Haiku 5.5 | Rechaza la explicación si contradice la fila, agrega algo o promete un resultado. Tampoco ve el relato. |

Ningún componente de IA busca en internet. Si una explicación se rechaza, la persona ve la información de la tabla, sin el texto de la IA.

**El dinero se calcula con código:** la persona dice cuánto es («3 millones») y [`core/monto.py`](core/monto.py) lo compara con los topes de la tabla, usando el salario mínimo de [`data/valores.json`](data/valores.json). La persona nunca tiene que pensar en salarios mínimos. Con esa cuenta también le dice si necesita abogado.

**Doble control de riesgo:** el intérprete y una lista de expresiones de alerta trabajan por separado, y basta con que uno detecte peligro. En esos casos la app descarta las rutas que empiezan por un acuerdo con la otra persona. Además, cuando propone hablar con la otra persona, advierte que no lo haga si no es seguro.

**Si la persona habla de hacerse daño,** la app no muestra ninguna ruta legal, solo las líneas 106 y 123, y no guarda esa consulta en las estadísticas ni en el pasaporte.

## Documentos para llevar

Cuando hay una ruta clara, la web y el bot de WhatsApp ofrecen dos PDF ([`core/documentos.py`](core/documentos.py)):

| Documento | Para quién | Qué trae |
| --- | --- | --- |
| Mis pasos | La persona | A dónde ir, qué decir, qué llevar y qué hacer si no funciona, en lenguaje claro |
| Resumen del caso | Quien la atiende | Datos que dio la persona, competencia y su fundamento, normas, requisito previo y soportes |

Los arma el código con la ficha de los abogados y la explicación ya validada: no se llama a la IA otra vez. La persona puede agregar los hechos con sus palabras; ese texto no va a la IA ni se guarda. El nombre y el documento se llenan a mano. No es una remisión oficial ni prueba de conciliación. En 23 rutas, el resumen para quien atiende también compara los requisitos del trámite con lo que se sabe y lista los datos que faltan ([`data/requisitos.json`](data/requisitos.json)); lo que no se sabe dice «No consta». **Los abogados todavía deben aprobar el formato** ([`data/documentos.json`](data/documentos.json)) y los PDF lo dicen. En WhatsApp, el bot pregunta antes de enviarlos, y los archivos quedan en el chat y en Kapso. No se envían a las entidades.

## Papeles que faltan

Debajo de «Qué llevar», la web deja marcar los papeles que la persona ya tiene. El código ([`core/papeles.py`](core/papeles.py)), sin IA, muestra los que faltan, quién los tiene y cómo conseguirlos. Si un papel lo tiene una entidad, el botón «Pedir este papel» abre el derecho de petición con el pedido ya escrito. Lo que se marca no se guarda. En los casos de peligro no aparece: no se espera a reunir documentos. Los abogados del equipo aprobaron cómo se consigue cada papel ([`data/papeles.json`](data/papeles.json)) el 13 de diciembre de 2026.

## Derecho de petición con seguimiento

Cuando a la persona le falta un papel o una información que tiene una entidad, la web ofrece **Pedir a una entidad** (`paginas/peticion.py`). También aparece debajo de cada ruta.

1. **Preguntas, una por pantalla:** entidad, qué pide (con ideas sugeridas), qué pasó (frase por frase), nombre, tipo y número de documento, correo, celular o dirección, y ciudad. Son los requisitos del art. 16 de la Ley 1755 de 2015. Si la persona viene de una orientación, la entidad, la ciudad y los hechos se llenan con lo que ya contó (el relato solo vive en la sesión) y solo se pregunta lo que falta.
2. **Escrito formal** con el **modelo de PQR del equipo** ([`data/peticion.json`](data/peticion.json) → `plantilla`): lugar y fecha, «Señores, ENTIDAD, E. S. D.», asunto, introducción, I. HECHOS (PRIMERO, SEGUNDO…), II. CONSIDERACIONES (la situación y la norma de la ruta firmada, más los plazos del art. 14), III. PETICIÓN (PRIMERA, SEGUNDA…), anexos si los hay, NOTIFICACIONES y firma. Lo arma el código, sin IA ([`core/peticion.py`](core/peticion.py)). Cambios frente al modelo, aprobados: «con Cédula…» en vez de «identificado» y la cita del Código sin la frase repetida.
3. **Versión en lenguaje claro** para que la persona revise cada pedido: lo deja, lo cambia, lo quita o agrega otro. Al aprobar se guarda una huella del escrito: si algo cambia, el visto bueno deja de valer.
4. **Entrega:** con los secretos `SMTP_*` configurados, el botón **Enviar ahora** manda el escrito y el PDF al correo de PQRS de la entidad, con copia a la persona y su correo como dirección de respuesta ([`core/correo.py`](core/correo.py), solo biblioteca estándar). La fecha del envío es la de radicación (Ley 1755, art. 15) y el plazo se calcula de inmediato. Un doble toque no envía dos veces. Sin SMTP, la página ofrece el PDF y un enlace que abre el correo de la persona. La app no inventa correos de entidades: la persona copia el de la página oficial. El proveedor de correo trata datos personales, así que la política de datos debe mencionarlo antes de activarlo.
5. **Plazo:** con la fecha de entrega, [`core/plazos.py`](core/plazos.py) calcula días hábiles con los festivos de la Ley 51 de 1983. Son 10 días para copias o información, 15 para lo general y 30 para consultas (Ley 1755, art. 14). Por ejemplo, 15 días hábiles desde el 13 de diciembre de 2026 vencen el martes 5 de enero de 2027.
6. **Seguimiento:** con Mi pasaporte abierto, la pestaña **Mis peticiones** muestra cuántos días faltan y permite marcar «Ya me respondieron» o registrar una prórroga (máximo el doble del plazo). Solo se guardan la entidad, el tipo, el radicado y las fechas. El escrito, el nombre y el documento no se guardan.
7. **Avisos por WhatsApp: preparados, pero desactivados.** WhatsApp exige una plantilla aprobada por Meta para escribirle a alguien días después. La web no los promete: pide anotar la fecha.

Normas verificadas con Croma (Función Pública) el 13 de diciembre de 2026. El formato, basado en el modelo de PQR del equipo, lo aprobó el abogado Esteban Arce ese mismo día.

## Si recibiste una demanda o una denuncia

Quien recibe una demanda o una denuncia no necesita la ruta de quien reclama. La app le explica con calma qué hacer hoy y dónde pedir un abogado gratis ([`data/defensa.json`](data/defensa.json)). Se llega con dos botones de la pantalla inicial, desde la lista sin IA o al contar el problema. Una frase clara, como «me demandaron», siempre lleva aquí. Si la persona solo habla de un aviso o una citación, decide la IA que interpreta el relato, porque puede venir de un arrendador o de una empresa.

Un lector opcional explica las palabras de un documento con un glosario fijo, sin IA. No dice cuándo vence un plazo. Siempre se puede pegar el texto; las fotos y los PDF solo aparecen si el servidor tiene Tesseract y Poppler. **Los abogados todavía deben aprobar esta guía**, y la pantalla lo dice. Más detalles en [`docs/defensa.md`](docs/defensa.md).

## Cómo elige la sede

La app no manda a todo el mundo al mismo sitio. El código (no la IA) compara 4.274 lugares gratuitos de los 1.122 municipios del país, tomados de datos abiertos de MinJusticia, ICBF, MinTIC, MEN y la Defensoría, y reunidos por los abogados del equipo. Elige en este orden:

1. El **tipo de entidad** que pide la ruta. Por el valor del caso, descarta los centros que no pueden atenderlo.
2. La **cercanía**. En Bogotá usa la localidad y estima la ubicación con la calle y la carrera, con un error típico de 0,8 km. Nunca usa el GPS.
3. El **horario**: prefiere las sedes que atienden más días u horas.

Muestra la mejor opción con su motivo y hasta dos alternativas. Si en el municipio no hay esa entidad, muestra la más cercana y una entidad local que también orienta.

## Resultados de la evaluación

`scripts/evaluar.py` corre los relatos de [`data/casos.csv`](data/casos.csv) con el flujo y los modelos reales. Resultado del 13 de diciembre de 2026:

| Medida | Resultado |
| --- | --- |
| Categoría correcta | 63 de 63 |
| Ruta correcta | 63 de 63 |
| Riesgos detectados | 14 de 14 |
| Explicaciones rechazadas por el verificador | 1 de 49; en esos casos se muestra la ficha sin el texto de la IA |
| Tiempo promedio por caso | 5 segundos |

**Relatos que la app no conocía:** los abogados escribieron aparte 30 relatos ([`data/casos_abogados.csv`](data/casos_abogados.csv)). La primera vez que la app los vio, acertó la ruta en 28 de 30 según el script. Después corregimos una falsa alarma de peligro («no me ha amenazado») y hoy acierta 29 de 30. En el que falta, los abogados esperaban que la app remitiera de una vez a una persona, y la app hace primero una pregunta. En otros dos muestra los contactos de emergencia aunque los abogados no los marcaron como riesgo: una persona a la que le cambiaron la chapa y otra a la que no le entregan la insulina. Esas rutas sí fueron las esperadas.

**Cómo leer estas cifras:** el equipo escribió los 63 casos de la primera tabla mientras desarrollaba la app y usó algunos para ajustarla. Sirven para comprobar que los cambios no dañan lo que ya funcionaba, pero **no miden el acierto con relatos nuevos**. Cuando la app pregunta algo, el caso cuenta como acierto si alguna de las respuestas posibles lleva a la ruta esperada.

El modelo no siempre responde igual: en otras corridas acertó entre 61 y 63. Por ejemplo, en una de ellas *"desde que el de al lado empezó a construir se me está rajando la pared de la sala"* terminó remitido a una persona, aunque la tabla sí tiene una ruta.

## Privacidad

- **Nuestro sistema no guarda el relato**, ni en la base de datos ni en los registros técnicos.
- El relato se procesa con Claude, un servicio externo de inteligencia artificial en Estados Unidos. Antes quitamos los teléfonos, cédulas, correos, direcciones y placas que logramos detectar (`core/privacidad.py`). El filtro no es perfecto: puede dejar pasar un nombre y no quita datos sensibles, como la violencia o la salud.
- **Quien no quiera usar inteligencia artificial** puede elegir su problema de una lista en la web. Esa ruta no llama a ningún modelo.
- La página «Tus datos» explica qué usamos, quién lo recibe y cómo borrarlo. **Falta definir la entidad responsable de los datos** (`data/responsable.json`); mientras tanto, la página lo dice. Lo hecho y lo pendiente está en [docs/proteccion_datos](docs/proteccion_datos/README.md).
- Si la persona usa el micrófono o manda una nota de voz, Groq convierte el audio en texto. En WhatsApp, la nota no se descarga hasta que la persona acepta el aviso de uso. Nosotros no guardamos el audio. Groq tampoco lo conserva por defecto, pero puede guardarlo hasta 30 días para investigar fallas o abusos; eso se desactiva en los controles de datos de la cuenta.
- **En WhatsApp, los mensajes también pasan por WhatsApp y por Kapso, que los conserva en su plataforma.** Quien no quiera eso puede usar la web.
- Hay tres consentimientos separados: el aviso de uso (obligatorio), las estadísticas anónimas (opcional) y el pasaporte (opcional). Rechazar los opcionales no impide recibir orientación.
- Las estadísticas no guardan teléfono ni identificador, ni tienen vínculo con los pasaportes.
- Los documentos PDF se crean en memoria cuando la persona los pide. No los guardamos ni se los enviamos a ninguna entidad. Si los pide por WhatsApp, pasan por WhatsApp y por Kapso, que los conserva en su plataforma.
- El nombre, el documento y el contacto solo se piden para armar un derecho de petición. No van a la IA y no se guardan. Por defecto la persona entrega el escrito; solo si el equipo configura el correo (`SMTP_*`) y la persona pulsa «Enviar ahora», el escrito sale a la entidad por ese proveedor de correo.
- El pasaporte se puede descargar desde la web y borrar por completo, desde la web o desde WhatsApp.
- El panel solo muestra datos agregados. Los grupos con menos de 10 casos se juntan con otros. Los funcionarios nunca ven pasaportes.
- Cuando un caso no tiene una ruta clara, la IA sugiere de qué podría tratarse (por ejemplo, trabajo o salud). El panel lo muestra aparte, como sugerencia sin confirmar. No cambia la orientación ni los demás conteos.

## Qué es real y qué es simulado

| | Estado |
| --- | --- |
| Orientación en web y WhatsApp | Real |
| Tabla de 43 rutas | Preparada por los abogados del equipo y firmada por el abogado Esteban Arce el 13 de diciembre. Si a alguna fila le falta la firma, la app muestra el aviso "Versión en construcción". |
| Textos de consentimiento | Aprobados por los abogados el 13 de diciembre, salvo el aviso de voz y la última versión del aviso de uso, que siguen en revisión. Falta nombrar al responsable de los datos y un correo de contacto. |
| Documentos PDF para llevar | Reales. El formato y la lista de requisitos están pendientes de aprobación de los abogados. |
| Guías y orientación breve de otros temas | Tomadas de las fichas de los abogados, pendientes de su aprobación final. |
| Derecho de petición | Real. Formato aprobado por el abogado Esteban Arce. La persona entrega el escrito; la app no lo envía. Los avisos por WhatsApp están desactivados. |
| Consultas del panel | **Simuladas** para la demostración, con un aviso visible |
| Cifras del mapa del panel | Datos oficiales de 2025. Fuentes: Rama Judicial (SIERJU), Policía Nacional, MinJusticia y DANE |
| Cuenta de demostración del panel | **Pública a propósito:** el correo y la contraseña aparecen en la pantalla de acceso para que el jurado pueda entrar. Solo ve datos agregados. Para quitarla, configura el secreto `DEMO_CORREO = "no"`. Las demás cuentas las crea el equipo y su contraseña nunca está en el repositorio. |
| Estado de procesos judiciales | Consulta real a la Rama Judicial por medio de Croma |
| Código de acceso al pasaporte | Llega por WhatsApp. Si `DEMO_MODE` está activo, aparece en pantalla con un aviso de "Modo demostración". |

### Límites actuales

- **WhatsApp funciona con el número de pruebas de Kapso.** Cada celular se registra antes a mano, así que el público no puede escribirle directamente. La web ofrece la misma orientación, sin registro.
- Cubre arriendo, deudas, cuota de alimentos, convivencia, daños y protección frente a la violencia en la familia. Para otros temas (trabajo, salud, consumo, servicios públicos, centrales de riesgo, custodia, divorcio, herencias, estafas y comparendos, entre otros) da una orientación breve tomada de las fichas de los abogados ([`data/temas.json`](data/temas.json)) y remite a una persona. El resto se remite directamente.
- Las direcciones, los horarios y los teléfonos vienen de directorios oficiales, pero algunos pueden estar desactualizados y menos de la mitad publica su horario. Por eso la app pide confirmar antes de ir. Cuatro sedes de Bogotá se confirmaron en su página oficial ([`data/sedes.json`](data/sedes.json)).
- En WhatsApp, quien manda una nota de voz recibe el texto completo y un audio con lo esencial. El audio lo genera gTTS, un servicio de Google que recibe el texto de la respuesta, nunca el relato ni el teléfono.

## Tecnología

- **Python 3.12** y **Streamlit** para la web.
- **FastAPI** en Render para el bot, con **Kapso** como conexión con WhatsApp.
- **Claude API** con salidas estructuradas.
- **PostgreSQL** en Supabase.
- **fpdf2** para crear los documentos PDF.
- **Croma API** para consultar procesos de la Rama Judicial.
- **Whisper** en Groq para pasar la voz a texto, y **gTTS** para leer en voz alta el aviso de uso y las respuestas de WhatsApp.

```
app.py            Orientación en la web
paginas/          Pedir a una entidad, Mi pasaporte y Tus datos
web/              Panel para entidades
core/             Flujo de orientación, sin depender del canal
whatsapp/         Bot de WhatsApp
data/             Rutas, remisiones, alertas, textos y casos
scripts/          Evaluación, conversión de la tabla, funcionarios y datos simulados
tests/            Pruebas automáticas, sin llamadas a servicios externos
```

## Cómo correrlo

Necesitas Python 3.12 y una clave de la API de Claude. En PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .streamlit\secrets.example.toml .streamlit\secrets.toml
```

En macOS o Linux, activa el entorno con `source .venv/bin/activate` y copia el archivo con `cp`.

Escribe tu `ANTHROPIC_API_KEY` en `.streamlit/secrets.toml` y ejecuta:

```powershell
streamlit run app.py
```

Con esa clave ya funciona la orientación. Lo demás es opcional:

| Para usar | Configura |
| --- | --- |
| Estadísticas, panel, pasaporte y seguimiento de peticiones | `DATABASE_URL` (PostgreSQL) |
| Procesos judiciales | `CROMA_API_KEY` |
| Contar el problema con la voz | `GROQ_API_KEY` ([console.groq.com](https://console.groq.com)); para WhatsApp, también en Render |
| WhatsApp | `KAPSO_API_KEY`, `KAPSO_PHONE_NUMBER_ID` y `KAPSO_WEBHOOK_SECRET` |

`.streamlit/secrets.toml` está excluido del repositorio. Nunca subas claves.

### Base de datos, panel y datos de demostración

Estos comandos también crean las tablas si no existen:

```powershell
python scripts/crear_funcionario.py usuario "Nombre" "Entidad" 11
python scripts/simular_registros.py
```

`11` es el código de Bogotá; también se puede usar `nacional`. La contraseña se pide en pantalla y solo se guarda su hash bcrypt. Para eliminar los datos simulados: `python scripts/simular_registros.py --borrar`.

### Bot de WhatsApp

[`render.yaml`](render.yaml) publica el servicio en Render. En Kapso se agrega un webhook hacia `https://TU-SERVICIO.onrender.com/whatsapp` con el evento `whatsapp.message.received` y la misma clave de `KAPSO_WEBHOOK_SECRET`. Los mensajes sin una firma válida se rechazan.

### Pruebas y evaluación

```powershell
pip install pytest httpx -r whatsapp/requirements.txt
pytest
python scripts/evaluar.py
python scripts/evaluar.py --casos data/casos_abogados.csv
```

`evaluar.py` llama a Claude y consume créditos. Las pruebas que usan base de datos solo corren si `TEST_DATABASE_URL` apunta a un PostgreSQL local.

### Actualizar las rutas

Los abogados editan [`data/tabla_rutas.csv`](data/tabla_rutas.csv). Este comando la revisa y genera `data/rutas.json` solo si no hay errores:

```powershell
python scripts/hoja_a_json.py data/tabla_rutas.csv
```

## Equipo

Tres abogados y un desarrollador. Todo el código se escribió durante el evento.
