#!/bin/sh
# Instala o actualiza el capataz completo en una máquina Linux con systemd. Desde tu copia, con tu usuario:
#   sudo sh instalar.sh                    instala; repetirlo actualiza y conserva claves, fichas y lotes
#   sudo sh instalar.sh fastapi httpx      además instala esos paquetes de Python para las pruebas de tu proyecto
#   sudo sh instalar.sh --comprobar        solo revisa, no cambia nada
# Primero comprueba y pregunta; hasta ahí no cambia nada. No borra usuarios ni carpetas que no creó, y se detiene si
# encuentra una instalación hecha a mano. No muestra ninguna clave.
set -eu
umask 022
cd "$(dirname "$0")"
AQUI="$(pwd -P)"
CASA=/home/capataz
PROGRAMA="$CASA/capataz"
CONFIG="$CASA/.config/capataz"
FICHA="$PROGRAMA/fichas/ficha.toml"
MARCA=/etc/capataz-instalador
export PYTHONDONTWRITEBYTECODE=1

alto() { echo "ALTO: $1" >&2; exit 1; }
paso() { echo; echo "== $1"; }
como() { sudo -u capataz -H env -u XDG_CONFIG_HOME -u XDG_DATA_HOME "$@"; }   # hay máquinas que los fijan para todos
ayuda() { python3 -m capataz.instalacion "$@"; }   # corre desde $AQUI
en_marcha() { ls "$CASA"/trabajo-pendiente*.json >/dev/null 2>&1 || systemctl is-active --quiet capataz-examen.service; }
leer_ficha() {   # deja NOMBRE, REMOTO, RAMA, CLON, LLAVE y CANAL
    leidos="$(como sh -c 'cd "$1" && python3 -B -m capataz.instalacion datos "$2"' - "$PROGRAMA" "$FICHA")" || return 1
    { read -r NOMBRE; read -r REMOTO; read -r RAMA; read -r CLON; read -r LLAVE; read -r CANAL; } <<DATOS
$leidos
DATOS
}

# --- comprobación final, que también corre sola -----------------------------------------------------------
comprobar() {
    FALLOS=0
    bien() { echo "  bien: $1"; }
    mal() { echo "  MAL: $1"; FALLOS=1; }
    for u in capataz worker revisor monitor; do
        if id "$u" >/dev/null 2>&1; then bien "usuario $u"; else mal "falta el usuario $u"; fi
    done
    v="$(cd / && timeout 60 /opt/opencode/bin/opencode --version 2>/dev/null </dev/null)" || v=""
    if [ "$v" = "$(ayuda version)" ]; then bien "OpenCode $v"; else mal "OpenCode dice «$v» y se esperaba $(ayuda version)"; fi
    for s in capataz-config.service capataz-lanzador.service capataz-lote.path capataz-examen.path; do
        if systemctl is-active --quiet "$s"; then bien "$s"; else mal "$s no está en marcha: journalctl -u $s -n 20"; fi
    done
    if [ -e /etc/systemd/system/capataz-monitor.service ]; then
        if systemctl is-active --quiet capataz-monitor.service; then bien "capataz-monitor.service"
        else mal "capataz-monitor.service no está en marcha: journalctl -u capataz-monitor -n 20"; fi
    fi
    if python3 -c 'import urllib.request as u; u.urlopen("http://127.0.0.1:8091/", timeout=10)' 2>/dev/null; then
        bien "el configurador responde"
    else mal "el configurador no responde en 127.0.0.1:8091"; fi
    for f in "$CONFIG"/opencode_clave "$CONFIG"/opencode_clave_worker "$CONFIG"/web_clave "$CONFIG"/telegram_token; do
        [ -e "$f" ] || continue
        if [ "$(stat -c '%a %U' "$f")" = "600 capataz" ]; then bien "solo capataz lee $(basename "$f")"
        else mal "$(basename "$f") debería ser de capataz y tener permisos 600"; fi
    done
    if [ ! -f "$FICHA" ] || ! leer_ficha; then mal "la ficha $FICHA falta o tiene errores"
    else
        if como sh -c 'cd "$1" && python3 -B -m capataz comprobar --ficha "$2"' - "$PROGRAMA" "$FICHA"; then
            bien "worker y revisor responden"
        else mal "revisa los agentes de arriba"; fi
        if [ -d "$CLON/.git" ] && git_proyecto ls-remote --exit-code "$REMOTO" "refs/heads/$RAMA" >/dev/null 2>&1; then
            bien "acceso a $NOMBRE en GitHub"
        else mal "el capataz todavía no puede leer $NOMBRE ($REMOTO, rama $RAMA)"; fi
    fi
    [ "$FALLOS" = 0 ]
}
git_proyecto() {
    (cd / && como env GIT_TERMINAL_PROMPT=0 \
        GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=15 -i $LLAVE -o IdentitiesOnly=yes" git "$@" </dev/null)
}

[ "$(id -u)" = 0 ] || alto "corre con sudo: sudo sh instalar.sh"
if [ "${1:-}" = --comprobar ]; then
    [ -e "$MARCA" ] || alto "aquí no hay una instalación hecha con instalar.sh"
    if comprobar; then echo "TODO BIEN"; exit 0; fi
    echo "HAY PUNTOS POR RESOLVER"; exit 1
fi

# --- 1. comprobaciones: nada cambia hasta terminarlas ------------------------------------------------------
paso "1/8 Comprobar el sistema"
for p in "$@"; do
    case "$p" in ""|-*|*[!A-Za-z0-9._=\<\>~!,-]*) alto "no entiendo «$p». Uso: sudo sh instalar.sh [--comprobar | PAQUETE...]" ;; esac
done
case "$AQUI/" in "$PROGRAMA"/*) alto "corre instalar.sh desde tu copia descargada, no desde la instalada" ;; esac
[ "$(uname -s)" = Linux ] && [ -d /run/systemd/system ] || alto "hace falta Linux con systemd"
[ "$(getconf LONG_BIT)" = 64 ] || alto "hace falta un sistema de 64 bits"
[ -x /usr/bin/python3 ] && /usr/bin/python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' \
    || alto "hace falta Python 3.11 o superior en /usr/bin/python3"
python3 -c 'from capataz.instalacion import plataforma; plataforma()' 2>/dev/null \
    || alto "no hay OpenCode para esta máquina ($(uname -m)): hace falta x86_64 o arm64"
command -v sudo >/dev/null || alto "hace falta sudo"

if [ ! -e "$MARCA" ]; then
    for u in capataz worker revisor monitor capataz-consumo; do
        ! id "$u" >/dev/null 2>&1 || alto "ya existe el usuario «$u». No toco una instalación que no hice yo"
    done
    for r in "$CASA" /opt/opencode /opt/capataz-monitor /srv/pizarras /srv/venv-worker /srv/trabajo-worker \
             /srv/revisor-trabajo /etc/capataz /etc/sudoers.d/capataz-worker /usr/local/bin/capataz-aislado; do
        [ ! -e "$r" ] || alto "ya existe $r. No toco una instalación que no hice yo"
    done
    python3 - <<'PY' || exit 1
import socket, sys
for puerto in (4096, 4097, 8090, 8091):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", puerto))
        except OSError:
            sys.exit(f"ALTO: otro programa usa el puerto {puerto}")
PY
elif en_marcha; then
    alto "hay un lote o un examen de modelos en marcha: espera a que termine"
fi
# Si una actualización se cortó justo al cambiar el programa, el anterior (con sus fichas) sigue al lado.
[ -e "$PROGRAMA" ] || [ ! -e "$PROGRAMA.vieja" ] || mv "$PROGRAMA.vieja" "$PROGRAMA"
FALTAN=""
command -v git >/dev/null || FALTAN="$FALTAN git"
command -v ssh-keygen >/dev/null || FALTAN="$FALTAN openssh-client"
[ -x /usr/bin/bwrap ] || FALTAN="$FALTAN bubblewrap"
python3 -c 'import ensurepip, venv' 2>/dev/null || FALTAN="$FALTAN python3-venv"
[ -e /etc/ssl/certs/ca-certificates.crt ] || FALTAN="$FALTAN ca-certificates"
[ -z "$FALTAN" ] || command -v apt-get >/dev/null || alto "instala primero:$FALTAN"
echo "Sistema correcto.${FALTAN:+ Se instalarán con apt:$FALTAN}"

# --- 2. preguntas ------------------------------------------------------------------------------------------
paso "2/8 Tu proyecto"
pregunta() { printf '%s' "$1"; IFS= read -r respuesta || alto "falta una respuesta"; }
oculta() {   # lo escrito no se ve ni queda en ningún registro
    printf '%s' "$1"
    if [ -t 0 ]; then
        trap 'stty echo' EXIT; trap 'exit 130' INT TERM
        stty -echo; IFS= read -r respuesta || respuesta=""; stty echo; echo
        trap - EXIT INT TERM
    else IFS= read -r respuesta || respuesta=""; echo; fi
}
PROYECTO_NUEVO=""
TOKEN="" CHAT="" CANAL_NUEVO=archivo
if [ -f "$FICHA" ]; then
    echo "Se conserva la ficha que ya tienes: $FICHA"
else
    PROYECTO_NUEVO=1
    while :; do
        pregunta "Nombre corto del proyecto (por ejemplo mi-tienda): "; P_NOMBRE="$respuesta"
        pregunta "Dirección en GitHub (https://github.com/usuario/proyecto): "; P_DIRECCION="$respuesta"
        pregunta "Rama principal [main]: "; P_RAMA="${respuesta:-main}"
        ayuda revisar "$P_NOMBRE" "$P_DIRECCION" "$P_RAMA" >/dev/null && break
        echo "Probemos otra vez."
    done
    pregunta "¿Quieres avisos y botones por Telegram? Necesitas un bot propio [s/N]: "
    case "$respuesta" in
        s|S|si|SI|Si|sí|Sí|SÍ)
            oculta "Token del bot (no se ve al escribir): "; TOKEN="$respuesta"
            pregunta "Número de tu chat: "; CHAT="$respuesta"
            case "$TOKEN" in ""|*[!A-Za-z0-9:_-]*) alto "ese token no tiene la forma de uno de Telegram" ;; esac
            case "${CHAT#-}" in ""|*[!0-9]*) alto "el chat debe ser un número" ;; esac
            CANAL_NUEVO=telegram ;;
    esac
fi

# --- 3. usuario y programa: desde aquí cambia la máquina ---------------------------------------------------
paso "3/8 Usuario y programa"
if [ -n "$FALTAN" ]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q </dev/null >/dev/null
    # shellcheck disable=SC2086
    apt-get install -y -q $FALTAN </dev/null >/dev/null || alto "apt no pudo instalar:$FALTAN"
fi
echo "Instalado con instalar.sh. No borres este archivo: permite actualizar." > "$MARCA"
id capataz >/dev/null 2>&1 || useradd -m -s /bin/bash capataz
passwd -l capataz >/dev/null
chmod 700 "$CASA"
como sh -c 'umask 077; mkdir -p "$HOME/.ssh" "$HOME/.config/capataz"; chmod 700 "$HOME/.ssh" "$HOME/.config" "$HOME/.config/capataz"'
# El valor llega por la entrada, nunca como argumento. El chmod hace falta: con permisos heredados (ACL) umask no manda.
guardar() { como sh -c 'umask 077; : > "$1"; chmod 600 "$1"; cat > "$1"' - "$CONFIG/$1"; }
if [ "$CANAL_NUEVO" = telegram ]; then
    printf '%s\n' "$TOKEN" | guardar telegram_token
    printf '%s\n' "$CHAT" | guardar telegram_chat_id
fi
TOKEN=""
# El programa instalado es de root: la cuenta capataz lo corre pero no lo cambia. Se arma al lado y se cambia de una vez.
rm -rf "$PROGRAMA.nueva" "$PROGRAMA.vieja"
mkdir "$PROGRAMA.nueva"
tar -C "$AQUI" --exclude=./.git --exclude=./fichas --exclude=__pycache__ --exclude=.pytest_cache -cf - . \
    | tar -C "$PROGRAMA.nueva" --no-same-owner -xf -
if [ -d "$PROGRAMA/fichas" ]; then cp -a "$PROGRAMA/fichas" "$PROGRAMA.nueva/fichas"
else mkdir "$PROGRAMA.nueva/fichas"; fi
chown -R root:root "$PROGRAMA.nueva"
chmod -R u=rwX,go=rX "$PROGRAMA.nueva"
if [ -n "$PROYECTO_NUEVO" ]; then
    ayuda ficha "$AQUI/ejemplos/pi/ficha.toml" "$P_NOMBRE" "$P_DIRECCION" "$P_RAMA" "$CANAL_NUEVO" \
        > "$PROGRAMA.nueva/fichas/ficha.toml" || alto "no pude escribir la ficha"
fi
[ ! -e "$PROGRAMA" ] || mv "$PROGRAMA" "$PROGRAMA.vieja"
mv "$PROGRAMA.nueva" "$PROGRAMA"
rm -rf "$PROGRAMA.vieja"
echo "Programa en $PROGRAMA"

# --- 4. claves ---------------------------------------------------------------------------------------------
paso "4/8 Claves"
[ -s "$CONFIG/opencode_clave" ] || python3 -c 'import secrets; print(secrets.token_urlsafe(32))' | guardar opencode_clave
leer_ficha || alto "la ficha $FICHA tiene errores"
[ -s "$LLAVE" ] || como ssh-keygen -q -t ed25519 -N "" -C "capataz-$NOMBRE" -f "$LLAVE" </dev/null
chmod 600 "$LLAVE"   # ssh se niega a usarla con otros permisos
if ! como ssh-keygen -F github.com >/dev/null 2>&1; then
    HUESPED="$(ayuda github)" || alto "sin esas llaves no puedo reconocer a GitHub"
    printf '%s\n' "$HUESPED" | como sh -c 'umask 077; cat >> "$HOME/.ssh/known_hosts"'
fi
echo "Claves internas listas (no se muestran)."
if [ ! -s "$CONFIG/web_clave" ]; then
    echo "Elige la contraseña del configurador (8 caracteres o más)."
    intentos=0
    until como sh -c 'cd "$1" && python3 -B -m capataz web-clave' - "$PROGRAMA"; do
        intentos=$((intentos + 1)); [ "$intentos" -lt 3 ] || alto "sin contraseña no hay configurador: corre esto otra vez"
    done
fi

# --- 5. OpenCode -------------------------------------------------------------------------------------------
paso "5/8 OpenCode"
QUIERO="$(ayuda version)"
TENGO="$(cd / && timeout 60 /opt/opencode/bin/opencode --version 2>/dev/null </dev/null)" || TENGO=""
if [ "$TENGO" != "$QUIERO" ]; then
    echo "Descargando la versión $QUIERO"
    BAJADA="$(mktemp -d)"
    trap 'rm -rf "$BAJADA"' EXIT
    ayuda opencode "$BAJADA/opencode" || exit 1
    install -D -m 755 -o root -g root "$BAJADA/opencode" /opt/opencode/bin/opencode
    rm -rf "$BAJADA"; trap - EXIT
fi
echo "OpenCode $QUIERO, con la huella comprobada al descargarlo."

# --- 6. worker, revisor y pruebas aisladas -----------------------------------------------------------------
paso "6/8 Worker, revisor y pruebas aisladas"
DESDE_INSTALADOR=1 sh "$AQUI/scripts/pi/alta_worker.sh" "$@" </dev/null
sh "$AQUI/scripts/pi/alta_aislado.sh" </dev/null

# --- 7. configurador, monitor y avisos ---------------------------------------------------------------------
paso "7/8 Configurador, monitor y avisos"
VECINA="$(dirname "$AQUI")"
if [ -f "$VECINA/monitor/monitor/servidor.py" ]; then
    MONITOR_LOCAL="$VECINA/monitor" OFICINA_LOCAL="$VECINA/oficina" sh "$AQUI/scripts/pi/alta_monitor_servicio.sh" </dev/null
else
    sh "$AQUI/scripts/pi/alta_monitor.sh" </dev/null   # la carpeta de pizarras hace falta igual
    echo "Sin monitor: no está la carpeta $VECINA/monitor."
fi
sh "$AQUI/scripts/pi/alta_config.sh" </dev/null
[ "$CANAL" != telegram ] || sh "$AQUI/scripts/pi/alta_escucha.sh" </dev/null

# --- 8. acceso al proyecto ---------------------------------------------------------------------------------
paso "8/8 Acceso a tu proyecto"
traer() { [ -d "$CLON/.git" ] || git_proyecto clone --quiet --branch "$RAMA" "$REMOTO" "$CLON" 2>/dev/null; }
PENDIENTE=""
if ! traer; then
    PAGINA="$(printf '%s' "$REMOTO" | sed -n 's#^git@github.com:\(.*\)\.git$#https://github.com/\1/settings/keys/new#p')"
    echo "Pega esta llave pública en ${PAGINA:-tu repositorio} y marca «Allow write access»:"
    echo
    cat "$LLAVE.pub"
    echo
    printf 'Cuando la hayas guardado, pulsa Enter (o escribe «luego»): '
    IFS= read -r respuesta || respuesta=luego
    echo
    if [ "$respuesta" = luego ] || ! traer; then
        PENDIENTE="El capataz todavía no puede leer tu proyecto. Pega la llave y corre esto otra vez."
    fi
fi

echo
if [ -n "$PENDIENTE" ]; then
    echo "INSTALADO, FALTA UN PASO: $PENDIENTE"
    exit 0
fi
paso "Comprobación"
if comprobar; then
    echo
    echo "INSTALACIÓN CORRECTA"
    echo "Protege la rama «$RAMA» en GitHub: el capataz sube ramas de lote y tú las fusionas."
    echo "Configurador: http://127.0.0.1:8091 (en esta máquina)"
else
    echo
    echo "INSTALADO, CON PUNTOS POR RESOLVER (los que dicen MAL). Para revisar otra vez: sudo sh instalar.sh --comprobar"
    exit 1
fi
