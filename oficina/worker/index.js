// Servidor de PERLA en Cloudflare. Guarda el último resumen que envía la Pi y lo entrega.
// La página y sus archivos los sirve Cloudflare sin pasar por aquí (.assetsignore, _headers y _redirects).
// Lo que entra se vuelve a validar aquí: se guarda una copia armada campo por campo, nunca el texto recibido.
import { IDS, validar } from '../js/datos.js';

const CLAVE_KV = 'resumen';
const MAX_BYTES = 4096;
const MIN_CLAVE = 32;

// Las de los archivos fijos están en _headers.
const CABECERAS = {
  'Content-Security-Policy': "default-src 'none'; frame-ancestors 'none'",
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'Strict-Transport-Security': 'max-age=31536000',
};

/** El resumen armado de nuevo, solo con lo permitido. Null si no sirve. */
export function limpio(dato) {
  const r = validar(dato);
  if (!r) return null;
  return {
    v: 1, hora: r.hora,
    agentes: IDS.filter(id => r.estados[id]).map(id => ({
      id, estado: r.estados[id],
      ...(r.nombres[id] && { nombre: r.nombres[id] }),
      ...(r.programas[id] && { programa: r.programas[id] }),
      ...(r.proyectos[id] && { proyecto: r.proyectos[id] }),
    })),
  };
}

// Compara las huellas para que el tiempo de respuesta no dé pistas de la clave.
async function misma(a, b) {
  const [x, y] = await Promise.all([a, b].map(async s => new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))));
  return x.reduce((d, n, i) => d | (n ^ y[i]), 0) === 0;
}

async function guardar(peticion, env) {
  const clave = env.CLAVE_ENVIO;
  if (!clave || clave.length < MIN_CLAVE || !await misma(peticion.headers.get('Authorization') ?? '', `Bearer ${clave}`))
    return new Response(null, { status: 401 });
  if (Number(peticion.headers.get('Content-Length') ?? 0) > MAX_BYTES) return new Response(null, { status: 413 });
  const texto = await peticion.text();
  if (texto.length > MAX_BYTES) return new Response(null, { status: 413 });
  let resumen = null;
  try { resumen = limpio(JSON.parse(texto)); } catch { /* no es JSON */ }
  if (!resumen) return new Response(null, { status: 400 });
  await env.ESTADO.put(CLAVE_KV, JSON.stringify(resumen));
  return new Response(null, { status: 204 });
}

async function responder(peticion, env) {
  const { pathname } = new URL(peticion.url), lee = peticion.method === 'GET' || peticion.method === 'HEAD';
  if (pathname === '/estado') return peticion.method === 'PUT' ? guardar(peticion, env) : new Response(null, { status: 405, headers: { Allow: 'PUT' } });
  if (!lee) return new Response(null, { status: 405, headers: { Allow: 'GET, HEAD' } });
  if (pathname === '/estado.json') {
    const texto = await env.ESTADO.get(CLAVE_KV, { cacheTtl: 30 });
    return texto === null
      ? new Response(null, { status: 404, headers: { 'Cache-Control': 'no-store' } })
      : new Response(texto, { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
  }
  return new Response(null, { status: 404 });
}

export default {
  async fetch(peticion, env) {
    const r = await responder(peticion, env);
    const h = new Headers(r.headers);
    for (const [k, v] of Object.entries(CABECERAS)) h.set(k, v);
    return new Response(r.body, { status: r.status, headers: h });
  },
};
