// Contrato del resumen: palabras de lista cerrada, números con límite y un nombre corto que solo admite letras.
export const IDS = ['w1', 'w2', 'w3', 'capataz', 'analista', 'r1', 'r2', 'r3'];
export const ESTADOS = ['programando', 'revisando', 'probando', 'coordinando', 'atendiendo', 'esperando', 'festejando', 'libre'];
export const PROGRAMAS = ['opencode', 'kilo', 'claude'];
export const MAX_PROYECTO = 6;
export const LIMITE_SENAL_MS = 15 * 60 * 1000;
const FORMATO_NOMBRE = /^\p{L}{2,14}$/u;
const FORMATO_HORA = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?Z$/;

/** Copia solo lo permitido. Devuelve null si no es un resumen de la versión 1. */
export function validar(dato) {
  if (!dato || typeof dato !== 'object' || dato.v !== 1 || !Array.isArray(dato.agentes)) return null;
  if (typeof dato.hora !== 'string' || !FORMATO_HORA.test(dato.hora) || Number.isNaN(Date.parse(dato.hora))) return null;
  const estados = {}, proyectos = {}, nombres = {}, programas = {};
  for (const a of dato.agentes.slice(0, 50)) {
    if (!a || !IDS.includes(a.id)) continue;
    estados[a.id] = ESTADOS.includes(a.estado) ? a.estado : null;
    // el proyecto viaja como número; el alias que ve la gente está en reparto.js
    proyectos[a.id] = Number.isInteger(a.proyecto) && a.proyecto >= 1 && a.proyecto <= MAX_PROYECTO ? a.proyecto : null;
    nombres[a.id] = typeof a.nombre === 'string' && FORMATO_NOMBRE.test(a.nombre) ? a.nombre : null;
    programas[a.id] = PROGRAMAS.includes(a.programa) ? a.programa : null;
  }
  const n = dato.aprobadas_hoy;
  return { hora: dato.hora, estados, proyectos, nombres, programas, aprobadas: Number.isInteger(n) && n >= 0 && n <= 999 ? n : null };
}

/** True si el resumen es reciente. Una hora futura por más del límite tampoco vale. */
export function haySenal(resumen, ahoraMs) {
  return resumen !== null && Math.abs(ahoraMs - Date.parse(resumen.hora)) <= LIMITE_SENAL_MS;
}

/** La hora que muestra PERLA: corre mientras haya datos recientes y, si dejan de llegar, se queda en la del último. */
export function momento(resumen, ahoraMs) {
  return haySenal(resumen, ahoraMs) ? ahoraMs : Date.parse(resumen.hora);
}

/** Los estados para PERLA. Un festejo dura segundos: si se corta la señal en medio, no se repite para siempre. */
export function estadosDe(resumen, ahoraMs) {
  if (haySenal(resumen, ahoraMs)) return resumen.estados;
  return Object.fromEntries(Object.entries(resumen.estados).map(([id, e]) => [id, e === 'festejando' ? 'libre' : e]));
}
