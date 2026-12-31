#!/bin/sh
# Prueba instalar.sh de principio a fin. SOLO en una máquina desechable: crea usuarios y servicios de verdad.
#   sudo env MAQUINA_DESECHABLE=1 sh tests/instalador/prueba.sh CARPETA_DEL_CAPATAZ
# La carpeta debe tener la ficha de ejemplo pública (en la suite ya está). No usa modelos: el lote lo hace un agente falso.
set -eu
[ "${MAQUINA_DESECHABLE:-}" = 1 ] || { echo "solo en una máquina desechable: MAQUINA_DESECHABLE=1"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "correr con sudo"; exit 1; }
CODIGO="$(cd "${1:?falta la carpeta del capataz}" && pwd)"
DATOS="$(cd "$(dirname "$0")" && pwd)"
CASA=/home/capataz
FICHA="$CASA/capataz/fichas/ficha.toml"
SALIDA="$(mktemp -d)"
CLAVE_WEB=contrasena-de-prueba
paso() { echo; echo "##### $1"; }
mal() { echo "FALLÓ: $1"; exit 1; }
huellas() { find "$CASA/.config/capataz" "$CASA/.ssh" "$CASA/capataz/fichas" -type f ! -name '*.json' -exec sha256sum {} + | sort -k2; }
instalar() { (cd "$CODIGO" && sh instalar.sh "$@") > "$SALIDA/ultima" 2>&1 || { cat "$SALIDA/ultima"; return 1; }; cat "$SALIDA/ultima"; }

paso "1. Se detiene sin cambiar nada si encuentra una instalación ajena"
mkdir /srv/pizarras
if instalar < /dev/null; then mal "siguió con /srv/pizarras ajena"; fi
grep -q "No toco una instalación que no hice yo" "$SALIDA/ultima" || mal "no dijo por qué se detuvo"
! id capataz >/dev/null 2>&1 && [ ! -e /etc/capataz-instalador ] || mal "cambió algo antes de comprobar"
rmdir /srv/pizarras

paso "2. Instala desde cero (la llave todavía no está en GitHub)"
printf '%s\n' "Nombre malo" "https://github.com/alguien/proyecto-inventado" "" \
    "calculadora" "https://github.com/alguien/proyecto-inventado" "" "n" "$CLAVE_WEB" "$CLAVE_WEB" "luego" | instalar
grep -q "INSTALADO, FALTA UN PASO" "$SALIDA/ultima" || mal "no avisó de la llave pendiente"
[ "$(/opt/opencode/bin/opencode --version)" = 1.19.6 ] || mal "OpenCode no es la versión fijada"
for f in "$CASA/.config/capataz/opencode_clave" "$CASA/.config/capataz/opencode_clave_worker"; do
    ! grep -qF "$(cat "$f")" "$SALIDA/ultima" || mal "mostró la clave $f"
done
! grep -qF "$CLAVE_WEB" "$SALIDA/ultima" || mal "mostró la contraseña del configurador"

[ "$(stat -c %a /etc/capataz-instalador)" = 644 ] || mal "la marca del instalador tiene permisos de más"

for f in "$CASA"/.config/capataz/*clave* "$CASA"/.ssh/calculadora_escritura /etc/capataz/*.env; do
    [ "$(stat -c %a "$f")" = 600 ] || mal "$f no quedó con permisos 600"
done

paso "3. Un proyecto inventado en lugar de GitHub"
git init -q --bare /srv/proyecto-inventado.git
(
    TRABAJO="$(mktemp -d)"
    cp -r "$DATOS/proyecto/." "$TRABAJO"
    cd "$TRABAJO"
    git init -q -b main .
    git add -A
    git -c user.name=Prueba -c user.email=prueba@example.com commit -q -m "Proyecto inventado"
    git push -q /srv/proyecto-inventado.git main
)
chown -R capataz:capataz /srv/proyecto-inventado.git
sed -i 's#^remoto = .*#remoto = "/srv/proyecto-inventado.git"#' "$FICHA"

paso "4. Agente falso y segunda instalación: conserva claves y fichas"
huellas > "$SALIDA/antes"
install -m 755 "$DATOS/opencode_falso.py" /opt/opencode/bin/opencode
systemctl restart opencode-worker opencode-revisor
instalar < /dev/null
grep -q "INSTALACIÓN CORRECTA" "$SALIDA/ultima" || mal "la segunda instalación no terminó bien"
huellas > "$SALIDA/despues"
diff "$SALIDA/antes" "$SALIDA/despues" || mal "cambió claves o fichas"
git --git-dir=/srv/proyecto-inventado.git show capataz/inicio:orquesta/proyecto.toml | grep -q calculadora \
    || mal "no subió los archivos de inicio"

paso "5. Un lote completo con el agente falso"
sudo -iu capataz sh -c 'SUBIR=1 sh ~/capataz/scripts/pi/lanzar.sh /srv/pizarras/prueba L-001'
i=0
while [ -e "$CASA/trabajo-pendiente.json" ] && [ "$i" -lt 90 ]; do sleep 2; i=$((i + 1)); done
journalctl -u capataz-lote --no-pager -n 30
[ -e "$CASA/trabajo-pendiente.json.hecho" ] || mal "el lote no terminó"
python3 - <<'PY' || mal "el lote no quedó aprobado"
import json, sys
estado = json.load(open("/srv/pizarras/prueba/estado.json", encoding="utf-8"))
tareas = {t["id"]: t["estado"] for t in estado["tareas"]}
print(tareas)
sys.exit(tareas != {"T1": "aprobada"})
PY
git --git-dir=/srv/proyecto-inventado.git show lote-L-001:calculo.py | grep -q "def resta" || mal "la rama del lote no subió"

paso "6. Quita el worker y lo vuelve a instalar con el OpenCode verdadero"
huellas | grep -v opencode_clave_worker > "$SALIDA/antes"
sh "$CODIGO/scripts/pi/baja_worker.sh" --confirmar
! id worker >/dev/null 2>&1 || mal "el worker sigue"
mv "$CASA/capataz" "$CASA/capataz.vieja"   # como si una actualización se hubiera cortado a la mitad
instalar < /dev/null
grep -q "INSTALACIÓN CORRECTA" "$SALIDA/ultima" || mal "no quedó bien tras reinstalar el worker"
huellas | grep -v opencode_clave_worker | diff "$SALIDA/antes" - || mal "cambió claves o fichas"
[ -x /opt/opencode/bin/opencode ] && ! head -c 2 /opt/opencode/bin/opencode | grep -q '#!' || mal "quedó el agente falso"

paso "7. Un segundo proyecto, dos veces"
alta() { printf '%s\n' "$@" | sh "$CASA/capataz/scripts/pi/alta_proyecto.sh" > "$SALIDA/ultima" 2>&1; }
SALIO=0; alta "https://github.com/alguien/proyecto-dos" "calculadora" "" "dos" "" "luego" || SALIO=$?
cat "$SALIDA/ultima"
[ "$SALIO" = 3 ] && grep -q "ya lo usa ficha.toml" "$SALIDA/ultima" || mal "no rechazó el nombre repetido o no avisó de la llave"
SEGUNDA="$CASA/capataz/fichas/ficha-dos.toml"
[ "$(stat -c '%a %U' "$SEGUNDA")" = "644 root" ] && [ "$(stat -c '%a %U' "$CASA/.ssh/dos_escritura")" = "600 capataz" ] \
    || mal "permisos de la ficha o de la llave"
huellas > "$SALIDA/antes"
alta "https://github.com/Alguien/Proyecto-Dos.git" "luego" || true
grep -q "ya tiene ficha" "$SALIDA/ultima" || mal "no reconoció el proyecto ya añadido"
huellas | diff "$SALIDA/antes" - || mal "repetir el alta cambió algo"
cp -r /srv/proyecto-inventado.git /srv/proyecto-dos.git
git --git-dir=/srv/proyecto-dos.git update-ref -d refs/heads/capataz/inicio
chown -R capataz:capataz /srv/proyecto-dos.git
sed -i 's#^remoto = .*#remoto = "/srv/proyecto-dos.git"#' "$SEGUNDA"
FICHA="$SEGUNDA" sh "$CASA/capataz/scripts/pi/alta_proyecto.sh" < /dev/null | tee "$SALIDA/ultima"
grep -q "PROYECTO LISTO: dos" "$SALIDA/ultima" || mal "el segundo proyecto no quedó listo"
git --git-dir=/srv/proyecto-dos.git show capataz/inicio:orquesta/proyecto.toml | grep -q '"dos"' || mal "sin rama de inicio"

paso "8. La comprobación suelta"
instalar --comprobar < /dev/null
echo; echo "PRUEBA DEL INSTALADOR CORRECTA"
