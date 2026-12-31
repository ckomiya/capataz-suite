import { crearPerla } from './perla.js';

const CADA_MS = 30000;
const perla = crearPerla();
let ultima = -Infinity, turno;

async function consultar() {
  ultima = performance.now();
  try {
    const r = await fetch('estado.json', { cache: 'no-store', signal: AbortSignal.timeout(10000) });
    if (r.ok) perla.recibir(await r.json());
  } catch { /* se queda con el último resumen */ }
  programar();
}
// Con la pestaña oculta no consulta; al volver, lo hace en cuanto se cumplen los 30 segundos desde la última vez.
function programar() {
  clearTimeout(turno);
  if (!document.hidden) turno = setTimeout(consultar, Math.max(0, ultima + CADA_MS - performance.now()));
}
document.addEventListener('visibilitychange', programar);
programar();
