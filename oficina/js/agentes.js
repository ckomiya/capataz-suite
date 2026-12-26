// Qué hace cada personaje y hacia dónde camina. No dibuja nada.
import { ALTO, ANCHO, CELDA, DESCANSOS, OBSTACULOS, asiento, cama, junto, pieDeCama } from './plano.js';
import { crearRejilla, ruta } from './rutas.js';
import { IDS } from './datos.js';

const SENTADO = new Set(['programando', 'revisando', 'probando', 'coordinando', 'atendiendo', 'esperando']);
const VELOCIDAD = 44;                       // píxeles por segundo
const rejilla = crearRejilla(ANCHO, ALTO, CELDA, OBSTACULOS);

export function crearOficina(azar = Math.random) {
  return {
    azar, iniciada: false,
    agentes: IDS.map((id, i) => ({
      id, x: 0, y: 0, camino: [], hacia: 'front', presente: false, estado: null,
      descanso: i, espera: 4 + azar() * 8, meta: null,
    })),
  };
}

function metaDe(a, noche) {
  if (SENTADO.has(a.estado)) return { clave: 'mesa', p: asiento(a.id), pose: 'sentado', hace: a.estado };
  if (a.estado === 'festejando') return { clave: 'fiesta', p: junto(a.id), pose: 'front', hace: 'festejando' };
  if (noche) return { clave: 'cama', p: pieDeCama(a.id), pose: 'cama', hace: 'durmiendo' };
  const d = DESCANSOS[a.descanso];
  return { clave: `descanso${a.descanso}`, ...d };
}

function dirigir(a, meta, saltar) {
  const cambia = !a.meta || a.meta.clave !== meta.clave;
  a.meta = meta;
  if (!cambia && !saltar) return;
  const camino = saltar ? null : ruta(rejilla, [a.x, a.y], meta.p);
  if (camino) a.camino = camino;
  else { [a.x, a.y] = meta.p; a.camino = []; }
}

/** Aplica los estados recibidos. La primera vez, o con «saltar», cada uno aparece ya en su lugar. */
export function aplicar(oficina, estados, noche, saltar = false) {
  for (const a of oficina.agentes) {
    const estado = estados[a.id] ?? null, aparece = estado !== null && !a.presente;
    a.estado = estado;
    a.presente = estado !== null;
    if (a.presente) dirigir(a, metaDe(a, noche), saltar || aparece || !oficina.iniciada);
  }
  oficina.iniciada = true;
  oficina.noche = noche;
}

function otroDescanso(oficina, a) {
  const usados = new Set(oficina.agentes.map(b => b.descanso));
  const libres = DESCANSOS.map((_, i) => i).filter(i => !usados.has(i));
  // si alguien espera conversación, es lo primero que se ocupa
  const cita = libres.find(i => DESCANSOS[i].con !== undefined && oficina.agentes.some(b =>
    b !== a && b.presente && b.meta?.clave === `descanso${DESCANSOS[i].con}`));
  return cita ?? libres[Math.floor(oficina.azar() * libres.length)];
}

export function avanzar(oficina, dt) {
  for (const a of oficina.agentes) {
    if (!a.presente) continue;
    let resto = VELOCIDAD * dt;
    while (a.camino.length && resto > 0) {
      const [u, v] = a.camino[0], dx = u - a.x, dy = v - a.y, d = Math.hypot(dx, dy);
      if (d > 0.01) a.hacia = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 'side' : 'der') : (dy < 0 ? 'back' : 'front');
      if (d <= resto) { a.x = u; a.y = v; a.camino.shift(); resto -= d; }
      else { a.x += dx / d * resto; a.y += dy / d * resto; resto = 0; }
    }
    if (!a.camino.length && a.estado === 'libre' && !oficina.noche && (a.espera -= dt) < 0) {
      a.espera = 7 + oficina.azar() * 12;
      a.descanso = otroDescanso(oficina, a);
      dirigir(a, metaDe(a, false), false);
    }
  }
}

/** Id del personaje que está en ese punto del dibujo; si hay varios, el de más adelante. */
export function agenteEn(oficina, x, y) {
  let mejor = null;
  for (const a of oficina.agentes) {
    if (!a.presente) continue;
    const acostado = enSuLugar(a) && a.meta.pose === 'cama', [u, v] = cama(a.id);
    const dentro = acostado ? x >= u && x <= u + 16 && y >= v && y <= v + 31 : Math.abs(x - a.x) <= 11 && y >= a.y - 37 && y <= a.y + 3;
    if (dentro && (!mejor || a.y > mejor.y)) mejor = a;
  }
  return mejor?.id ?? null;
}

export const enSuLugar = a => a.presente && a.camino.length === 0;
export const trabaja = a => enSuLugar(a) && a.meta.clave === 'mesa';
export const conversa = (oficina, a) => enSuLugar(a) && a.meta.hace === 'charla' &&
  oficina.agentes.some(b => enSuLugar(b) && b.meta.clave === `descanso${a.meta.con}`);
