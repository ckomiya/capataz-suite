// Datos de ZAFIRO, la versión privada: la respuesta de /api/oficina del monitor. Aquí sí hay textos, así que esta página
// solo se sirve dentro de la red privada. Los textos los escriben agentes: se ponen siempre como texto, nunca como HTML.
import { textoHora } from './hora.js';
import { DESFASE_HORAS } from './ajustes.js';
import { ESTADOS, IDS } from './datos.js';
import { REPARTO } from './reparto.js';
import { fraseDe, programaDe } from './textos.js';

const DESCANSO = {
  cafe: 'Tomando café', juego: 'Jugando en la maquinita', libro: 'Leyendo', tele: 'Descansando en el sofá', charla: 'Conversando',
  regar: 'Regando la planta', mirar: 'Buscando un libro', ventana: 'Mirando por la ventana', durmiendo: 'Durmiendo', pausa: 'Tomando un descanso',
};
const TEXTOS = ['nombre', 'maquina', 'modelo', 'proyecto', 'lote', 'tarea', 'titulo', 'desde', 'reintento', 'aviso'];
const texto = v => typeof v === 'string' && v.trim() ? v.trim().slice(0, 300) : null;
const conteo = v => Number.isInteger(v) && v >= 0 ? v : null;

/** {agentes: {id: ficha}, aprobadas, fuera}, o null si la respuesta no sirve. */
export function leerPrivado(dato) {
  if (!dato || dato.v !== 1 || !Array.isArray(dato.agentes)) return null;
  const agentes = {};
  for (const a of dato.agentes) {
    if (!a || !IDS.includes(a.id)) continue;
    agentes[a.id] = { id: a.id, estado: ESTADOS.includes(a.estado) ? a.estado : null, ...Object.fromEntries(TEXTOS.map(k => [k, texto(a[k])])) };
  }
  return { agentes, aprobadas: conteo(dato.aprobadas_hoy), fuera: (conteo(dato.fuera?.workers) ?? 0) + (conteo(dato.fuera?.revisores) ?? 0) };
}

export function duracion(desde, ahoraMs) {
  const m = Math.floor((ahoraMs - Date.parse(desde)) / 60000);
  if (!Number.isFinite(m) || m < 0) return null;
  if (m >= 1440) return `${Math.floor(m / 1440)} d ${Math.floor((m % 1440) / 60)} h`;
  return m < 1 ? 'menos de 1 min' : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`;
}

/** El monitor no manda el programa, pero el proveedor del modelo lo dice: todo lo que no es Kilo ni Claude pasa por OpenCode. */
function programa(a) {
  const proveedor = a.modelo?.includes('/') ? a.modelo.split('/')[0] : null;
  return programaDe(a.id, proveedor && (['kilo', 'claude'].includes(proveedor) ? proveedor : 'opencode'));
}

export const nombreDe = a => a.nombre ?? REPARTO[a.id].nombre;

/** Líneas de la ficha de un agente, solo con lo que se sabe. */
export function lineasDe(a, hace, ahoraMs) {
  const union = partes => partes.filter(Boolean).join(' · ') || null;
  const reintentoMs = a.reintento && !Number.isNaN(Date.parse(a.reintento)) ? Date.parse(a.reintento) : null;
  const hora = reintentoMs !== null ? textoHora(reintentoMs) : null;
  const dia = ms => Math.floor((ms + DESFASE_HORAS * 3600e3) / 86400e3);
  const manana = reintentoMs !== null && dia(reintentoMs) === dia(ahoraMs) + 1;
  const tiempo = a.desde && duracion(a.desde, ahoraMs);
  return {
    hace: a.estado === 'libre' ? DESCANSO[hace] ?? 'Libre' : fraseDe(a.estado, a.proyecto) ?? 'Sin datos',
    tarea: union([a.lote, a.tarea, a.titulo]),
    tiempo: union([tiempo && `Desde hace ${tiempo}`, hora && (manana ? `reintenta mañana a las ${hora}` : `reintenta a las ${hora}`)]),
    aviso: a.aviso,
    equipo: union([programa(a), a.modelo, a.maquina]),
  };
}
