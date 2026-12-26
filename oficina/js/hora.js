// La hora de la oficina, la misma para todos los visitantes (js/ajustes.js).
import { DESFASE_HORAS } from './ajustes.js';

const DESFASE_MS = DESFASE_HORAS * 3600 * 1000;
export const NOCHE_DESDE = 22;
export const NOCHE_HASTA = 6;

export function horaLocal(ms) {
  const d = new Date(ms + DESFASE_MS);
  return { h: d.getUTCHours(), m: d.getUTCMinutes() };
}

export function esNoche(ms) {
  const { h } = horaLocal(ms);
  return h >= NOCHE_DESDE || h < NOCHE_HASTA;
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
