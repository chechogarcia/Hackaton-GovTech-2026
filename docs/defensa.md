# Cuando la persona recibe una demanda o una denuncia

## Recorrido para la demostración

1. Abre Orientación y elige «Recibí una demanda o una notificación» o «Me denunciaron». También se puede entrar desde la lista sin IA o al contar el problema.
2. Prueba con «Me demandaron por una deuda con pagaré en Bogotá». Comprueba que se ofrezca ayuda para responder, sin invitar a cobrar o conciliar. Si hay señales de peligro, comprueba primero la ayuda urgente.
3. Lee el mensaje de calma, la opción gratuita y la frase lista para usar al llamar. Abre «Buscar una sede cerca de mí» y elige Bogotá para probar el directorio. La línea nacional permanece visible aunque falte el municipio.
4. Acepta la lectura opcional. Usa solo material ficticio. En «Pegar texto» prueba con «PRUEBA. Demanda de restitución de inmueble. Córrase traslado a la parte demandada. Se cita a audiencia el 15 de enero de 2027 a las 09:30». Descarga la guía. Repite con una foto y con un PDF. Comprueba que la fecha se marque para verificar y que no se calcule un vencimiento.
5. Vuelve a empezar. Escribe «Me denunciaron». Debe ofrecer orientación para pedir defensa pública. «Quiero denunciar a mi vecino» no debe entrar por esa coincidencia. En WhatsApp la orientación funciona por texto o voz y la lectura del documento se ofrece en la web.

## Integración

Las 43 fichas siguen intactas. Las dos nuevas salidas de defensa son remisiones con motivos recibi_demanda y me_denunciaron. No alimentan el generador de reclamaciones. No requieren una migración. El intérprete clasifica la posición de la persona y hay reglas de respaldo para expresiones frecuentes, incluso sin API. Una ruta de protección y las alertas de autolesión conservan su prioridad.

El equipo jurídico revisa data/defensa.json, sus referencias, glosario y mensajes antes de cambiar el campo aprobada. Revisar también data/politica_datos.md, data/alertas.json y el contacto en data/remision.json. Las sedes vienen de la configuración y el directorio existentes. Confirmar disponibilidad antes de ir. La orientación gratuita no garantiza representación.

## Lector

- JPG, PNG, cámara, un PDF o un fragmento de texto. Hasta 8 MB por envío, 6 fotos o las primeras 6 páginas de un PDF. El texto pegado admite 12 000 caracteres. El lector revisa hasta 60 000 caracteres por página y muestra hasta 12 referencias de tiempo por hoja.
- La guía usa frases de un catálogo, reconoce temas y explica expresiones. Puede perder contexto, especialmente ante negaciones, varias personas o fechas. No determina el estado del caso, la autenticidad, el destinatario, la autoridad competente ni el plazo aplicable. Una página sin coincidencias requiere revisión humana.
- Los archivos llegan al servidor de Streamlit. Se procesan en memoria sin incluirlos en el relato, Claude, estadísticas, pasaporte o logs de aplicación. No enviar archivos por WhatsApp. Probar con copias sin datos identificables.
- En Linux instalar las dependencias del sistema de packages.txt junto con requirements.txt. Comprobar que tesseract --list-langs incluye spa y que están disponibles pdftotext y pdftoppm. En macOS, si faltan Tesseract o Poppler, se usa Swift con PDFKit y Vision. La primera ejecución puede tardar. Si el reconocimiento falla, se puede pegar el texto o pedir ayuda sin documento.
- Ejecutar .venv/bin/python -m pytest -q tests/test_defensa.py y después la suite completa. El ensayo Linux de OCR sustituye los procesos por respuestas simuladas. Antes de publicar, probar una foto real de una hoja ficticia, un PDF escaneado y uno con texto en el servidor de destino. Confirmar que al volver a empezar desaparece la guía anterior.
- La integración y el despliegue quedan a cargo de Sergio. Excluir docs/relevo_codex.md del envío.
