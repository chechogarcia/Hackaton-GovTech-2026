# La web nueva de cercanIA

La cara de la página se hizo de nuevo, desde cero, en HTML, CSS y JavaScript. El cerebro sigue siendo `core/`: el intérprete, la tabla de rutas de los abogados, la voz, la base de datos y las reglas de privacidad no cambian. Streamlit queda solo como el servidor que conecta las dos partes; la persona nunca ve un botón de Streamlit.

## Por qué así

- El jurado entra por la misma dirección de siempre y la app conserva las mismas claves y la misma base de datos. No hay un servidor nuevo que desplegar.
- `core/` ya cumple lo que el jurado evalúa (acertar la autoridad, citar la norma, remitir cuando no hay certeza). Rehacerlo sería riesgo sin ganancia.
- Las páginas anteriores siguen en la app como respaldo, ocultas del menú: `/orientacion`, `/mi_pasaporte`, `/tus_datos` y `/panel_entidades`.

Se descartó una página independiente (por ejemplo en Vercel) que le hablara al servidor de WhatsApp en Render: cambiaba la dirección, el plan gratis de Render tarda cerca de un minuto en despertar y un error ahí tumbaba también WhatsApp.

## Cómo funciona

```
navegador                                   servidor (Streamlit, invisible)
web/front/  ── enviar(accion, datos) ──▶     web/puente.py ──▶ web/orientacion.py ─┐
(pantallas)  ◀── vista (JSON) ─────────      (una sola pieza       web/pasaporte.py  ├─▶ core/
                                             a pantalla completa)  web/portal.py    ─┘
```

1. `app.py` monta `web.puente.mostrar` como página principal. El componente ocupa toda la ventana (`position: fixed`) y el resto de Streamlit queda oculto.
2. Cuando la persona hace algo que necesita al servidor, el navegador manda `{n, accion, datos}`. `n` es un número que sube en cada envío; el servidor atiende cada `n` una sola vez.
3. El servidor responde con una **vista**: un diccionario solo con textos, números y listas, listo para pintar. Nunca objetos de Python ni datos que la pantalla no necesite.
4. Los pasos que no necesitan al servidor (elegir cómo contar, grabar, revisar lo escrito) ocurren solo en el navegador, sin recargar nada. Por eso las transiciones son suaves.

### El contrato

Del navegador al servidor: `{"n": 7, "accion": "orientacion.enviar_relato", "datos": {"relato": "…"}}`.
El prefijo de la acción dice qué módulo la atiende: `general`, `orientacion`, `pasaporte` o `portal`.

Del servidor al navegador:

```json
{
  "rev": 12,
  "respuesta_a": 7,
  "seccion": "orientacion",
  "en_revision": true,
  "aviso": null,
  "audio": null,
  "datos": {"pantalla": "ruta", "...": "lo que esa pantalla necesita"}
}
```

- `respuesta_a`: el `n` atendido. El navegador quita el estado de carga cuando lo recibe.
- `aviso`: `{"tipo": "error" | "info", "texto": "…"}` o `null`. Los errores dicen qué pasó y qué hacer, sin disculpas vagas.
- `audio`: `{"id": 3, "mp3": "<base64>"}` cuando la persona pidió escuchar algo; el navegador lo reproduce una vez.
- `datos`: lo arma `vista()` del módulo de la sección activa.

Cada módulo de `web/` expone lo mismo:

```python
ACCIONES: dict[str, Callable[[dict], None]]   # nombre sin prefijo -> función
def vista() -> dict                            # la vista de su sección, solo tipos JSON
```

El estado vive en `st.session_state`, como en la app anterior, con las mismas claves cuando es el mismo dato (`resultado`, `acepto_aviso`, `acepto_estadisticas`, `municipio_elegido`, `pasaporte`, `funcionario`…), para que la página de respaldo y la nueva se entiendan.

## Reglas que no cambian

Todo lo de `CLAUDE.md` sigue valiendo. En especial:

- No se guarda el relato ni se escribe en logs, en la consola del navegador, en `localStorage` ni en la URL.
- Ningún contenido jurídico se escribe en el código: sale de `data/` a través de `core/`.
- Si hay riesgo, primero los contactos de emergencia y la salida rápida.
- En el panel nunca se muestra un grupo con menos de 10 casos (`core.panel.proteger`). Los funcionarios nunca ven pasaportes.
- Siempre: «Esto es orientación, no asesoría jurídica».

## Diseño

### Colores (brandbook, diciembre 2026)

| Nombre | Hex | Uso |
| --- | --- | --- |
| Crema | `#F6F0E4` | Fondo de todo (45 %) |
| Verde profundo | `#063D2A` | Titulares, la tarjeta principal, la barra activa |
| Verde bosque | `#075638` | Botones y enlaces |
| Salvia | `#A9BDA8` | Trazos, estados secundarios |
| Verde niebla | `#DCE8DC` | Botones secundarios, contenedores de descanso |
| Arcilla | `#C8795B` | Solo para dirigir la mirada: el micrófono, el trazo del resultado (5 %) |
| Texto | `#20251F` | Párrafos |
| Papel | `#FFFDF8` | Tarjetas claras sobre la crema |

### Tipografía

- **Nunito ExtraBold (800)** para titulares, botones y etiquetas: redondeada y amable, como pide el brandbook. Titulares grandes y apretados: `letter-spacing: -0.035em`, `line-height: 0.98`.
- **Inter (400 y 500)** para el texto. Líneas de menos de 70 caracteres.
- Escala: 14 · 17 · 20 · 26 · 34 · 48 · 72 px (con `clamp` en pantallas pequeñas). Texto base de 18 px: la app es para personas que leen poco.
- Nada de mayúsculas sostenidas ni de una palabra resaltada en otro color dentro de un titular.

### Lo único llamativo: el trazo

Un trazo orgánico dibujado a mano, como las curvas del PDF y las manos del logo. Aparece en dos momentos y en ningún otro:

1. Se dibuja bajo el titular de la primera pantalla.
2. En el resultado, se dibuja bajo el nombre de la autoridad a la que la persona debe ir: «tu puerta».

Todo lo demás es quieto y disciplinado.

### Formas

- Tarjeta principal (una por pantalla, la acción más importante): verde profundo, radio 32 px, texto crema.
- Tarjetas secundarias: papel `#FFFDF8` con un borde de 1 px `rgba(6,61,42,.10)`, radio 24 px. **Sin sombras.**
- Botones: pastillas (radio 999 px), mínimo 56 px de alto. Principal en verde profundo; secundario en verde niebla.
- Textura de papel: ruido muy suave sobre toda la página (SVG `feTurbulence`, opacidad 0,05).

### Movimiento

- Al cambiar de pantalla: la anterior se desvanece (180 ms) y la nueva entra; el titular sube detrás de una máscara (500 ms, `cubic-bezier(.2,.7,.1,1)`). Nada más entra animado.
- Al grabar: una forma orgánica, como la silueta del logo, respira y crece con el volumen real de la voz.
- Mientras el servidor piensa: un trazo que se dibuja en bucle con el texto «Buscando a qué puerta tocar…».
- Con `prefers-reduced-motion`, nada se mueve.

### Accesibilidad

Controles de al menos 48 px, foco visible (anillo de 3 px verde bosque con separación), navegación por teclado, el foco pasa al titular de cada pantalla nueva, etiquetas para lectores de pantalla, contraste AA, nada se comunica solo con color, funciona a 320 px.

### Estructura de pantalla

```
┌──────────────────────────────────────────────────────────────────┐
│ [logo]   (Orientación) (Mi pasaporte) (Portal de entidades)   ((◖ Escuchar)) │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Titular grande, alineado a la izquierda                         │
│  ~~~~~~~ trazo                                                   │
│  Una frase corta de apoyo.                                       │
│                                                                  │
│  ┌──────────── tarjeta principal (verde profundo) ────────────┐  │
│  │ (●) Acción principal                                        │  │
│  │     Explicación de una línea                                │  │
│  └─────────────────────────────────────────────────────────────┘  │
│  ┌──── secundaria ────┐  ┌──── secundaria ────┐                   │
│  └────────────────────┘  └────────────────────┘                   │
│                                                                  │
│  Esto es orientación, no asesoría jurídica.     ¿Peligro? 123     │
└──────────────────────────────────────────────────────────────────┘
```

Contenido alineado a la izquierda, columna de máximo 1120 px. En el celular la barra muestra el logo y «Escuchar»; las tres secciones pasan a una barra fija abajo.

## Secciones

- **Orientación** (`web/orientacion.py`, `front/js/orientacion.js`): aviso y permisos → ¿qué necesitas hoy? → ¿cómo quieres contarnos? (hablar, escribir o elegir de una lista sin inteligencia artificial) → escuchando → «esto fue lo que dijiste» → una pregunta por pantalla → emergencia si hay riesgo → resultado (pasos, autoridad, por qué y norma, qué llevar, cómo llegar y sedes, abogado, formas sin juicio) o remisión a una persona. Cubre todo lo que muestra hoy `app.py`.
- **Mi pasaporte** (`web/pasaporte.py`, `front/js/pasaporte.js`): número → código → crear o abrir → orientaciones guardadas y procesos (radicados) → descargar mis datos, salir y borrar.
- **Portal de entidades** (`web/portal.py`, `front/js/portal.js`): acceso de funcionarios → filtros por departamento y municipio → consultas por tema, tendencia, motivos de remisión; todo con el mínimo de 10 casos.

## Cómo probar en local

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt -r whatsapp/requirements.txt
# .streamlit/secrets.toml con DATABASE_URL de una base de prueba y DEMO_MODE = "true"
.venv/bin/streamlit run app.py
.venv/bin/python -m pytest -q
```

Sin `ANTHROPIC_API_KEY` el camino con inteligencia artificial remite a una persona; el camino «elegir de una lista» funciona completo.
