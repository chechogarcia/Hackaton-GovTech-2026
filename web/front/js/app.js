// El marco de la web nueva: barra de arriba, sección activa, avisos, audio y pie.
import { alRecibir, enviar } from './puente.js';
import * as ui from './ui.js';
import * as portal from './portal.js';

const MODULOS = { portal };
const PIES = {
  portal: ['Datos anónimos y agregados. Nunca mostramos nombres ni casos de personas.', 'cercanIA, Hackathon GovTech 2026'],
  orientacion: ['Esto es orientación, no asesoría jurídica.', '¿Estás en peligro? Llama al 123'],
};

const raiz = document.getElementById('app');
const nav = ui.h('nav', { class: 'secciones', 'aria-label': 'Secciones' });
const botonEscuchar = ui.h('button', { class: 'escuchar', type: 'button', 'aria-pressed': 'false' }, ui.onda(), ui.h('span', {}, 'Escuchar esta pantalla'));
const barra = ui.h('header', { class: 'barra' },
  ui.h('div', { class: 'contenedor barra__fila' },
    ui.h('a', { class: 'marca', href: '/', target: '_top', 'aria-label': 'cercanIA, inicio' },
      ui.h('img', { src: 'img/marca.png', alt: 'cercanIA', width: 380, height: 380 })),
    nav,
    ui.h('div', { class: 'barra__fin' }, botonEscuchar)));
const principal = ui.h('main', { id: 'principal', tabindex: '-1' }, ui.h('div', { class: 'contenedor', id: 'seccion' }));
const pieTexto = ui.h('div', { class: 'contenedor' });
const pie = ui.h('footer', { class: 'pie' }, pieTexto);
raiz.append(barra, principal, pie, ui.h('div', { class: 'avisos', 'aria-live': 'polite' }));

document.body.addEventListener('scroll', () => barra.classList.toggle('con-borde', document.body.scrollTop > 8), { passive: true });

// El marco de Streamlit bloquea los enlaces que salen de la pieza: se lo pedimos al servidor.
document.addEventListener('click', (e) => {
  const a = e.target.closest && e.target.closest('a[target="_top"][href="/"]');
  if (!a) return;
  e.preventDefault();
  enviar('general.inicio');
});

// ---------- Escuchar esta pantalla ----------
let reproductor = null;
let ultimoAudio = 0;
const oyentesEscuchar = new Set();
let escuchando = false;
function marcarEscuchar(activo) {
  escuchando = activo;
  botonEscuchar.setAttribute('aria-pressed', String(activo));
  oyentesEscuchar.forEach((f) => f(activo));
}
// Los módulos a pantalla completa ponen su propio botón y usan este.
const escuchar = { alternar: () => botonEscuchar.click(), alCambiar: (f) => oyentesEscuchar.add(f) };
function detener() {
  if (reproductor) { reproductor.pause(); reproductor = null; }
  marcarEscuchar(false);
}
botonEscuchar.addEventListener('click', () => {
  // Un segundo toque detiene, también mientras el audio todavía viene en camino.
  if (escuchando) { detener(); return; }
  const zona = document.querySelector('[data-leer]') || principal;
  const texto = zona.innerText.replace(/\s+/g, ' ').trim().slice(0, 2500);
  if (!texto) return;
  marcarEscuchar(true);
  enviar('general.leer', { texto }).then((v) => { if (!v || !v.audio) detener(); });
});
function reproducir(audio) {
  if (!audio || audio.id === ultimoAudio) return;
  ultimoAudio = audio.id;
  if (!escuchando) return;
  detener();
  reproductor = new Audio(`data:audio/mpeg;base64,${audio.mp3}`);
  marcarEscuchar(true);
  reproductor.addEventListener('ended', detener);
  reproductor.play().catch(detener);
}

// ---------- Secciones ----------
let navClave = '';
function pintarNav(vista) {
  const clave = `${vista.seccion}`;
  if (clave === navClave) return;
  navClave = clave;
  nav.replaceChildren(...Object.entries(vista.secciones).map(([id, s]) => {
    const actual = id === vista.seccion;
    const a = ui.h('a', { href: s.url || '#', target: s.url ? '_top' : null, 'aria-current': actual ? 'page' : null }, s.titulo);
    if (!s.url) a.addEventListener('click', (e) => { e.preventDefault(); if (!actual) enviar('general.ir', { seccion: id }); });
    return a;
  }));
  const [izq, der] = PIES[vista.seccion] || PIES.orientacion;
  pieTexto.replaceChildren(ui.h('span', {}, izq), ui.h('span', {}, der));
}

const contenedor = document.getElementById('seccion');
alRecibir((vista) => {
  pintarNav(vista);
  reproducir(vista.audio);
  if (vista.aviso) ui.avisar(vista.aviso.texto, vista.aviso.tipo);
  const modulo = MODULOS[vista.seccion];
  document.body.classList.toggle('app-completa', !!(modulo && modulo.pantallaCompleta));
  if (modulo) modulo.render(vista.datos || {}, contenedor, { enviar, ui, vista, escuchar });
});
