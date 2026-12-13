// Portal de entidades: el mapa de zonas calientes (datos oficiales, sin entrar) y las
// consultas que llegan a cercanIA (solo funcionarios, nunca grupos de menos de 10 casos).
import { h, icono, titular, boton, campo, pantalla, miles } from './ui.js';

let esqueleto = null;
let pestana = 'zonas';
let panelConsultas = null;
let paneles = {};
let pestanas = {};

function construirEsqueleto(contenedor) {
  const cabeza = h('div', { class: 'portal__texto' },
    titular('Portal de entidades', { conTrazo: true, clase: 'titular titular--medio' }),
    h('p', { class: 'apoyo' },
      'Dónde la justicia queda lejos y qué problemas llegan a cercanIA. Para decidir dónde abrir una casa de justicia, reforzar un juzgado o llevar una jornada de atención.'));

  const segmento = h('div', { class: 'segmento', role: 'tablist', 'aria-label': 'Qué quieres ver' });
  for (const [id, texto] of [['zonas', 'Zonas calientes'], ['consultas', 'Consultas en cercanIA']]) {
    const b = h('button', { type: 'button', role: 'tab', id: `pestana-${id}`, 'aria-controls': `panel-${id}` }, texto);
    b.addEventListener('click', () => elegir(id));
    pestanas[id] = b;
    segmento.append(b);
  }

  const marco = h('div', { class: 'mapa-marco' },
    h('iframe', { src: 'mapa/index.html?embebido', title: 'Mapa de zonas calientes de justicia en Colombia', loading: 'eager' }));
  paneles.zonas = h('section', { class: 'portal__panel', id: 'panel-zonas', role: 'tabpanel', 'aria-labelledby': 'pestana-zonas' },
    marco,
    h('p', { class: 'nota portal__fuente' },
      'Datos oficiales de 2025: juzgados, casas de justicia, demanda y distancia a ayuda legal gratuita. Toca un departamento para ver sus municipios y la ficha de cada uno.'));

  panelConsultas = h('div', { class: 'consultas' });
  paneles.consultas = h('section', { class: 'portal__panel', id: 'panel-consultas', role: 'tabpanel', 'aria-labelledby': 'pestana-consultas', 'data-leer': '' }, panelConsultas);

  esqueleto = h('div', { class: 'portal' }, h('div', { class: 'portal__cabeza' }, cabeza, h('div', { class: 'portal__pestanas' }, segmento)), paneles.zonas, paneles.consultas);
  contenedor.replaceChildren(esqueleto);
  elegir(pestana);
}

function elegir(id) {
  pestana = id;
  for (const [clave, b] of Object.entries(pestanas)) {
    b.setAttribute('aria-selected', String(clave === id));
    b.tabIndex = clave === id ? 0 : -1;
    paneles[clave].hidden = clave !== id;
  }
  paneles.zonas.toggleAttribute('data-leer', id === 'zonas');
}

export function render(datos, contenedor, ctx) {
  if (!esqueleto || !contenedor.contains(esqueleto)) construirEsqueleto(contenedor);
  const clave = `${datos.pantalla}:${JSON.stringify(datos)}`;
  pantalla(panelConsultas, clave, () => {
    switch (datos.pantalla) {
      case 'panel': return vistaPanel(datos, ctx);
      case 'acceso': return vistaAcceso(datos, ctx);
      case 'error_base': return franjaSola(datos.mensaje || 'No pudimos conectarnos a la base de datos. Intenta de nuevo en unos minutos.', 'alerta');
      default: return franjaSola('Las consultas no están disponibles en este momento. El mapa de zonas calientes sí lo está.', 'info');
    }
  });
}

function franjaSola(texto, tipo) {
  return h('div', { class: 'pila' }, h('div', { class: `franja${tipo === 'alerta' ? ' franja--alerta' : ''}` }, icono(tipo === 'alerta' ? 'alerta' : 'info'), h('p', { class: 'franja__texto' }, texto)));
}

// ---------- Entrar ----------
function vistaAcceso(datos, { enviar }) {
  const usuario = campo({ etiqueta: 'Usuario', autocompletar: 'username', max: 80 });
  const clave = campo({ etiqueta: 'Contraseña', tipo: 'password', autocompletar: 'current-password', max: 200 });
  const entrar = boton({ texto: 'Entrar', tipoHtml: 'submit', ancho: true });
  const formulario = h('form', { class: 'acceso__formulario', novalidate: true },
    h('h2', { class: 'subtitulo', tabindex: '-1' }, 'Entrar al portal'),
    h('p', { class: 'nota' }, 'Solo para funcionarios autorizados. Si necesitas acceso, habla con el equipo de cercanIA.'),
    datos.mensaje ? h('div', { class: 'franja' }, icono('info'), h('p', { class: 'franja__texto' }, datos.mensaje)) : null,
    usuario.nodo, clave.nodo, entrar);
  formulario.addEventListener('submit', (e) => {
    e.preventDefault();
    const u = usuario.entrada.value.trim();
    if (!u || !clave.entrada.value) { (u ? clave : usuario).entrada.focus(); return; }
    entrar.setAttribute('aria-busy', 'true');
    const datosAcceso = { usuario: u, clave: clave.entrada.value };
    clave.entrada.value = '';
    enviar('portal.entrar', datosAcceso).then((v) => {
      entrar.removeAttribute('aria-busy');
      // Reemplaza lo último que se envió para que la contraseña no quede guardada en la sesión.
      if (v && v.datos && v.datos.pantalla === 'panel') enviar('general.ir', { seccion: 'portal' });
      else clave.entrada.focus();
    });
  });

  const explicacion = h('aside', { class: 'tarjeta tarjeta--principal acceso__lado' },
    h('h2', { class: 'subtitulo' }, 'Para entidades públicas'),
    h('p', {}, 'Ayudan a ver dónde falta atención y a planear mejor: qué problemas consultan más, cuántas consultas terminan con una persona y por qué, y cómo cambian semana a semana.'),
    h('p', {}, 'Si en un lugar hay menos de 10 casos, no mostramos el dato para proteger a las personas.'),
    h('div', { class: 'acceso__candado' }, icono('candado'), h('span', {}, 'Cada entrada queda registrada.')));

  return h('div', { class: 'acceso' }, h('div', { class: 'tarjeta acceso__tarjeta' }, formulario), explicacion);
}

// ---------- Panel ----------
function vistaPanel(datos, { enviar }) {
  const f = datos.funcionario || {};
  const cabeza = h('div', { class: 'panel__cabeza' },
    h('div', {},
      h('h2', { class: 'subtitulo', tabindex: '-1' }, `Hola, ${f.nombre || ''}`),
      h('p', { class: 'nota' }, `${f.entidad || ''}. Ves los datos de ${f.region === 'Nacional' ? 'todo el país' : f.region}.`)),
    boton({ texto: 'Salir', tipo: 'suave', icono: 'salir', onClick: () => enviar('portal.salir') }));

  const partes = [cabeza];
  if (datos.simulados) {
    partes.push(h('div', { class: 'franja franja--alerta' }, icono('alerta'),
      h('p', { class: 'franja__texto' }, h('strong', {}, 'Datos simulados para la demostración. '), 'No describen casos reales.')));
  }
  partes.push(filtros(datos.filtros || {}, enviar));

  if (!datos.suficientes) {
    partes.push(h('div', { class: 'franja' }, icono('info'),
      h('p', { class: 'franja__texto' }, `Todavía no hay suficientes casos para mostrar (mínimo ${datos.minimo || 10}).`)));
    return h('div', { class: 'panel' }, partes);
  }

  partes.push(h('div', { class: 'cifras' }, (datos.cifras || []).map((c, i) =>
    h('div', { class: `tarjeta cifra${i === 0 ? ' cifra--principal' : ''}` },
      h('p', { class: 'cifra-grande' }, c.valor),
      h('p', { class: 'cifra__titulo' }, c.titulo),
      c.nota ? h('p', { class: 'nota' }, c.nota) : null))));

  partes.push(h('div', { class: 'bloques' }, acomodar(datos.bloques || []).map(([b, ancho]) => bloque(b, ancho))));
  if (datos.pie) partes.push(h('p', { class: 'nota panel__pie' }, datos.pie));
  return h('div', { class: 'panel' }, partes);
}

function filtros(fl, enviar) {
  const cambiar = (departamento, municipio) => enviar('portal.filtrar', { departamento, municipio });
  let depto;
  if (fl.departamentos) {
    depto = campo({ etiqueta: 'Departamento', valor: fl.departamento || '', opciones: [{ valor: '', nombre: 'Todo el país' }, ...fl.departamentos] });
    depto.entrada.addEventListener('change', () => cambiar(depto.entrada.value || null, null));
  } else {
    depto = campo({ etiqueta: 'Departamento', valor: fl.departamento_fijo || '' });
    depto.entrada.readOnly = true;
  }
  const mpio = campo({ etiqueta: 'Municipio', valor: fl.municipio || '', opciones: [{ valor: '', nombre: 'Todos los municipios' }, ...(fl.municipios || [])] });
  mpio.entrada.addEventListener('change', () => cambiar(fl.departamentos ? (depto.entrada.value || null) : (fl.departamento || null), mpio.entrada.value || null));
  return h('div', { class: 'filtros' }, depto.nodo, mpio.nodo);
}

// Las tarjetas de barras van de a dos; si una queda sin pareja, ocupa todo el ancho.
function acomodar(bloques) {
  const esAncho = (b) => b.tipo !== 'barras';
  const resto = [...bloques], salida = [];
  while (resto.length) {
    const b = resto.shift();
    if (esAncho(b)) { salida.push([b, true]); continue; }
    const i = resto.findIndex((o) => !esAncho(o));
    if (i === -1) { salida.push([b, true]); continue; }
    salida.push([b, false], [resto.splice(i, 1)[0], false]);
  }
  return salida;
}

function bloque(b, ancho) {
  if (b.tipo === 'linea') return tarjetaBloque(b, 'bloque--ancho', linea(b.puntos || []), b.puntos && b.puntos.length ? tablaDe(['Desde', 'Casos'], b.puntos.map((p) => [p.fecha, p.valor])) : null);
  if (b.tipo === 'barras') return tarjetaBloque(b, `${b.tono === 'sugerencia' ? 'bloque--sugerencia' : ''}${ancho ? ' bloque--ancho' : ''}`, barras(b.filas || [], b.tono), (b.filas || []).length ? tablaDe([b.columna || 'Grupo', 'Casos'], b.filas.map((f) => [f.etiqueta, f.valor])) : null);
  if (b.tipo === 'tabla') {
    const filas = b.filas || [];
    const tabla = tablaDe(b.columnas || [], filas);
    const cuerpo = filas.length > 8
      ? h('div', {}, tablaDe(b.columnas || [], filas.slice(0, 8)), h('details', { class: 'ver-tabla' }, h('summary', {}, `Ver las ${filas.length} filas`), tabla))
      : tabla;
    return tarjetaBloque(b, 'bloque--ancho', cuerpo, null);
  }
  return null;
}

function tarjetaBloque(b, clase, cuerpo, tablaAlterna) {
  return h('article', { class: `tarjeta bloque ${clase}` },
    h('h3', { class: 'bloque__titulo' }, b.titulo),
    b.nota ? h('p', { class: 'nota' }, b.nota) : null,
    b.vacia ? h('p', { class: 'bloque__vacio' }, b.vacia) : cuerpo,
    tablaAlterna ? h('details', { class: 'ver-tabla' }, h('summary', {}, 'Ver como tabla'), tablaAlterna) : null);
}

function barras(filas, tono) {
  const max = Math.max(1, ...filas.map((f) => f.valor));
  return h('ol', { class: `barras${tono === 'sugerencia' ? ' barras--sugerencia' : ''}` }, filas.map((f, i) =>
    h('li', {},
      h('span', { class: 'barras__etq' }, f.etiqueta),
      h('span', { class: 'barras__val' }, miles(f.valor)),
      h('span', { class: 'barras__pista', 'aria-hidden': 'true' },
        h('i', { style: { '--v': (f.valor / max).toFixed(4), animationDelay: `${0.05 * i}s` } })))));
}

function linea(puntos) {
  if (!puntos.length) return null;
  const W = 720, H = 220, M = { i: 40, d: 12, a: 14, b: 30 };
  const max = Math.max(...puntos.map((p) => p.valor)) * 1.12 || 1;
  const x = (i) => M.i + (puntos.length === 1 ? (W - M.i - M.d) / 2 : (i * (W - M.i - M.d)) / (puntos.length - 1));
  const y = (v) => H - M.b - (v / max) * (H - M.a - M.b);
  const d = puntos.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p.valor).toFixed(1)}`).join(' ');
  const area = `${d} L${x(puntos.length - 1).toFixed(1)} ${H - M.b} L${x(0).toFixed(1)} ${H - M.b} Z`;
  const svg = h('svg', { viewBox: `0 0 ${W} ${H}`, class: 'linea', role: 'img', 'aria-label': `Casos por periodo, de ${puntos[0].fecha} a ${puntos[puntos.length - 1].fecha}` });
  for (const t of [0, 0.5, 1]) {
    const v = Math.round((max / 1.12) * t);
    svg.append(h('line', { x1: M.i, x2: W - M.d, y1: y(v), y2: y(v), class: 'linea__guia' }),
      h('text', { x: M.i - 8, y: y(v) + 4, 'text-anchor': 'end', class: 'linea__eje' }, miles(v)));
  }
  svg.append(h('path', { d: area, class: 'linea__area' }), h('path', { d, class: 'linea__trazo', pathLength: '1' }));
  const paso = Math.max(1, Math.ceil(puntos.length / 6));
  puntos.forEach((p, i) => {
    const punto = h('circle', { cx: x(i), cy: y(p.valor), r: 4.5, class: 'linea__punto' });
    punto.append(h('title', {}, `${p.fecha}: ${miles(p.valor)} casos`));
    svg.append(punto);
    if (i % paso === 0 || i === puntos.length - 1) svg.append(h('text', { x: x(i), y: H - 8, 'text-anchor': 'middle', class: 'linea__eje' }, p.etiqueta));
  });
  return svg;
}

function tablaDe(columnas, filas) {
  return h('div', { class: 'tabla-marco' }, h('table', { class: 'tabla' },
    h('thead', {}, h('tr', {}, columnas.map((c, i) => h('th', { scope: 'col', class: i === columnas.length - 1 ? 'num' : null }, c)))),
    h('tbody', {}, filas.map((fila) => h('tr', {}, fila.map((celda, i) =>
      h('td', { class: typeof celda === 'number' ? 'num' : null }, typeof celda === 'number' ? miles(celda) : celda)))))));
}
