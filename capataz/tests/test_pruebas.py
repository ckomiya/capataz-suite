"""Pruebas en otros lenguajes. El corredor inventado (Python) escribe una hoja JUnit a partir de los archivos .caso."""
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from capataz import lider, proyecto, pruebas, revisor
from capataz.comun import Resultado
from capataz.compuerta import evaluar, informe
from capataz.ficha import validar_ficha
from capataz.instalacion import crear_ficha
from capataz.lote import prompt_worker
from capataz.paquete import Tarea, TareaLote
from capataz.pruebas import HOJA, ErrorHoja, Pruebas, leer_hoja
from capataz.trabajo import _ignorado
from test_compuerta import _commit, _estados, _git
from test_lote import CABECERA, estados, montar

FICHA = Path(__file__).parents[1] / "ejemplos/pi/ficha.toml"
SECCION = """
[pruebas]
lenguaje = "node-26"
orden = ["node", "--test", "--test-reporter=junit", "--test-reporter-destination={hoja}"]
archivos = ["tests/*"]
protegidos = ["package.json"]
"""
CORREDOR = '''import pathlib, sys
casos = [l.split() for p in sorted(pathlib.Path("tests").glob("*.caso")) for l in p.read_text().splitlines()]
marca = {"ok": "", "mal": "<failure/>", "salta": "<skipped/>"}
if not pathlib.Path("sin-hoja").exists():
    open(sys.argv[1], "w").write("<testsuites>" + "".join(
        f'<testcase name="{n}">{marca[e]}</testcase>' for n, e in casos) + "</testsuites>")
print("corrieron", len(casos))
sys.exit(any(e == "mal" for _, e in casos) and not pathlib.Path("miente").exists())
'''
P = Pruebas("python-3", ["python3", "correr.py", "{hoja}"], ["tests/*.caso"], ["correr.py"])


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _commit(r, {"correr.py": CORREDOR, "suma.js": "1\n", "tests/a.caso": "uno ok\ndos ok\n"}, "base")
    _git(r, "branch", "base")
    return r


def _cambio(repo, cambios, tarea=None):
    _git(repo, "checkout", "-q", "-B", "cabeza", "base")
    _commit(repo, cambios, "worker")
    return evaluar(repo, "base", "cabeza", tarea, pruebas=P)


def _git_salida(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def _falla(v, *numeros):
    assert {n for n, e in _estados(v).items() if e == "falla"} == set(numeros), informe(v)


def test_pruebas_nuevas_en_archivo_nuevo_se_aprueban(repo):
    v = _cambio(repo, {"suma.js": "2\n", "tests/b.caso": "tres ok\n"},
                Tarea(archivos=["suma.js", "tests/b.caso"], pruebas_nuevas_minimas=1))
    assert v.resultado == "aprobado", informe(v)
    assert "corrieron 3" in v.salida_pruebas and [r.numero for r in v.reglas] == list(range(1, 9))


@pytest.mark.parametrize("cambios, reglas", [
    ({"tests/a.caso": None, "tests/b.caso": "uno ok\ndos ok\n"}, {1}),
    ({"tests/a.caso": "uno ok\ndos ok\ntres ok\n"}, {3}),
    ({"tests/b.caso": "tres salta\n"}, {4}),
    ({"correr.py": CORREDOR + "\n"}, {5}),
    ({"orquesta/x": "1"}, {5}),
    ({"tests/b.caso": "tres mal\n"}, {7}),
    ({"tests/b.caso": "tres mal\n", "miente": "1"}, {7}),   # código 0, pero la hoja dice que falla
    ({"sin-hoja": "1"}, {6, 7}),
    ({"sin-hoja": "1", HOJA: '<testsuite><testcase name="x"/><testcase name="y"/></testsuite>'}, {6, 7}),
    ({"sin-hoja": "1", HOJA + "/x": "1"}, {6, 7}),
])
def test_rechazos(repo, cambios, reglas):
    _falla(_cambio(repo, cambios), *reglas)


def test_cambio_autorizado_no_deja_bajar_el_numero(repo):
    tarea = Tarea(pueden_cambiar=["tests/a.caso"])
    assert _cambio(repo, {"tests/a.caso": "uno ok\nnueva ok\n"}, tarea).resultado == "aprobado"
    _falla(_cambio(repo, {"tests/a.caso": "uno ok\n"}, tarea), 6)


def test_pide_las_pruebas_nuevas_de_la_tarea(repo):
    _falla(_cambio(repo, {"suma.js": "2\n"}, Tarea(pruebas_nuevas_minimas=1)), 6)


def test_proyecto_sin_pruebas_todavia(repo):
    _git(repo, "rm", "-q", "tests/a.caso")
    _git(repo, "commit", "-q", "-m", "vacio")
    _git(repo, "branch", "-f", "base")
    assert _cambio(repo, {"tests/b.caso": "uno ok\n"}, Tarea(pruebas_nuevas_minimas=1)).resultado == "aprobado"


@pytest.mark.parametrize("texto", ["", "hola", "<testsuite>",
                                   '<!DOCTYPE a [<!ENTITY x "y">]><testsuite><testcase name="&x;"/></testsuite>'])
def test_hoja_ilegible(tmp_path, texto):
    ruta = tmp_path / "h.xml"
    ruta.write_text(texto)
    with pytest.raises(ErrorHoja):
        leer_hoja(ruta)


def test_hoja_falta_o_es_un_enlace(tmp_path):
    (tmp_path / "real.xml").write_text("<testsuite/>")
    (tmp_path / "enlace.xml").symlink_to(tmp_path / "real.xml")
    for nombre in ("nada.xml", "enlace.xml"):
        with pytest.raises(ErrorHoja):
            leer_hoja(tmp_path / nombre)


def _ficha(tmp_path, seccion):
    ruta = tmp_path / "ficha.toml"
    ruta.write_text(FICHA.read_text(encoding="utf-8") + seccion, encoding="utf-8")
    return ruta


def test_ficha_con_pruebas_vale_y_no_pasa_a_otro_proyecto(tmp_path):
    ruta = _ficha(tmp_path, SECCION)
    assert not validar_ficha(ruta).errores
    p = pruebas.de_ficha(tomllib.loads(ruta.read_text(encoding="utf-8")))
    assert p.para_worker(True) == ("capataz-aislado --lenguaje node-26 node --test --test-reporter=junit "
                                   f"--test-reporter-destination={HOJA}")
    assert p.para_worker(False).startswith("node --test")
    otra = crear_ficha(ruta.read_text(encoding="utf-8"), "otro", "git@github.com:alguien/otro.git", "main", None)
    assert "[pruebas]" not in otra
    assert pruebas.de_ficha(tomllib.loads(FICHA.read_text(encoding="utf-8"))) is None


@pytest.mark.parametrize("viejo, nuevo", [
    ("node-26", "../x"), ('"node", "--test"', '"/bin/sh", "--test"'), ("{hoja}", "x"), ('["tests/*"]', "[]"),
    ("tests/*", "../fuera"), ("protegidos", "otros"),
])
def test_ficha_con_pruebas_mal_escritas(tmp_path, viejo, nuevo):
    ruta = _ficha(tmp_path, SECCION.replace(viejo, nuevo))
    assert validar_ficha(ruta).errores
    if "otros" not in nuevo:
        with pytest.raises(ValueError):
            pruebas.de_ficha(tomllib.loads(ruta.read_text(encoding="utf-8")))


def test_la_ficha_corta_lleva_el_lenguaje_y_no_la_orden(tmp_path):
    datos = tomllib.loads(_ficha(tmp_path, SECCION).read_text(encoding="utf-8"))
    corta = tmp_path / "orquesta" / "proyecto.toml"
    corta.parent.mkdir()
    corta.write_text(proyecto.proyecto_corto(datos["proyecto"], datos["pruebas"]), encoding="utf-8")
    assert not validar_ficha(corta).errores
    assert "orden" not in corta.read_text(encoding="utf-8") and lider.lenguaje(corta) == "node-26"
    limites = lider._limites(tomllib.loads(corta.read_text(encoding="utf-8"))["pruebas"])
    assert "node-26" in limites and "`tests/*`" in limites and "`package.json`" in limites and "pytest" not in limites


def test_instrucciones_del_worker_y_del_revisor():
    p = Pruebas("node-26", ["node", "--test", "{hoja}"], ["tests/*"], ["package.json"])
    t = TareaLote("T1", "x", [], Path("T1.md"), "TAREA")
    texto = prompt_worker("", t, 1, "", probar=p.para_worker(True), pruebas=p)
    assert "capataz-aislado --lenguaje node-26 node --test" in texto and "`package.json`" in texto and "pytest" not in texto
    assert "Salida real de las pruebas" in revisor.construir_pedido({}, "d", "s", "i", "las pruebas")
    assert _ignorado((HOJA,)) and not _ignorado(("a", HOJA))


def test_lote_completo_con_otro_lenguaje(repo, tmp_path):
    paquete = tmp_path / "lote"
    paquete.mkdir()
    (paquete / "lote.md").write_text("# Lote L-9\nVariante: serie-3\nMotivo: prueba.\n", encoding="utf-8")
    (paquete / "T1.md").write_text(CABECERA.format(id="T1", titulo="Sumar", dep="ninguna", fn="sumar").replace(
        "calc.py, tests/test_calc.py", "suma.js, tests/b.caso"), encoding="utf-8")

    def toca_una_existente(carpeta):
        (carpeta / HOJA).write_text("la dejó el worker al probar")
        (carpeta / "tests/a.caso").write_text("uno ok\ndos ok\ntres ok\n")

    def bien(carpeta):
        toca_una_existente(carpeta)
        (carpeta / "tests/a.caso").write_text("uno ok\ndos ok\n")
        (carpeta / "tests/b.caso").write_text("tres ok\n")

    lote, cfg = montar(tmp_path, repo, paquete, {("T1", 1): toca_una_existente, ("T1", 2): bien}, pruebas=P)
    lote.correr()
    assert estados(lote) == {"T1": "aprobada"}
    primero, segundo = (x[2] for x in cfg.worker.llamadas)
    assert f"python3 correr.py {HOJA}" in primero and "cambia tests/a.caso" in segundo
    assert HOJA not in _git_salida(repo, "ls-tree", "-r", "--name-only", lote.p.estado["rama"])


@pytest.mark.skipif(not shutil.which("node"), reason="falta node")
def test_hoja_real_de_node(tmp_path):
    (tmp_path / "a.test.mjs").write_text(
        "import test from 'node:test'; import assert from 'node:assert';\n"
        "test('bien', () => {}); test('mal', () => assert.equal(1, 2)); test.skip('luego', () => {});\n")
    (tmp_path / "vacio.test.mjs").write_text("")
    r = subprocess.run(["node", "--test", "--test-reporter=spec", "--test-reporter-destination=stdout",
                        "--test-reporter=junit", f"--test-reporter-destination={HOJA}"],
                       cwd=tmp_path, capture_output=True, text=True, timeout=60)
    h = leer_hoja(tmp_path / HOJA, ["*.test.mjs"])
    assert (h.total, h.fallan, h.saltadas) == (3, ["mal"], 1) and "bien" in r.stdout
