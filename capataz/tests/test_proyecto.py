import subprocess
import tomllib

import pytest

from capataz import proyecto as pr
from capataz import repo as git
from capataz.cli import main
from capataz.ficha import validar_ficha
from capataz.instalacion import ErrorInstalacion
from capataz.rutas import RAIZ

FICHAS = RAIZ / "tests" / "datos" / "fichas"
OTRO = "https://github.com/alguien/otro"


def _git(carpeta, *args):
    subprocess.run(["git", "-C", str(carpeta), "-c", "user.name=x", "-c", "user.email=x@example.com", *args], check=True,
                   capture_output=True)


@pytest.fixture
def fichas(tmp_path):
    carpeta = tmp_path / "fichas"
    carpeta.mkdir()
    (carpeta / "ficha.toml").write_text((FICHAS / "ficha.toml").read_text(encoding="utf-8"), encoding="utf-8")
    return carpeta


def test_buscar_reconoce_el_repositorio_escrito_de_otra_forma(fichas):
    assert pr.buscar(fichas, "https://github.com/Alguien/Tienda-Demo") == fichas / "ficha.toml"
    assert pr.buscar(fichas, OTRO) is None
    with pytest.raises(ErrorInstalacion):
        pr.buscar(fichas, "https://ejemplo.com/a/b")


def test_la_ficha_nueva_copia_agentes_y_avisos_y_cambia_el_proyecto(fichas):
    texto = pr.nueva_ficha(fichas, "otro", OTRO, "main")
    nueva, base = tomllib.loads(texto), tomllib.loads((fichas / "ficha.toml").read_text(encoding="utf-8"))
    assert all(nueva[k] == base[k] for k in ("agente", "modelo", "avisos", "maquina"))
    assert nueva["proyecto"]["remoto"] == "git@github.com:alguien/otro.git" and nueva["proyecto"]["clon"] == "~/otro-lote"
    assert texto.startswith("# Ficha de otro")


def test_no_repite_repositorio_nombre_ni_archivo(fichas):
    for nombre, direccion in (("nuevo", "https://github.com/alguien/tienda-demo"), ("tienda-demo", OTRO), ("tienda", OTRO)):
        with pytest.raises(ErrorInstalacion):   # «tienda» choca en la copia y en la llave
            pr.nueva_ficha(fichas, nombre, direccion, "main")
    (fichas / "ficha-otro.toml").write_text("", encoding="utf-8")
    with pytest.raises(ErrorInstalacion, match="ya existe"):
        pr.nueva_ficha(fichas, "otro", OTRO, "main")


def test_la_version_corta_no_lleva_agentes_ni_rutas(fichas, tmp_path):
    texto = pr.proyecto_corto(tomllib.loads((fichas / "ficha.toml").read_text(encoding="utf-8"))["proyecto"])
    corta = tmp_path / "proyecto.toml"
    corta.write_text(texto, encoding="utf-8")
    assert validar_ficha(corta).errores == []
    assert "~" not in texto and "git@" not in texto and "agente]" not in texto
    corta.write_text(texto + '[[agente]]\nnombre = "x"\n', encoding="utf-8")
    assert validar_ficha(corta).errores
    corta.write_text("", encoding="utf-8")
    assert validar_ficha(corta).errores
    with pytest.raises(ErrorInstalacion):
        pr.proyecto_corto({**tomllib.loads(texto)["proyecto"], "nombre": 'a"\nb'})


def test_se_planifica_y_se_valida_con_la_version_corta(fichas, tmp_path, capsys):
    proyecto = tmp_path / "proyecto"
    (proyecto / "orquesta").mkdir(parents=True)
    corta = proyecto / "orquesta" / "proyecto.toml"
    corta.write_text(pr.proyecto_corto(tomllib.loads((fichas / "ficha.toml").read_text(encoding="utf-8"))["proyecto"]),
                     encoding="utf-8")
    pedido = tmp_path / "pedido.txt"
    pedido.write_text("contar gastos", encoding="utf-8")
    assert main(["analista", "pedido", "--funciones", str(pedido), "--proyecto", str(proyecto), "--lote", "L-001"]) == 0
    salida = capsys.readouterr().out
    assert "tienda-demo" in salida and str(corta) in salida and "corren sin red" in salida
    main(["validar", str(RAIZ / "ejemplos" / "orquesta" / "lotes" / "L-004"), "--ficha", str(corta),
          "--reglas", str(FICHAS / "reglas.toml")])
    assert "Resultado: 0 errores" in capsys.readouterr().out


@pytest.fixture
def github(tmp_path):
    """(remoto, copia del capataz, copia de la persona)"""
    remoto, persona, clon = tmp_path / "remoto.git", tmp_path / "persona", tmp_path / "clon"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(persona)], check=True)
    (persona / "README.md").write_text("hola\n", encoding="utf-8")
    (persona / ".gitignore").write_text(".claude/\n", encoding="utf-8")
    _git(persona, "add", "-A")
    _git(persona, "commit", "-qm", "uno")
    _git(persona, "push", "-q", str(remoto), "main")
    subprocess.run(["git", "clone", "-q", str(remoto), str(clon)], check=True)
    return remoto, clon, persona


def _traer(clon):
    _git(clon, "fetch", "-q", "--prune", "origin")


def _subir(remoto, clon):
    git.subir(clon, pr.RAMA_INICIO, str(remoto))
    _traer(clon)


DATOS = {"nombre": "otro", "etapa": "mvp", "criticidad": "prototipo", "prioridad": "cuota", "cuota_max_lote": 200000,
         "rama_principal": "main"}


def test_rama_de_inicio_de_principio_a_fin(github):
    remoto, clon, persona = github
    assert pr.preparar_inicio(clon, "main", DATOS, "skill 1\n") == "nueva"
    _subir(remoto, clon)
    cambios = git.archivos_cambiados(clon, "origin/main", "origin/capataz/inicio")
    assert sorted(cambios) == [("A", pr.SKILL), ("A", "CLAUDE.md"), ("A", "orquesta/proyecto.toml")]
    assert git.git(clon, "status", "--porcelain") == ""
    assert pr.preparar_inicio(clon, "main", DATOS, "skill 1\n") == "subida"

    # La persona edita CLAUDE.md en el PR y main avanza; llega otra skill: se conserva lo suyo y se sube sin forzar.
    _git(persona, "fetch", "-q", str(remoto), "capataz/inicio:pr")
    _git(persona, "checkout", "-q", "pr")
    (persona / "CLAUDE.md").write_text("lo mio\n", encoding="utf-8")
    _git(persona, "commit", "-qam", "edito")
    _git(persona, "push", "-q", str(remoto), "pr:capataz/inicio")
    _git(persona, "checkout", "-q", "main")
    (persona / "otro.txt").write_text("x", encoding="utf-8")
    _git(persona, "add", "otro.txt")
    _git(persona, "commit", "-qm", "avanza")
    _git(persona, "push", "-q", str(remoto), "main")
    _traer(clon)
    assert pr.preparar_inicio(clon, "main", DATOS, "skill 2\n") == "nueva"
    _subir(remoto, clon)
    assert git.leer_archivo(clon, "origin/capataz/inicio", "CLAUDE.md") == "lo mio\n"
    assert git.leer_archivo(clon, "origin/capataz/inicio", "otro.txt") == "x"

    # Fusionada con «squash» y la rama sin borrar: completo; con otra skill, el PR nuevo trae solo ese archivo.
    _git(persona, "fetch", "-q", str(remoto), "capataz/inicio")
    _git(persona, "merge", "-q", "--squash", "FETCH_HEAD")
    _git(persona, "commit", "-qm", "inicio")
    _git(persona, "push", "-q", str(remoto), "main")
    _traer(clon)
    assert pr.preparar_inicio(clon, "main", DATOS, "skill 2\n") == "completo"
    assert pr.preparar_inicio(clon, "main", DATOS, "skill 3\n") == "nueva"
    _subir(remoto, clon)
    assert git.archivos_cambiados(clon, "origin/main", "origin/capataz/inicio") == [("M", pr.SKILL)]


def test_no_agrega_claude_md_si_el_proyecto_ya_da_instrucciones(github):
    remoto, clon, persona = github
    (persona / "AGENTS.md").write_text("reglas\n", encoding="utf-8")
    _git(persona, "add", "AGENTS.md")
    _git(persona, "commit", "-qm", "dos")
    _git(persona, "push", "-q", str(remoto), "main")
    _traer(clon)
    assert pr.preparar_inicio(clon, "main", DATOS, "s\n") == "nueva"
    assert git.leer_archivo(clon, pr.RAMA_INICIO, "CLAUDE.md") is None
