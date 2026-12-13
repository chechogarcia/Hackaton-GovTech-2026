# Protección de datos: qué está hecho y qué falta

Los abogados del equipo prepararon estos documentos para la entidad que adopte CercanIA. Describen una versión futura, que guardaría los casos. **El prototipo no guarda relatos, nombres ni cédulas**, así que su política es otra: [`data/politica_datos.md`](../../data/politica_datos.md).

| Lo que piden los documentos | En el prototipo |
|---|---|
| Autorización antes del relato, con casillas aparte y sin marcar | Hecho: aviso de uso, estadísticas y pasaporte se piden por separado |
| Opción para orientarse sin inteligencia artificial | Hecho en la web. En WhatsApp se envía el enlace |
| Preguntas sensibles opcionales | Hecho: «No sé» siempre está disponible y se avisa |
| Filtro de datos que identifican, antes de la IA | Hecho en parte: teléfonos, cédulas, correos, direcciones, placas y nombres con una presentación clara («me llamo…»). No detecta todos los nombres |
| Cambiar los datos sensibles por categorías antes de la IA | **No está hecho.** La IA recibe el relato para entenderlo y detectar peligro. La app lo dice |
| Nunca mostrar cifras de menos de 10 personas | Hecho en el panel, por número de casos |
| «Mis datos»: ver, descargar y borrar | Hecho en Mi pasaporte |
| Salida rápida | Hecho en la web cuando hay señales de peligro |
| Relato fuera de enlaces y registros técnicos | Hecho |
| Datos del responsable y del oficial de datos | **Falta.** Se llenan en `data/responsable.json` |
| GPS, edad y género | No se piden |
| Nombre y cédula | Solo se piden para armar un derecho de petición. No van a la IA ni se guardan |
| Contratos con proveedores, estudio de impacto, registro ante la SIC y capacitación | Le corresponden a la entidad que lo adopte, antes de abrirlo al público |
