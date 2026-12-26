// Situaciones inventadas para mirar la escena sin conectarla a nada.
const base = { w1: 'libre', w2: 'libre', w3: 'libre', capataz: 'libre', analista: 'libre', r1: 'libre', r2: 'libre', r3: 'libre' };
export const SITUACIONES = {
  trabajo: { nombre: 'Con trabajo', estados: { ...base, w1: 'programando', w2: 'programando', capataz: 'coordinando', r1: 'revisando' }, aprobadas: 4 },
  lleno: { nombre: 'Todos trabajan', estados: { w1: 'programando', w2: 'programando', w3: 'programando', capataz: 'probando', analista: 'atendiendo', r1: 'revisando', r2: 'revisando', r3: 'revisando' }, aprobadas: 6 },
  libre: { nombre: 'Sin trabajo', estados: base, aprobadas: 7 },
  aprobada: { nombre: 'Tarea aprobada', estados: { ...base, w1: 'festejando', w2: 'programando', r2: 'revisando', capataz: 'probando' }, aprobadas: 5 },
  cupo: { nombre: 'Pausa por cupo', estados: { ...base, w1: 'esperando', w2: 'esperando' }, aprobadas: 3 },
  apagada: { nombre: 'Se corta la señal', estados: { ...base, w1: 'programando', capataz: 'coordinando' }, aprobadas: 4, vieja: true },
};
const PROYECTO = { w1: 1, w2: 2, w3: 3, capataz: 1, analista: 2, r1: 1, r2: 2, r3: 3 };
const PROGRAMA = { w1: 'opencode', w2: 'opencode', w3: 'claude', r1: 'opencode', r2: 'kilo', r3: 'opencode' };

export function resumenDe(clave, ahoraMs) {
  const s = SITUACIONES[clave], hora = new Date(ahoraMs - (s.vieja ? 3600e3 : 0)).toISOString().slice(0, 19) + 'Z';
  return { v: 1, hora, agentes: Object.entries(s.estados).map(([id, estado]) => ({ id, estado, ...(PROGRAMA[id] && { programa: PROGRAMA[id] }), ...(estado === 'libre' ? {} : { proyecto: PROYECTO[id] }) })), aprobadas_hoy: s.aprobadas };
}
