"""scripts/pi/lanzar.sh con dos proyectos, sin red: git cambia la dirección de GitHub por un repositorio local."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from capataz.cli import main
from capataz.comun import Resultado
from capataz.ficha import leer_toml, validar_ficha

RAIZ = Path(__file__).resolve().parent.parent
PI = RAIZ / "tests" / "datos" / "fichas"
pytestmark = pytest.mark.skipif(not shutil.which("sh") or os.name == "nt", reason="lanzar.sh corre en Linux")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=p", "-c", "user.email=p@localhost", *args],
                   check=True, capture_output=True)


def preparar(tmp_path, ficha, lote="L-001"):
    """HOME falso con el clon del proyecto y un «GitHub» local que tiene lotes/<id> en su rama principal."""
    p = leer_toml(PI / ficha, Resultado())["proyecto"]
    casa = tmp_path / "casa"
    origen = tmp_path / "github"
    origen.mkdir()
    casa.mkdir(exist_ok=True)
    git(origen, "init", "-q", "-b", p["rama_principal"])
    (origen / "lotes" / lote).mkdir(parents=True)
    (origen / "lotes" / lote / "lote.md").write_text(f"# Lote {lote} de {p['nombre']}\n", encoding="utf-8")
    git(origen, "add", "-A")
    git(origen, "commit", "-qm", "paquete")
    clon = casa / p["clon"].removeprefix("~/")
    subprocess.run(["git", "init", "-q", str(clon)], check=True)
    return casa, clon, p, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{origen}.insteadOf",
                           "GIT_CONFIG_VALUE_0": p["remoto"]}


def lanzar(casa, *args, **entorno):
    return subprocess.run(["sh", str(RAIZ / "scripts" / "pi" / "lanzar.sh"), *args], capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"], "HOME": str(casa), "CAPATAZ_FICHAS": str(PI), **entorno})


def valor(args, opcion):
    return args[args.index(opcion) + 1]


@pytest.mark.parametrize("ficha", ["ficha.toml", "ficha-agenda.toml", "ficha-panel.toml"])
def test_cada_proyecto_usa_su_repositorio_rama_y_llave(tmp_path, ficha):
    casa, clon, p, entorno = preparar(tmp_path, ficha)
    r = lanzar(casa, str(casa / "pizarra"), "L-001", FICHA=f"tests/datos/fichas/{ficha}", SUBIR="1", **entorno)
    assert r.returncode == 0, r.stderr + r.stdout
    args = json.loads((casa / "trabajo-pendiente.json").read_text(encoding="utf-8"))["args"]
    assert p["nombre"] in (Path(args[0]) / "lote.md").read_text(encoding="utf-8")
    assert valor(args, "--repo") == str(clon)
    assert valor(args, "--desde") == f"origin/{p['rama_principal']}"
    assert valor(args, "--remoto") == p["remoto"]
    assert valor(args, "--clave-ssh") == str(casa / p["clave_ssh_archivo"].removeprefix("~/"))
    assert valor(args, "--ficha") == f"tests/datos/fichas/{ficha}"
    assert valor(args, "--reglas") == "tests/datos/fichas/reglas.toml"


def test_sin_ficha_sigue_siendo_tienda_demo(tmp_path):
    r = lanzar(tmp_path, str(tmp_path / "pizarra"))
    assert r.returncode == 0, r.stderr
    args = json.loads((tmp_path / "trabajo-pendiente.json").read_text(encoding="utf-8"))["args"]
    assert args[0] == "ejemplos/orquesta/lotes/L-L2"
    assert valor(args, "--repo") == f"{tmp_path}/tienda-lote" and valor(args, "--desde") == "origin/base/L2"
    assert "--remoto" not in args and "--clave-ssh" not in args


def test_no_deja_nada_pendiente_si_algo_falta(tmp_path):
    casa, clon, _, entorno = preparar(tmp_path, "ficha-agenda.toml")
    otra = "tests/datos/fichas/ficha-agenda.toml"
    casos = [
        lanzar(casa, "pz", "L-009", FICHA=otra, **entorno),          # el paquete no está en la rama principal
        lanzar(casa, "pz", "L-../x", FICHA=otra, **entorno),         # identificador no válido
        lanzar(casa, "pz", FICHA=otra, **entorno),                   # el lote de ejemplo es de tienda-demo
        lanzar(casa, "pz", "L-001", FICHA="tests/datos/fichas/no.toml", **entorno),
        lanzar(casa, "pz", "L-001", **entorno),                      # falta la copia de tienda-demo
    ]
    assert [r.returncode for r in casos] == [1] * 5
    assert not (casa / "trabajo-pendiente.json").exists()


@pytest.mark.parametrize("ficha", ["ficha.toml", "ficha-agenda.toml", "ficha-panel.toml"])
def test_las_fichas_de_la_pi_son_validas(ficha):
    assert validar_ficha(PI / ficha).errores == []


def test_el_lider_nombra_la_rama_principal_de_la_ficha(tmp_path, capsys):
    proyecto = tmp_path / "agenda-demo"
    proyecto.mkdir()
    (tmp_path / "f.txt").write_text("algo", encoding="utf-8")
    pz = tmp_path / "pz"
    pz.mkdir()
    (pz / "estado.json").write_text(json.dumps(
        {"lote": "L-001", "rama": "lote-L-001", "tareas": [{"id": "T1", "estado": "escalada", "fallos": ["x"]}]}))
    comun = ["--proyecto", str(proyecto), "--lote", "L-001", "--ficha", str(PI / "ficha-agenda.toml")]
    for orden in (["pedido", "--funciones", str(tmp_path / "f.txt")], ["cierre", "--pizarra", str(pz)]):
        assert main(["lider", *orden, *comun]) == 0
        texto = capsys.readouterr().out
        assert "`master`" in texto and "`main`" not in texto


def test_el_cierre_con_una_ficha_que_no_existe_da_un_error_claro(tmp_path, capsys):
    assert main(["lider", "cierre", "--proyecto", str(tmp_path), "--lote", "L-001", "--ficha", str(tmp_path / "no.toml")]) == 1
    assert "no existe la ficha" in capsys.readouterr().out


def test_los_agentes_salen_de_la_ficha_en_orden(tmp_path):
    casa, _, _, entorno = preparar(tmp_path, "ficha-panel.toml")
    r = lanzar(casa, str(casa / "pizarra"), "L-001", FICHA="tests/datos/fichas/ficha-panel.toml", **entorno)
    assert r.returncode == 0, r.stderr + r.stdout
    args = json.loads((casa / "trabajo-pendiente.json").read_text(encoding="utf-8"))["args"]
    orden = {rol: [args[i + 1] for i, x in enumerate(args) if x == f"--agente-{rol}"] for rol in ("worker", "revisor")}
    assert orden["worker"] == ["pi-opencode-worker-deepseek", "pi-opencode-worker", "pi-local-worker"]
    assert orden["revisor"] == ["pi-openrouter-revisor", "pi-opencode-revisor-deepseek", "pi-opencode-revisor"]


AGENTE_LAPTOP = """
[[agente]]
nombre = "laptop-worker"
maquina = "laptop"
herramienta = "opencode"
roles = ["worker"]
estado = "activo"
api = "http://127.0.0.1:4098"
api_archivos = "http://127.0.0.1:4100"
clave_api_archivo = "~/.config/capataz/puente_clave"
carpeta_trabajo = "~/.capataz-puente/carpeta-worker"
version_opencode = "1.19.6"
modelo = "opencode/subq-savant-1.4-free"
"""


def test_la_ficha_con_puente_es_valida_y_un_respaldo_sin_clave_se_salta(tmp_path, monkeypatch, capsys):
    from capataz.cli import _agentes
    # La ficha ya no presta la laptop: aquí se añade su agente como dice el README, para probar el puente.
    ficha = tmp_path / "ficha-puente.toml"
    ficha.write_text((PI / "ficha-panel.toml").read_text(encoding="utf-8") + AGENTE_LAPTOP, encoding="utf-8")
    assert not validar_ficha(ficha).errores
    monkeypatch.setenv("HOME", str(tmp_path))
    carpeta = tmp_path / ".config" / "capataz"
    carpeta.mkdir(parents=True)
    (carpeta / "opencode_clave_worker").write_text("a")
    (carpeta / "opencode_clave_worker").chmod(0o600)
    assert [a.nombre for a in _agentes(ficha, ["pi-opencode-worker", "laptop-worker"])] == ["pi-opencode-worker"]
    assert "sin respaldo" in capsys.readouterr().out
    (carpeta / "puente_clave").write_text("b")
    (carpeta / "puente_clave").chmod(0o600)
    agentes = _agentes(ficha, ["pi-opencode-worker", "laptop-worker"])
    assert agentes[0].transporte is None and agentes[1].transporte is not None
    assert [a.etiqueta for a in agentes] == ["BRUNO, OpenCode de la Pi (mimo-v2.6-flash)",
                                          "OpenCode de la laptop (subq-savant-1.4)"]


def test_lanzar_deja_el_equipo_de_la_ficha_sin_claves_ni_direcciones(tmp_path):
    casa, _, _, entorno = preparar(tmp_path, "ficha-panel.toml")
    r = lanzar(casa, str(casa / "pizarra"), "L-001", FICHA="tests/datos/fichas/ficha-panel.toml", **entorno)
    assert r.returncode == 0, r.stderr + r.stdout
    ruta = casa / "equipo-panel-demo.json"
    texto = ruta.read_text(encoding="utf-8")
    datos = json.loads(texto)
    assert [a["nombre"] for a in datos["roles"]["revisor"]] == ["pi-openrouter-revisor",
                                                               "pi-opencode-revisor-deepseek", "pi-opencode-revisor",
                                                               "pi-kilo-revisor"]
    assert datos["roles"]["worker"][0]["modelo"] == "opencode/deepseek-v4.1-flash-free"
    assert "127.0.0.1" not in texto and "clave" not in texto and "~" not in texto
    assert ruta.stat().st_mode & 0o777 == 0o640


def test_la_ficha_de_prueba_de_la_laptop_solo_usa_workers_de_la_laptop(tmp_path):
    casa, _, _, entorno = preparar(tmp_path, "ficha-laptop.toml")
    assert not validar_ficha(PI / "ficha-laptop.toml").errores
    r = lanzar(casa, str(casa / "pizarra"), "L-001", FICHA="tests/datos/fichas/ficha-laptop.toml", DEV="laptop", **entorno)
    assert r.returncode == 0, r.stderr + r.stdout
    args = json.loads((casa / "trabajo-pendiente-laptop.json").read_text(encoding="utf-8"))["args"]
    assert [args[i + 1] for i, x in enumerate(args) if x == "--agente-worker"] == ["laptop-opencode-worker-deepseek",
                                                                                 "laptop-opencode-worker",
                                                                                 "laptop-claude-worker"]
    assert "--remoto" not in args


def test_el_lote_lleva_una_copia_de_los_ajustes(tmp_path):
    casa, _, _, entorno = preparar(tmp_path, "ficha-panel.toml")
    guardados = casa / ".config" / "capataz" / "ajustes.json"
    guardados.parent.mkdir(parents=True)
    guardados.write_text(json.dumps({"fichas": {"ficha-panel.toml": {"uso": {"pi-opencode-worker-deepseek": "apagado"}}}}),
                         encoding="utf-8")
    r = lanzar(casa, str(casa / "pizarra"), "L-001", FICHA="tests/datos/fichas/ficha-panel.toml", **entorno)
    assert r.returncode == 0, r.stderr + r.stdout
    args = json.loads((casa / "trabajo-pendiente.json").read_text(encoding="utf-8"))["args"]
    assert "pi-opencode-worker-deepseek" not in args and "pi-opencode-worker" in args
    copia = Path(valor(args, "--ajustes"))
    guardados.write_text("{}", encoding="utf-8")
    assert "apagado" in copia.read_text(encoding="utf-8")


@pytest.mark.parametrize("ficha", ["ficha.toml", "ficha-agenda.toml", "ficha-panel.toml"])
def test_con_worker_el_lote_sale_con_sus_agentes_y_su_nombre(tmp_path, ficha):
    from capataz import ajustes, equipos, web_config
    casa, _, _, entorno = preparar(tmp_path, ficha)
    worker = equipos.workers_de(web_config.fichas(PI), {"alias": {}, "fichas": {}}, ficha)[0]
    r = lanzar(casa, str(casa / "pizarra"), "L-001", FICHA=f"tests/datos/fichas/{ficha}", WORKER=worker["nombre"], **entorno)
    assert r.returncode == 0, r.stderr + r.stdout
    args = json.loads((casa / "trabajo-pendiente.json").read_text(encoding="utf-8"))["args"]
    nombres = [args[i + 1] for i, x in enumerate(args) if x == "--agente-worker"]
    assert len(nombres) == len(worker["miembros"])
    copia = ajustes.leer(Path(valor(args, "--ajustes")))
    datos = leer_toml(PI / ficha, Resultado(), copia)
    assert {a["alias"] for a in datos["agente"] if a["nombre"] in nombres} == {worker["nombre"]}
    assert validar_ficha(PI / ficha, copia).errores == []
    assert not list((casa / ".config" / "capataz" / "ajustes-lotes").glob("worker-*"))


def test_con_un_worker_que_no_existe_no_queda_nada_pendiente(tmp_path):
    casa, _, _, entorno = preparar(tmp_path, "ficha.toml")
    r = lanzar(casa, str(casa / "pizarra"), "L-001", WORKER="NADIE", **entorno)
    assert r.returncode != 0 and "NADIE" in r.stderr + r.stdout
    assert not (casa / "trabajo-pendiente.json").exists()


def test_sin_github_el_catalogo_no_espera_minutos(tmp_path, monkeypatch):
    from capataz import lanzador

    visto = {}
    monkeypatch.setattr(lanzador, "_git", lambda clon, *a, env=None: visto.update(env) or (1, ""))
    proyecto = {"rama_principal": "main", "clave_ssh_archivo": "llave-inventada", "remoto": "git@ejemplo:a/b.git"}
    assert lanzador.traer(tmp_path, proyecto) is False
    assert "ConnectTimeout=10" in visto["GIT_SSH_COMMAND"]


def ficha_propia(tmp_path, cambiar):
    """Copia del capataz con una ficha cambiada, como la tendría otra persona."""
    raiz = tmp_path / "capataz"
    shutil.copytree(RAIZ, raiz, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "tests", "fichas"))
    ruta = raiz / "fichas" / "ficha.toml"
    ruta.parent.mkdir()
    ruta.write_text(cambiar((PI / "ficha.toml").read_text(encoding="utf-8")), encoding="utf-8")
    return raiz, ruta


def lanzar_desde(raiz, casa):
    return subprocess.run(["sh", str(raiz / "scripts" / "pi" / "lanzar.sh"), str(casa / "pizarra")], capture_output=True,
                          text=True, env={"PATH": os.environ["PATH"], "HOME": str(casa)})


def test_los_modelos_salen_de_la_ficha(tmp_path):
    from capataz.cli import _error_respaldo
    raiz, ruta = ficha_propia(tmp_path, lambda t: t.replace("deepseek-v4.1-flash-free", "otro-uno-free")
                              .replace("mimo-v2.6-flash-free", "otro-dos-free"))
    casa = tmp_path / "casa"
    casa.mkdir()
    r = lanzar_desde(raiz, casa)
    assert r.returncode == 0, r.stderr + r.stdout
    args = json.loads((casa / "trabajo-pendiente.json").read_text(encoding="utf-8"))["args"]
    por_nombre = {a["nombre"]: a["modelo"] for a in leer_toml(ruta, Resultado())["agente"]}
    assert valor(args, "--modelo") == por_nombre[valor(args, "--agente-worker")] == "opencode/otro-uno-free"
    assert valor(args, "--ficha") == "fichas/ficha.toml"
    assert valor(args, "--reglas") == "ejemplos/pi/reglas.toml"   # sin reglas propias, las de ejemplo
    assert valor(args, "--modelo-revisor") == por_nombre[valor(args, "--agente-revisor")]
    respaldos = [args[i + 1] for i, x in enumerate(args) if x == "--modelo-respaldo"]
    assert _error_respaldo(ruta, valor(args, "--modelo"), respaldos) == ""


def test_un_agente_activo_sin_modelo_no_se_lanza(tmp_path):
    raiz, _ = ficha_propia(tmp_path, lambda t: t.replace('modelo = "opencode/deepseek-v4.1-flash-free"\n', "", 1))
    casa = tmp_path / "casa"
    casa.mkdir()
    r = lanzar_desde(raiz, casa)
    assert r.returncode != 0 and "pi-opencode-worker-deepseek" in r.stderr
    assert not (casa / "trabajo-pendiente.json").exists()


def test_la_regla_de_sudo_es_una_sola():
    """Cada alta escribía la suya: repetir alta_worker.sh quitaba el permiso de las pruebas encerradas."""
    pi = RAIZ / "scripts" / "pi"
    assert "/usr/local/bin/capataz-aislado" in (pi / "sudoers-capataz-worker").read_text(encoding="utf-8")
    for nombre in ("alta_worker.sh", "alta_aislado.sh"):
        texto = (pi / nombre).read_text(encoding="utf-8")
        assert "NOPASSWD" not in texto and '"$AQUI/sudoers-capataz-worker" /etc/sudoers.d/capataz-worker' in texto
