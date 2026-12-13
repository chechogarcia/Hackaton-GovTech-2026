> **Plantilla para la entidad que adopte CercanIA.** Describe una versión futura, no el prototipo actual. Lo que la app hace hoy está en [`data/politica_datos.md`](../../data/politica_datos.md) y las diferencias, en el [README de esta carpeta](README.md).

# Cercanía · Paquete de protección de datos

**Actualizado:** 12 de diciembre de 2026

## Documentos del paquete

| Documento | Para quién | Qué es |
|---|---|---|
| [Política de Tratamiento de Datos](Politica-Tratamiento-Datos-Cercania.md) | Público | La política que se publica en la app |
| [Autorización de datos sensibles](Autorizacion-Datos-Sensibles-Cercania.md) | Público y equipo técnico | Las pantallas de consentimiento |
| [Ficha del Responsable](Ficha-Responsable-SIC-Cercania.md) | Cliente que implementa el chatbot | Los datos que llena el cliente, alineados con la SIC |
| [Manual interno](Manual-Interno-Datos-Cercania.md) | Equipo del Responsable | Procedimientos de consultas, reclamos, incidentes, IA y estadísticas |

Los datos del Responsable **no aparecen como espacios vacíos**. La Política y la Autorización usan variables `{{así}}` que la app llena con la Ficha que entrega cada cliente. Si falta un campo obligatorio, la app no se publica.

## Lo que hace el cliente al implementar Cercanía

- ☐ Llenar la [Ficha del Responsable](Ficha-Responsable-SIC-Cercania.md), secciones A a D, y la E si aplica.
- ☐ Aceptar a su nombre los Términos Comerciales y el Anexo de Tratamiento de Datos de Anthropic. Cercanía no le envía datos sensibles, lo que es coherente con su Anexo («Special categories of personal data: None»).
- ☐ Firmar el contrato de transmisión con el proveedor del servidor.
- ☐ Hacer el **estudio de impacto de privacidad** que exige la Circular Externa 002 de 2024 de la SIC (Manual, sección 9).
- ☐ Revisar si debe inscribirse en el RNBD y, si aplica, inscribir la base dentro de los 2 meses siguientes a su creación.
- ☐ Designar al Oficial de Protección de Datos y firmar los compromisos de confidencialidad.

## Lo que debe hacer la app (equipo técnico)

**Configuración**
- ☐ Cargar `config/responsable.json`, reemplazar las variables `{{...}}` y bloquear la publicación si falta un campo.

**Autorización**
- ☐ Mostrarla antes de pedir el relato o la ubicación.
- ☐ 7 casillas separadas, ninguna marcada de antemano. Solo la 1 es necesaria para el asistente.
- ☐ El botón «Usar sin guardar datos» lleva a la ruta por botones, sin enviar nada a la IA.
- ☐ Guardar la prueba de cada autorización: fecha, hora, versión, casillas e identificador aleatorio.

**Preguntas y ubicación**
- ☐ «Esta pregunta es opcional» y «Prefiero no decir» en cada pregunta sensible.
- ☐ El género lo declara la persona. De los menores solo se pide cuántos son y su rango de edad.
- ☐ El GPS se activa solo con un botón. El mapa externo recibe solo la dirección de la sede.

**IA y almacenamiento**
- ☐ **Filtro previo a la IA:** quitar datos de identificación y cambiar los datos sensibles por categorías antes de enviar texto a Anthropic. Si el filtro falla, no se envía. Sin botones de retroalimentación.
- ☐ HTTPS, cifrado, base de identificación separada de la de casos y doble factor para el equipo.
- ☐ El relato nunca aparece en URL, logs ni analítica.
- ☐ Tarea diaria que borra o anonimiza lo que lleve 1 año sin actividad.

**Derechos y estadísticas**
- ☐ Pantalla «Mis datos»: ver, descargar, corregir, retirar autorizaciones, borrar todo y salida rápida.
- ☐ Radicado y confirmación automática de recibo para cada consulta o reclamo.
- ☐ El tablero de estadísticas suprime cifras de menos de 10 personas.

## Fuentes consultadas con Croma

Todas consultadas el 12 de diciembre de 2026 a través de Croma, la API de datos de gobierno.

| Norma o dato | Herramienta de Croma | Identificador | Fuente oficial |
|---|---|---|---|
| Ley 1581 de 2012 | Gestor Normativo de Función Pública | `norm_id 49981` · Diario Oficial 48587 | [Función Pública](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=49981) |
| Decreto 1377 de 2013 | Gestor Normativo de Función Pública | `norm_id 53646` · Diario Oficial 48834 | [Función Pública](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=53646) |
| Decreto 090 de 2018 (RNBD) | Gestor Normativo de Función Pública | `norm_id 85039` · Diario Oficial 50.480 | [Función Pública](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=85039) |
| Sentencia C-748 de 2011 | Relatoría de la Corte Constitucional | `relatoria_id 2780` | [Corte Constitucional](https://www.corteconstitucional.gov.co/relatoria/2011/C-748-11.htm) |
| Circular Única SIC, Título V (RNBD, incidentes, transferencias), actualizado el 9 de enero de 2026 | Búsqueda web de Croma | Circular 001 de 2026 | [SIC](https://sedeelectronica.sic.gov.co/transparencia/normativa/titulo-v-actualizado-el-9-de-enero-de-2026) |
| Países con nivel adecuado de protección (incluye EE. UU.) | Búsqueda web de Croma | Documento SIC, mayo de 2026 | [SIC](https://sedeelectronica.sic.gov.co/sites/default/files/normativa/Pa%C3%ADses%20con%20nivel%20adecuado%20de%20protecci%C3%B3n%20v.2%20%281%29.pdf) |
| Circular Externa 002 de 2024 (datos personales e IA) | Búsqueda web de Croma | Diario Oficial 52.856 | [SIC](https://sedeelectronica.sic.gov.co/transparencia/normativa/circular-externa-2-de-2024-de-la-superintendencia-de-industria-y-comercio-lineamientos-sobre-el-tratamiento-de-datos) |
| Reporte de incidentes de seguridad (15 días hábiles) | Búsqueda web de Croma | Concepto SIC 21-17773 | [SIC](https://sedeelectronica.sic.gov.co/publicaciones/boletin-juridico/concepto/cumplimiento-de-la-obligacion-del-reporte-de-incidentes-de-seguridad) |
| Líneas 155, 123 y 122 | Búsqueda web de Croma | — | [Policía Nacional](https://www.policia.gov.co/patrulla-purpura) |
| Línea 141 | Búsqueda web de Croma | — | [ICBF](https://www.icbf.gov.co/especiales/linea-141) |
| Términos Comerciales y Anexo de Tratamiento de Datos de Anthropic | Búsqueda web de Croma | Términos del 17 de junio de 2025 · Anexo del 24 de febrero de 2025 | [Anthropic](https://www.anthropic.com/legal) |
