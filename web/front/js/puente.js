// Conversación con el servidor (Streamlit, invisible). Ver web/DISENO.md.
// Nunca se escribe en la consola nada que haya escrito la persona.

let ultima = null;
let pendiente = null;
let n = Date.now();
const oyentes = [];

function alPadre(tipo, extra = {}) {
  window.parent.postMessage({ isStreamlitMessage: true, type: `streamlit:${tipo}`, ...extra }, '*');
}

window.addEventListener('message', (evento) => {
  if (evento.source !== window.parent) return;
  const datos = evento.data;
  if (!datos || datos.type !== 'streamlit:render') return;
  const vista = datos.args && datos.args.vista;
  if (!vista || (ultima && vista.rev <= ultima.rev)) return;
  ultima = vista;
  if (pendiente && vista.respuesta_a === pendiente.n) terminar(vista);
  for (const fn of oyentes) fn(vista);
});

function terminar(vista) {
  const p = pendiente;
  pendiente = null;
  document.documentElement.classList.remove('ocupado');
  p.resolver(vista);
}

alPadre('componentReady', { apiVersion: 1 });
alPadre('setFrameHeight', { height: 720 });

/** Llama a `fn` con cada vista nueva (y con la última, si ya llegó). */
export function alRecibir(fn) {
  oyentes.push(fn);
  if (ultima) fn(ultima);
}

/** Manda una acción. Mientras espera, la interfaz no acepta otra. */
export function enviar(accion, datos = {}) {
  if (pendiente) return pendiente.promesa;
  n += 1;
  const mio = n;
  document.documentElement.classList.add('ocupado');
  let resolver;
  const promesa = new Promise((r) => { resolver = r; });
  pendiente = { n: mio, resolver, promesa };
  alPadre('setComponentValue', { value: { n: mio, accion, datos }, dataType: 'json' });
  // Si el servidor no contesta, la interfaz no queda bloqueada para siempre.
  setTimeout(() => { if (pendiente && pendiente.n === mio) terminar(ultima); }, 90000);
  return promesa;
}

export const ocupado = () => pendiente !== null;
export const vistaActual = () => ultima;
