import test from 'node:test';
import assert from 'node:assert/strict';
import { DESFASE_HORAS } from '../js/ajustes.js';
import { esNoche, textoFecha, textoHora } from '../js/hora.js';

/** Una hora de la oficina, sea cual sea su desfase. */
const enLaOficina = texto => Date.parse(`${texto}:00Z`) - DESFASE_HORAS * 3600e3;

test('la noche va de 22:00 a 6:00 en la oficina', () => {
  for (const [hm, n] of [['21:59', false], ['22:00', true], ['00:00', true], ['05:59', true], ['06:00', false], ['12:00', false]])
    assert.equal(esNoche(enLaOficina(`2026-07-10T${hm}`)), n, hm);
});
test('muestra la hora de la oficina', () => assert.equal(textoHora(enLaOficina('2026-01-09T22:05')), '22:05'));
test('la fecha es la de la oficina', () => assert.equal(textoFecha(enLaOficina('2026-12-26T22:05')), 'sábado 26 de diciembre de 2026'));
test('el desfase es un número de horas válido', () => assert.ok(Number.isFinite(DESFASE_HORAS) && Math.abs(DESFASE_HORAS) <= 14));
