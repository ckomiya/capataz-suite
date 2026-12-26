import { crearPerla } from './perla.js';

const CADA_MS = 30000;
const perla = crearPerla();

async function consultar() {
  try {
    const r = await fetch('estado.json', { cache: 'no-store', signal: AbortSignal.timeout(10000) });
    if (r.ok) perla.recibir(await r.json());
  } catch { /* se queda con el último resumen */ }
  setTimeout(consultar, CADA_MS);
}
consultar();
