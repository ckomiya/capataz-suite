import test from 'node:test';
import assert from 'node:assert/strict';
import { DESFASE_HORAS } from '../js/ajustes.js';
import { lineasDe } from '../js/privado.js';

const oficina = texto => new Date(Date.parse(texto + 'Z') - DESFASE_HORAS * 3600e3).toISOString();
const agente = extra => ({ id: 'w1', estado: 'esperando', nombre: 'UNO', desde: null, reintento: null, ...extra });

test('reintento el mismo día de la oficina', () => {
  const ahora = Date.parse(oficina('2026-01-10T10:00:00'));
  const l = lineasDe(agente({ reintento: oficina('2026-01-10T23:00:00') }), undefined, ahora);
  assert.equal(l.tiempo, 'reintenta a las 23:00');
});

test('reintento a las 00:30 del día siguiente dice mañana', () => {
  const ahora = Date.parse(oficina('2026-01-10T23:50:00'));
  const l = lineasDe(agente({ reintento: oficina('2026-01-11T00:30:00') }), undefined, ahora);
  assert.equal(l.tiempo, 'reintenta mañana a las 00:30');
});

test('dos o más días después, en el pasado o sin reintento no dice mañana', () => {
  const ahora = Date.parse(oficina('2026-01-10T10:00:00'));
  const pasado = lineasDe(agente({ reintento: oficina('2026-01-09T10:00:00') }), undefined, ahora);
  assert.equal(pasado.tiempo, 'reintenta a las 10:00');
  const lejos = lineasDe(agente({ reintento: oficina('2026-01-12T10:00:00') }), undefined, ahora);
  assert.equal(lejos.tiempo, 'reintenta a las 10:00');
  const ninguno = lineasDe(agente({ reintento: null }), undefined, ahora);
  assert.equal(ninguno.tiempo, null);
  const invalido = lineasDe(agente({ reintento: 'mañana' }), undefined, ahora);
  assert.equal(invalido.tiempo, null);
});

test('«Desde hace» sigue junto al reintento separado por punto medio', () => {
  const ahora = Date.parse(oficina('2026-01-10T10:00:00'));
  const l = lineasDe(agente({ desde: oficina('2026-01-10T09:00:00'), reintento: oficina('2026-01-11T00:30:00') }), undefined, ahora);
  assert.equal(l.tiempo, 'Desde hace 1 h 0 min · reintenta mañana a las 00:30');
});
