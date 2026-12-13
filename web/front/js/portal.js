// Portal de entidades: el tablero de trabajo de los funcionarios.
// Zonas calientes (datos oficiales) se ve sin entrar. Las consultas de cercanIA piden usuario y contraseña
// y nunca traen grupos de menos de 10 casos: eso lo garantiza el servidor (core/panel.py).
import { h, icono, onda, miles } from './ui.js';

export const pantallaCompleta = true;

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const PALETA = ['#063D2A', '#3F7D5C', '#C8795B', '#8FAE94', '#8C6A4F', '#E0AE8F', '#5F7F6E', '#B7C9B5'];
const AGRUPADO = /\(agrupados\)/i;
const SIN_CLARO = /^otros temas/i;
const COLOR_AGRUPADO = '#D9D3C6';
const COLOR_SIN_CLARO = '#B4AC9C';
const RESPONSABILIDAD = { contractual: '#063D2A', extracontractual: '#C8795B', 'no aplica': '#A9BDA8', 'sin ruta': '#D9D3C6' };
const MOTIVOS_COLORES = ['#063D2A', '#C8795B', '#8FAE94', '#8C6A4F', '#D9D3C6'];
const PESTANAS = [['resumen', 'Resumen'], ['conflictos', 'Conflictos'], ['territorio', 'Territorio'], ['remisiones', 'Remisiones']];
const reducido = matchMedia('(prefers-reduced-motion: reduce)').matches;

const EXTRA = {
  chevron: '<path d="M7 10l5 5 5-5"/>',
  arriba: '<path d="M12 19V5M6.5 10.5L12 5l5.5 5.5"/>',
  abajo: '<path d="M12 5v14M6.5 13.5L12 19l5.5-5.5"/>',
  orden: '<path d="M8.5 9.5L12 6l3.5 3.5M8.5 14.5L12 18l3.5-3.5"/>',
  persona: '<circle cx="12" cy="8" r="3.8"/><path d="M4.8 20.2a7.2 7.2 0 0 1 14.4 0"/>',
  escudo: '<path d="M12 3.2l7.2 2.9v5.4c0 4.5-3.1 8.1-7.2 9.3-4.1-1.2-7.2-4.8-7.2-9.3V6.1z"/><path d="M9 12l2.2 2.2L15.2 10"/>',
  pin: '<path d="M12 20.8s-6.8-6-6.8-11.2a6.8 6.8 0 0 1 13.6 0c0 5.2-6.8 11.2-6.8 11.2z"/><circle cx="12" cy="9.6" r="2.4"/>',
  tablero: '<rect x="3.5" y="3.5" width="7" height="8" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="5" rx="1.6"/><rect x="13.5" y="11.5" width="7" height="9" rx="1.6"/><rect x="3.5" y="14.5" width="7" height="6" rx="1.6"/>',
  libro: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H20v3H6.5A2.5 2.5 0 0 1 4 20.5z"/>',
  calendario: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  flecha: '<path d="M5 12h14M13 6l6 6-6 6"/>',
};
function ico(nombre) {
  if (!EXTRA[nombre]) return icono(nombre);
  const s = icono('_');
  s.innerHTML = EXTRA[nombre];
  return s;
}

// ---------- Formatos ----------
const num = (n) => miles(Math.round(n));
const pct = (x) => `${Math.round(x * 100)} %`;
const partes = (dmy) => dmy.split('/').map(Number);
const corta = (dmy) => { const [d, m] = partes(dmy); return `${d} ${MESES[m - 1]}`; };
const larga = (dmy) => { const [d, m, y] = partes(dmy); return `${d} de ${MESES[m - 1]} de ${y}`; };
function iniciales(nombre = '') {
  const p = nombre.split(/\s+/).filter((x) => x && !/^(de|del|la|los|las|y)$/i.test(x));
  return ((p[0] || '?')[0] + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase();
}
const PERIODOS = {
  semana: { ultima: 'Última semana completa', promedio: 'Promedio por semana', alta: 'Semana más alta', curso: 'Semana en curso', incompleto: 'puede estar incompleta', del: 'Semana del', previas: 'las 4 semanas anteriores' },
  mes: { ultima: 'Último mes completo', promedio: 'Promedio por mes', alta: 'Mes más alto', curso: 'Mes en curso', incompleto: 'puede estar incompleto', del: 'Mes de', previas: 'los 4 meses anteriores' },
};

// ---------- Estado ----------
let raiz, lienzo, titulo, chip, sub, alcance, barraPestanas, contenido, zonaMapa, globo, avisoLateral, usuario, botonOir;
let pantallaAcceso, barraMetricas, escenario, marcoMapa, fichaMapa, chipFuente, mapaEstado = null, mapaNivel = null, mapaPendiente = null;
let ctx = null;
let miniMapa, miniDatos = null, miniCargando = false, miniSobre = null, indNav, indPestanas;
let transicion = false, vistaPintada = null;
let vista = null; // 'consultas' | 'zonas' | 'guia'
let pestana = 'resumen';
let ultimo = {};
let firma = '';
let animar = true;
let orden = { col: 'casos', dir: -1 };
const navBotones = {};
const botonesPestana = {};

export function render(datos, contenedor, contexto) {
  ctx = contexto;
  if (!raiz || !contenedor.contains(raiz)) construir(contenedor);
  const antes = ultimo.pantalla;
  const nueva = JSON.stringify(datos);
  if (nueva === firma) return;
  firma = nueva;
  ultimo = datos;
  if (vista === null) vista = datos.pantalla === 'panel' ? 'consultas' : 'zonas';
  else if (datos.pantalla === 'panel' && antes !== 'panel') { vista = 'consultas'; pestana = 'resumen'; animar = true; }
  else if (antes === 'panel' && datos.pantalla !== 'panel') vista = datos.mensaje ? 'consultas' : 'zonas';
  pintar();
}

// ---------- Marco ----------
function construir(contenedor) {
  globo = h('div', { class: 'globo', role: 'tooltip', 'aria-hidden': 'true' });

  indNav = h('span', { class: 'desliza desliza--nav', 'aria-hidden': 'true', hidden: true });
  const nav = h('nav', { class: 'lateral__nav', 'aria-label': 'Portal de entidades' },
    indNav,
    h('p', { class: 'lateral__grupo' }, 'Consultas en cercanIA'),
    itemNav('consultas', 'Tablero', 'tablero'),
    h('p', { class: 'lateral__grupo' }, 'Datos oficiales'),
    itemNav('zonas', 'Zonas calientes', 'mapa'),
    h('p', { class: 'lateral__grupo' }, 'Ayuda'),
    itemNav('guia', 'Cómo leer los datos', 'libro'));

  botonOir = h('button', { type: 'button', class: 'nav-item nav-item--oir', 'aria-pressed': 'false' }, onda(), h('span', {}, 'Escuchar esta pantalla'));
  botonOir.addEventListener('click', () => ctx && ctx.escuchar && ctx.escuchar.alternar());
  if (ctx && ctx.escuchar) ctx.escuchar.alCambiar((v) => botonOir.setAttribute('aria-pressed', String(v)));

  avisoLateral = h('div', { class: 'lateral__aviso' });
  usuario = h('div', { class: 'lateral__usuario' });
  const lateral = h('aside', { class: 'lateral' },
    h('a', { class: 'lateral__marca', href: '/', target: '_top', 'aria-label': 'cercanIA, ir al inicio' },
      h('img', { src: 'img/marca.png', alt: '', width: 380, height: 380 }),
      h('span', {}, h('b', {}, 'Portal de entidades'), h('small', {}, 'cercanIA'))),
    nav,
    h('div', { class: 'lateral__espacio' }, miniMapa = h('section', { class: 'mini-mapa', 'aria-label': 'Índice de zona caliente por departamento' })),
    avisoLateral,
    h('div', { class: 'lateral__pie' },
      h('a', { class: 'nav-item', href: '/', target: '_top' }, ico('atras'), h('span', {}, 'Volver a cercanIA')),
      botonOir,
      usuario));

  titulo = h('h1', { tabindex: '-1' });
  chip = h('span', { class: 'chip-simulado', hidden: true, tabindex: '0', 'data-globo': 'Datos de prueba para la demostración. No describen casos reales.' }, h('i'), 'Datos simulados');
  sub = h('p', { class: 'lienzo__sub' });
  chipFuente = h('span', { class: 'chip-fuente', hidden: true, tabindex: '0', 'data-globo': 'Rama Judicial, Policía Nacional, MinJusticia y DANE, 2025.' }, ico('escudo'), 'Datos oficiales 2025');
  alcance = h('div', { class: 'alcance' });
  const cabeza = h('header', { class: 'lienzo__cabeza' },
    h('div', { class: 'lienzo__titulos' }, h('div', { class: 'lienzo__fila' }, titulo, chip, chipFuente), sub),
    alcance);

  indPestanas = h('span', { class: 'desliza', 'aria-hidden': 'true', hidden: true });
  barraPestanas = h('div', { class: 'pestanas pestanas--desliza', role: 'tablist', 'aria-label': 'Vistas del tablero' }, indPestanas);
  for (const [id, texto] of PESTANAS) {
    const b = h('button', { type: 'button', role: 'tab', 'aria-selected': 'false' }, texto);
    b.addEventListener('click', () => { if (pestana !== id) { pestana = id; transicion = true; pintar(); } });
    botonesPestana[id] = b;
    barraPestanas.append(b);
  }

  contenido = h('div', { class: 'contenido' });
  // Zonas calientes: el mapa es solo el territorio; las cifras, la leyenda y la ficha son del tablero.
  barraMetricas = h('div', { class: 'pestanas', role: 'tablist', 'aria-label': 'Cifra del mapa', hidden: true });
  escenario = h('section', { class: 'panel escenario', 'aria-label': 'Mapa de zonas calientes' });
  fichaMapa = h('aside', { class: 'panel ficha-mapa', 'data-leer': '', 'aria-live': 'polite' });
  zonaMapa = h('div', { class: 'zonas', hidden: true }, escenario, fichaMapa);
  lienzo = h('div', { class: 'lienzo' }, cabeza, barraPestanas, barraMetricas, contenido, zonaMapa);
  window.addEventListener('message', (e) => {
    if (!marcoMapa || e.source !== marcoMapa.contentWindow || !e.data || e.data.tipo !== 'cercania-mapa') return;
    if (e.data.evento === 'estado') {
      mapaEstado = e.data.estado; pintarMapa();
      if (mapaPendiente) { mandarMapa('pieza', mapaPendiente); mapaPendiente = null; }
    }
    else if (e.data.evento === 'sobre') marcarFila(e.data.pieza);
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && vista === 'zonas') mandarMapa('atras'); });
  pantallaAcceso = h('div', { class: 'acceso-t' });
  raiz = h('div', { class: 'tablero' }, lateral, lienzo, pantallaAcceso, globo);
  contenedor.replaceChildren(raiz);
  activarGlobos();
  activarFoco();
  // Las fuentes y el ancho de la ventana cambian el tamaño de los botones: los indicadores se recolocan sin animar.
  const recolocar = () => colocarIndicadores(false);
  new ResizeObserver(recolocar).observe(barraPestanas);
  new ResizeObserver(recolocar).observe(nav);
  if (document.fonts) document.fonts.ready.then(recolocar);
}

function itemNav(id, texto, nombreIcono) {
  const b = h('button', { type: 'button', class: 'nav-item' }, ico(nombreIcono), h('span', {}, texto),
    id === 'consultas' ? h('span', { class: 'nav-item__candado', 'aria-label': 'pide entrar' }, ico('candado')) : null);
  b.addEventListener('click', () => irA(id));
  navBotones[id] = b;
  return b;
}

function irA(id) {
  if (vista === id) return;
  vista = id;
  transicion = true;
  pintar();
  document.body.scrollTo({ top: 0, behavior: 'instant' });
  titulo.focus({ preventScroll: true });
}

function pintar() {
  const primera = animar;
  pintarVista();
  if (ultimo.pantalla === 'acceso') { vistaPintada = null; return; }
  colocarIndicadores(true);
  pintarMini();
  if ((transicion || primera) && !reducido) entrada(vistaPintada !== vista);
  transicion = false;
  vistaPintada = vista;
}

/** Lo que cambió entra con un leve ascenso escalonado: responde a lo que tocó la persona. */
function entrada(cambioVista) {
  const piezas = vista === 'zonas' ? [escenario, fichaMapa] : [...contenido.querySelectorAll(':scope > :not(.rejilla), :scope > .rejilla > *')];
  if (cambioVista) piezas.unshift(lienzo.querySelector('.lienzo__titulos'));
  piezas.forEach((el, i) => {
    el.classList.remove('sube');
    void el.offsetWidth;
    el.style.setProperty('--n', String(i));
    el.classList.add('sube');
  });
}

function colocarIndicadores(animado) {
  colocar(indNav, navBotones[vista], 'y', animado);
  colocar(indPestanas, barraPestanas.hidden ? null : botonesPestana[pestana], 'x', animado);
}

/** Una pastilla que se desliza hasta la opción elegida, en vez de aparecer de golpe. */
function colocar(ind, boton, eje, animado) {
  const visible = !!boton && boton.offsetParent !== null && boton.offsetWidth > 0;
  ind.hidden = !visible;
  if (!visible) { delete ind.dataset.listo; return; }
  ind.classList.toggle('quieto', !animado || !ind.dataset.listo || reducido);
  if (eje === 'y') { ind.style.transform = `translateY(${boton.offsetTop}px)`; ind.style.height = `${boton.offsetHeight}px`; }
  else { ind.style.transform = `translateX(${boton.offsetLeft}px)`; ind.style.width = `${boton.offsetWidth}px`; }
  ind.dataset.listo = '1';
}

// ---------- Mini mapa del lateral: el índice de zona caliente de cada departamento ----------
// Verde donde la justicia está cerca, arcilla donde queda lejos: el mismo sentido del mapa grande, con más contraste sobre el fondo.
const RAMPA_MAPA = [[0, [178, 202, 180]], [0.45, [232, 210, 172]], [0.75, [207, 138, 102]], [1, [150, 66, 36]]];
function colorRampa(t) {
  let i = 0;
  while (i < RAMPA_MAPA.length - 2 && t > RAMPA_MAPA[i + 1][0]) i++;
  const [t0, a] = RAMPA_MAPA[i];
  const [t1, b] = RAMPA_MAPA[i + 1];
  const k = Math.min(1, Math.max(0, (t - t0) / (t1 - t0)));
  return `rgb(${a.map((x, j) => Math.round(x + (b[j] - x) * k)).join(',')})`;
}
const decimal = (x) => x.toLocaleString('es-CO', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function pintarMini() {
  if (!miniMapa) return;
  if (!miniDatos) {
    if (!miniCargando) {
      miniCargando = true;
      fetch('mapa/datos-reales.json').then((r) => r.json()).then((datos) => { miniDatos = armarMini(datos); pintarMini(); })
        .catch(() => { miniMapa.hidden = true; });
    }
    return;
  }
  const elegido = vista === 'zonas' ? (mapaEstado && mapaEstado.dpto) || null : (ultimo.pantalla === 'panel' && ultimo.filtros && ultimo.filtros.departamento) || null;
  if (elegido !== miniDatos.elegido) {
    for (const [c, el] of miniDatos.piezas) el.classList.toggle('elegido', c === elegido);
    const el = miniDatos.piezas.get(elegido);
    if (el) el.parentNode.append(el, miniDatos.marca);  // el borde del elegido queda encima de sus vecinos, y el punto encima de todo
    miniDatos.elegido = elegido;
  }
  pintarDatoMini();
}

function armarMini(datos) {
  const lista = datos.dptos.filter((d) => typeof d.idx === 'number');
  const vals = lista.map((d) => d.idx);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const d of lista) for (const pol of d.p) for (const anillo of pol) for (const [x, y] of anillo) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  const S = 20;
  const svg = h('svg', { class: 'mini-mapa__svg', viewBox: `-4 -4 ${((x1 - x0) * S + 8).toFixed(1)} ${((y1 - y0) * S + 8).toFixed(1)}`, 'aria-hidden': 'true' });
  const piezas = new Map();
  const porCodigo = new Map();
  for (const d of lista) {
    const t = Math.pow((d.idx - lo) / Math.max(1e-9, hi - lo), 1.15);
    const ruta = d.p.map((pol) => pol.map((anillo) => `M${anillo.map(([x, y]) => `${((x - x0) * S).toFixed(1)} ${((y1 - y) * S).toFixed(1)}`).join('L')}Z`).join('')).join('');
    const el = h('path', { d: ruta, 'data-c': d.c, style: `--c:${colorRampa(t)};--retraso:${Math.round(120 + t * 700)}ms` });
    piezas.set(d.c, el);
    porCodigo.set(d.c, { c: d.c, n: d.n, idx: d.idx, t, color: colorRampa(t) });
    svg.append(el);
  }
  const marca = h('g', { class: 'mini-mapa__marca' }, h('circle', { class: 'mini-mapa__onda', r: 3.2 }), h('circle', { r: 3.2 }));
  svg.append(marca);
  const top = [...porCodigo.values()].sort((a, b) => b.idx - a.idx)[0];

  svg.addEventListener('pointerover', (e) => {
    const c = (e.target.getAttribute && e.target.getAttribute('data-c')) || null;
    if (c !== miniSobre) { miniSobre = c; pintarDatoMini(); }
  });
  svg.addEventListener('pointerleave', () => { miniSobre = null; pintarDatoMini(); });
  svg.addEventListener('click', (e) => { const c = e.target.getAttribute && e.target.getAttribute('data-c'); if (c) verEnMapa(c); });

  const dato = h('button', { type: 'button', class: 'mini-mapa__dato' });
  dato.addEventListener('click', () => verEnMapa(dato.dataset.c));
  miniMapa.replaceChildren(h('p', { class: 'lateral__grupo' }, 'Índice de zona caliente'), svg, dato);
  requestAnimationFrame(() => requestAnimationFrame(() => miniMapa.classList.add('listo')));
  return { svg, piezas, porCodigo, top, marca, dato, hi, elegido: undefined };
}

function pintarDatoMini() {
  const m = miniDatos;
  const c = miniSobre || m.elegido || m.top.c;
  const d = m.porCodigo.get(c);
  if (!d) return;
  const etiqueta = miniSobre ? 'Ver en el mapa' : m.elegido ? (vista === 'zonas' ? 'En el mapa' : 'Estás viendo') : 'Más urgente';
  m.dato.dataset.c = c;
  m.dato.setAttribute('aria-label', `${d.n}: índice de zona caliente ${decimal(d.idx)}. Ver en el mapa`);
  m.dato.replaceChildren(
    h('span', { class: 'mini-mapa__fila' }, h('i', { style: `background:${d.color}` }), h('b', {}, d.n), h('span', { class: 'num' }, decimal(d.idx))),
    h('small', {}, etiqueta));
  const el = m.piezas.get(c);
  if (el) {
    const b = el.getBBox();
    m.marca.style.transform = `translate(${(b.x + b.width / 2).toFixed(1)}px, ${(b.y + b.height / 2).toFixed(1)}px)`;
  }
}

function pintarVista() {
  const d = ultimo;
  const dentro = d.pantalla === 'panel';
  // Sin sesión, todo el portal queda detrás de la pantalla de acceso.
  const acceso = d.pantalla === 'acceso';
  raiz.classList.toggle('tablero--acceso', acceso);
  if (acceso) {
    pantallaAcceso.replaceChildren(...vistaAcceso(d));
    const correo = pantallaAcceso.querySelector('input');
    if (correo && matchMedia('(min-width: 901px)').matches) correo.focus({ preventScroll: true });  // en celular no abre el teclado de una
    return;
  }
  pantallaAcceso.replaceChildren();
  for (const [id, b] of Object.entries(navBotones)) {
    if (id === vista) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  }
  navBotones.consultas.querySelector('.nav-item__candado').hidden = dentro;
  pintarLateral(d, dentro);

  zonaMapa.hidden = vista !== 'zonas';
  barraMetricas.hidden = vista !== 'zonas' || !mapaEstado;
  chipFuente.hidden = vista !== 'zonas';
  barraPestanas.hidden = !(vista === 'consultas' && dentro && d.suficientes);
  for (const [id, b] of Object.entries(botonesPestana)) b.setAttribute('aria-selected', String(id === pestana));
  chip.hidden = !(dentro && d.simulados && vista === 'consultas');
  alcance.replaceChildren();
  contenido.setAttribute('data-leer', '');
  lienzo.classList.toggle('lienzo--mapa', vista === 'zonas');

  if (vista === 'zonas') {
    titulo.textContent = 'Zonas calientes';
    sub.textContent = 'Dónde la justicia queda lejos, con datos oficiales de 2025. Toca un departamento para ver sus municipios.';
    contenido.replaceChildren(h('p', { class: 'solo-lector' }, 'Mapa de Colombia por departamento y municipio, con datos oficiales de 2025. La ficha de al lado dice las cifras del lugar elegido.'));
    contenido.removeAttribute('data-leer');
    asegurarMapa();
    if (mapaEstado) pintarMapa();
    return;
  }
  if (vista === 'guia') {
    titulo.textContent = 'Cómo leer los datos';
    sub.textContent = 'Qué cuenta cada cifra y cómo protegemos a las personas.';
    contenido.replaceChildren(vistaGuia());
    return;
  }

  titulo.textContent = 'Tablero de consultas';
  if (!dentro) {
    if (d.pantalla === 'error_base') {
      sub.textContent = 'No pudimos conectarnos a los datos.';
      contenido.replaceChildren(estado('alerta', d.mensaje || 'No pudimos conectarnos a la base de datos. Intenta de nuevo en unos minutos.'));
    } else if (d.pantalla === 'acceso') {
      sub.textContent = 'Solo para funcionarios autorizados.';
      contenido.replaceChildren(vistaEntrar(d));
    } else {
      sub.textContent = 'Las consultas no están disponibles en este momento.';
      contenido.replaceChildren(estado('info', 'El tablero de consultas no está disponible ahora. El mapa de zonas calientes sí lo está.', 'Ver zonas calientes', () => irA('zonas')));
    }
    return;
  }

  const lugar = pintarAlcance(d);
  const m = leer(d);
  sub.textContent = m.rango ? `${lugar}, ${m.rango}.` : `${lugar}.`;
  if (!d.suficientes) {
    contenido.replaceChildren(estado('info', `Todavía no hay suficientes casos para mostrar aquí (mínimo ${d.minimo || 10}). Prueba con todo el departamento o todo el país.`));
    return;
  }
  const vistas = { resumen: vistaResumen, conflictos: vistaConflictos, territorio: vistaTerritorio, remisiones: vistaRemisiones };
  contenido.replaceChildren(vistas[pestana](d, m));
  if (d.pie) contenido.append(h('p', { class: 'pie-t' }, ico('escudo'), d.pie));
  animar = false;
}

function pintarLateral(d, dentro) {
  if (dentro && d.simulados) {
    // El aviso grande está en el encabezado; aquí basta una línea que lo recuerde en todas las vistas.
    avisoLateral.replaceChildren(h('p', { class: 'aviso-linea', tabindex: '0', 'data-globo': 'Son de prueba para la demostración. No describen casos reales.' },
      h('i'), 'Datos simulados'));
  } else if (!dentro) {
    avisoLateral.replaceChildren(h('div', { class: 'aviso-t aviso-t--suave' },
      h('p', { class: 'aviso-t__titulo' }, ico('mapa'), 'El mapa es público'),
      h('p', {}, 'Zonas calientes usa datos oficiales y se ve sin entrar. Las consultas piden usuario y contraseña.')));
  } else avisoLateral.replaceChildren();

  usuario.hidden = !!(dentro && d.abierto);  // acceso abierto de demostración: no hay a quién mostrar ni de dónde salir
  if (dentro && d.abierto) usuario.replaceChildren();
  else if (dentro) {
    const fn = d.funcionario || {};
    const salir = h('button', { type: 'button', class: 'icono-t', 'aria-label': 'Salir', 'data-globo': 'Salir' }, ico('salir'));
    salir.addEventListener('click', () => ctx.enviar('portal.salir'));
    usuario.replaceChildren(h('span', { class: 'avatar' }, iniciales(fn.nombre)),
      h('span', { class: 'usuario__texto' }, h('b', {}, fn.nombre || ''), h('small', {}, fn.entidad || '')), salir);
  } else {
    const entrar = h('button', { type: 'button', class: 'nav-item' }, ico('persona'), h('span', {}, 'Entrar'));
    entrar.addEventListener('click', () => irA('consultas'));
    usuario.replaceChildren(entrar);
  }
}

function asegurarMapa() {
  if (marcoMapa) return;
  marcoMapa = h('iframe', { src: 'mapa/index.html?embebido', title: 'Mapa de zonas calientes de justicia en Colombia' });
  escenario.append(marcoMapa);
  fichaMapa.replaceChildren(h('p', { class: 'ficha-mapa__espera' }, 'Cargando el mapa…'));
}

function mandarMapa(accion, valor = null) {
  if (marcoMapa && marcoMapa.contentWindow) marcoMapa.contentWindow.postMessage({ tipo: 'cercania-mapa', accion, valor }, location.origin);
}

/** Lo que cuenta el mapa se dibuja con los componentes del tablero: pestañas, ruta, leyenda y ficha. */
function pintarMapa() {
  const m = mapaEstado;
  if (!m) return;
  if (vista === 'zonas') barraMetricas.hidden = false;
  barraMetricas.replaceChildren(...m.metricas.map((x) => {
    const b = h('button', { type: 'button', role: 'tab', 'aria-selected': String(x.id === m.metrica), 'data-globo': `${x.desc}.` }, x.corto);
    b.addEventListener('click', () => { if (x.id !== m.metrica) mandarMapa('metrica', x.id); });
    return b;
  }));

  const M = m.metricas.find((x) => x.id === m.metrica);
  const ruta = h('nav', { class: 'escenario__ruta', 'aria-label': 'Dónde estás en el mapa' }, ...m.ruta.flatMap((r, i) => {
    const ultimo = i === m.ruta.length - 1;
    const b = h('button', { type: 'button', 'aria-current': ultimo ? 'location' : null, disabled: ultimo ? '' : null }, r.nombre);
    if (!ultimo && r.ir) b.addEventListener('click', () => mandarMapa('ir', r.ir));
    return i ? [h('span', { class: 'escenario__sep', 'aria-hidden': 'true' }, '/'), b] : [b];
  }));
  const rampa = `linear-gradient(90deg, ${m.rampa.map((c, i) => `${c} ${Math.round((i / (m.rampa.length - 1)) * 100)}%`).join(', ')})`;
  const leyenda = h('div', { class: 'escenario__leyenda', 'data-globo': `${M.largo}: ${M.desc.toLowerCase()}.` },
    h('span', {}, 'Menos'), h('span', { class: 'escenario__rampa', style: `background:${rampa}` }), h('span', {}, 'Más urgente'));
  const ayuda = h('p', { class: 'escenario__ayuda' }, m.nivel === 'pais' ? 'Toca un departamento · arrastra para girar' : 'Toca un municipio · Esc para volver');
  for (const viejo of escenario.querySelectorAll('.escenario__ruta, .escenario__leyenda, .escenario__ayuda')) viejo.remove();
  escenario.append(ruta, leyenda, ayuda);

  const cambioNivel = mapaNivel !== `${m.nivel}:${m.ruta.map((r) => r.nombre).join('/')}`;
  mapaNivel = `${m.nivel}:${m.ruta.map((r) => r.nombre).join('/')}`;
  fichaMapa.replaceChildren(...fichaDelMapa(m));
  if (cambioNivel && !reducido) { fichaMapa.classList.remove('entra'); void fichaMapa.offsetWidth; fichaMapa.classList.add('entra'); }
  chipFuente.setAttribute('data-globo', `Fuentes: ${m.fuente}`);
  pintarMini();
}

function fichaDelMapa(m) {
  const f = m.ficha;
  const cabeza = h('div', { class: 'ficha-mapa__cabeza' },
    h('p', { class: 'ficha-mapa__kicker' }, f.kicker),
    h('h2', {}, f.titulo),
    h('p', { class: 'ficha-mapa__cifra' }, h('span', { class: 'num' }, f.cifra), h('small', {}, f.unidad)),
    f.comparado ? h('p', { class: `comparado comparado--${f.comparado.tono}` }, f.comparado.tono === 'igual' ? null : ico(f.comparado.tono === 'alto' ? 'arriba' : 'abajo'), f.comparado.texto) : null);

  const stats = h('dl', { class: `ficha-mapa__stats${f.stats.length > 4 ? ' ficha-mapa__stats--largo' : ''}` },
    ...f.stats.map((x) => h('div', { class: x.alerta ? 'alerta' : null }, h('dt', {}, x.nombre), h('dd', { class: 'num' }, x.valor))));

  const partes = [cabeza, consultasDelDepto(m), repartoMapa(m), stats].filter(Boolean);
  if (f.nota) partes.push(h('p', { class: 'nota-t ficha-mapa__nota' }, f.nota));
  if (f.lista) {
    const lista = h('ol', { class: 'ranking' }, ...f.lista.map((x, i) => {
      const b = h('button', { type: 'button', 'data-pieza': x.pieza },
        h('span', { class: 'ranking__puesto num' }, String(i + 1)),
        h('span', { class: 'ranking__nombre' }, x.nombre),
        h('span', { class: 'ranking__barra' }, h('i', { style: `width:${(x.ancho * 100).toFixed(1)}%;background:${x.color}` })),
        h('span', { class: 'ranking__valor num' }, x.valor));
      b.addEventListener('pointerenter', () => mandarMapa('resaltar', x.pieza));
      b.addEventListener('focus', () => mandarMapa('resaltar', x.pieza));
      b.addEventListener('click', () => mandarMapa('pieza', x.pieza));
      return h('li', {}, b);
    }));
    lista.addEventListener('pointerleave', () => mandarMapa('resaltar', null));
    partes.push(h('div', { class: 'ficha-mapa__lista' },
      h('div', { class: 'ficha-mapa__lista-cabeza' }, h('h3', {}, f.listaTitulo), h('span', { class: 'tenue' }, `${f.lista.length} · de más a menos`)),
      lista));
  } else {
    const volver = h('button', { type: 'button', class: 't-boton t-boton--secundario' }, ico('atras'), `Volver a ${m.ruta[1].nombre}`);
    volver.addEventListener('click', () => mandarMapa('ir', 'dpto'));
    partes.push(volver);
  }
  return partes;
}

/** Los 1.120 municipios repartidos de menos a más urgente, con el color del mapa. */
function repartoMapa(m) {
  const r = m.reparto;
  const W = 320, H = 64, n = r.bins.length, paso = W / n, max = Math.max(...r.bins.map((b) => b.n), 1);
  const alto = (v) => (v ? Math.max(2, (Math.sqrt(v) / Math.sqrt(max)) * H) : 0);
  const svg = h('svg', { viewBox: `0 0 ${W} ${H + 2}`, class: 'reparto-mapa__svg', 'aria-hidden': 'true', preserveAspectRatio: 'none' });
  r.bins.forEach((b, i) => {
    const x = i * paso + 1, w = paso - 2;
    const apagado = (r.sel && b.sel === 0) || (r.marca != null && i !== r.marca);
    svg.append(h('rect', { x, y: H - alto(b.n), width: w, height: alto(b.n), rx: 1.5, fill: b.color, opacity: r.sel || r.marca != null ? (apagado ? 0.22 : 0.4) : 1 }));
    if (r.sel && b.sel) svg.append(h('rect', { x, y: H - alto(b.sel), width: w, height: alto(b.sel), rx: 1.5, fill: b.color }));
  });
  if (r.marca != null) {
    const x = r.marca * paso + paso / 2;
    svg.append(h('rect', { x: r.marca * paso + 1, y: H - alto(r.bins[r.marca].n), width: paso - 2, height: alto(r.bins[r.marca].n), rx: 1.5, fill: r.bins[r.marca].color }));
    svg.append(h('line', { x1: x, x2: x, y1: 0, y2: H, class: 'reparto-mapa__marca' }));
  }
  const titulo = r.marca != null ? `Dónde queda entre los ${num(r.total)} municipios`
    : r.sel ? `Sus municipios entre los ${num(r.total)} del país` : `Cómo se reparten los ${num(r.total)} municipios`;
  return h('figure', { class: 'reparto-mapa' },
    h('figcaption', {}, titulo),
    svg,
    h('div', { class: 'reparto-mapa__eje' }, h('span', {}, 'Menos urgente'), h('span', {}, 'Más urgente')));
}

function marcarFila(pieza) {
  for (const b of fichaMapa.querySelectorAll('.ranking button.en-foco')) b.classList.remove('en-foco');
  if (!pieza) return;
  const b = fichaMapa.querySelector(`.ranking button[data-pieza="${CSS.escape(pieza)}"]`);
  if (!b) return;
  b.classList.add('en-foco');
  const caja = b.closest('.ficha-mapa__lista');
  if (caja) {
    const rb = b.getBoundingClientRect(), rc = caja.getBoundingClientRect();
    if (rb.top < rc.top + 40 || rb.bottom > rc.bottom) caja.scrollTo({ top: caja.scrollTop + rb.top - rc.top - rc.height / 2 + rb.height / 2, behavior: reducido ? 'instant' : 'smooth' });
  }
}

function nombreDepto(d) {
  const fl = d.filtros || {};
  if (!fl.departamento) return null;
  return fl.departamentos ? ((fl.departamentos.find((x) => x.valor === fl.departamento) || {}).nombre || null) : fl.departamento_fijo;
}

/** Del tablero al mapa: abre las zonas calientes en el departamento que se está mirando. */
function verEnMapa(codigo) {
  const pieza = codigo && codigo !== 'nacional' ? `dpto:${codigo}` : null;
  irA('zonas');
  if (!pieza) return;
  if (mapaEstado) mandarMapa('pieza', pieza); else mapaPendiente = pieza;
}

/** Del mapa al tablero: las consultas de cercanIA en ese departamento, si el funcionario puede verlas. */
function consultasDelDepto(m) {
  const d = ultimo;
  if (m.nivel === 'pais' || !m.dpto) return null;
  const nombre = m.ruta[1].nombre;
  if (d.pantalla !== 'panel') {
    const b = h('button', { type: 'button', class: 'cruce-mapa__enlace' }, ico('candado'), 'Entra para ver las consultas de cercanIA aquí');
    b.addEventListener('click', () => irA('consultas'));
    return h('div', { class: 'cruce-mapa' }, b);
  }
  const fl = d.filtros || {};
  const puede = fl.departamentos ? fl.departamentos.some((x) => x.valor === m.dpto) : fl.departamento === m.dpto;
  if (!puede) {
    return h('div', { class: 'cruce-mapa' }, h('p', { class: 'nota-t' },
      fl.departamentos ? `Todavía no hay 10 consultas de cercanIA en ${nombre}: no se muestran para proteger a las personas.` : `Tu usuario ve las consultas de ${fl.departamento_fijo || 'tu región'}.`));
  }
  const b = h('button', { type: 'button', class: 'cruce-mapa__enlace' }, ico('tablero'), `Ver las consultas de ${nombre} en cercanIA`, ico('flecha'));
  b.addEventListener('click', () => {
    pestana = 'resumen';
    irA('consultas');
    if (fl.departamentos && fl.departamento !== m.dpto) {
      transicion = true;
      lienzo.classList.add('cargando');
      ctx.enviar('portal.filtrar', { departamento: m.dpto, municipio: null }).finally(() => lienzo.classList.remove('cargando'));
    }
  });
  return h('div', { class: 'cruce-mapa' }, b);
}

function pintarAlcance(d) {
  const fl = d.filtros || {};
  const depto = fl.departamentos ? (fl.departamentos.find((x) => x.valor === fl.departamento) || {}).nombre : fl.departamento_fijo;
  const mpio = (fl.municipios || []).find((x) => x.valor === fl.municipio);
  const cambiar = (departamento, municipio) => {
    transicion = true;
    lienzo.classList.add('cargando');
    ctx.enviar('portal.filtrar', { departamento, municipio }).finally(() => lienzo.classList.remove('cargando'));
  };
  const selDepto = fl.departamentos
    ? selector('Departamento', [{ valor: '', nombre: 'Todo el país' }, ...fl.departamentos], fl.departamento || '', (v) => cambiar(v || null, null))
    : h('span', { class: 'selector selector--fijo', tabindex: '0', 'data-globo': 'Tu usuario solo ve esta región' },
      h('span', { class: 'selector__etq' }, 'Departamento'), h('b', {}, fl.departamento_fijo || ''), ico('candado'));
  const selMpio = selector('Municipio', [{ valor: '', nombre: 'Todos' }, ...(fl.municipios || [])], fl.municipio || '',
    (v) => cambiar(fl.departamento || null, v || null));
  alcance.replaceChildren(selDepto, selMpio);
  if (mpio) return depto ? `${mpio.nombre}, ${depto}` : mpio.nombre;
  return depto || 'Todo el país';
}

function selector(etiqueta, opciones, valor, alCambiar) {
  const sel = h('select', { 'aria-label': etiqueta },
    opciones.map((o) => h('option', { value: o.valor ?? '', selected: (o.valor ?? '') === valor }, o.nombre)));
  sel.addEventListener('change', () => alCambiar(sel.value));
  return h('label', { class: 'selector' }, h('span', { class: 'selector__etq' }, etiqueta), h('span', { class: 'selector__caja' }, sel, ico('chevron')));
}

// ---------- Datos ----------
function leer(d) {
  const porId = Object.fromEntries((d.bloques || []).map((b) => [b.id, b]));
  const filas = (id) => (porId[id] && !porId[id].vacia ? porId[id].filas || [] : []);
  const cats = filas('categorias');
  const total = cats.reduce((s, x) => s + x.valor, 0) || Number(String(((d.cifras || [])[0] || {}).valor || '0').replace(/\D/g, ''));
  const motivos = filas('motivos_remision');
  const remitidos = motivos.reduce((s, x) => s + x.valor, 0);
  const remPorCat = Object.fromEntries(filas('remitidos_categoria').map((x) => [x.etiqueta, x.valor]));
  const colores = {};
  let i = 0;
  for (const x of cats) colores[x.etiqueta] = AGRUPADO.test(x.etiqueta) ? COLOR_AGRUPADO : SIN_CLARO.test(x.etiqueta) ? COLOR_SIN_CLARO : PALETA[i++ % PALETA.length];
  const t = porId.tendencia;
  const puntos = t && !t.vacia ? t.puntos || [] : [];
  const periodo = t && /mes/.test(t.titulo) ? 'mes' : 'semana';
  const rango = puntos.length ? `del ${corta(puntos[0].fecha)} al ${larga(puntos[puntos.length - 1].fecha)}` : '';
  return { porId, filas, cats, total, motivos, remitidos, remPorCat, colores, tendencia: t, puntos, P: PERIODOS[periodo], rango };
}

function resumenSerie(p) {
  if (!p.length) return null;
  const completos = p.length > 1 ? p.slice(0, -1) : p;
  const prom = completos.reduce((s, x) => s + x.valor, 0) / completos.length;
  const alta = completos.reduce((a, b) => (b.valor > a.valor ? b : a), completos[0]);
  const ult = completos[completos.length - 1];
  const previos = completos.slice(-5, -1);
  const base = previos.length ? previos.reduce((s, x) => s + x.valor, 0) / previos.length : 0;
  return { prom, alta, ult, cambio: base ? (ult.valor - base) / base : null, enCurso: p.length > 1 ? p[p.length - 1] : null };
}

// ---------- Vistas ----------
function vistaResumen(d, m) {
  const r = resumenSerie(m.puntos);
  const rem = (d.cifras || [])[1];
  const cifra = h('span', {}, num(m.total));
  if (animar && !reducido) contar(cifra, m.total);
  let delta = null;
  if (r && r.cambio !== null) {
    const cambio = Math.round(r.cambio * 100);
    const ayuda = `${m.P.ultima} frente al promedio de ${m.P.previas}`;
    delta = cambio === 0
      ? h('span', { class: 'delta delta--igual', tabindex: '0', 'data-globo': ayuda }, 'Estable')
      : h('span', { class: `delta${cambio < 0 ? ' delta--baja' : ''}`, tabindex: '0', 'data-globo': ayuda },
        ico(cambio < 0 ? 'abajo' : 'arriba'), `${cambio > 0 ? '+' : ''}${cambio} %`);
  }
  const hero = h('section', { class: 'panel hero' },
    h('div', { class: 'hero__fila' },
      h('div', {},
        etiqueta('Consultas que aceptaron estadísticas', 'Personas que aceptaron que su consulta cuente para las estadísticas, sin nada que las identifique.'),
        h('p', { class: 'cifra' }, cifra, delta)),
      h('div', { class: 'hero__lado' },
        etiqueta('Remitidas a una persona', rem && rem.nota),
        h('p', { class: 'cifra cifra--lado' }, conUnidad(rem ? rem.valor : pct(m.remitidos / (m.total || 1)))))),
    m.puntos.length ? grafLinea(m.puntos, m.P) : h('p', { class: 'vacio-t' }, (m.tendencia && m.tendencia.vacia) || 'Sin datos de tendencia.'),
    r ? h('dl', { class: 'stats' },
      stat(m.P.ultima, num(r.ult.valor), corta(r.ult.fecha)),
      stat(m.P.promedio, num(r.prom)),
      stat(m.P.alta, num(r.alta.valor), corta(r.alta.fecha)),
      r.enCurso ? stat(m.P.curso, num(r.enCurso.valor), m.P.incompleto) : stat('Remitidas', num(m.remitidos))) : null);

  const conflictos = h('section', { class: 'panel' },
    cabezaPanel('Conflictos', `${m.cats.length} tipos de problema`),
    h('div', { class: 'panel__cuerpo' }, m.cats.length ? reparto(m.cats, m.colores, m.total) : null, tablaConflictos(m)));
  return h('div', { class: 'rejilla' }, hero, conflictos);
}

function vistaConflictos(d, m) {
  const b = m.porId.detalle_tipo;
  const grupos = new Map();
  for (const [cat, subcat, n] of (b && b.filas) || []) {
    if (!grupos.has(cat)) grupos.set(cat, []);
    grupos.get(cat).push([subcat, n]);
  }
  const lista = h('div', { class: 'grupos' });
  let i = 0;
  for (const [cat, subs] of grupos) {
    const tot = subs.reduce((s, x) => s + x[1], 0);
    const maxS = Math.max(...subs.map((x) => x[1]));
    const color = m.colores[cat] || COLOR_AGRUPADO;
    lista.append(h('details', { class: 'grupo', open: i < 2, 'data-cat': cat },
      h('summary', {},
        h('i', { class: 'punto', style: `--c:${color}` }),
        h('span', { class: 'grupo__nombre' }, cat),
        h('span', { class: 'grupo__tipos' }, `${subs.length} ${subs.length === 1 ? 'tipo' : 'tipos'}`),
        h('span', { class: 'num' }, num(tot)),
        h('span', { class: 'grupo__flecha' }, ico('chevron'))),
      h('ul', {}, subs.map(([s, n]) => h('li', {},
        h('span', { class: 'grupo__sub' }, s),
        h('span', { class: 'mini' }, h('i', { style: `width:${((n / maxS) * 100).toFixed(1)}%;--c:${color}` })),
        h('span', { class: 'num' }, num(n)),
        h('span', { class: 'num tenue' }, pct(n / tot)))))));
    i++;
  }
  const izquierda = h('section', { class: 'panel' },
    cabezaPanel('Detalle por tipo de conflicto', null, 'Toca un conflicto para abrir o cerrar sus tipos.'),
    h('div', { class: 'panel__cuerpo' }, grupos.size ? lista : h('p', { class: 'vacio-t' }, 'Sin datos.')));

  const derecha = h('div', { class: 'rejilla' });
  const resp = m.filas('responsabilidad');
  if (resp.length) {
    const tot = resp.reduce((s, x) => s + x.valor, 0);
    const colores = Object.fromEntries(resp.map((x) => [x.etiqueta, RESPONSABILIDAD[x.etiqueta.toLowerCase()] || COLOR_AGRUPADO]));
    derecha.append(h('section', { class: 'panel' },
      cabezaPanel('Tipo de responsabilidad', null, 'Sale de la ruta que eligió el código, nunca de la inteligencia artificial.'),
      h('div', { class: 'panel__cuerpo' }, reparto(resp, colores, tot, false, 'data-par'), leyenda(resp, colores, tot, 'data-par'))));
  }
  const sug = m.porId.sugerencias;
  if (sug && !sug.vacia && (sug.filas || []).length) {
    const maxS = Math.max(...sug.filas.map((x) => x.valor));
    derecha.append(h('section', { class: 'panel panel--sugerencia' },
      cabezaPanel('De qué podrían tratarse los otros temas', null),
      h('div', { class: 'panel__cuerpo' },
        h('p', { class: 'chip-ia' }, 'Sugerencia de la IA, sin confirmar'),
        sug.nota ? h('p', { class: 'nota-t' }, sug.nota) : null,
        h('ul', { class: 'lista-barras' }, sug.filas.map((x) => h('li', {},
          h('span', {}, x.etiqueta), h('span', { class: 'num' }, num(x.valor)),
          h('span', { class: 'mini mini--ancha' }, h('i', { style: `width:${((x.valor / maxS) * 100).toFixed(1)}%;--c:#A9BDA8` }))))))));
  }
  return h('div', { class: 'rejilla rejilla--2' }, izquierda, derecha);
}

function vistaTerritorio(d, m) {
  const b = m.porId.por_municipio;
  const enlace = h('section', { class: 'panel cruce' },
    h('div', {},
      h('h2', {}, 'Crúzalo con las zonas calientes'),
      h('p', { class: 'nota-t' }, 'El mapa muestra, con datos oficiales de 2025, dónde hay más demanda de justicia y la ayuda queda más lejos. Úsalo junto a estas consultas para decidir dónde abrir una casa de justicia o llevar una jornada.')),
    botonT(nombreDepto(d) ? `Ver ${nombreDepto(d)} en el mapa` : 'Ver zonas calientes', 'flecha', () => verEnMapa((d.filtros || {}).departamento), 'secundario'));
  if (!b || !(b.filas || []).length) {
    return h('div', { class: 'rejilla' },
      estado('pin', d.filtros && d.filtros.municipio
        ? 'Estás viendo un solo municipio. Elige «Todos» en Municipio para compararlo con los demás.'
        : 'Todavía no hay casos en más de un municipio para comparar.'),
      enlace);
  }
  return h('div', { class: 'rejilla' },
    h('section', { class: 'panel' },
      cabezaPanel('Conflictos por municipio', null, 'Cada celda cuenta los casos de un conflicto en un municipio. Las vacías tienen menos de 10 casos o ninguno: se suman en «Otros (agrupados)».'),
      h('div', { class: 'panel__cuerpo' }, matriz(b.filas, m))),
    enlace);
}

function vistaRemisiones(d, m) {
  const total = m.total || 1;
  const prom = m.remitidos / total;
  const motivos = m.motivos;
  const colores = Object.fromEntries(motivos.map((x, i) => [x.etiqueta, AGRUPADO.test(x.etiqueta) ? COLOR_AGRUPADO : MOTIVOS_COLORES[i % MOTIVOS_COLORES.length]]));
  const hero = h('section', { class: 'panel remision' },
    h('div', { class: 'remision__cifra' },
      etiqueta('Remitidas a una persona', 'La app no adivina: cuando la ruta no es clara, manda a la persona con alguien que la oriente.'),
      h('p', { class: 'cifra' }, conUnidad(pct(prom))),
      h('p', { class: 'nota-t' }, `${num(m.remitidos)} de ${num(m.total)} consultas. Muestran dónde la oferta de justicia no es clara.`)),
    h('div', { class: 'remision__motivos' },
      h('h2', {}, 'Por qué se remite'),
      motivos.length ? reparto(motivos, colores, m.remitidos || 1, false, 'data-par') : null,
      motivos.length ? leyenda(motivos, colores, m.remitidos || 1, 'data-par') : h('p', { class: 'vacio-t' }, 'Sin datos.')));

  const filas = m.cats
    .filter((c) => !AGRUPADO.test(c.etiqueta) && m.remPorCat[c.etiqueta] !== undefined)
    .map((c) => ({ etiqueta: c.etiqueta, total: c.valor, rem: m.remPorCat[c.etiqueta], tasa: m.remPorCat[c.etiqueta] / c.valor }))
    .sort((a, b) => b.tasa - a.tasa);
  const tope = Math.max(prom, ...filas.map((x) => x.tasa)) || 1;
  const tasas = h('section', { class: 'panel' },
    cabezaPanel('Tasa de remisión por conflicto', null, `La línea marca el promedio (${pct(prom)}). Los conflictos con menos de 10 remisiones no aparecen.`),
    h('div', { class: 'panel__cuerpo' }, filas.length ? h('ol', { class: 'tasas' }, filas.map((x) => h('li', { 'data-cat': x.etiqueta },
      h('span', { class: 'tasas__nombre' }, h('i', { class: 'punto', style: `--c:${m.colores[x.etiqueta] || COLOR_AGRUPADO}` }), x.etiqueta),
      h('span', { class: 'tasas__pista' },
        h('i', { class: x.tasa > prom * 1.25 ? 'alta' : '', style: `width:${((x.tasa / tope) * 100).toFixed(1)}%` }),
        h('b', { style: `left:${((prom / tope) * 100).toFixed(1)}%` })),
      h('span', { class: 'num' }, pct(x.tasa)),
      h('span', { class: 'num tenue' }, `${num(x.rem)} de ${num(x.total)}`)))) : h('p', { class: 'vacio-t' }, 'Sin datos suficientes.')));
  return h('div', { class: 'rejilla' }, hero, tasas);
}

function vistaEntrar(d) {
  const usuarioC = campoT('Usuario', 'text', 'username');
  const claveC = campoT('Contraseña', 'password', 'current-password');
  const boton = h('button', { type: 'submit', class: 't-boton' }, 'Entrar');
  const form = h('form', { class: 'entrada__form', novalidate: true },
    h('h2', {}, 'Entrar al tablero'),
    h('p', { class: 'nota-t' }, 'Usa el usuario y la contraseña que te entregó el equipo de cercanIA.'),
    d.mensaje ? h('p', { class: 'entrada__aviso' }, ico('info'), d.mensaje) : null,
    usuarioC.nodo, claveC.nodo, boton,
    h('p', { class: 'entrada__registro' }, ico('candado'), 'Cada entrada queda registrada con la fecha y la región que consultas.'));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const u = usuarioC.entrada.value.trim();
    if (!u || !claveC.entrada.value) { (u ? claveC : usuarioC).entrada.focus(); return; }
    boton.setAttribute('aria-busy', 'true');
    boton.disabled = true;
    const acceso = { usuario: u, clave: claveC.entrada.value };
    claveC.entrada.value = '';
    ctx.enviar('portal.entrar', acceso).then((v) => {
      boton.removeAttribute('aria-busy');
      boton.disabled = false;
      // Lo último que se envió no debe ser la contraseña: se reemplaza enseguida.
      if (v && v.datos && v.datos.pantalla === 'panel') ctx.enviar('general.ir', { seccion: 'portal' });
      else claveC.entrada.focus();
    });
  });
  const items = [
    ['grafica', 'Cuántas consultas llegan y cómo cambian semana a semana.'],
    ['lista', 'Qué conflictos consultan más, por tipo y por municipio.'],
    ['persona', 'Cuántas terminan con una persona, y por qué.'],
    ['escudo', 'Nunca un grupo de menos de 10 casos: nadie puede ser reconocido.'],
  ];
  const lado = h('div', { class: 'entrada__lado' },
    h('h3', {}, 'Lo que vas a ver'),
    h('ul', {}, items.map(([i, t]) => h('li', {}, h('span', { class: 'entrada__ico' }, ico(i)), t))));
  return h('section', { class: 'panel entrada' }, form, lado);
}

/** Curvas de nivel alrededor de un pico: el mismo lenguaje de las zonas calientes. */
function curvas() {
  const svg = h('svg', { class: 'acceso-t__curvas', viewBox: '-300 -300 600 600', 'aria-hidden': 'true' });
  for (let k = 1; k <= 11; k++) {
    const r = 22 + k * 25;
    const pts = [];
    for (let i = 0; i <= 96; i++) {
      const a = (i / 96) * Math.PI * 2;
      const w = 1 + 0.07 * Math.sin(3 * a + k * 0.7) + 0.05 * Math.sin(5 * a - k * 0.4) + 0.03 * Math.cos(7 * a + k);
      pts.push(`${(Math.cos(a) * r * w * 1.12).toFixed(1)},${(Math.sin(a) * r * w).toFixed(1)}`);
    }
    svg.append(h('path', { d: `M${pts.join('L')}Z`, class: k <= 2 ? 'caliente' : null, style: `--i:${k}` }));
  }
  return svg;
}

function vistaAcceso(d) {
  const correoC = campoT('Correo', 'text', 'username');
  correoC.entrada.setAttribute('inputmode', 'email');
  correoC.entrada.setAttribute('placeholder', 'nombre@entidad.gov.co');
  const claveC = campoT('Contraseña', 'password', 'current-password');
  const boton = h('button', { type: 'submit', class: 't-boton' }, 'Entrar', ico('flecha'));
  const form = h('form', { class: 'acceso-t__form', novalidate: true },
    h('h2', {}, 'Entrar al portal'),
    h('p', { class: 'nota-t' }, 'Con el correo y la contraseña que te entregó el equipo de cercanIA.'),
    d.mensaje ? h('p', { class: 'entrada__aviso' }, ico('info'), d.mensaje) : null,
    correoC.nodo, claveC.nodo, boton);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const u = correoC.entrada.value.trim();
    if (!u || !claveC.entrada.value) { (u ? claveC : correoC).entrada.focus(); return; }
    boton.setAttribute('aria-busy', 'true');
    boton.disabled = true;
    const acceso = { usuario: u, clave: claveC.entrada.value };
    claveC.entrada.value = '';
    ctx.enviar('portal.entrar', acceso).then((v) => {
      boton.removeAttribute('aria-busy');
      boton.disabled = false;
      // Lo último que se envió no debe ser la contraseña: se reemplaza enseguida.
      if (v && v.datos && v.datos.pantalla === 'panel') ctx.enviar('general.ir', { seccion: 'portal' });
      else claveC.entrada.focus();
    });
  });

  let demo = null;
  if (d.demo) {
    const usar = h('button', { type: 'button', class: 't-boton t-boton--secundario' }, 'Entrar con esta cuenta');
    usar.addEventListener('click', () => {
      correoC.entrada.value = d.demo.correo;
      claveC.entrada.value = d.demo.clave;
      form.requestSubmit();
    });
    demo = h('div', { class: 'demo-t' },
      h('p', { class: 'demo-t__titulo' }, ico('persona'), 'Cuenta de demostración'),
      h('dl', {},
        h('div', {}, h('dt', {}, 'Correo'), h('dd', { class: 'num' }, d.demo.correo)),
        h('div', {}, h('dt', {}, 'Contraseña'), h('dd', { class: 'num' }, d.demo.clave))),
      h('p', { class: 'nota-t' }, 'Ve todo el país con los datos simulados de la demostración.'),
      usar);
  }

  const lado = h('section', { class: 'acceso-t__lado' },
    curvas(),
    h('a', { class: 'acceso-t__marca', href: '/', target: '_top', 'aria-label': 'cercanIA, ir al inicio' },
      h('span', { class: 'acceso-t__logo' }, h('img', { src: 'img/marca.png', alt: '', width: 380, height: 380 })),
      h('span', {}, h('b', {}, 'Portal de entidades'), h('small', {}, 'cercanIA'))),
    h('div', { class: 'acceso-t__texto' },
      h('h1', {}, 'Qué consulta la gente y dónde la justicia queda lejos.'),
      h('p', {}, 'Un tablero para alcaldías, gobernaciones y entidades de justicia: decidan dónde abrir una casa de justicia o llevar una jornada.')),
    h('dl', { class: 'acceso-t__datos' },
      h('div', {}, h('dd', { class: 'num' }, '1.120'), h('dt', {}, 'municipios con datos oficiales de 2025')),
      h('div', {}, h('dd', { class: 'num' }, '10'), h('dt', {}, 'casos mínimo por grupo: nadie puede ser reconocido')),
      h('div', {}, h('dd', { class: 'num' }, '0'), h('dt', {}, 'relatos, nombres o teléfonos en estas estadísticas'))));

  return [lado, h('section', { class: 'acceso-t__derecha' }, h('div', { class: 'acceso-t__caja' }, form, demo))];
}

function vistaGuia() {
  const items = [
    ['escudo', 'Solo datos anónimos', 'Cada consulta que acepta estadísticas guarda el tipo de problema, el municipio y si se remitió a una persona. Nunca el relato, el nombre ni el teléfono.'],
    ['persona', 'Mínimo 10 casos', 'Si un grupo tiene menos de 10 casos se junta con otros y aparece como «Otros (agrupados)». Así nadie puede ser reconocido.'],
    ['flecha', 'Remitidas a una persona', 'Cuando no hay una categoría clara, faltan datos, hay varias autoridades posibles o la revisión automática no aprueba la explicación, la app no adivina: remite a una persona.'],
    ['calendario', 'Semanas y meses', 'La tendencia va por semana. Si alguna semana no llega a 10 casos, se muestra por mes. El último periodo puede estar incompleto.'],
    ['mapa', 'Zonas calientes', 'Un índice de 0 a 100 por municipio que mezcla demanda de justicia, distancia a la ayuda legal gratuita y hogares sin internet, con datos oficiales de 2025.'],
    ['alerta', 'Datos simulados', 'Mientras el tablero tenga datos de prueba para la demostración, lo avisa arriba y en la barra lateral.'],
  ];
  return h('section', { class: 'panel guia' }, items.map(([i, t, x]) => h('article', {},
    h('span', { class: 'entrada__ico' }, ico(i)), h('h2', {}, t), h('p', {}, x))));
}

// ---------- Piezas ----------
function cabezaPanel(texto, derecha, nota) {
  return h('div', { class: 'panel__cabeza' },
    h('div', {}, h('h2', {}, texto), nota ? h('p', { class: 'nota-t' }, nota) : null),
    derecha ? h('span', { class: 'panel__meta' }, derecha) : null);
}

function etiqueta(texto, ayuda) {
  return h('p', { class: 'etq' }, texto, ayuda ? h('span', { class: 'etq__ayuda', tabindex: '0', role: 'img', 'data-globo': ayuda, 'aria-label': ayuda }, ico('info')) : null);
}

/** «14 %» en letra monoespaciada deja un hueco: el signo va aparte y más pequeño. */
function conUnidad(texto) {
  const [, n, unidad] = String(texto).match(/^(.*?)\s*(%)$/) || [null, texto, ''];
  return h('span', {}, n, unidad ? h('small', { class: 'unidad' }, unidad) : null);
}

function stat(titulo, valor, nota) {
  return h('div', {}, h('dt', {}, titulo), h('dd', {}, valor, nota ? h('small', {}, nota) : null));
}

function estado(nombreIcono, texto, accion, alHacer) {
  return h('section', { class: 'panel estado' }, h('span', { class: 'entrada__ico' }, ico(nombreIcono)), h('p', {}, texto),
    accion ? botonT(accion, 'flecha', alHacer, 'secundario') : null);
}

function botonT(texto, nombreIcono, alHacer, tipo = '') {
  const b = h('button', { type: 'button', class: `t-boton${tipo ? ` t-boton--${tipo}` : ''}` }, texto, nombreIcono ? ico(nombreIcono) : null);
  b.addEventListener('click', alHacer);
  return b;
}

let nCampo = 0;
function campoT(texto, tipo, auto) {
  const id = `campo-t-${++nCampo}`;
  const entrada = h('input', { id, type: tipo, autocomplete: auto, maxlength: tipo === 'password' ? '200' : '80', spellcheck: 'false', autocapitalize: 'off' });
  return { entrada, nodo: h('div', { class: 't-campo' }, h('label', { for: id }, texto), entrada) };
}

function reparto(filas, colores, total, conEtiquetas = true, attr = 'data-cat') {
  const barra = h('div', { class: 'reparto', role: 'img', 'aria-label': filas.map((x) => `${x.etiqueta}: ${pct(x.valor / total)}`).join(', ') });
  filas.forEach((x, i) => {
    const parte = x.valor / total;
    barra.append(h('div', {
      class: 'reparto__seg', [attr]: x.etiqueta,
      'data-globo': `${x.etiqueta}: ${num(x.valor)} casos, ${pct(parte)}`,
      style: `flex-grow:${x.valor};--c:${colores[x.etiqueta] || COLOR_AGRUPADO};--i:${i}`,
    }, h('span', { class: 'reparto__barra' }),
    conEtiquetas && parte >= 0.07 ? h('span', { class: 'reparto__etq' }, x.etiqueta, h('small', {}, pct(parte))) : null));
  });
  return barra;
}

function leyenda(filas, colores, total, attr = 'data-cat') {
  return h('ul', { class: 'leyenda' }, filas.map((x) => h('li', { [attr]: x.etiqueta },
    h('i', { class: 'punto', style: `--c:${colores[x.etiqueta] || COLOR_AGRUPADO}` }),
    h('span', {}, x.etiqueta), h('span', { class: 'num' }, num(x.valor)), h('span', { class: 'num tenue' }, pct(x.valor / total)))));
}

function tablaConflictos(m) {
  const prom = m.remitidos / (m.total || 1);
  const filas = m.cats.map((c) => {
    const rem = m.remPorCat[c.etiqueta];
    return { nombre: c.etiqueta, casos: c.valor, parte: c.valor / (m.total || 1), rem: rem ?? null, tasa: rem !== undefined ? rem / c.valor : null };
  });
  const maxParte = Math.max(...filas.map((x) => x.parte), 0.0001);
  const columnas = [['nombre', 'Conflicto', false], ['casos', 'Casos', true], ['parte', 'Participación', true], ['rem', 'Remitidas', true], ['tasa', 'Tasa de remisión', true]];
  const cuerpo = h('tbody');
  const cabeza = h('tr');
  const pintarFilas = () => {
    const ord = [...filas].sort((a, b) => {
      const x = a[orden.col], y = b[orden.col];
      if (x === null) return 1;
      if (y === null) return -1;
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * orden.dir;
    });
    cuerpo.replaceChildren(...ord.map((x) => h('tr', { 'data-cat': x.nombre },
      h('td', {}, h('span', { class: 'celda-nombre' }, h('i', { class: 'punto', style: `--c:${m.colores[x.nombre] || COLOR_AGRUPADO}` }), x.nombre)),
      h('td', { class: 'num' }, num(x.casos)),
      h('td', { class: 'num' }, h('span', { class: 'mini' }, h('i', { style: `width:${((x.parte / maxParte) * 100).toFixed(1)}%;--c:${m.colores[x.nombre] || COLOR_AGRUPADO}` })), h('span', { class: 'ancho-fijo' }, pct(x.parte))),
      h('td', { class: 'num' }, x.rem === null ? h('span', { class: 'tenue', 'data-globo': 'Menos de 10: se suman en «Otros (agrupados)»' }, '—') : num(x.rem)),
      h('td', { class: 'num' }, x.tasa === null ? h('span', { class: 'tenue' }, '—')
        : h('span', { class: `tasa${x.tasa > prom * 1.25 ? ' tasa--alta' : ''}` }, pct(x.tasa))))));
    cabeza.replaceChildren(...columnas.map(([id, texto, numerica]) => {
      const activa = orden.col === id;
      const b = h('button', { type: 'button' }, texto, ico(activa ? (orden.dir < 0 ? 'abajo' : 'arriba') : 'orden'));
      b.addEventListener('click', () => {
        orden = { col: id, dir: activa ? -orden.dir : (numerica ? -1 : 1) };
        pintarFilas();
      });
      return h('th', { scope: 'col', class: `${numerica ? 'num' : ''}${activa ? ' activa' : ''}`, 'aria-sort': activa ? (orden.dir < 0 ? 'descending' : 'ascending') : null }, b);
    }));
  };
  pintarFilas();
  return h('div', { class: 'tabla-marco' }, h('table', { class: 'tabla-t' }, h('thead', {}, cabeza), cuerpo));
}

function matriz(filas, m) {
  const muns = [];
  const celdas = {};
  const totales = {};
  for (const [mun, cat, n] of filas) {
    if (!celdas[mun]) { muns.push(mun); celdas[mun] = {}; totales[mun] = 0; }
    celdas[mun][cat] = n;
    totales[mun] += n;
  }
  const presentes = new Set(filas.map((x) => x[1]));
  const cats = [...m.cats.map((c) => c.etiqueta).filter((c) => presentes.has(c)),
    ...[...presentes].filter((c) => c !== 'Todos' && !m.cats.some((x) => x.etiqueta === c))];
  const max = Math.max(1, ...filas.filter((x) => x[1] !== 'Todos').map((x) => x[2]));
  const tabla = h('table', { class: 'matriz' },
    h('thead', {}, h('tr', {}, h('th', { scope: 'col', class: 'matriz__esquina' }, 'Municipio'),
      cats.map((c) => h('th', { scope: 'col', 'data-cat': c }, h('i', { class: 'punto', style: `--c:${m.colores[c] || COLOR_AGRUPADO}` }), h('span', {}, c))),
      h('th', { scope: 'col', class: 'num' }, 'Total'))),
    h('tbody', {}, muns.map((mun) => h('tr', {},
      h('th', { scope: 'row' }, AGRUPADO.test(mun) ? 'Otros municipios (agrupados)' : mun),
      cats.map((c) => {
        const n = celdas[mun][c];
        if (n === undefined) return h('td', { class: 'matriz__vacia', 'data-cat': c }, h('span', { 'aria-label': 'menos de 10 o ninguno' }, '·'));
        const t = n / max;
        return h('td', { 'data-cat': c, style: `background:${calor(t)};color:${t > 0.6 ? '#FFFDF8' : '#1F2620'}`, 'data-globo': `${mun}, ${c}: ${num(n)} casos` }, num(n));
      }),
      h('td', { class: 'num matriz__total' }, num(totales[mun]))))));
  return h('div', {}, h('div', { class: 'tabla-marco' }, tabla), h('div', { class: 'escala', 'aria-hidden': 'true' },
    h('span', {}, 'Menos casos'), h('i'), h('span', {}, 'Más casos')));
}

const RAMPA = [[0, [232, 238, 228]], [0.35, [236, 220, 201]], [0.7, [214, 146, 110]], [1, [162, 78, 46]]];
function calor(t) {
  const x = Math.max(0, Math.min(1, t));
  for (let i = 1; i < RAMPA.length; i++) {
    const [t1, c1] = RAMPA[i];
    const [t0, c0] = RAMPA[i - 1];
    if (x <= t1) {
      const k = (x - t0) / (t1 - t0);
      return `rgb(${c0.map((v, j) => Math.round(v + (c1[j] - v) * k)).join(',')})`;
    }
  }
  return 'rgb(162,78,46)';
}

// ---------- Gráfica de tendencia ----------
let nGrafica = 0;
function grafLinea(p, P) {
  const caja = h('div', { class: 'grafica' });
  const tabla = h('table', { class: 'solo-lector' }, h('caption', {}, 'Casos por periodo'),
    h('tbody', {}, p.map((x) => h('tr', {}, h('th', { scope: 'row' }, larga(x.fecha)), h('td', {}, num(x.valor))))));
  const conAnimacion = animar && !reducido;
  let dibujos = 0;
  const id = `gl${++nGrafica}`;
  const dibujar = () => {
    const W = caja.clientWidth;
    const H = caja.clientHeight;
    if (!W || !H) return;
    const iz = 54, de = 30, ar = 20, ab = 40;
    const max = Math.max(...p.map((x) => x.valor), 1);
    const tope = redondo(max * 1.08);
    const paso = p.length > 1 ? (W - iz - de) / (p.length - 1) : 0;
    const X = (i) => (p.length > 1 ? iz + i * paso : (iz + W - de) / 2);
    const Y = (v) => ar + (1 - v / tope) * (H - ar - ab);
    const pts = p.map((x, i) => [X(i), Y(x.valor)]);
    const segs = segmentos(pts);
    const n = pts.length;
    const nueva = conAnimacion && !dibujos;
    const svg = h('svg', { class: 'linea-t', width: W, height: H, viewBox: `0 0 ${W} ${H}`, 'aria-hidden': 'true' });
    svg.innerHTML = `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#075638" stop-opacity=".2"/><stop offset=".75" stop-color="#075638" stop-opacity=".03"/><stop offset="1" stop-color="#075638" stop-opacity="0"/></linearGradient></defs>`;
    for (const t of [0, 0.5, 1]) {
      const y = Y(tope * t);
      svg.append(h('line', { x1: iz, x2: W - de, y1: y, y2: y, class: 'linea-t__guia' }),
        h('text', { x: iz - 14, y: y + 4, 'text-anchor': 'end', class: 'linea-t__eje' }, num(tope * t)));
    }
    const inicio = `M${f(pts[0][0])} ${f(pts[0][1])}`;
    const cuerpo = n > 1 ? segs.slice(0, -1).join(' ') : '';
    svg.append(h('path', { d: `${inicio} ${segs.join(' ')} L${f(pts[n - 1][0])} ${H - ab} L${f(pts[0][0])} ${H - ab} Z`, fill: `url(#${id})`, class: `linea-t__area${nueva ? ' aparece' : ''}` }));
    svg.append(h('path', { d: `${inicio} ${cuerpo}`, class: `linea-t__trazo${nueva ? ' dibuja' : ''}`, pathLength: '1' }));
    if (n > 1) svg.append(h('path', { d: `M${f(pts[n - 2][0])} ${f(pts[n - 2][1])} ${segs[n - 2]}`, class: `linea-t__curso${nueva ? ' aparece' : ''}` }));
    const cada = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((W - iz - de) / 110))));
    p.forEach((x, i) => {
      if (i % cada === 0 || (i === n - 1 && (n - 1) % cada > cada / 2)) {
        svg.append(h('text', { x: X(i), y: H - 12, 'text-anchor': 'middle', class: 'linea-t__eje' }, corta(x.fecha)));
      }
    });
    // La semana en curso sigue sumando: un pulso suave lo dice sin palabras.
    svg.append(h('circle', { cx: pts[n - 1][0], cy: pts[n - 1][1], r: 4, class: 'linea-t__latido' }));
    svg.append(h('circle', { cx: pts[n - 1][0], cy: pts[n - 1][1], r: 4, class: `linea-t__fin${nueva ? ' aparece' : ''}` }));
    const guia = h('line', { class: 'linea-t__cursor', y1: ar - 6, y2: H - ab, x1: 0, x2: 0, visibility: 'hidden' });
    const punto = h('circle', { class: 'linea-t__punto', r: 5.5, cx: 0, cy: 0, visibility: 'hidden' });
    const capa = h('rect', { x: 0, y: 0, width: W, height: H, fill: 'transparent' });
    svg.append(guia, punto, capa);
    const mover = (clientX) => {
      const r = svg.getBoundingClientRect();
      const i = p.length > 1 ? Math.max(0, Math.min(n - 1, Math.round((clientX - r.left - iz) / paso))) : 0;
      guia.setAttribute('x1', X(i)); guia.setAttribute('x2', X(i)); guia.setAttribute('visibility', 'visible');
      punto.setAttribute('cx', X(i)); punto.setAttribute('cy', Y(p[i].valor)); punto.setAttribute('visibility', 'visible');
      mostrarGlobo(r.left + X(i), r.top + Y(p[i].valor),
        h('span', {}, `${P.del} ${larga(p[i].fecha)}${i === n - 1 && n > 1 ? `, ${P.incompleto}` : ''}`),
        h('b', {}, `${num(p[i].valor)} casos`));
    };
    capa.addEventListener('pointermove', (e) => mover(e.clientX));
    capa.addEventListener('pointerdown', (e) => mover(e.clientX));
    capa.addEventListener('pointerleave', () => { ocultarGlobo(); guia.setAttribute('visibility', 'hidden'); punto.setAttribute('visibility', 'hidden'); });
    caja.replaceChildren(svg);
    dibujos++;
  };
  new ResizeObserver(dibujar).observe(caja);
  return h('div', { class: 'grafica-marco' }, caja, tabla);
}

const f = (v) => v.toFixed(1);
function redondo(v) {
  const e = 10 ** Math.floor(Math.log10(v));
  const pasos = [1, 1.2, 1.4, 1.6, 1.8, 2, 2.5, 3, 3.5, 4, 5, 6, 7, 8, 9, 10];
  return pasos.find((s) => s * e >= v) * e;
}

/** Curva monótona: no inventa picos entre puntos. Un tramo «C …» por cada par de puntos. */
function segmentos(pts) {
  const n = pts.length;
  if (n < 2) return [];
  const dx = [], m = [], t = [];
  for (let i = 0; i < n - 1; i++) { dx[i] = pts[i + 1][0] - pts[i][0]; m[i] = (pts[i + 1][1] - pts[i][1]) / dx[i]; }
  t[0] = m[0]; t[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) t[i] = m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (m[i] === 0) { t[i] = 0; t[i + 1] = 0; continue; }
    const a = t[i] / m[i], b = t[i + 1] / m[i], s = a * a + b * b;
    if (s > 9) { const k = 3 / Math.sqrt(s); t[i] = k * a * m[i]; t[i + 1] = k * b * m[i]; }
  }
  const salida = [];
  for (let i = 0; i < n - 1; i++) {
    const k = dx[i] / 3;
    salida.push(`C${f(pts[i][0] + k)} ${f(pts[i][1] + t[i] * k)} ${f(pts[i + 1][0] - k)} ${f(pts[i + 1][1] - t[i + 1] * k)} ${f(pts[i + 1][0])} ${f(pts[i + 1][1])}`);
  }
  return salida;
}

function contar(nodo, fin) {
  const t0 = performance.now();
  const dur = 1100;
  const paso = (t) => {
    const k = Math.min(1, (t - t0) / dur);
    nodo.textContent = num(fin * (1 - (1 - k) ** 3));
    if (k < 1) requestAnimationFrame(paso);
  };
  nodo.textContent = num(0);
  requestAnimationFrame(paso);
}

// ---------- Globos y foco compartido ----------
function mostrarGlobo(x, y, ...hijos) {
  globo.replaceChildren(...hijos);
  globo.classList.toggle('abajo', y < 80);
  globo.style.left = '0px';
  const ancho = globo.offsetWidth || 160;
  globo.style.left = `${Math.max(ancho / 2 + 8, Math.min(window.innerWidth - ancho / 2 - 8, x))}px`;
  globo.style.top = `${y}px`;
  globo.classList.add('visible');
}
function ocultarGlobo() { globo.classList.remove('visible'); }

function activarGlobos() {
  const mostrar = (el) => {
    const r = el.getBoundingClientRect();
    mostrarGlobo(r.left + r.width / 2, r.top, h('span', {}, el.getAttribute('data-globo')));
  };
  raiz.addEventListener('pointerover', (e) => { const el = e.target.closest('[data-globo]'); if (el) mostrar(el); });
  raiz.addEventListener('pointerout', (e) => { const el = e.target.closest('[data-globo]'); if (el && !el.contains(e.relatedTarget)) ocultarGlobo(); });
  raiz.addEventListener('focusin', (e) => { const el = e.target.closest('[data-globo]'); if (el) mostrar(el); });
  raiz.addEventListener('focusout', ocultarGlobo);
  document.body.addEventListener('scroll', ocultarGlobo, { passive: true });
}

/** Al pasar sobre un conflicto, se resalta en todas las piezas de la vista (data-cat).
 *  Las piezas que no son conflictos (data-par) solo se resaltan dentro de su propio panel. */
function activarFoco() {
  let actual = null;
  const limpiar = () => {
    if (!actual) return;
    actual.ambito.classList.remove('con-foco-cat', 'con-foco-par');
    for (const el of actual.ambito.querySelectorAll('.en-foco')) el.classList.remove('en-foco');
    actual = null;
  };
  contenido.addEventListener('pointerover', (e) => {
    const el = e.target.closest('[data-cat],[data-par]');
    if (!el) { limpiar(); return; }
    const attr = el.hasAttribute('data-cat') ? 'data-cat' : 'data-par';
    const valor = el.getAttribute(attr);
    const ambito = attr === 'data-cat' ? contenido : (el.closest('.panel') || contenido);
    if (actual && actual.attr === attr && actual.valor === valor && actual.ambito === ambito) return;
    limpiar();
    actual = { attr, valor, ambito };
    ambito.classList.add(attr === 'data-cat' ? 'con-foco-cat' : 'con-foco-par');
    for (const x of ambito.querySelectorAll(`[${attr}]`)) x.classList.toggle('en-foco', x.getAttribute(attr) === valor);
  });
  contenido.addEventListener('pointerleave', limpiar);
}
