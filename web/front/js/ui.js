// Piezas compartidas de la interfaz: crear nodos, íconos, botones, el trazo y las transiciones.

/** h('div', {class: 'x', onclick: fn}, 'texto', otroNodo) */
export function h(etiqueta, attrs = {}, ...hijos) {
  const svg = ['svg', 'path', 'circle', 'rect', 'line', 'polyline', 'g', 'text'].includes(etiqueta);
  const el = svg ? document.createElementNS('http://www.w3.org/2000/svg', etiqueta) : document.createElement(etiqueta);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.setAttribute('class', v);
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k in el && !svg && typeof v !== 'string') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  agregar(el, hijos);
  return el;
}

function agregar(el, hijos) {
  for (const hijo of hijos.flat(Infinity)) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    el.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
  }
}

const TRAZOS = {
  microfono: '<rect x="9" y="2.5" width="6" height="12" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
  lapiz: '<path d="M4 20l1.2-4.6L16.6 4a2 2 0 0 1 2.8 0l.6.6a2 2 0 0 1 0 2.8L8.6 18.8z"/><path d="M14.5 6l3.5 3.5"/>',
  lista: '<path d="M8 7h12M8 12h12M8 17h8"/><circle cx="4" cy="7" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="17" r="1"/>',
  carpeta: '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.5h7.5A2.5 2.5 0 0 1 21 10v7.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>',
  edificio: '<path d="M3 21h18M5 21V9l7-5 7 5v12M9 21v-6h6v6M9 11h.01M15 11h.01"/>',
  atras: '<path d="M15 5l-7 7 7 7"/>',
  telefono: '<path d="M5 4h3.5l1.8 4.5-2.3 1.4a11 11 0 0 0 6.1 6.1l1.4-2.3L20 15.5V19a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
  mapa: '<path d="M9 4L3 6.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5z"/><path d="M9 4v13.5M15 6.5V20"/>',
  documento: '<path d="M7 3h7l5 5v11.5A1.5 1.5 0 0 1 17.5 21h-10A1.5 1.5 0 0 1 6 19.5v-15A1.5 1.5 0 0 1 7.5 3z"/><path d="M14 3v5h5M9.5 13h5M9.5 16.5h5"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  candado: '<rect x="4.5" y="10.5" width="15" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
  salir: '<path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4M10 16l-4-4 4-4M6 12h10"/>',
  descargar: '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M5 20h14"/>',
  mas: '<path d="M12 5v14M5 12h14"/>',
  alerta: '<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.5h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.5h.01"/>',
  cerrar: '<path d="M6 6l12 12M18 6L6 18"/>',
  grafica: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
};

/** Ícono de línea, 24×24, del color del texto. */
export function icono(nombre) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('viewBox', '0 0 24 24');
  s.setAttribute('aria-hidden', 'true');
  s.setAttribute('fill', 'none');
  s.setAttribute('stroke', 'currentColor');
  s.setAttribute('stroke-width', '1.9');
  s.setAttribute('stroke-linecap', 'round');
  s.setAttribute('stroke-linejoin', 'round');
  s.innerHTML = TRAZOS[nombre] || '';
  return s;
}

/** Las barritas de audio del botón «Escuchar». */
export function onda() {
  return h('span', { class: 'onda', 'aria-hidden': 'true' }, h('i'), h('i'), h('i'), h('i'), h('i'));
}

/** El trazo a mano que se dibuja bajo un titular. */
export function trazo({ color = 'var(--arcilla)', retraso = 0 } = {}) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('class', 'trazo');
  s.setAttribute('viewBox', '0 0 420 26');
  s.setAttribute('aria-hidden', 'true');
  s.innerHTML =
    `<path pathLength="1" d="M5 17 C 70 7, 150 6, 225 11 S 350 21, 414 9" stroke="${color}" stroke-width="5.5"/>` +
    `<path pathLength="1" d="M42 21 C 120 15, 205 15, 290 18" stroke="${color}" stroke-width="2.6"/>`;
  s.querySelectorAll('path').forEach((p, i) => { p.style.animationDelay = `${retraso + i * 0.25}s`; });
  return s;
}

/** Titular que sube detrás de una máscara. Con `trazo`, lo subraya. */
export function titular(texto, { nivel = 1, clase = 'titular', conTrazo = false, id } = {}) {
  const t = h(`h${nivel}`, { class: clase, tabindex: '-1', id }, h('span', { class: 'entra-titular' }, h('span', {}, texto)));
  if (!conTrazo) return t;
  return h('div', { class: 'con-trazo' }, t, trazo({ retraso: 0.35 }));
}

/**
 * Botón. Si onClick devuelve una promesa, el botón queda ocupado hasta que termine.
 * tipo: principal | secundario | suave | texto
 */
export function boton({ texto, tipo = 'principal', icono: nombre, onClick, href, ancho = false, tipoHtml = 'button', etiqueta }) {
  const clase = `boton boton--${tipo}${ancho ? ' boton--ancho' : ''}`;
  const hijos = [nombre ? icono(nombre) : null, h('span', {}, texto)];
  if (href) return h('a', { class: clase, href, target: '_top', 'aria-label': etiqueta }, hijos);
  const b = h('button', { class: clase, type: tipoHtml, 'aria-label': etiqueta }, hijos);
  if (onClick) {
    b.addEventListener('click', (e) => {
      const r = onClick(e);
      if (r && typeof r.then === 'function') {
        b.setAttribute('aria-busy', 'true');
        r.finally(() => b.removeAttribute('aria-busy'));
      }
    });
  }
  return b;
}

/** Campo con etiqueta. Devuelve {nodo, entrada}. */
let campos = 0;
export function campo({ etiqueta, tipo = 'text', valor = '', ayuda, max, autocompletar, opciones }) {
  const id = `campo-${++campos}`;
  const entrada = opciones
    ? h('select', { id }, opciones.map((o) => h('option', { value: o.valor ?? '', selected: (o.valor ?? '') === (valor ?? '') }, o.nombre)))
    : h('input', { id, type: tipo, value: valor, maxlength: max, autocomplete: autocompletar, spellcheck: 'false' });
  const nodo = h('div', { class: 'campo' }, h('label', { for: id }, etiqueta), entrada, ayuda ? h('span', { class: 'ayuda' }, ayuda) : null);
  return { nodo, entrada };
}

/**
 * Cambia el contenido de `contenedor` solo si `clave` cambió: la pantalla anterior se
 * desvanece, la nueva entra y el foco pasa a su titular.
 */
export function pantalla(contenedor, clave, construir) {
  if (contenedor.dataset.clave === clave) return false;
  const primera = !contenedor.dataset.clave;
  contenedor.dataset.clave = clave;
  const poner = () => {
    const nodo = construir();
    nodo.classList.add('pantalla');
    contenedor.replaceChildren(nodo);
    if (!primera) {
      const t = nodo.querySelector('[tabindex="-1"]');
      if (t) t.focus({ preventScroll: true });
      document.body.scrollTo({ top: 0, behavior: 'instant' });
    }
  };
  const actual = contenedor.firstElementChild;
  if (!actual || primera || matchMedia('(prefers-reduced-motion: reduce)').matches) poner();
  else {
    actual.classList.add('saliendo');
    setTimeout(poner, 170);
  }
  return true;
}

/** Aviso flotante que se va solo. */
export function avisar(texto, tipo = 'info') {
  const zona = document.querySelector('.avisos');
  if (!zona || !texto) return;
  const cerrar = () => nodo.remove();
  const nodo = h('div', { class: `aviso aviso--${tipo}`, role: tipo === 'error' ? 'alert' : 'status' },
    icono(tipo === 'error' ? 'alerta' : 'info'), h('span', {}, texto),
    h('button', { type: 'button', 'aria-label': 'Cerrar aviso', onclick: cerrar }, icono('cerrar')));
  zona.append(nodo);
  setTimeout(cerrar, tipo === 'error' ? 9000 : 5000);
}

export function miles(n) {
  return Number(n).toLocaleString('es-CO');
}
