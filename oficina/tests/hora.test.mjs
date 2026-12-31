import test from 'node:test';
import assert from 'node:assert/strict';
import { DESFASE_HORAS } from '../js/ajustes.js';
import { cieloDe, esNoche, textoFecha, textoHora } from '../js/hora.js';

/** Una hora de la oficina, sea cual sea su desfase. */
const enLaOficina = texto => Date.parse(`${texto}:00Z`) - DESFASE_HORAS * 3600e3;

test('la noche va de 22:00 a 6:00 en la oficina', () => {
  for (const [hm, n] of [['21:59', false], ['22:00', true], ['00:00', true], ['05:59', true], ['06:00', false], ['12:00', false]])
    assert.equal(esNoche(enLaOficina(`2026-07-10T${hm}`)), n, hm);
});
test('el cielo oscurece de 18:00 a 19:00 y aclara de 5:30 a 6:30', () => {
  for (const [hm, o] of [['12:00', 0], ['18:00', 0], ['18:30', 0.5], ['19:00', 1], ['23:59', 1], ['00:00', 1], ['05:30', 1], ['06:00', 0.5], ['06:30', 0]])
    assert.ok(Math.abs(cieloDe(enLaOficina(`2026-07-10T${hm}`)).oscuro - o) < 1e-6, hm);
});
test('el sol sale por la mañana y se pone por la tarde', () => {
  assert.equal(cieloDe(enLaOficina('2026-07-10T06:00')).manana, true);
  assert.equal(cieloDe(enLaOficina('2026-07-10T18:30')).manana, false);
});
test('muestra la hora de la oficina', () => assert.equal(textoHora(enLaOficina('2026-01-09T22:05')), '22:05'));
test('la fecha es la de la oficina', () => assert.equal(textoFecha(enLaOficina('2026-12-26T22:05')), 'sábado 26 de diciembre de 2026'));
test('el desfase es un número de horas válido', () => assert.ok(Number.isFinite(DESFASE_HORAS) && Math.abs(DESFASE_HORAS) <= 14));
