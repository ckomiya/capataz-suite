// Lo que dice cada personaje, siempre a partir de listas fijas.
import { PROGRAMA, PROGRAMA_FIJO, PROYECTOS, REPARTO } from './reparto.js';

const TRABAJO = {
  programando: 'Programando', revisando: 'Revisando', probando: 'Probando', coordinando: 'Coordinando', atendiendo: 'Analizando',
  esperando: 'En pausa:', festejando: 'Tarea aprobada:',
};

/** Frase de quien trabaja. Null si está libre o no hay datos. */
export function fraseDe(estado, proyecto) {
  if (!TRABAJO[estado]) return null;
  return proyecto ? `${TRABAJO[estado]} proyecto ${proyecto}` : TRABAJO[estado].replace(':', '');
}

/** «BRUNO · Programador»; sin repetir cuando el nombre ya es el puesto. */
export function tituloDe(id, nombre) {
  const { rol, nombre: propio } = REPARTO[id], n = nombre ?? propio;
  return n.toLowerCase() === rol.toLowerCase() ? rol : `${n} · ${rol}`;
}

export const programaDe = (id, clave) => PROGRAMA_FIJO[id] ?? PROGRAMA[clave] ?? null;

/** Globo de PERLA: quién es, con qué programa trabaja y, si trabaja, en qué proyecto ficticio. */
export function globoPublico(id, resumen) {
  return {
    titulo: tituloDe(id, resumen.nombres[id]),
    lineas: [fraseDe(resumen.estados[id], PROYECTOS[resumen.proyectos[id] - 1]), programaDe(id, resumen.programas[id])].filter(Boolean),
  };
}
