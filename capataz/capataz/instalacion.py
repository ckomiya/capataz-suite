"""Lo que `instalar.sh` no hace bien en sh: validar respuestas, escribir la ficha y descargar OpenCode comprobando su huella.

    python3 -m capataz.instalacion revisar NOMBRE DIRECCION RAMA           comprueba y muestra la dirección de git
    python3 -m capataz.instalacion ficha EJEMPLO NOMBRE DIRECCION RAMA archivo|telegram      escribe la ficha en la salida
    python3 -m capataz.instalacion datos FICHA              nombre, remoto, rama, copia, llave y canal, uno por línea
    python3 -m capataz.instalacion opencode DESTINO         descarga el programa y lo deja en DESTINO
    python3 -m capataz.instalacion node DESTINO             lo mismo con Node
    python3 -m capataz.instalacion github                   las llaves públicas de GitHub, para known_hosts

Nunca recibe ni muestra claves.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import platform
import re
import sys
import tarfile
import tomllib
import urllib.request
from pathlib import Path

OPENCODE = "1.19.6"
# Huella (sha512) que publica npm para cada paquete de esa versión. Al cambiar de versión se cambian las tres.
HUELLAS = {
    "linux-x64": "SUQS023u46+2+wMUej1Cm8VSFpHUd2c6cO4m2r7suRaCgrdIjR1iXr7ebl31xb/gHzaYS65xnj1fxRqHpzhU1A==",
    "linux-x64-baseline": "514i1cj8ZGcgQKXg3EqAe2YVV5ID7EK3u6LuIqsSPhpVnWDwWjiJejYzhOWHbRMYpfbVbt6DHabs9BUbwHn7zg==",
    "linux-arm64": "WnlZe6BgxKMeauniWrfiKNSq2tkz4FGwAdsBMeN5WPwsxURVu6Qm2eQuv1SvmJYGEmNKxyVfX3m1worvcP+c9Q==",
}
NODE = "26.15.1"
# sha256 de cada .tar.xz, de https://nodejs.org/dist/v26.15.1/SHASUMS256.txt. Al cambiar de versión se cambian las dos.
HUELLAS_NODE = {
    "linux-x64": "382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae",
    "linux-arm64": "47740c479c839dec174bfffccda8207540211c4d33031759fa168472f2fa6420",
}
CANALES = ("archivo", "telegram")


class ErrorInstalacion(Exception):
    pass


def revisar(nombre: str, direccion: str, rama: str) -> tuple[str, str, str]:
    """(nombre, remoto ssh, rama) o un error que se entiende. Acepta la dirección https o la ssh de GitHub."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", nombre):
        raise ErrorInstalacion("el nombre va en minúsculas, con números o guiones (por ejemplo: mi-tienda)")
    m = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                     r"([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+?)(?:\.git)?/?", direccion)
    if not m or m[2] in (".", ".."):
        raise ErrorInstalacion("la dirección debe ser de GitHub, como https://github.com/usuario/proyecto")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._/-]*", rama) or ".." in rama or rama.endswith(("/", ".", ".lock")):
        raise ErrorInstalacion("ese nombre de rama no es válido")
    return nombre, f"git@github.com:{m[1]}/{m[2]}.git", rama


def crear_ficha(ejemplo: str, nombre: str, direccion: str, rama: str, canal: str | None) -> str:
    """La ficha de ejemplo con los datos del proyecto (sin `canal`, con sus mismos avisos). Falla si el ejemplo cambió de forma, en vez de escribir algo a medias."""
    nombre, remoto, rama = revisar(nombre, direccion, rama)
    if canal is not None and canal not in CANALES:
        raise ErrorInstalacion(f"canal de avisos desconocido: {canal}")
    base = nombre.replace("-", "_")
    nuevos = {"nombre": nombre, "remoto": remoto, "rama_principal": rama, "clon": f"~/{nombre}-lote",
              "clave_ssh_archivo": f"~/.ssh/{base}_escritura"}
    partes = [p for p in re.split(r"(?m)^(?=\[)", ejemplo) if not p.startswith("[pruebas]")]   # el lenguaje es de cada proyecto
    lugar = [i for i, p in enumerate(partes) if p.startswith("[proyecto]")]
    avisos = [i for i, p in enumerate(partes) if p.startswith("[avisos]")]
    if len(lugar) != 1 or len(avisos) != 1:
        raise ErrorInstalacion("la ficha de ejemplo no tiene un solo [proyecto] y un solo [avisos]")
    for campo, valor in nuevos.items():
        partes[lugar[0]], n = re.subn(rf'(?m)^{campo} = "[^"\n]*"', lambda _: f'{campo} = "{valor}"', partes[lugar[0]])
        if n != 1:
            raise ErrorInstalacion(f"la ficha de ejemplo no tiene «{campo}» en [proyecto]")
    if canal == "telegram":
        partes[avisos[0]] = ('[avisos]\ncanal = "telegram"\ntoken_archivo = "~/.config/capataz/telegram_token"\n'
                             'chat_id_archivo = "~/.config/capataz/telegram_chat_id"   # solo ese chat manda\n')
    texto = "".join(partes)
    escrita = tomllib.loads(texto)
    if any(escrita["proyecto"].get(k) != v for k, v in nuevos.items()) or canal not in (None, escrita["avisos"]["canal"]):
        raise ErrorInstalacion("la ficha no quedó como se esperaba")
    return texto


def datos(ficha: Path) -> list[str]:
    leida = tomllib.loads(ficha.read_text(encoding="utf-8"))
    p = leida["proyecto"]
    valores = [p["nombre"], p["remoto"], p["rama_principal"], os.path.expanduser(p["clon"]),
               os.path.expanduser(p["clave_ssh_archivo"]), leida.get("avisos", {}).get("canal", "archivo")]
    for v in valores:
        if not isinstance(v, str) or not v or v.startswith("-") or any(c.isspace() for c in v):
            raise ErrorInstalacion("a [proyecto] de la ficha le falta un dato o tiene espacios")
    return valores


def plataforma(maquina: str | None = None, cpuinfo: str | None = None) -> str:
    maquina = maquina or platform.machine()
    if maquina in ("aarch64", "arm64"):
        return "linux-arm64"
    if maquina not in ("x86_64", "amd64"):
        raise ErrorInstalacion(f"no hay OpenCode para esta máquina ({maquina})")
    if cpuinfo is None:
        cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace")
    return "linux-x64" if re.search(r"\bavx2\b", cpuinfo) else "linux-x64-baseline"


def bajar_opencode(destino: Path, cual: str | None = None, abrir=urllib.request.urlopen, huellas=None) -> None:
    """Escribe el programa en `destino` solo si la huella del paquete es la esperada."""
    cual = cual or plataforma()
    url = f"https://registry.npmjs.org/opencode-{cual}/-/opencode-{cual}-{OPENCODE}.tgz"
    try:
        with abrir(url, timeout=300) as r:
            paquete = r.read()
    except OSError as e:
        raise ErrorInstalacion(f"no pude descargar OpenCode {OPENCODE} ({e}). Si ya lo retiraron, hace falta otra "
                               "versión del capataz") from e
    if base64.b64encode(hashlib.sha512(paquete).digest()).decode() != (huellas or HUELLAS)[cual]:
        raise ErrorInstalacion("la descarga de OpenCode no coincide con la huella esperada: no la instalo")
    with tarfile.open(fileobj=io.BytesIO(paquete), mode="r:gz") as t:
        programa = t.extractfile("package/bin/opencode")
        if programa is None:
            raise ErrorInstalacion("el paquete de OpenCode no trae el programa")
        destino.write_bytes(programa.read())
    destino.chmod(0o755)


def bajar_node(destino: Path, cual: str | None = None, abrir=urllib.request.urlopen, huellas=None) -> None:
    """Escribe el programa `node` en `destino` solo si la huella del paquete es la esperada. npm no se instala."""
    cual = (cual or plataforma()).removesuffix("-baseline")
    nombre = f"node-v{NODE}-{cual}"
    try:
        with abrir(f"https://nodejs.org/dist/v{NODE}/{nombre}.tar.xz", timeout=300) as r:
            paquete = r.read()
    except OSError as e:
        raise ErrorInstalacion(f"no pude descargar Node {NODE} ({e})") from e
    if hashlib.sha256(paquete).hexdigest() != (huellas or HUELLAS_NODE)[cual]:
        raise ErrorInstalacion("la descarga de Node no coincide con la huella esperada: no la instalo")
    with tarfile.open(fileobj=io.BytesIO(paquete), mode="r:xz") as t:
        destino.write_bytes(t.extractfile(f"{nombre}/bin/node").read())
    destino.chmod(0o755)


def llaves_github(abrir=urllib.request.urlopen) -> list[str]:
    try:
        with abrir("https://api.github.com/meta", timeout=30) as r:
            llaves = json.load(r)["ssh_keys"]
    except (OSError, ValueError, KeyError) as e:
        raise ErrorInstalacion("no pude leer las llaves públicas de GitHub (api.github.com)") from e
    buenas = [k for k in llaves if re.fullmatch(r"[a-z0-9-]+ [A-Za-z0-9+/=]+", k)]
    if not buenas:
        raise ErrorInstalacion("GitHub no devolvió llaves reconocibles")
    return [f"github.com {k}" for k in buenas]


def main(argumentos: list[str]) -> int:
    try:
        match argumentos:
            case ["revisar", nombre, direccion, rama]:
                print(revisar(nombre, direccion, rama)[1])
            case ["ficha", ejemplo, nombre, direccion, rama, canal]:
                print(crear_ficha(Path(ejemplo).read_text(encoding="utf-8"), nombre, direccion, rama, canal), end="")
            case ["datos", ficha]:
                print("\n".join(datos(Path(ficha))))
            case ["opencode", destino]:
                bajar_opencode(Path(destino))
            case ["node", destino]:
                bajar_node(Path(destino))
            case ["github"]:
                print("\n".join(llaves_github()))
            case ["version"]:
                print(OPENCODE)
            case ["version-node"]:
                print(NODE)
            case _:
                print(__doc__)
                return 2
    except (ErrorInstalacion, OSError, KeyError, tomllib.TOMLDecodeError) as e:
        print(f"ERROR  {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
