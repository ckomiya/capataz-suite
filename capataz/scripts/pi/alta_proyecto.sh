#!/bin/sh
# Añade un proyecto al capataz, o completa lo que le falte a uno ya añadido. Con tu usuario:
#   sudo sh /home/capataz/capataz/scripts/pi/alta_proyecto.sh
# Pregunta la dirección de GitHub, crea la ficha y la llave, copia el proyecto y sube una rama con la skill para planificar.
# Repetirlo no pisa nada. No muestra ninguna clave privada. instalar.sh lo usa con FICHA=... y sin preguntas.
# Sale con 3 si queda un paso de la persona.
set -eu
umask 022
[ "$(id -u)" = 0 ] || { echo "correr con sudo"; exit 1; }
CASA=/home/capataz
PROGRAMA="$CASA/capataz"
FICHA="${FICHA:-}"
alto() { echo "ALTO: $1" >&2; exit 1; }
id capataz >/dev/null 2>&1 && [ -d "$PROGRAMA" ] || alto "falta el capataz (corre antes instalar.sh)"
como() { (cd / && sudo -u capataz -H env -u XDG_CONFIG_HOME -u XDG_DATA_HOME PYTHONDONTWRITEBYTECODE=1 "$@"); }
ayuda() { como sh -c 'cd "$1" && shift && exec python3 -B -m "$@"' - "$PROGRAMA" "$@" </dev/null; }
pregunta() { printf '%s' "$1"; IFS= read -r respuesta || alto "falta una respuesta"; }

if [ -z "$FICHA" ]; then
    CARPETA="$(ayuda capataz.proyecto carpeta)"
    while :; do
        pregunta "Dirección en GitHub (https://github.com/usuario/proyecto): "; DIRECCION="$respuesta"
        FICHA="$(ayuda capataz.proyecto buscar "$DIRECCION")" && break
        echo "Probemos otra vez."
    done
    if [ -n "$FICHA" ]; then
        echo "Ese proyecto ya tiene ficha ($FICHA). Completo lo que falte."
    else
        NUEVA="$(mktemp)"
        trap 'rm -f "$NUEVA"' EXIT
        while :; do
            pregunta "Nombre corto (por ejemplo mi-tienda): "; NOMBRE="$respuesta"
            pregunta "Rama principal [main]: "; RAMA="${respuesta:-main}"
            ayuda capataz.proyecto ficha "$NOMBRE" "$DIRECCION" "$RAMA" > "$NUEVA" && break
            echo "Probemos otra vez."
        done
        FICHA="$CARPETA/ficha-$NOMBRE.toml"
        install -m 644 -o "$(stat -c %u "$CARPETA")" -g "$(stat -c %g "$CARPETA")" "$NUEVA" "$FICHA"
        echo "Ficha creada: $FICHA (mismos agentes y avisos que ficha.toml)"
    fi
fi

leidos="$(ayuda capataz.instalacion datos "$FICHA")" || alto "la ficha $FICHA tiene errores"
{ read -r NOMBRE; read -r REMOTO; read -r RAMA; read -r CLON; read -r LLAVE; read -r _; } <<DATOS
$leidos
DATOS

como sh -c 'umask 077; mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"'
como test -s "$LLAVE" || como ssh-keygen -q -t ed25519 -N "" -C "capataz-$NOMBRE" -f "$LLAVE" </dev/null
como chmod 600 "$LLAVE"   # ssh se niega a usarla con otros permisos
if ! como ssh-keygen -F github.com >/dev/null 2>&1; then
    HUESPED="$(ayuda capataz.instalacion github)" || alto "sin esas llaves no puedo reconocer a GitHub"
    printf '%s\n' "$HUESPED" | como sh -c 'umask 077; cat >> "$HOME/.ssh/known_hosts"'
fi

git_proyecto() {
    como env GIT_TERMINAL_PROMPT=0 \
        GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=15 -i $LLAVE -o IdentitiesOnly=yes" git "$@" </dev/null
}
# 0 = copiado; 1 = GitHub no deja leer; 2 = se lee, pero no hay esa rama
traer() {
    CODIGO=0
    git_proyecto ls-remote --exit-code "$REMOTO" "refs/heads/$RAMA" >/dev/null 2>&1 || CODIGO=$?
    [ "$CODIGO" != 2 ] || return 2
    [ "$CODIGO" = 0 ] || return 1
    como test -d "$CLON/.git" || git_proyecto clone --quiet --branch "$RAMA" "$REMOTO" "$CLON" || return 1
    git_proyecto -C "$CLON" fetch --quiet --prune "$REMOTO" "+refs/heads/$RAMA:refs/remotes/origin/$RAMA" \
        "+refs/heads/capataz/inicio*:refs/remotes/origin/capataz/inicio*" || return 1
}
pagina() { printf '%s' "$REMOTO" | sed -n 's#^git@github.com:\(.*\)\.git$#https://github.com/\1/settings/keys/new#p'; }
mostrar_llave() {
    PAGINA="$(pagina)"
    echo "Abre ${PAGINA:-«Settings > Deploy keys > Add deploy key» en tu repositorio}"
    echo "- En «Title» escribe capataz."
    echo "- En «Key» pega esta línea completa, que es la llave pública:"
    echo
    como cat "$LLAVE.pub"
    echo
    echo "- Marca «Allow write access» y pulsa «Add key»."
}
OTRA_VEZ="corre esto otra vez: sudo sh $PROGRAMA/scripts/pi/alta_proyecto.sh"

R=0; traer || R=$?
if [ "$R" = 1 ]; then
    mostrar_llave
    printf 'Cuando la hayas guardado, pulsa Enter (o escribe «luego»): '
    IFS= read -r respuesta || respuesta=luego
    echo
    if [ "$respuesta" != luego ]; then R=0; traer || R=$?; fi
fi
case "$R" in
    1) echo "FALTA UN PASO: el capataz todavía no puede leer $NOMBRE. Pega la llave y $OTRA_VEZ"; exit 3 ;;
    2) echo "FALTA UN PASO: $NOMBRE no tiene la rama «$RAMA». Si el repositorio está vacío, crea un primer archivo en GitHub (por ejemplo README.md) y $OTRA_VEZ"
       exit 3 ;;
esac
echo "Copia del proyecto: $CLON"

if ! MENSAJE="$(ayuda capataz.proyecto inicio "$FICHA" 2>&1)"; then
    echo "$MENSAJE"
    PAGINA="$(pagina)"
    echo "FALTA UN PASO: no pude subir los archivos de inicio. Lo más común: la llave está en GitHub sin «Allow write access»."
    echo "Bórrala en ${PAGINA%/new}, pégala otra vez con esa casilla marcada y $OTRA_VEZ"
    mostrar_llave
    exit 3
fi
echo "$MENSAJE"
[ -z "${DESDE_INSTALADOR:-}" ] || exit 0
echo
echo "PROYECTO LISTO: $NOMBRE"
echo "- Protege la rama «$RAMA» en GitHub: el capataz sube ramas de lote y tú las fusionas."
echo "- Revisa en el configurador qué workers y revisores lo atienden (tarda hasta un minuto en aparecer)."
echo "- Después de fusionar los archivos de inicio, haz git pull en tu computadora y abre Claude Code en el proyecto."
echo "- Si sus pruebas usan otros paquetes: sudo sh $PROGRAMA/scripts/pi/alta_worker.sh PAQUETE..."
