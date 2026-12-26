import test from 'node:test';
import assert from 'node:assert/strict';
import { DESFASE_HORAS } from '../js/ajustes.js';
import { DESCANSOS } from '../js/plano.js';
import { duracion, leerPrivado, lineasDe, nombreDe } from '../js/privado.js';

const agente = extra => ({ id: 'w1', estado: 'programando', nombre: 'UNO', maquina: 'pi', modelo: 'm/a', proyecto: 'tienda-demo', lote: 'L-001', tarea: 'T2', titulo: 'Sumar gastos', desde: '2026-01-10T15:00:00+00:00', reintento: null, aviso: null, ...extra });
const dato = (...agentes) => ({ v: 1, agentes, aprobadas_hoy: 2, fuera: { workers: 1, revisores: 2 } });
const ahora = Date.parse('2026-01-10T15:12:30Z');

test('lee los agentes conocidos y cuenta los que no caben', () => {
  const r = leerPrivado(dato(agente(), agente({ id: 'w9' }), null));
  assert.deepEqual(Object.keys(r.agentes), ['w1']); assert.equal(r.fuera, 3); assert.equal(r.aprobadas, 2);
});
test('una respuesta que no sirve es null y un estado raro es «Sin datos»', () => {
  for (const d of [null, {}, { v: 2, agentes: [] }, { v: 1 }]) assert.equal(leerPrivado(d), null);
  const a = leerPrivado(dato(agente({ estado: 'volando' }))).agentes.w1;
  assert.equal(a.estado, null); assert.equal(lineasDe(a, undefined, ahora).hace, 'Sin datos');
});
test('la ficha muestra tarea, tiempo y equipo', () => {
  assert.deepEqual(lineasDe(leerPrivado(dato(agente())).agentes.w1, undefined, ahora), {
    hace: 'Programando proyecto tienda-demo', tarea: 'L-001 · T2 · Sumar gastos', tiempo: 'Desde hace 12 min', aviso: null, equipo: 'OpenCode · m/a · pi',
  });
});
test('la pausa por cupo dice a qué hora de la oficina reintenta', () => {
  const l = lineasDe(leerPrivado(dato(agente({ estado: 'esperando', reintento: new Date(Date.parse('2026-01-10T19:02:00Z') - DESFASE_HORAS * 3600e3).toISOString() }))).agentes.w1, undefined, ahora);
  assert.equal(l.tiempo, 'Desde hace 12 min · reintenta a las 19:02');
});
test('lo que falta no se inventa', () => {
  const a = leerPrivado(dato({ id: 'capataz', estado: 'libre', nombre: 5 })).agentes.capataz;
  assert.equal(nombreDe(a), 'CAPATAZ');
  assert.deepEqual(lineasDe(a, 'cafe', ahora), { hace: 'Tomando café', tarea: null, tiempo: null, aviso: null, equipo: 'Programa propio, sin IA' });
});
test('hay texto para cada descanso', () => {
  for (const d of DESCANSOS) assert.notEqual(lineasDe({ id: 'w1', estado: 'libre' }, d.hace, ahora).hace, 'Libre');
});
test('el programa sale del proveedor del modelo', () => {
  const equipo = modelo => lineasDe({ id: 'w1', estado: 'libre', modelo }, 'cafe', ahora).equipo;
  assert.equal(equipo('kilo/x/y'), 'Kilo · kilo/x/y'); assert.equal(equipo('claude/x'), 'Claude Code · claude/x'); assert.equal(equipo('otro/x'), 'OpenCode · otro/x');
  assert.equal(equipo(null), null);
});
test('duración', () => {
  assert.equal(duracion('2026-01-10T15:12:00Z', ahora), 'menos de 1 min');
  assert.equal(duracion('2026-01-10T13:00:00Z', ahora), '2 h 12 min');
  for (const d of ['2026-01-10T16:00:00Z', 'ayer']) assert.equal(duracion(d, ahora), null);
});
