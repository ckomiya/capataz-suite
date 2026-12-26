import test from 'node:test';
import assert from 'node:assert/strict';
import { ESTADOS, IDS, estadosDe, haySenal, momento, validar } from '../js/datos.js';
import { SITUACIONES, resumenDe } from '../js/demo.js';

const bueno = extra => ({ v: 1, hora: '2026-01-10T15:42:00Z', agentes: [{ id: 'w1', estado: 'programando' }], ...extra });

test('un texto libre no pasa por ningún campo', () => {
  const secreto = 'clave-inventada';
  const r = validar(bueno({
    proyecto: secreto, aprobadas_hoy: secreto,
    agentes: [{ id: 'w1', estado: 'libre', tarea: secreto, proyecto: secreto, nombre: secreto, programa: secreto, modelo: secreto }, { id: secreto, estado: 'libre' }, { id: 'w2', estado: secreto }],
  }));
  assert.ok(!JSON.stringify(r).includes(secreto));
  assert.deepEqual(r.estados, { w1: 'libre', w2: null });
  assert.deepEqual(r.proyectos, { w1: null, w2: null });
  assert.equal(r.aprobadas, null);
});

test('el proyecto es un número del 1 al 6', () => {
  for (const [n, sale] of [[1, 1], [6, 6], [0, null], [7, null], [1.5, null], ['1', null]])
    assert.equal(validar(bueno({ agentes: [{ id: 'w1', estado: 'libre', proyecto: n }] })).proyectos.w1, sale);
});

test('el nombre solo admite de 2 a 14 letras', () => {
  const sale = nombre => validar(bueno({ agentes: [{ id: 'w1', estado: 'libre', nombre }] })).nombres.w1;
  for (const n of ['UNO', 'SEÑAL', 'Ñandú']) assert.equal(sale(n), n);
  for (const n of ['A', 'A'.repeat(15), 'UNO DOS', 'a.b', '10.0.0.1', 'a/b', '<b>', 'UNO\n', 5, null]) assert.equal(sale(n), null);
});

test('la hora no admite texto agregado', () => {
  for (const hora of ['2026-01-10T15:42:00Z secreto', '2026-13-45T99:99Z', 'ayer', null, 5]) assert.equal(validar(bueno({ hora })), null);
  assert.ok(validar(bueno({ hora: '2026-01-10T15:42Z' })));
});

test('rechaza lo que no es un resumen', () => {
  for (const d of [null, 1, 'x', [], {}, { v: 2, agentes: [] }, bueno({ agentes: 'w1' })]) assert.equal(validar(d), null);
  assert.deepEqual(validar(bueno({ agentes: [null, 3, {}] })).estados, {});
});

test('las aprobadas van de 0 a 999', () => {
  assert.equal(validar(bueno({ aprobadas_hoy: 0 })).aprobadas, 0);
  for (const n of [-1, 1000, 1.5, '4', NaN]) assert.equal(validar(bueno({ aprobadas_hoy: n })).aprobadas, null);
});

test('la señal vence a los 15 minutos', () => {
  const r = validar(bueno()), t = Date.parse(r.hora);
  assert.ok(haySenal(r, t + 15 * 60e3));
  assert.ok(!haySenal(r, t + 15 * 60e3 + 1));
  assert.ok(!haySenal(r, t - 16 * 60e3));
  assert.ok(!haySenal(null, t));
});

test('sin señal, la hora queda detenida en la del último resumen', () => {
  const r = validar(bueno()), t = Date.parse(r.hora);
  assert.equal(momento(r, t + 60e3), t + 60e3);
  assert.equal(momento(r, t + 24 * 3600e3), t);
});

test('sin señal nadie festeja para siempre y los demás siguen igual', () => {
  const r = validar(bueno({ agentes: [{ id: 'w1', estado: 'festejando' }, { id: 'w2', estado: 'programando' }] })), t = Date.parse(r.hora);
  assert.deepEqual(estadosDe(r, t), { w1: 'festejando', w2: 'programando' });
  assert.deepEqual(estadosDe(r, t + 3600e3), { w1: 'libre', w2: 'programando' });
});

test('las situaciones de demostración cumplen el contrato', () => {
  for (const k of Object.keys(SITUACIONES)) {
    const r = validar(resumenDe(k, Date.now()));
    assert.deepEqual(Object.keys(r.estados).sort(), [...IDS].sort());
    assert.ok(Object.values(r.estados).every(e => ESTADOS.includes(e)));
    assert.equal(haySenal(r, Date.now()), k !== 'apagada');
  }
});
