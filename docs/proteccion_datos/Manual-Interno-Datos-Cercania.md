> **Plantilla para la entidad que adopte CercanIA.** Describe una versión futura, no el prototipo actual. Lo que la app hace hoy está en [`data/politica_datos.md`](../../data/politica_datos.md) y las diferencias, en el [README de esta carpeta](README.md).

# Manual interno de políticas y procedimientos de protección de datos · Cercanía

**Versión {{politica.version}} · Vigente desde {{politica.fecha_vigencia}} · Uso interno**

Este manual cumple el deber del artículo 17, literal k, de la Ley 1581 de 2012: adoptar un manual interno para cumplir la ley y, en especial, atender consultas y reclamos. También permite demostrar ante la SIC las medidas adoptadas (Decreto 1377 de 2013, arts. 26 y 27, principio de responsabilidad demostrada).

Aplica a todo el equipo de {{responsable.razon_social}} y a los Encargados que traten datos de Cercanía.

---

## 1. Roles

| Rol | Quién | Qué hace |
|---|---|---|
| **Responsable del Tratamiento** | {{responsable.razon_social}} | Aprueba este manual y la Política, firma los contratos con los Encargados y responde ante la SIC |
| **Oficial de Protección de Datos (OPD)** | {{oficial.nombre_o_area}} | Atiende consultas y reclamos, lleva los registros, coordina incidentes y capacita al equipo (Decreto 1377 de 2013, art. 23) |
| **Líder técnico** | Designado por el Responsable | Implementa los controles de seguridad, las tareas de borrado y la anonimización, y conserva los registros de acceso |
| **Revisor de contenidos** | Designado por el Responsable | Revisa los textos de autorización y las estadísticas antes de publicarlas |
| **Encargados** | Proveedor del servidor, proveedor de IA y servicio de mapas | Tratan los datos solo por cuenta del Responsable, según su contrato de transmisión |

**Principio de mínimo acceso:** nadie lee relatos o conversaciones salvo el OPD para atender una solicitud del Titular, un incidente o una orden de autoridad. Cada acceso queda registrado.

## 2. Inventario de bases de datos

| Base | Contenido | Clasificación | Conservación | Ubicación |
|---|---|---|---|---|
| B1 · Identificación | Nombre, cédula, edad, género, contacto | Personal privado | 1 año desde la última actividad | {{proveedores.servidor.nombre}} ({{proveedores.servidor.pais}}) |
| B2 · Casos | Relato, hechos, fechas, conversación, datos de menores, ubicación | **Sensible** | 1 año desde la última actividad | {{proveedores.servidor.nombre}} ({{proveedores.servidor.pais}}), separada de B1 |
| B3 · Autorizaciones | Identificador aleatorio, fecha y hora, versión del texto y casillas | Prueba legal | Mientras se traten los datos y 2 años más | {{proveedores.servidor.nombre}} |
| B4 · Solicitudes | Consultas, reclamos y respuestas | Personal privado | 5 años desde el cierre | {{proveedores.servidor.nombre}} |
| B5 · Estadísticas | Cifras agregadas sin identificación | Anonimizada (no es dato personal) | Indefinida | {{proveedores.servidor.nombre}} |

El OPD revisa este inventario cada 6 meses y cada vez que cambie un dato, una finalidad o un proveedor.

## 3. Procedimiento de autorización

1. La app muestra la autorización antes de pedir cualquier dato.
2. Cada casilla se registra por separado en B3, con la versión del texto.
3. Si cambia el texto de la autorización por un cambio de finalidad, se pide una autorización nueva la próxima vez que la persona entre (Decreto 1377 de 2013, art. 5).
4. Si la persona pide prueba de su autorización, el OPD la entrega en el plazo de una consulta (10 días hábiles).

## 4. Atención de consultas (conocer sus datos)

**Plazo legal:** 10 días hábiles desde el recibo, prorrogables 5 días hábiles más, avisando antes del vencimiento el motivo y la nueva fecha (Ley 1581 de 2012, art. 14).

| Paso | Qué hacer | Plazo interno |
|---|---|---|
| 1 | Recibir por correo, por «Mis datos», por escrito o por teléfono. Asignar un **número de radicado** y enviar confirmación automática de recibo. | Día 0 |
| 2 | Verificar la identidad. Por la app: sesión activa. Por otros canales: el Titular confirma datos que solo él conoce de su consulta. **Nunca** se pide copia de la cédula si no es indispensable. | Día 1 |
| 3 | Si lo pide un tercero, verificar la legitimación: causahabiente, representante, apoderado o autorizado (Decreto 1377 de 2013, art. 20). | Día 2 |
| 4 | Reunir la información de B1 a B4 vinculada al Titular. | Día 5 |
| 5 | Responder por el mismo canal, en lenguaje claro y en formato fácil de leer (Ley 1581 de 2012, art. 11). | Máximo día 8 |
| 6 | Si no alcanza el tiempo, enviar el aviso de prórroga. | Antes del día 10 |

## 5. Atención de reclamos (corregir, actualizar, borrar o revocar)

**Plazo legal:** 15 días hábiles desde el día siguiente al recibo, prorrogables 8 días hábiles más con aviso (Ley 1581 de 2012, art. 15).

| Paso | Qué hacer | Plazo |
|---|---|---|
| 1 | Radicar el reclamo y confirmar el recibo. | Día 0 |
| 2 | Revisar que esté completo: identificación, hechos, dirección de respuesta y documentos. Si falta algo, pedirlo. | Dentro de **5 días** |
| 3 | Si en 2 meses no llega lo pedido, cerrar el reclamo por desistimiento y avisar. | 2 meses |
| 4 | Si el reclamo no es de Cercanía, trasladarlo a quien corresponda y avisar al Titular. | Máximo **2 días hábiles** |
| 5 | Marcar los datos con la leyenda **«reclamo en trámite»** y el motivo, hasta que se decida. | Máximo **2 días hábiles** |
| 6 | Resolver: corregir, actualizar, suprimir o revocar. Comunicarlo a los Encargados. | Día 10 |
| 7 | Responder al Titular con lo que se hizo. | Máximo **día 15** |
| 8 | Si no alcanza el tiempo, enviar el aviso de prórroga. | Antes del día 15 |

**Supresión:** se borra de B1 y B2 de forma irreversible, incluidas las copias de respaldo en su siguiente ciclo de rotación. Se conserva en B3 la prueba de la autorización y en B4 el registro del reclamo.

**Revocatoria:** procede en cualquier momento, salvo que exista un deber legal o contractual de conservar el dato (Decreto 1377 de 2013, art. 9; Sentencia C-748 de 2011).

## 6. Registro de solicitudes

El OPD lleva una hoja de control con: radicado, fecha de recibo, canal, tipo (consulta o reclamo), motivo, fecha límite, prórroga, fecha de respuesta y resultado. Si la base está inscrita en el RNBD, consolida cada semestre los reclamos y los reporta a la SIC (Circular Única, Título V, numeral 2.1, literal f).

## 7. Gestión de incidentes de seguridad

Un incidente es cualquier violación de seguridad, pérdida, robo o acceso no autorizado a datos de Cercanía.

| Fase | Qué hacer | Plazo |
|---|---|---|
| **Detectar** | Cualquier persona del equipo o Encargado que note un incidente avisa al OPD. | Inmediato |
| **Contener** | El líder técnico corta el acceso, rota credenciales y conserva la evidencia. | Primeras 24 horas |
| **Evaluar** | Determinar qué datos se afectaron, cuántas personas y si hubo datos sensibles o de menores. | 72 horas |
| **Reportar a la SIC** | Si la base está en el RNBD, por el RNBD. Si no, por el módulo «Reporte de incidentes de seguridad» de la Delegatura de Protección de Datos. | **15 días hábiles** desde que el OPD lo conoce |
| **Avisar a los Titulares** | Comunicar en lenguaje claro qué pasó, qué datos se afectaron y qué pueden hacer. Por seguridad, no enviar el aviso a un canal que otra persona pueda ver si el caso involucra violencia. | Tan pronto se conozca el alcance |
| **Corregir** | Aplicar las medidas para que no se repita y documentarlas. | 30 días |

Fundamento: Ley 1581 de 2012, art. 17, literal n; Circular Única de la SIC, Título V, numeral 2.1, literal f.

## 8. Controles de seguridad

- HTTPS en todas las comunicaciones y cifrado de B1 a B4 en reposo.
- B1 y B2 separadas, unidas solo por un identificador aleatorio.
- Acceso con usuario propio, doble factor y registro de cada acceso. Se revisan los permisos cada 3 meses.
- **Filtro previo a la IA (obligatorio):** antes de enviar texto al proveedor de IA, se quitan automáticamente nombre, cédula, teléfonos, correos, direcciones, placas y nombres de terceros, y los datos sensibles se cambian por categorías generales («hecho de violencia», «tema de salud», «hay menores en el caso»). El proveedor de IA **nunca recibe datos sensibles**. Si el filtro falla, el mensaje no se envía y la persona sigue por la ruta de botones.
- No se envía retroalimentación ni calificaciones al proveedor de IA.
- El relato nunca se escribe en URL, logs, analítica ni archivos de diagnóstico.
- Copias de respaldo cifradas, con rotación de máximo 35 días.
- Tarea automática diaria que borra o anonimiza los registros de B1 y B2 con más de 1 año sin actividad, y deja constancia de cuántos registros procesó.

## 9. Inteligencia artificial

Según la Circular Externa 002 de 2024 de la SIC:

1. **Estudio de impacto de privacidad** antes de abrir al público y cada vez que cambie el modelo, el proveedor o las finalidades. Debe contener la descripción del tratamiento, la evaluación y clasificación de riesgos y las medidas de mitigación.
2. **Ponderación** documentada de idoneidad, necesidad, razonabilidad y proporcionalidad del uso de IA.
3. **Matriz de riesgos** con estos riesgos mínimos y sus controles:

| Riesgo | Control |
|---|---|
| El proveedor de IA recibe datos sensibles fuera de su contrato | Filtro previo obligatorio, pruebas mensuales del filtro con casos ficticios y bloqueo del envío si el filtro falla |
| La IA da una orientación equivocada | Reglas revisadas por abogados, fuente oficial en cada guía y canal humano disponible |
| Reidentificación en estadísticas | Umbral mínimo de 10 personas y supresión complementaria |
| Acceso indebido a relatos | Separación de B1 y B2, doble factor y registro de accesos |
| Contacto que pone en riesgo a una víctima | Seguimiento solo con autorización y aviso de riesgo antes de activarlo |

4. El OPD revisa la matriz cada 6 meses.

## 10. Entrega de estadísticas a entidades y aliados

1. El revisor de contenidos genera las cifras desde B5, nunca desde B1 o B2 directamente.
2. Aplica el umbral: ninguna celda con menos de 10 personas, más supresión complementaria.
3. El OPD aprueba la entrega.
4. El receptor firma antes un **acuerdo de uso** en el que se compromete a no reidentificar, no cruzar con otras bases para ese fin, citar la fuente y no redistribuir sin permiso.
5. Se registra cada entrega: fecha, receptor, contenido y versión.

## 11. Contratos con Encargados

Cada contrato de transmisión incluye como mínimo (Decreto 1377 de 2013, art. 25):

- Alcance del tratamiento y actividades por cuenta del Responsable.
- Obligación de cumplir la Política de Cercanía y las finalidades autorizadas.
- Seguridad de las bases de datos.
- Confidencialidad, también después de terminar el contrato.
- Aviso al Responsable de cualquier incidente en máximo 48 horas.
- Devolución o borrado de los datos al terminar el contrato.

Para Anthropic, los Términos Comerciales y el Anexo de Tratamiento de Datos (DPA) cumplen esta función. El Responsable los acepta a su nombre y conserva copia.

## 12. Capacitación y confidencialidad

- Toda persona que acceda a datos firma un **compromiso de confidencialidad** antes de empezar (Ley 1581 de 2012, art. 4, literal h).
- Capacitación al ingresar y una vez al año: este manual, cómo reconocer un dato sensible, cómo atender una solicitud y cómo reportar un incidente.
- Se guarda registro de asistencia.

## 13. Registro Nacional de Bases de Datos

Si el Responsable está obligado (Decreto 090 de 2018):

- Inscribir las bases B1 a B4 dentro de los **2 meses** siguientes a su creación.
- Actualizar dentro de los primeros **10 días hábiles** de cada mes si hubo cambios sustanciales.
- Actualizar cada año **entre el 2 de enero y el 31 de marzo**.
- Reportar los reclamos cada semestre y los incidentes dentro de los 15 días hábiles.

## 14. Revisión del manual

El OPD revisa este manual una vez al año, o antes si cambia la ley, una instrucción de la SIC, un proveedor o el funcionamiento de Cercanía. Cada versión se aprueba por el Responsable y se archiva.

## 15. Evidencias que se conservan

Para demostrar cumplimiento ante la SIC (Decreto 1377 de 2013, art. 26):

- Política, Autorización y este manual en todas sus versiones.
- Registro de autorizaciones (B3).
- Hoja de control de solicitudes.
- Registro de incidentes y de sus reportes a la SIC.
- Estudio de impacto de privacidad y matriz de riesgos.
- Contratos con Encargados.
- Acuerdos de uso de estadísticas y registro de entregas.
- Compromisos de confidencialidad y registros de capacitación.
- Constancias de las tareas de borrado y anonimización.
