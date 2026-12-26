import test from 'node:test';
import assert from 'node:assert/strict';
import { agenteEn, aplicar, avanzar, conversa, crearOficina, enSuLugar, trabaja } from '../js/agentes.js';
import { ALTO, ANCHO, CELDA, DESCANSOS, ESCRITORIOS, OBSTACULOS, asiento, cama, junto, pieDeCama } from '../js/plano.js';
import { celdaDe, crearRejilla, ruta } from '../js/rutas.js';
import { IDS } from '../js/datos.js';

const azar = (s = 7) => () => (s = s * 16807 % 2147483647) / 2147483647;
const todos = e => Object.fromEntries(IDS.map(id => [id, e]));
const correr = (o, seg) => { for (let i = 0; i < seg * 20; i++) avanzar(o, 0.05); };

test('se puede llegar a pie de cualquier lugar a cualquier otro', () => {
  const r = crearRejilla(ANCHO, ALTO, CELDA, OBSTACULOS);
  const lugares = [...IDS.flatMap(id => [asiento(id), junto(id), pieDeCama(id)]), ...DESCANSOS.map(d => d.p)];
  for (const a of lugares) for (const b of lugares) {
    const c = ruta(r, a, b);
    assert.ok(c, `${a} a ${b}`);
    assert.deepEqual(c.at(-1), b);
    for (const p of c.slice(0, -1)) assert.equal(r.ocupada[celdaDe(r, p)], 0, `pisa un mueble en ${p}`);
  }
});

test('sin camino posible, la ruta es null', () => {
  const r = crearRejilla(40, 24, 8, [[16, 0, 8, 24]]);
  assert.equal(ruta(r, [4, 10], [36, 10]), null);
});

test('hay un escritorio por agente y un descanso para cada uno', () => {
  assert.deepEqual(Object.keys(ESCRITORIOS), IDS);
  assert.ok(DESCANSOS.length > IDS.length);
  DESCANSOS.forEach((d, i) => { if (d.con !== undefined) assert.equal(DESCANSOS[d.con].con, i); });
});

test('quien trabaja camina hasta su silla y se sienta', () => {
  const o = crearOficina(azar()); aplicar(o, todos('libre'), false); aplicar(o, { ...todos('libre'), w1: 'programando' }, false);
  const a = o.agentes[0];
  assert.ok(!enSuLugar(a));
  correr(o, 20);
  assert.ok(trabaja(a)); assert.deepEqual([a.x, a.y], asiento('w1')); assert.equal(a.meta.pose, 'sentado');
});

test('cambiar de trabajo no lo levanta de la silla', () => {
  const o = crearOficina(azar()); aplicar(o, todos('programando'), false); aplicar(o, todos('esperando'), false);
  assert.ok(o.agentes.every(trabaja)); assert.equal(o.agentes[0].meta.hace, 'esperando');
});

test('de noche duermen los libres y siguen los que trabajan', () => {
  const o = crearOficina(azar()); aplicar(o, { ...todos('libre'), r1: 'revisando' }, false); aplicar(o, { ...todos('libre'), r1: 'revisando' }, true);
  correr(o, 25);
  for (const a of o.agentes) assert.equal(a.meta.pose, a.id === 'r1' ? 'sentado' : 'cama');
  assert.ok(o.agentes.every(enSuLugar));
});

test('los libres cambian de actividad y nunca comparten lugar', () => {
  const o = crearOficina(azar()); aplicar(o, todos('libre'), false);
  const vistos = new Set(); let charla = false;
  for (let i = 0; i < 6000; i++) {
    avanzar(o, 0.05);
    assert.equal(new Set(o.agentes.map(a => a.descanso)).size, IDS.length);
    vistos.add(o.agentes[0].descanso); charla ||= o.agentes.some(a => conversa(o, a));
  }
  assert.ok(vistos.size > 3); assert.ok(charla);
});

test('un agente sin datos no está; al volver aparece en su lugar', () => {
  const o = crearOficina(azar()); aplicar(o, { w1: 'libre', w2: null }, false);
  assert.deepEqual(o.agentes.filter(a => a.presente).map(a => a.id), ['w1']);
  aplicar(o, { w1: 'libre', w2: 'programando' }, false);
  assert.ok(trabaja(o.agentes[1]));
});

test('se reconoce a quién se señala, sentado o en su cama', () => {
  const o = crearOficina(azar()); aplicar(o, { w1: 'programando', w2: 'libre' }, true);
  const [x, y] = asiento('w1'), [u, v] = cama('w2');
  assert.equal(agenteEn(o, x, y - 20), 'w1');
  assert.equal(agenteEn(o, u + 8, v + 10), 'w2');
  assert.equal(agenteEn(o, cama('w3')[0] + 8, v + 10), null);
  assert.equal(agenteEn(o, 5, 5), null);
});
