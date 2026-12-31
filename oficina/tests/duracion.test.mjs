import test from 'node:test';
import assert from 'node:assert/strict';
import { duracion } from '../js/privado.js';

const ahora = Date.parse('2026-01-12T12:00:00Z');
const antes = ms => new Date(ahora - ms).toISOString();

test('por debajo de 24 horas no cambia', () => {
  assert.equal(duracion(antes((23 * 60 + 59) * 60000), ahora), '23 h 59 min');
  assert.equal(duracion(antes(30 * 1000), ahora), 'menos de 1 min');
  assert.equal(duracion(antes(45 * 60000), ahora), '45 min');
});

test('exactamente 24 horas son 1 d 0 h', () => {
  assert.equal(duracion(antes(24 * 60 * 60000), ahora), '1 d 0 h');
});

test('días y horas con los minutos sobrantes descartados', () => {
  assert.equal(duracion(antes((51 * 60 + 3) * 60000), ahora), '2 d 3 h');
  assert.equal(duracion(antes((49 * 60 + 59) * 60000), ahora), '2 d 1 h');
});

test('fecha futura o no válida sigue dando null', () => {
  assert.equal(duracion('2099-01-01T00:00:00Z', ahora), null);
  assert.equal(duracion('no-es-fecha', ahora), null);
});
