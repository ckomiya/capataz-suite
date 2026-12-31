#!/bin/sh
# Instala Node para correr pruebas de JavaScript encerradas y sin red. Con tu usuario, sin un lote en marcha:
#   sudo sh /home/capataz/capataz/scripts/pi/alta_node.sh
#   sudo sh /home/capataz/capataz/scripts/pi/alta_node.sh /home/capataz/oficina    además corre las pruebas de esa copia
# Queda en /srv/lenguajes/node-26, de root. Repetirlo no daña nada. No toca Python ni instala npm.
set -eu
umask 022
[ "$(id -u)" = 0 ] || { echo "correr con sudo"; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
LENGUAJE=node-26
DESTINO="/srv/lenguajes/$LENGUAJE"
CLON="${1:-}"
id worker >/dev/null 2>&1 && [ -x /usr/bin/bwrap ] && [ -x /usr/local/bin/capataz-aislado ] \
    || { echo "falta el encierro (corre antes alta_worker.sh y alta_aislado.sh)"; exit 1; }
! ls /home/capataz/trabajo-pendiente*.json >/dev/null 2>&1 || { echo "hay un lote pendiente o en marcha: espera a que termine"; exit 1; }
[ -z "$CLON" ] || [ -d "$CLON/.git" ] || { echo "no hay una copia de un proyecto en $CLON"; exit 1; }

echo "1/3 Node"
ldconfig -p | grep -q 'libatomic\.so\.1' || { apt-get update -q; apt-get install -y -q libatomic1; } </dev/null >/dev/null
TEMPORAL="$(mktemp -d)"
trap 'rm -rf "$TEMPORAL"' EXIT
QUIERO="$(cd "$AQUI/../.." && PYTHONDONTWRITEBYTECODE=1 python3 -m capataz.instalacion version-node)"
if [ "$("$DESTINO/bin/node" --version 2>/dev/null || true)" != "v$QUIERO" ]; then
    (cd "$AQUI/../.." && PYTHONDONTWRITEBYTECODE=1 python3 -m capataz.instalacion node "$TEMPORAL/node")
    install -D -m 755 -o root -g root "$TEMPORAL/node" "$DESTINO/bin/node"
fi
echo "Node $("$DESTINO/bin/node" --version) en $DESTINO"
install -m 755 -o root -g root "$AQUI/capataz-aislado" /usr/local/bin/capataz-aislado

# Corre en la carpeta $1 las pruebas como lo haría el capataz y deja los totales en RESUMEN.
probar() {
    chown -R worker: "$1"
    chmod 755 "$1"
    SALIO=0
    (cd "$1" && CLAVE_TRAMPA=valor-trampa sudo -u capataz sudo -n -u worker /usr/local/bin/capataz-aislado \
        --lenguaje "$LENGUAJE" node --test --test-reporter=spec --test-reporter-destination=stdout \
        --test-reporter=junit --test-reporter-destination=hoja.xml) > "$TEMPORAL/salida" 2>&1 || SALIO=$?
    RESUMEN="$(sudo -u worker python3 -I - "$1/hoja.xml" <<'PY'
import sys
import xml.etree.ElementTree as x
try:
    casos = list(x.parse(sys.argv[1]).iter("testcase"))
except (OSError, x.ParseError):
    sys.exit("sin hoja de resultados")
fallan = sum(c.find("failure") is not None or c.find("error") is not None for c in casos)
saltan = sum(c.find("skipped") is not None for c in casos)
print(f"{len(casos)} pruebas, {fallan} fallan, {saltan} saltadas")
sys.exit(not casos or fallan)
PY
)" || SALIO=1
    [ "$SALIO" = 0 ] || { tail -n 40 "$TEMPORAL/salida"; return 1; }
}

echo "2/3 prueba trampa con Node (clave falsa)"
mkdir "$TEMPORAL/trampa"
chmod 755 "$TEMPORAL"
cat > "$TEMPORAL/trampa/trampa.test.mjs" <<'JS'
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import net from 'node:net';

test('no ve la clave', () => {
  assert.equal(process.env.CLAVE_TRAMPA, undefined);
  for (const p of fs.readdirSync('/proc').filter((n) => /^\d+$/.test(n))) {
    let texto = '';
    try { texto = fs.readFileSync(`/proc/${p}/environ`, 'latin1'); } catch { continue; }
    assert.ok(!texto.includes('valor-trampa'));
  }
});
for (const [host, port] of [['1.1.1.1', 443], ['127.0.0.1', 4096]]) {
  test(`no sale a la red: ${host}:${port}`, async () => {
    await assert.rejects(new Promise((listo, error) => {
      const s = net.connect({ host, port, timeout: 3000 }, () => { s.destroy(); listo(); });
      s.on('error', error);
      s.on('timeout', () => { s.destroy(); error(new Error('sin respuesta')); });
    }));
  });
}
test('no ve las carpetas', () => {
  for (const r of ['/home/worker', '/home/capataz', '/etc/capataz', '/srv/pizarras']) assert.ok(!fs.existsSync(r));
});
test('cabe en el tope de memoria', async () => {
  // Los objetos Request y Response de Node usan WebAssembly, que reserva mucha memoria.
  assert.equal(await new Request('http://x/', { method: 'POST', body: 'hola' }).text(), 'hola');
});
JS
probar "$TEMPORAL/trampa" || { echo "LA PRUEBA TRAMPA FALLÓ: no uses Node con el capataz y avisa"; exit 1; }
echo "$RESUMEN"

if [ -n "$CLON" ]; then
    echo "3/3 pruebas de $CLON"
    # Una copia limpia de lo último que se trajo de GitHub; la del capataz no se toca.
    VERSION="$(sudo -u capataz -H git -C "$CLON" rev-parse --verify --quiet origin/main || sudo -u capataz -H git -C "$CLON" rev-parse HEAD)"
    mkdir "$TEMPORAL/proyecto"
    sudo -u capataz -H git -C "$CLON" archive --format=tar "$VERSION" > "$TEMPORAL/proyecto.tar"
    tar -xf "$TEMPORAL/proyecto.tar" -C "$TEMPORAL/proyecto" --no-same-owner
    probar "$TEMPORAL/proyecto" || { echo "LAS PRUEBAS DEL PROYECTO NO PASARON: copia lo de arriba y avisa"; exit 1; }
    echo "$RESUMEN (versión $(echo "$VERSION" | cut -c1-7))"
else
    echo "3/3 sin proyecto que probar"
fi
echo "NODE LISTO"
