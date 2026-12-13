> **Plantilla para la entidad que adopte CercanIA.** Describe una versión futura, no el prototipo actual. Lo que la app hace hoy está en [`data/politica_datos.md`](../../data/politica_datos.md) y las diferencias, en el [README de esta carpeta](README.md).

# Ficha del Responsable del Tratamiento · Cercanía

**Para el cliente que implementa el chatbot.** Cercanía funciona como una plantilla. Cada cliente (entidad pública, consultorio jurídico, ONG o empresa) que despliega el chatbot pasa a ser el **Responsable del Tratamiento** y debe llenar esta ficha antes de salir a producción. La app toma estos datos y los pone automáticamente en la Política y en la Autorización, en los campos marcados `{{así}}`.

**Regla de publicación:** la app **no se publica** si falta algún campo obligatorio. Ningún campo vacío o `{{variable}}` debe ser visible para la persona usuaria.

Todos los campos responden a lo que exige la SIC. La columna «Fundamento» indica la norma.

---

## A. Identificación del Responsable (obligatorio)

| Variable | Campo | Ejemplo de formato | Fundamento |
|---|---|---|---|
| `{{responsable.razon_social}}` | Nombre o razón social completa, como figura en el RUT o en el acto de creación | Fundación Ejemplo S.A.S. | Decreto 1377/2013, art. 13 num. 1; Ley 1581/2012, art. 12 lit. d |
| `{{responsable.tipo_documento}}` | NIT (persona jurídica) o C.C. (persona natural) | NIT | Ley 1581/2012, art. 12 lit. d |
| `{{responsable.numero_documento}}` | Número con dígito de verificación | 900.000.000-0 | Ley 1581/2012, art. 12 lit. d |
| `{{responsable.naturaleza}}` | Pública o privada | Privada | Decreto 090/2018 (define si debe inscribirse en el RNBD) |
| `{{responsable.domicilio}}` | Ciudad y departamento del domicilio principal | Bogotá D.C., Colombia | Decreto 1377/2013, art. 13 num. 1 |
| `{{responsable.direccion}}` | Dirección física para recibir correspondencia | Calle 00 # 00-00, oficina 000 | Decreto 1377/2013, art. 13 num. 1 |
| `{{responsable.correo_datos}}` | Correo **exclusivo** para protección de datos | datospersonales@dominio.co | Decreto 1377/2013, art. 13 num. 1 |
| `{{responsable.telefono}}` | Teléfono con indicativo | +57 601 000 0000 | Decreto 1377/2013, art. 13 num. 1 |
| `{{responsable.sitio_web}}` | Sitio web donde funciona Cercanía | https://cercania.dominio.co | Decreto 1377/2013, art. 17 (medios de difusión) |

## B. Oficial de Protección de Datos (obligatorio)

| Variable | Campo | Fundamento |
|---|---|---|
| `{{oficial.nombre_o_area}}` | Persona o área que atiende consultas y reclamos | Decreto 1377/2013, art. 13 num. 4 y art. 23 |
| `{{oficial.cargo}}` | Cargo | Decreto 1377/2013, art. 23 |
| `{{oficial.correo}}` | Correo de contacto (puede ser el mismo de datos) | Decreto 1377/2013, art. 23 |
| `{{oficial.horario}}` | Horario de atención de los canales presenciales y telefónicos | Ley 1581/2012, art. 11 (información sin barreras) |

## C. Publicación de la política (obligatorio)

| Variable | Campo | Fundamento |
|---|---|---|
| `{{politica.version}}` | Número de versión | Decreto 1377/2013, art. 13 |
| `{{politica.fecha_vigencia}}` | Fecha de entrada en vigencia | Decreto 1377/2013, art. 13 num. 6 |
| `{{politica.url}}` | Enlace público donde se publica la política | Decreto 1377/2013, arts. 16 y 17 |
| `{{politica.url_historial}}` | Enlace a las versiones anteriores | Decreto 1377/2013, art. 13 (cambios sustanciales) |

## D. Encargados y proveedores (obligatorio)

| Variable | Campo | Fundamento |
|---|---|---|
| `{{proveedores.servidor.nombre}}` | Proveedor del servidor o base de datos | Decreto 1377/2013, art. 25 (contrato de transmisión) |
| `{{proveedores.servidor.pais}}` | País donde están los servidores | Ley 1581/2012, art. 26; Circular Única SIC, Título V, Cap. 3 |
| `{{proveedores.ia.nombre}}` | Proveedor de IA (por defecto: Anthropic PBC) | Decreto 1377/2013, arts. 24 y 25 |
| `{{proveedores.mapas.nombre}}` | Servicio de mapas (por defecto: Google Maps) | Decreto 1377/2013, arts. 24 y 25 |

## E. Registro Nacional de Bases de Datos (solo si aplica)

Se debe llenar si el Responsable es una **persona jurídica pública** o una **sociedad o entidad sin ánimo de lucro con activos de más de 100.000 UVT** (Decreto 090 de 2018).

| Variable | Campo | Fundamento |
|---|---|---|
| `{{rnbd.obligado}}` | Sí o No | Decreto 090/2018 |
| `{{rnbd.radicado}}` | Número de radicado de la base «Usuarios de Cercanía» | Circular Única SIC, Título V, num. 2.2 |
| `{{rnbd.fecha_inscripcion}}` | Fecha de inscripción (máximo 2 meses después de crear la base) | Decreto 090/2018, art. 2 |

## F. Valores fijos de Cercanía (no los cambia el cliente)

Son decisiones del producto. Si el cliente quiere cambiarlas, debe actualizar la Política y pedir una nueva autorización a las personas usuarias (Decreto 1377/2013, art. 5).

| Concepto | Valor |
|---|---|
| Conservación de datos identificables | 1 año desde la última actividad, luego se borran o anonimizan |
| Conservación de la prueba de autorización | Mientras se traten los datos y 2 años más |
| Umbral mínimo de las estadísticas | Ninguna cifra de menos de 10 personas |
| Edad mínima de uso | 18 años |
| Respuesta a consultas | 10 días hábiles, prorrogables 5 |
| Respuesta a reclamos | 15 días hábiles, prorrogables 8 |
| Reporte de incidentes a la SIC | 15 días hábiles desde su detección |

---

## Archivo de configuración para la app

El equipo técnico puede cargar la ficha como `config/responsable.json`:

```json
{
  "responsable": {
    "razon_social": "",
    "tipo_documento": "NIT",
    "numero_documento": "",
    "naturaleza": "privada",
    "domicilio": "Bogotá D.C., Colombia",
    "direccion": "",
    "correo_datos": "",
    "telefono": "",
    "sitio_web": ""
  },
  "oficial": { "nombre_o_area": "", "cargo": "", "correo": "", "horario": "" },
  "politica": { "version": "1.0", "fecha_vigencia": "", "url": "", "url_historial": "" },
  "proveedores": {
    "servidor": { "nombre": "", "pais": "Colombia" },
    "ia": { "nombre": "Anthropic PBC", "pais": "Estados Unidos" },
    "mapas": { "nombre": "Google Maps", "pais": "Estados Unidos" }
  },
  "rnbd": { "obligado": false, "radicado": "", "fecha_inscripcion": "" }
}
```

**Validación al arrancar:** si algún campo de las secciones A a D está vacío, la app muestra un error al administrador y no habilita el chatbot para el público.
