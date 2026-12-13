> **Plantilla para la entidad que adopte CercanIA.** Describe una versión futura, no el prototipo actual. Lo que la app hace hoy está en [`data/politica_datos.md`](../../data/politica_datos.md) y las diferencias, en el [README de esta carpeta](README.md).

# Autorización para el tratamiento de datos personales y datos sensibles · Cercanía

**Versión {{politica.version}} · {{politica.fecha_vigencia}}**

> **Para el equipo técnico.** Los campos `{{así}}` se llenan automáticamente con la [Ficha del Responsable](Ficha-Responsable-SIC-Cercania.md). Ninguno puede quedar visible sin llenar. Este texto se muestra **antes** de que la persona escriba su relato o comparta su ubicación. Cada casilla es independiente y **ninguna viene marcada**. Solo la casilla 1 es necesaria para usar el asistente. Si la persona no marca las demás, Cercanía igual debe funcionar (Decreto 1377 de 2013, art. 6: «Ninguna actividad podrá condicionarse a que el Titular suministre datos personales sensibles»). Si no marca ninguna, se ofrece la **ruta por botones**, sin guardar datos. Guarde como prueba (Ley 1581, art. 9; Decreto 1377, art. 8): fecha y hora, versión del texto, casillas marcadas y el identificador de la consulta.

---

## Pantalla 1 · Mensaje de bienvenida del chatbot (aviso de privacidad)

Es el **primer mensaje** que ve la persona, antes de escribir cualquier cosa. Cumple el contenido mínimo del aviso de privacidad (Decreto 1377 de 2013, art. 15; Ley 1581 de 2012, art. 12).

> **Hola, soy Cercanía.** Te oriento gratis sobre adónde ir y qué pedir según tu situación. **No soy abogado** y no llevo tu caso.
>
> **Antes de empezar, sobre tus datos:**
>
> - **Responsable:** {{responsable.razon_social}}, {{responsable.tipo_documento}} {{responsable.numero_documento}}. Contacto: {{responsable.correo_datos}} · {{responsable.telefono}}.
> - **Para qué:** usamos lo que nos cuentes para orientarte, mostrarte la sede más cercana y, **sin tu nombre**, hacer estadísticas que mejoran el acceso a la justicia.
> - **Datos sensibles:** lo que cuentes puede incluir hechos de violencia, salud, vida íntima o información de menores de edad. **No tienes que darlos.** Puedes responder «Prefiero no decir» y te seguimos orientando.
> - **Inteligencia artificial:** un asistente de IA en Estados Unidos ayuda a orientarte. **No recibe tu nombre, tu cédula ni tus datos sensibles.**
> - **Tiempo:** guardamos tus datos máximo **1 año**.
> - **Tus derechos:** puedes conocer, corregir o borrar tus datos y retirar tu permiso cuando quieras, en «Mis datos» o escribiendo a {{responsable.correo_datos}}.
> - **Política completa:** {{politica.url}}
>
> [ **Elegir qué autorizo** ] [ **Usar sin guardar datos** ]

**Reglas del mensaje**
- «Elegir qué autorizo» abre la Pantalla 2.
- «Usar sin guardar datos» abre la ruta por botones, que no guarda nada ni usa la IA.
- No se puede escribir en el chat hasta elegir uno de los dos botones.
- El enlace a la política abre en una pestaña nueva, sin cerrar el chat.
- El mensaje se puede escuchar en voz alta **solo si la persona lo pide**.

---

## Pantalla 2 · Autorización completa

**Responsable de tus datos:** {{responsable.razon_social}}, {{responsable.tipo_documento}} {{responsable.numero_documento}}, {{responsable.direccion}}, {{responsable.domicilio}} · Correo {{responsable.correo_datos}} · Teléfono {{responsable.telefono}}.

### Qué debes saber antes de autorizar

1. **Para qué usamos tus datos:** orientarte, mostrarte la sede más cercana, darte tu guía, guardar tu consulta, hacerte seguimiento si lo aceptas, protegerte si hay riesgo y producir estadísticas **anonimizadas**.
2. **Datos sensibles.** Estos datos se consideran **sensibles**:
   - El relato de tu caso, los hechos, las fechas y la conversación con el asistente, porque pueden revelar violencia, salud, vida sexual, origen étnico, creencias u otros aspectos íntimos.
   - Tu ubicación exacta y el lugar donde vives. La ley no los clasifica como sensibles, pero los protegemos con el mismo cuidado.
   - La información sobre menores de edad de tu caso.
3. **Como son datos sensibles, NO tienes que autorizar que los usemos.** Las preguntas sobre datos sensibles y sobre menores de edad son **opcionales**: puedes no responderlas o tocar «Prefiero no decir».
4. **Tu orientación no depende de que des datos sensibles.** Si no autorizas, puedes usar la ruta por botones.
5. **Tus derechos:** conocer, actualizar, corregir y borrar tus datos; pedir prueba de esta autorización; saber cómo los usamos; retirar esta autorización; ver gratis tus datos; y quejarse ante la Superintendencia de Industria y Comercio después de haber reclamado ante nosotros (Ley 1581 de 2012, art. 8).
6. **Dónde leer todo:** [Política de Tratamiento de Datos Personales de Cercanía]({{politica.url}}).

### Casillas de autorización

☐ **1. Datos generales y relato del caso (necesaria para usar el asistente).**
Autorizo a {{responsable.razon_social}} a recoger, guardar y usar los datos que yo decida darle, como nombre, cédula, edad, género, localidad, relato, hechos, fechas y conversación, para orientarme sobre mi caso y generar mi guía. Entiendo que **el relato y los hechos de mi caso pueden contener datos sensibles**, que no estoy obligado(a) a darlos y que los autorizo de forma **explícita** solo para esta finalidad.

☐ **2. Envío de mi conversación al asistente de inteligencia artificial en Estados Unidos.**
Autorizo de forma **expresa e inequívoca** que una versión de mi consulta, **sin mis datos de identificación y sin datos sensibles**, se envíe a Anthropic PBC (Estados Unidos), proveedor del asistente, solo para producir mi orientación. Mi relato completo se queda en Colombia. Sé que Estados Unidos está en la lista de países con nivel adecuado de protección de la Superintendencia de Industria y Comercio. También sé que el proveedor no puede usar mis datos para entrenar sus modelos ni para fines propios (Ley 1581 de 2012, art. 26, literal a).
*Si no marcas esta casilla, puedes usar la ruta por botones, que no envía tu relato fuera de Cercanía.*

☐ **3. Mi ubicación.**
Autorizo usar mi ubicación (GPS, si doy permiso en el celular, o la localidad que escriba) para mostrarme la sede más cercana. Si toco «Cómo llegar», la dirección se abre en un servicio de mapas de un tercero (por ejemplo, Google Maps).
*Si no la marcas, puedes escribir tu localidad o ver la lista de sedes.*

☐ **4. Información sobre menores de edad de mi caso.**
Declaro que soy madre, padre o representante legal de los menores que mencione. Autorizo usar **solo** cuántos son y su rango de edad, para orientarme en su interés superior (Ley 1581 de 2012, art. 7; Decreto 1377 de 2013, art. 12). No daré sus nombres, documentos ni fotos.

☐ **5. Estadísticas anonimizadas.**
Autorizo que, **después de quitar todo lo que me identifica**, mis datos se sumen a cifras agregadas por localidad, tema, rango de edad y género. Esas cifras se comparten con entidades públicas, como el Ministerio de Justicia y del Derecho y el Consejo Superior de la Judicatura, y con organizaciones aliadas que trabajan por el acceso a la justicia. Nunca se entregan cifras de grupos de menos de 10 personas, ni mi nombre, cédula, contacto, ubicación exacta o relato.

☐ **6. Seguimiento (opcional).**
Autorizo que me contacten por el canal que elija (correo, WhatsApp o SMS) para preguntarme si me atendieron y qué dificultades tuve. Puedo cancelarlo en cualquier momento.
*Si tu caso tiene que ver con violencia, piensa si alguien más puede ver tus mensajes antes de marcar esta casilla.*

☐ **7. Declaración.**
Soy mayor de 18 años. Leí y entendí la información anterior y la Política de Tratamiento de Datos de Cercanía.

[ **Aceptar las casillas marcadas** ] [ **No acepto: usar sin guardar datos** ]

---

## Pantalla 3 · Aviso en el momento de cada pregunta sensible

Muestre este aviso junto a cada pregunta que pueda revelar datos sensibles o de menores (Ley 1581 de 2012, art. 12, literal b; Decreto 1377 de 2013, art. 15):

> 🔒 **Esta pregunta es opcional.** Puedes tocar «Prefiero no decir» y seguir recibiendo orientación.

Ejemplos de preguntas que deben llevar el aviso: «¿Hay menores de edad en tu caso?», «¿Has sufrido violencia o amenazas?», «¿Con qué género te identificas?», «¿Dónde vives?».

---

## Pantalla 4 · «Mis datos» (siempre accesible desde el menú)

- **Ver** lo que Cercanía guarda sobre mí.
- **Descargar** mis datos.
- **Corregir** un dato.
- **Retirar** una autorización (casillas 2 a 6).
- **Borrar todo:** elimina mis datos identificables. Respondemos en máximo 15 días hábiles (Ley 1581 de 2012, art. 15).
- **Salida rápida:** cierra Cercanía y borra la consulta de este dispositivo.

Contacto del área de protección de datos: {{responsable.correo_datos}} · {{responsable.telefono}}.
