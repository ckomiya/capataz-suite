#!/bin/sh
# Instala o actualiza el monitor como servicio en la Pi. Uso, con tu usuario:  sudo sh alta_monitor_servicio.sh
# Copia «monitor/» de la rama main de capataz-monitor a /opt/capataz-monitor (de root) y lo corre como el usuario
# «monitor», que solo lee /srv/pizarras. Escucha en 127.0.0.1; no configura Tailscale: imprime la orden al final.
# Tambien instala la oficina animada (capataz-oficina, solo lectura) en /oficina/. La primera vez crea su llave y dice
# donde pegarla; mientras falte, el monitor queda instalado sin la oficina.
# Con MONITOR_LOCAL=CARPETA (y OFICINA_LOCAL=CARPETA) los toma de esas carpetas en vez de GitHub: asi lo usa instalar.sh.
# Se puede correr de nuevo sin danar nada.
set -eu
[ "$(id -u)" = 0 ] || { echo "correr con sudo"; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
CLON=/home/capataz/monitor-lote
LLAVE=/home/capataz/.ssh/monitor_escritura
OFICINA_CLON=/home/capataz/oficina
OFICINA_LLAVE=/home/capataz/.ssh/oficina_lectura
DESTINO=/opt/capataz-monitor
PUERTO=8090
MONITOR_LOCAL="${MONITOR_LOCAL:-}"
OFICINA_LOCAL="${OFICINA_LOCAL:-}"
[ -n "$MONITOR_LOCAL" ] || [ -d "$CLON/.git" ] || { echo "falta la copia de capataz-monitor en $CLON"; exit 1; }
sh "$AQUI/alta_monitor.sh"   # usuario «monitor» y permisos de /srv/pizarras

cd /
NUEVO="$(mktemp -d)"
trap 'rm -rf "$NUEVO"' EXIT
if [ -n "$MONITOR_LOCAL" ]; then
    tar -C "$MONITOR_LOCAL" --exclude=__pycache__ -cf "$NUEVO/monitor.tar" monitor
else
    # La oficina se busca en la misma cuenta de GitHub que el monitor.
    CUENTA="$(sudo -u capataz -H git -C "$CLON" remote get-url origin | sed -n 's#^.*[:/]\([^/:]*\)/[^/]*$#\1#p')"
    OFICINA_REPO="${OFICINA_REPO:-git@github.com:$CUENTA/capataz-oficina.git}"
    sudo -u capataz -H env GIT_SSH_COMMAND="ssh -o BatchMode=yes -i $LLAVE -o IdentitiesOnly=yes" \
        git -C "$CLON" fetch --quiet origin "+refs/heads/main:refs/remotes/origin/main"
    sudo -u capataz -H git -C "$CLON" archive --format=tar origin/main monitor > "$NUEVO/monitor.tar"
fi
tar -xf "$NUEVO/monitor.tar" -C "$NUEVO" --no-same-owner --no-same-permissions
grep -q -- "--host-permitido" "$NUEVO/monitor/servidor.py" \
    || { echo "main de capataz-monitor no tiene --host-permitido: fusiona primero su PR"; exit 1; }
install -d -m 755 "$DESTINO"
rm -rf "$DESTINO/monitor"
cp -r "$NUEVO/monitor" "$DESTINO/monitor"

# Oficina animada: opcional. Si algo falla se conserva la copia anterior y el monitor se instala igual.
git_oficina() {
    sudo -u capataz -H env GIT_SSH_COMMAND="ssh -o BatchMode=yes -i $OFICINA_LLAVE -o IdentitiesOnly=yes" git "$@"
}
traer_oficina() {
    if [ -n "$OFICINA_LOCAL" ]; then
        tar -C "$OFICINA_LOCAL" -cf "$NUEVO/oficina.tar" privada.html estilos.css js || return 1
    else
        [ -d "$OFICINA_CLON/.git" ] || git_oficina init --quiet "$OFICINA_CLON" || return 1
        git_oficina -C "$OFICINA_CLON" fetch --quiet --depth 1 "$OFICINA_REPO" \
            "+refs/heads/main:refs/remotes/origin/main" || return 1
        git_oficina -C "$OFICINA_CLON" archive --format=tar origin/main privada.html estilos.css js \
            > "$NUEVO/oficina.tar" || return 1
    fi
    mkdir "$NUEVO/oficina" || return 1
    tar -xf "$NUEVO/oficina.tar" -C "$NUEVO/oficina" --no-same-owner --no-same-permissions || return 1
    rm -rf "$DESTINO/oficina" && cp -r "$NUEVO/oficina" "$DESTINO/oficina"
}
OFICINA=""
AVISO_OFICINA=""
if ! grep -q -- "--oficina" "$NUEVO/monitor/servidor.py"; then
    AVISO_OFICINA="Oficina: sin instalar. main de capataz-monitor aun no la admite: fusiona el lote L-009 y corre esto otra vez."
elif [ -n "$MONITOR_LOCAL" ] && [ ! -f "$OFICINA_LOCAL/privada.html" ]; then
    AVISO_OFICINA="Oficina: sin instalar, no esta su carpeta."
else
    [ -n "$OFICINA_LOCAL" ] || [ -f "$OFICINA_LLAVE" ] \
        || sudo -u capataz -H ssh-keygen -q -t ed25519 -N "" -C capataz-oficina-lectura -f "$OFICINA_LLAVE"
    if traer_oficina; then
        AVISO_OFICINA="Oficina: instalada. Se abre en la direccion del monitor, terminada en /oficina/"
    else
        AVISO_OFICINA="Oficina: no se pudo leer capataz-oficina. Si es la primera vez, pega esta llave en GitHub
  (capataz-oficina > Settings > Deploy keys > Add deploy key, SIN marcar «Allow write access») y corre esto otra vez:
  $(cat "$OFICINA_LLAVE.pub")"
    fi
    [ ! -f "$DESTINO/oficina/privada.html" ] || OFICINA=" --oficina $DESTINO/oficina"
fi
chown -R root:root "$DESTINO"
chmod -R u=rwX,go=rX "$DESTINO"

# Las pizarras que ya existen quedan legibles para el grupo (las nuevas ya nacen asi).
chgrp -R monitor /srv/pizarras
chmod -R g+rX /srv/pizarras

# Nombres con los que se puede llegar por Tailscale (ademas de 127.0.0.1 y localhost).
NOMBRES=""
if command -v tailscale >/dev/null 2>&1; then
    NOMBRES="$(tailscale status --json | python3 -c '
import json, re, sys
yo = json.load(sys.stdin).get("Self") or {}
completo = (yo.get("DNSName") or "").rstrip(".")
vistos = [completo, completo.split(".")[0]] + list(yo.get("TailscaleIPs") or [])[:1]
print(" ".join(n for n in vistos if re.fullmatch(r"[A-Za-z0-9.-]+", n)))
')"
fi
EXTRA=""
for n in $NOMBRES; do EXTRA="$EXTRA --host-permitido $n"; done

cat > /etc/systemd/system/capataz-monitor.service <<UNIDAD
[Unit]
Description=Monitor del capataz (solo lectura, 127.0.0.1:$PUERTO)

[Service]
User=monitor
Group=monitor
WorkingDirectory=$DESTINO
ExecStart=/usr/bin/python3 -B -u -m monitor --pizarras /srv/pizarras --puerto $PUERTO$OFICINA$EXTRA
Restart=on-failure
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
CapabilityBoundingSet=
IPAddressDeny=any
IPAddressAllow=localhost

[Install]
WantedBy=multi-user.target
UNIDAD
systemctl daemon-reload
systemctl enable --quiet capataz-monitor.service
systemctl restart capataz-monitor.service
sleep 2
systemctl is-active --quiet capataz-monitor.service \
    || { echo "el monitor no arranco: journalctl -u capataz-monitor -n 20"; exit 1; }
python3 - "$PUERTO" <<'PY'
import json, sys, urllib.request
lotes = json.load(urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[1]}/api/lotes", timeout=10))
print(f"Monitor en marcha. Lotes que ve: {len(lotes)}")
for x in lotes:
    print(f"  {x['carpeta']}: {x['resultado']}")
PY
echo "Para verlo desde el celular (primero mira que no pise nada: tailscale serve status):"
echo "  sudo tailscale serve --bg --https=8443 http://127.0.0.1:$PUERTO"
echo "  y abre https://NOMBRE-DE-LA-PI:8443 (con http los celulares no abren direcciones ts.net)"
echo "Nombres aceptados:${NOMBRES:+ $NOMBRES}"
echo "$AVISO_OFICINA"
