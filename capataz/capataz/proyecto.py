"""Añadir un proyecto (lo usa scripts/pi/alta_proyecto.sh): su ficha y los archivos que necesita su repositorio.

    python3 -m capataz.proyecto carpeta                          la carpeta de fichas
    python3 -m capataz.proyecto buscar DIRECCION                 la ficha que ya atiende ese repositorio, o nada
    python3 -m capataz.proyecto ficha NOMBRE DIRECCION RAMA      la ficha nueva, por la salida
    python3 -m capataz.proyecto inicio FICHA                     sube la rama con los archivos de inicio, si hacen falta

Nunca recibe ni muestra claves.
"""
from __future__ import annotations

import re
import sys
import tempfile
import tomllib
from pathlib import Path

from . import repo as git
from .avisos import enlace_comparar
from .ficha import ESQ_PROYECTO_CORTO, PROYECTO_CORTO, validar_ficha
from .instalacion import ErrorInstalacion, crear_ficha, datos, revisar
from .pruebas import ESQ_CORTO
from .rutas import RAIZ, carpeta_fichas

RAMA_INICIO = "capataz/inicio"
SKILL = ".claude/skills/capataz-planificar/SKILL.md"
INSTRUCCIONES = """Proyecto en Python; pruebas con pytest.
Ejecutar pruebas: python -m pytest -q
No escribir claves ni datos personales en el código, las tareas o las pruebas.
"""
INSTRUCCIONES_OTRO = """Escribe aquí en qué está hecho el proyecto y cómo se corren sus pruebas.
No escribir claves ni datos personales en el código, las tareas o las pruebas.
"""


def _fichas(carpeta: Path) -> dict[Path, dict]:
    res = {}
    for ruta in sorted(Path(carpeta).glob("ficha*.toml"), key=lambda r: (len(r.name), r.name)):
        try:
            proyecto = tomllib.loads(ruta.read_text(encoding="utf-8")).get("proyecto")
        except (OSError, ValueError) as e:
            raise ErrorInstalacion(f"no pude leer {ruta} ({e.__class__.__name__})") from e
        if isinstance(proyecto, dict):
            res[ruta] = proyecto
    return res


def buscar(carpeta: Path, direccion: str) -> Path | None:
    """La ficha (la principal: la de nombre más corto) cuyo repositorio es ese. GitHub no distingue mayúsculas."""
    remoto = revisar("x", direccion, "main")[1].lower()
    return next((r for r, p in _fichas(carpeta).items() if str(p.get("remoto")).lower() == remoto), None)


def nueva_ficha(carpeta: Path, nombre: str, direccion: str, rama: str) -> str:
    """Los agentes y avisos de `ficha.toml` con los datos del proyecto nuevo. Error si algo ya es de otro."""
    ya = buscar(carpeta, direccion)
    if ya:
        raise ErrorInstalacion(f"ese repositorio ya tiene ficha: {ya}")
    modelo = Path(carpeta) / "ficha.toml"
    if not modelo.is_file():
        raise ErrorInstalacion(f"falta la ficha principal ({modelo})")
    texto = crear_ficha(modelo.read_text(encoding="utf-8"), nombre, direccion, rama, None)
    suyo = tomllib.loads(texto)["proyecto"]
    for ruta, p in _fichas(carpeta).items():
        for campo in ("nombre", "clon", "clave_ssh_archivo"):
            if p.get(campo) == suyo[campo]:
                raise ErrorInstalacion(f"«{suyo[campo]}» ya lo usa {ruta.name}: elige otro nombre")
    if (Path(carpeta) / f"ficha-{nombre}.toml").exists():
        raise ErrorInstalacion(f"ya existe ficha-{nombre}.toml: elige otro nombre")
    cuerpo = texto[re.search(r"(?m)^\[", texto).start():]   # sin el encabezado, que habla del otro proyecto
    texto = f"# Ficha de {nombre}, creada con alta_proyecto.sh.\n{cuerpo}"
    with tempfile.TemporaryDirectory() as d:
        prueba = Path(d) / "ficha.toml"
        prueba.write_text(texto, encoding="utf-8")
        errores = validar_ficha(prueba, {"alias": {}, "fichas": {}}).errores
    if errores:
        raise ErrorInstalacion(f"la ficha principal tiene errores: {errores[0]}")
    return texto


def proyecto_corto(proyecto: dict, pruebas: dict | None = None) -> str:
    """Lo que hace falta para planificar en otra máquina. Sin agentes, direcciones ni rutas de la Pi."""
    lineas = ["# Lo escribe alta_proyecto.sh a partir de la ficha del capataz. Lo lee /capataz-planificar.", "[proyecto]"]
    def anotar(campo: str, valor) -> None:
        if any(re.search(r'["\\\x00-\x1f\x7f]', x) for x in (valor if isinstance(valor, list) else [valor]) if isinstance(x, str)):
            raise ErrorInstalacion(f"«{campo}» de la ficha tiene caracteres que no se pueden copiar")
        escrito = "[" + ", ".join(f'"{x}"' for x in valor) + "]" if isinstance(valor, list) else \
            f'"{valor}"' if isinstance(valor, str) else valor
        lineas.append(f"{campo} = {escrito}")

    for campo in ESQ_PROYECTO_CORTO:
        anotar(campo, proyecto[campo])
    if pruebas:
        lineas += ["", "[pruebas]"]
        for campo in ESQ_CORTO:
            if campo in pruebas:
                anotar(campo, pruebas[campo])
    return "\n".join(lineas) + "\n"


def _es_parte_de(repo: Path, commit: str, otro: str) -> bool:
    try:
        git.git(repo, "merge-base", "--is-ancestor", commit, otro)
        return True
    except git.ErrorGit:
        return False


def preparar_inicio(repo: Path, rama: str, proyecto: dict, skill: str, pruebas: dict | None = None) -> str:
    """Deja la rama local `capataz/inicio` lista. Devuelve "completo" (la rama principal ya tiene todo), "subida" (ya está
    en GitHub, falta fusionarla) o "nueva" (hay que subirla). No toca la carpeta de trabajo ni la rama principal.
    """
    principal = git.resolver(repo, f"refs/remotes/origin/{rama}")
    fijos = {SKILL: skill, PROYECTO_CORTO: proyecto_corto(proyecto, pruebas)}

    def tiene(ref: str) -> bool:
        return (all(git.leer_archivo(repo, ref, r) == t for r, t in fijos.items())
                and any(git.leer_archivo(repo, ref, r) is not None for r in ("CLAUDE.md", "AGENTS.md")))

    if tiene(principal):
        return "completo"
    anterior = None
    try:
        anterior = git.resolver(repo, f"refs/remotes/origin/{RAMA_INICIO}")
    except git.ErrorGit:
        pass
    if anterior and _es_parte_de(repo, anterior, principal):
        anterior = None   # ya se fusionó
    if anterior and tiene(anterior):
        return "subida"
    nuevos = dict(fijos)
    if all(git.leer_archivo(repo, principal, r) is None for r in ("CLAUDE.md", "AGENTS.md")):
        previo = git.leer_archivo(repo, anterior, "CLAUDE.md") if anterior else None
        nuevos["CLAUDE.md"] = previo or (INSTRUCCIONES_OTRO if pruebas else INSTRUCCIONES)   # si la persona lo cambió en el PR abierto, vale lo suyo
    with tempfile.TemporaryDirectory(prefix="capataz-inicio-") as d:
        carpeta = Path(d) / "archivos"
        for ruta, texto in nuevos.items():
            (carpeta / ruta).parent.mkdir(parents=True, exist_ok=True)
            (carpeta / ruta).write_bytes(texto.encode("utf-8"))
        quien = {f"GIT_{x}_{y}": v for x in ("AUTHOR", "COMMITTER")
                 for y, v in (("NAME", "capataz"), ("EMAIL", "capataz@localhost"))}
        env = {"GIT_INDEX_FILE": str(Path(d) / "indice"), "GIT_WORK_TREE": str(carpeta), **quien}
        git.git(repo, "read-tree", principal, env=env)
        git.git(repo, "add", "-f", "--", *nuevos, env=env)
        arbol = git.git(repo, "write-tree", env=env).strip()
        # Con la rama anterior como segundo padre se sube sin forzar, y el PR muestra solo estos archivos.
        padres = ["-p", principal] + (["-p", anterior] if anterior else [])
        nuevo = git.git(repo, "commit-tree", arbol, *padres, "-m", "Archivos de inicio del capataz", env=env).strip()
    git.git(repo, "update-ref", f"refs/heads/{RAMA_INICIO}", nuevo)
    return "nueva"


def inicio(ficha: Path) -> str:
    """Prepara y sube la rama de inicio. Devuelve lo que se le dice a la persona."""
    _, remoto, rama, clon, llave, _ = datos(ficha)
    leida = tomllib.loads(ficha.read_text(encoding="utf-8"))
    skill = (RAIZ / "skills" / "capataz-planificar" / "SKILL.md").read_text(encoding="utf-8")
    estado = preparar_inicio(Path(clon), rama, leida["proyecto"], skill, leida.get("pruebas"))
    if estado == "completo":
        return "El proyecto ya tiene la skill y sus archivos de inicio."
    if estado == "nueva":
        git.subir(Path(clon), RAMA_INICIO, remoto, Path(llave), rama)
    enlace = enlace_comparar(remoto, rama, RAMA_INICIO) or f"rama {RAMA_INICIO}"
    return ("Falta fusionar los archivos de inicio (la skill para planificar). Abre el PR aquí y fusiónalo:\n"
            f"  {enlace}")


def main(argumentos: list[str]) -> int:
    try:
        match argumentos:
            case ["carpeta"]:
                print(carpeta_fichas())
            case ["buscar", direccion]:
                ficha = buscar(carpeta_fichas(), direccion)
                if ficha:
                    print(ficha)
            case ["ficha", nombre, direccion, rama]:
                print(nueva_ficha(carpeta_fichas(), nombre, direccion, rama), end="")
            case ["inicio", ficha]:
                print(inicio(Path(ficha)))
            case _:
                print(__doc__)
                return 2
    except (ErrorInstalacion, git.ErrorGit, OSError, KeyError, ValueError) as e:
        print(f"ERROR  {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
