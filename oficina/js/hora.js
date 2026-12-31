// La hora de la oficina, la misma para todos los visitantes (js/ajustes.js).
import { DESFASE_HORAS } from './ajustes.js';

const DESFASE_MS = DESFASE_HORAS * 3600 * 1000;
// los agentes duermen de noche; el cielo cambia antes, poco a poco
export const NOCHE_DESDE = 22;
export const NOCHE_HASTA = 6;
export const AMANECER = [5.5, 6.5];
export const ATARDECER = [18, 19];

export function horaLocal(ms) {
  const d = new Date(ms + DESFASE_MS);
  return { h: d.getUTCHours(), m: d.getUTCMinutes() };
}

export function esNoche(ms) {
  const { h } = horaLocal(ms);
  return h >= NOCHE_DESDE || h < NOCHE_HASTA;
}

/** Cuánto ha oscurecido el cielo, de 0 (día) a 1 (noche cerrada), y si el sol está del lado del amanecer. */
export function cieloDe(ms) {
  const h = ((ms + DESFASE_MS) / 3600e3 % 24 + 24) % 24, manana = h < 12;
  const avance = ([a, b]) => Math.max(0, Math.min(1, (h - a) / (b - a)));
  return { oscuro: manana ? 1 - avance(AMANECER) : avance(ATARDECER), manana };
}

const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

export function textoFecha(ms) {
  const d = new Date(ms + DESFASE_MS);
  return `${DIAS[d.getUTCDay()]} ${d.getUTCDate()} de ${MESES[d.getUTCMonth()]} de ${d.getUTCFullYear()}`;
}

export function textoHora(ms) {
  const { h, m } = horaLocal(ms);
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}
