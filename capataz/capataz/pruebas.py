"""Pruebas en otros lenguajes: la sección [pruebas] de la ficha y la compuerta que lee la hoja de resultados (JUnit XML).

    [pruebas]
    lenguaje = "node-26"          # carpeta de /srv/lenguajes (la instala, por ejemplo, scripts/pi/alta_node.sh)
    orden = ["node", "--test", "--test-reporter=spec", "--test-reporter-destination=stdout",
             "--test-reporter=junit", "--test-reporter-destination={hoja}"]   # texto para leer y la hoja
    archivos = ["tests/*"]        # los de pruebas: los que ya existen no se tocan. «*» también cruza carpetas
    protegidos = ["package.json"] # configuración que un worker no puede cambiar (opcional)

Sin esa sección el proyecto usa pytest y nada de esto corre. La orden se escribe en la ficha de la Pi, nunca en el
proyecto: un worker no puede cambiarla.

Limitación conocida: la hoja la escribe un proceso que ejecuta código del worker, así que se podría falsificar.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import stat
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from .comun import Resultado, revisar_tabla

HOJA = ".capataz-hoja.xml"   # queda en la carpeta de las pruebas; nunca cuenta como cambio del worker
MAX_HOJA = 20_000_000
LENGUAJES = Path("/srv/lenguajes")
ESQ_CORTO = {
    "lenguaje": ("str", True, None, None),
    "archivos": ("lista", True, None, None),
    "protegidos": ("lista", False, None, None),
}
ESQ_PRUEBAS = {**ESQ_CORTO, "orden": ("lista", True, None, None)}


class ErrorHoja(Exception):
    """La hoja de resultados falta o no se puede leer."""


@dataclass
class Pruebas:
    lenguaje: str
    orden: list[str]
    archivos: list[str]
    protegidos: list[str] = field(default_factory=list)

    def aislada(self) -> list[str]:
        """Los argumentos de `capataz-aislado`."""
        return ["--lenguaje", self.lenguaje, *self.directa()]

    def directa(self) -> list[str]:
        return [x.replace("{hoja}", HOJA) for x in self.orden]

    def para_worker(self, aislado: bool) -> str:
        """El comando que se le dice al worker."""
        return shlex.join(["capataz-aislado", *self.aislada()] if aislado else self.directa())

    def falta(self) -> str:
        """'' si el lenguaje está instalado en esta máquina; si no, qué falta."""
        programa = LENGUAJES / self.lenguaje / "bin" / self.orden[0]
        return "" if os.access(programa, os.X_OK) else f"falta {programa}: instala {self.lenguaje} en esta máquina"


@dataclass
class Hoja:
    total: int
    fallan: list[str]
    saltadas: int


def validar(datos, donde: str, res: Resultado, corto: bool = False) -> None:
    antes = len(res.errores)
    revisar_tabla(datos, ESQ_CORTO if corto else ESQ_PRUEBAS, donde, res)
    if len(res.errores) > antes:
        return
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9.]+)?", datos["lenguaje"]):
        res.error(donde, "«lenguaje» debe ser como node-26")
    if not datos["archivos"]:
        res.error(donde, "«archivos» necesita al menos un patrón")
    for patron in [*datos["archivos"], *datos.get("protegidos", [])]:
        if not patron.strip() or patron.startswith("/") or ".." in PurePosixPath(patron).parts:
            res.error(donde, f"patrón no válido «{patron}»: va desde la raíz del proyecto")
    if corto:
        return
    if not datos["orden"] or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", datos["orden"][0]):
        res.error(donde, "«orden» empieza con el nombre del programa, sin ruta")
    if sum(x.count("{hoja}") for x in datos["orden"]) != 1:
        res.error(donde, "«orden» debe llevar {hoja} una sola vez: ahí escribe los resultados en JUnit XML")


def de_ficha(datos: dict | None) -> Pruebas | None:
    """None si el proyecto usa pytest."""
    seccion = (datos or {}).get("pruebas")
    if seccion is None:
        return None
    res = Resultado()
    validar(seccion, "[pruebas]", res)
    if res.errores:
        raise ValueError(res.errores[0])
    return Pruebas(**seccion)


def coincide(ruta: str, patrones: Iterable[str]) -> bool:
    return any(fnmatchcase(ruta, p) for p in patrones)


class _Constructor(ET.TreeBuilder):
    def doctype(self, *_):   # antes de leer ninguna entidad
        raise ErrorHoja("la hoja de resultados trae una declaración que no se acepta")


def leer_hoja(ruta: Path, archivos: Iterable[str] = ()) -> Hoja:
    """La escribió otro usuario: no se siguen enlaces ni se aceptan archivos enormes o con entidades.

    Node anota un archivo sin pruebas como una prueba con el nombre del archivo: si coincide con `archivos`, no se cuenta.
    """
    try:
        with open(os.open(ruta, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)), "rb") as f:
            datos = f.read(MAX_HOJA + 1) if stat.S_ISREG(os.fstat(f.fileno()).st_mode) else b""
    except OSError as e:
        raise ErrorHoja("no hay hoja de resultados") from e
    if len(datos) > MAX_HOJA:
        raise ErrorHoja("la hoja de resultados es demasiado grande")
    try:
        casos = list(ET.fromstring(datos, ET.XMLParser(target=_Constructor())).iter("testcase"))
    except (ET.ParseError, ValueError, LookupError) as e:
        raise ErrorHoja("la hoja de resultados no es un JUnit XML legible") from e
    return Hoja(sum(not coincide(c.get("name", ""), archivos) for c in casos),
                [c.get("name", "?") for c in casos if c.find("failure") is not None or c.find("error") is not None],
                sum(c.find("skipped") is not None for c in casos))


def evaluar(repo: Path, base: str, cabeza: str, tarea, pruebas: Pruebas, tiempo: int, usuario: str | None):
    """Las mismas 8 reglas de `compuerta.evaluar`, sin conocer el lenguaje. `base` y `cabeza` son commits."""
    from . import compuerta as co
    from . import repo as git
    v = co.Veredicto()
    cambios = git.archivos_cambiados(repo, base, cabeza)
    suyos = [(e, r) for e, r in cambios if coincide(r, pruebas.archivos)]
    co.anotar(v, 1, [f"borrado {r}" for e, r in suyos if e == "D"])
    co.anotar(v, 2, [], omitida="se protege el archivo entero (regla 3)")
    co.anotar(v, 3, [f"cambia {r}: las pruebas nuevas van en un archivo nuevo" for e, r in suyos
                     if e not in ("A", "D") and r not in tarea.pueden_cambiar])
    protegidas = [r for _, r in cambios if r.startswith("orquesta/") or coincide(r, pruebas.protegidos)]

    def correr(ref: str):
        """(hoja o None, código o None, salida o motivo)"""
        with git.copia_temporal(repo, ref) as carpeta:
            ruta = carpeta / HOJA
            if ruta.is_dir() and not ruta.is_symlink():   # nunca vale una que viniera en el proyecto
                shutil.rmtree(ruta)
            else:
                ruta.unlink(missing_ok=True)
            codigo, salida = co._correr(pruebas.directa(), carpeta, tiempo, usuario, pruebas.aislada())
            if codigo is None:
                return None, None, salida
            try:
                return leer_hoja(ruta, pruebas.archivos), codigo, salida
            except ErrorHoja as e:
                return None, codigo, f"{e}. {co._cola(salida)}"

    # Un proyecto que todavía no tiene pruebas empieza de cero.
    tenia = any(coincide(r, pruebas.archivos) for r in git.git(repo, "ls-tree", "-r", "-z", "--name-only", base).split("\0"))
    antes, _, motivo = correr(base) if tenia else (Hoja(0, [], 0), 0, "")
    ahora, codigo, salida = correr(cabeza)
    if antes is None or ahora is None:
        fallas = ["no se pudo contar las pruebas" + (f" de antes del cambio: {motivo}" if antes is None else f": {salida}")]
        co.anotar(v, 4, [], omitida="sin hoja de resultados")
    else:
        subieron = ahora.saltadas - antes.saltadas
        co.anotar(v, 4, [f"hay {subieron} prueba(s) saltada(s) más que antes"] if subieron > 0 else [])
        fallas = co.fallas_de_conteo(antes.total, ahora.total, tarea)
    co.anotar(v, 5, [f"toca {r}" for r in protegidas])
    co.anotar(v, 6, fallas)
    v.salida_pruebas = salida if codigo is not None else ""
    v.en_caja = bool(usuario) and codigo is not None
    if codigo is None:
        malas = [salida]
    elif codigo != 0 or (ahora and ahora.fallan):
        nombres = "; ".join(ahora.fallan[:5]) if ahora else ""
        malas = [f"las pruebas terminaron con código {codigo}: " + (f"fallan {nombres}. " if nombres else "") + co._cola(salida)]
    elif ahora is None or not ahora.total:
        malas = ["no corrió ninguna prueba"]
    else:
        malas = []
    co.anotar(v, 7, malas)
    co.regla_archivos(v, cambios, tarea)
    return v
