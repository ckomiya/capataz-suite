#!/bin/sh
# Instala o actualiza en la Pi el envio del resumen publico a PERLA. Con tu usuario:
#   sudo sh /home/capataz/capataz/scripts/pi/alta_perla.sh https://DOMINIO-DE-PERLA
# Corre como el usuario «perla», que no puede leer las pizarras: solo pregunta al monitor en 127.0.0.1. La primera vez
# pide la clave de envio (sin mostrarla) y la guarda en un archivo que solo root y «perla» pueden leer.
# No abre puertos. Repetirlo actualiza el programa; para cambiar la clave, borrar /etc/capataz-perla/clave y correrlo.
# Para quitarlo: sudo systemctl disable --now capataz-perla
set -eu
[ "$(id -u)" = 0 ] || { echo "correr con sudo"; exit 1; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
DESTINO=/opt/capataz-perla
CLAVE_ARCHIVO=/etc/capataz-perla/clave
URL="${1:-}"
case "$URL" in
    https://*) ;;
    *) echo "uso: sudo sh alta_perla.sh https://DOMINIO-DE-PERLA"; exit 1 ;;
esac
URL="${URL%/}"
case "$URL" in *[!A-Za-z0-9.:/-]*) echo "la direccion tiene caracteres que no van"; exit 1 ;; esac
systemctl is-active --quiet capataz-monitor.service || { echo "falta el monitor (alta_monitor_servicio.sh)"; exit 1; }

id perla >/dev/null 2>&1 || useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin perla

install -d -m 750 -g perla /etc/capataz-perla
if [ ! -s "$CLAVE_ARCHIVO" ]; then
    printf 'Pega la clave de envio de PERLA (no se vera) y pulsa Enter: '
    trap 'stty echo 2>/dev/null || true' EXIT
    trap 'exit 1' INT TERM
    stty -echo 2>/dev/null || true
    IFS= read -r CLAVE
    stty echo 2>/dev/null || true
    trap - EXIT INT TERM
    echo
    [ "${#CLAVE}" -ge 32 ] || { echo "la clave debe tener al menos 32 caracteres; no se guardo nada"; exit 1; }
    ( umask 027; printf '%s\n' "$CLAVE" > "$CLAVE_ARCHIVO" )
    chgrp perla "$CLAVE_ARCHIVO"
    chmod 640 "$CLAVE_ARCHIVO"
fi

install -d -m 755 "$DESTINO" "$DESTINO/capataz"
install -m 644 "$AQUI/../../capataz/perla.py" "$DESTINO/capataz/perla.py"
: > "$DESTINO/capataz/__init__.py"
chmod 644 "$DESTINO/capataz/__init__.py"

cat > /etc/systemd/system/capataz-perla.service <<UNIDAD
[Unit]
Description=Envio del resumen publico a PERLA
After=capataz-monitor.service network-online.target
Wants=network-online.target

[Service]
User=perla
Group=perla
WorkingDirectory=$DESTINO
ExecStart=/usr/bin/python3 -B -u -m capataz.perla --destino $URL/estado --clave-archivo $CLAVE_ARCHIVO --estado /var/lib/capataz-perla
StateDirectory=capataz-perla
Restart=on-failure
RestartSec=60
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
CapabilityBoundingSet=
InaccessiblePaths=-/srv/pizarras

[Install]
WantedBy=multi-user.target
UNIDAD
systemctl daemon-reload
systemctl enable --quiet capataz-perla.service
systemctl restart capataz-perla.service
sleep 3
systemctl is-active --quiet capataz-perla.service \
    || { echo "no arranco: journalctl -u capataz-perla -n 20"; exit 1; }
echo "PERLA en marcha. Si algo falla al enviar, se ve con: journalctl -u capataz-perla -n 20"
