import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../worker/index.js';

const CLAVE = 'c'.repeat(40);
function entorno(extra) {
  const kv = new Map();
  return {
    kv, CLAVE_ENVIO: CLAVE,
    ESTADO: { get: async k => kv.get(k) ?? null, put: async (k, v) => { kv.set(k, v); } },
    ...extra,
  };
}
const pedir = (env, ruta, opciones) => worker.fetch(new Request(`https://perla.test${ruta}`, opciones), env);
const enviar = (env, cuerpo, clave = CLAVE) => pedir(env, '/estado', { method: 'PUT', headers: { Authorization: `Bearer ${clave}` }, body: typeof cuerpo === 'string' ? cuerpo : JSON.stringify(cuerpo) });
const bueno = { v: 1, hora: '2026-01-10T15:42:00Z', agentes: [{ id: 'w1', estado: 'programando', nombre: 'UNO', programa: 'kilo', proyecto: 2 }] };

test('lo enviado sale igual, y todo lo que sobra se pierde', async () => {
  const env = entorno(), s = 'clave-inventada';
  const sucio = { ...bueno, secreto: s, agentes: [{ ...bueno.agentes[0], titulo: s, modelo: s }, { id: s, estado: 'libre' }, { id: 'w2', estado: s }] };
  assert.equal((await enviar(env, sucio)).status, 204);
  const r = await pedir(env, '/estado.json'), texto = await r.text();
  assert.ok(!texto.includes(s));
  assert.deepEqual(JSON.parse(texto), bueno);
  assert.equal(r.headers.get('Cache-Control'), 'no-store');
});

test('sin la clave exacta no se escribe', async () => {
  const env = entorno();
  for (const clave of ['', 'x', `${CLAVE}x`, CLAVE.slice(1)]) assert.equal((await enviar(env, bueno, clave)).status, 401);
  assert.equal((await pedir(env, '/estado', { method: 'PUT', body: '{}' })).status, 401);
  assert.equal(env.kv.size, 0);
});

test('sin clave configurada, o corta, nadie escribe', async () => {
  for (const CLAVE_ENVIO of [undefined, '', 'corta']) {
    const env = entorno({ CLAVE_ENVIO });
    assert.equal((await enviar(env, bueno, CLAVE_ENVIO ?? '')).status, 401);
  }
});

test('rechaza lo grande, lo que no es un resumen y otros métodos', async () => {
  const env = entorno();
  assert.equal((await enviar(env, 'x'.repeat(5000))).status, 413);
  for (const c of ['no es json', '{}', '[]']) assert.equal((await enviar(env, c)).status, 400);
  assert.equal((await pedir(env, '/estado')).status, 405);
  assert.equal((await pedir(env, '/estado.json', { method: 'DELETE' })).status, 405);
  assert.equal((await pedir(env, '/', { method: 'POST' })).status, 405);
  assert.equal(env.kv.size, 0);
});

test('sin ningún resumen todavía responde 404', async () => assert.equal((await pedir(entorno(), '/estado.json')).status, 404));

test('lo que no es el resumen responde 404, y toda respuesta lleva las cabeceras de seguridad', async () => {
  const env = entorno();
  await enviar(env, bueno);
  for (const [ruta, codigo] of [['/estado.json', 200], ['/no-existe', 404], ['/estado', 405]]) {
    const r = await pedir(env, ruta);
    assert.equal(r.status, codigo);
    assert.equal(r.headers.get('Content-Security-Policy'), "default-src 'none'; frame-ancestors 'none'");
    assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
  }
});
