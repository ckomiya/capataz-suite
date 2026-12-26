import test from 'node:test';
import assert from 'node:assert/strict';
import { fraseDe, globoPublico } from '../js/textos.js';
import { PROGRAMA, PROYECTOS } from '../js/reparto.js';
import { ESTADOS, MAX_PROYECTO, PROGRAMAS, validar } from '../js/datos.js';

const globo = a => globoPublico(a.id, validar({ v: 1, hora: '2026-01-10T15:42:00Z', agentes: [a] }));

test('quien trabaja muestra nombre, puesto, proyecto ficticio y programa', () => {
  assert.deepEqual(globo({ id: 'w1', estado: 'programando', nombre: 'UNO', programa: 'opencode', proyecto: 1 }),
    { titulo: 'UNO · Programador', lineas: ['Programando proyecto Aurora', 'OpenCode'] });
  assert.deepEqual(globo({ id: 'r1', estado: 'revisando', programa: 'kilo', proyecto: 2 }), { titulo: 'VERA · QA', lineas: ['Revisando proyecto Brújula', 'Kilo'] });
});
test('quien está libre no dice qué hace', () => {
  assert.deepEqual(globo({ id: 'w3', estado: 'libre', programa: 'claude' }).lineas, ['Claude Code']);
  assert.deepEqual(globo({ id: 'w3', estado: 'libre' }).lineas, []);
});
test('capataz y líder analista', () => {
  assert.deepEqual(globo({ id: 'capataz', estado: 'coordinando', proyecto: 1 }), { titulo: 'Capataz', lineas: ['Coordinando proyecto Aurora', 'Programa propio, sin IA'] });
  assert.deepEqual(globo({ id: 'analista', estado: 'libre' }), { titulo: 'CLAUDIO · Líder analista', lineas: ['Claude Code'] });
});
test('sin proyecto dice solo la acción', () => { assert.equal(fraseDe('esperando', null), 'En pausa'); assert.equal(fraseDe(null, 'X'), null); });
test('hay alias para cada número y texto para cada estado y programa', () => {
  assert.equal(PROYECTOS.length, MAX_PROYECTO);
  for (const e of ESTADOS) if (e !== 'libre') assert.ok(fraseDe(e, 'X'));
  for (const p of PROGRAMAS) assert.ok(PROGRAMA[p]);
});
