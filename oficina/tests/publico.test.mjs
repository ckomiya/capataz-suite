// Lo que descarga quien abre PERLA y mira el código: ni archivos de ZAFIRO ni rastros de dónde corre.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const leer = f => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');

function descargados() {
  const pagina = leer('perla.html'), vistos = new Set(['perla.html']);
  const pendientes = [...pagina.matchAll(/(?:src|href)="([^"]+)"/g)].map(m => m[1]);
  while (pendientes.length) {
    const f = pendientes.pop(); if (vistos.has(f)) continue;
    vistos.add(f);
    for (const m of leer(f).matchAll(/from '\.\/([^']+)'/g)) pendientes.push(`js/${m[1]}`);
  }
  return [...vistos];
}

test('PERLA no descarga nada de ZAFIRO ni de la demostración', () => {
  const d = descargados();
  assert.ok(d.includes('js/perla.js') && d.includes('js/pintor.js'));
  for (const f of d) assert.doesNotMatch(f, /priva|demo|principal\.js/);
});
test('PERLA no contiene direcciones, rutas ni la API privada', () => {
  for (const f of descargados())
    assert.doesNotMatch(leer(f), /https?:|\/api\/|ts\.net|\b\d{1,3}(\.\d{1,3}){3}\b|\/home\/|\/srv\/|\bssh\b|token|localhost|\bPi\b|tailscale|zafiro|innerHTML|\beval\b/i, f);
});

test('a internet sube exactamente lo que descarga PERLA', () => {
  const permitidos = leer('.assetsignore').split('\n').filter(l => l.startsWith('!/') && !l.endsWith('/')).map(l => l.slice(2));
  assert.deepEqual(permitidos.sort(), descargados().sort());
});

test('los archivos fijos no pasan por el Worker y llevan sus cabeceras', () => {
  assert.doesNotMatch(leer('wrangler.jsonc'), /run_worker_first/);
  assert.match(leer('_redirects'), /^\/ \/perla 200$/m);
  const h = leer('_headers');
  assert.match(h, /^\/\*\n  Content-Security-Policy: default-src 'none'; script-src 'self'; .*frame-ancestors 'self' https:/m);
  assert.match(h, /^  X-Content-Type-Options: nosniff$/m);
});
