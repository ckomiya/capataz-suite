import base64
import hashlib
import io
import json
import tarfile
import tomllib

import pytest

from capataz import instalacion as ins
from capataz.ficha import validar_ficha
from capataz.rutas import EJEMPLOS, RAIZ

PUBLICA = RAIZ / "publicar" / "publico" / "capataz" / "ejemplos" / "pi" / "ficha.toml"   # en la suite ya es la de ejemplos
EJEMPLO = PUBLICA if PUBLICA.exists() else EJEMPLOS / "ficha.toml"


@pytest.mark.parametrize("direccion", ["https://github.com/alguien/mi.tienda", "https://github.com/alguien/mi.tienda.git",
                                       "https://github.com/alguien/mi.tienda/", "git@github.com:alguien/mi.tienda.git"])
def test_las_formas_de_escribir_la_direccion_dan_la_misma(direccion):
    assert ins.revisar("tienda", direccion, "main") == ("tienda", "git@github.com:alguien/mi.tienda.git", "main")


@pytest.mark.parametrize("nombre, direccion, rama", [
    ("Mi Tienda", "https://github.com/a/b", "main"), ("../x", "https://github.com/a/b", "main"),
    ("x", "https://ejemplo.com/a/b", "main"), ("x", "--upload-pack=x", "main"), ("x", "https://github.com/a/..", "main"),
    ("x", 'https://github.com/a/b"', "main"), ("x", "https://github.com/a/b", "-x"), ("x", "https://github.com/a/b", "a..b"),
    ("x", "https://github.com/a/b", 'main"'), ("x", "https://github.com/a/b\n", "main")])
def test_rechaza_respuestas_que_no_sirven(nombre, direccion, rama):
    with pytest.raises(ins.ErrorInstalacion):
        ins.revisar(nombre, direccion, rama)


@pytest.mark.parametrize("canal", ["archivo", "telegram"])
def test_la_ficha_nueva_es_valida_y_trae_los_datos(tmp_path, canal):
    ficha = tmp_path / "ficha.toml"
    ficha.write_text(ins.crear_ficha(EJEMPLO.read_text(encoding="utf-8"), "mi-tienda", "https://github.com/alguien/tienda",
                                     "principal", canal), encoding="utf-8")
    assert validar_ficha(ficha).errores == []
    nombre, remoto, rama, clon, llave, leido = ins.datos(ficha)
    assert (nombre, remoto, rama, leido) == ("mi-tienda", "git@github.com:alguien/tienda.git", "principal", canal)
    assert clon.endswith("/mi-tienda-lote") and llave.endswith("/.ssh/mi_tienda_escritura") and "~" not in clon + llave
    ejemplo = tomllib.loads(EJEMPLO.read_text(encoding="utf-8"))
    assert tomllib.loads(ficha.read_text(encoding="utf-8"))["agente"] == ejemplo["agente"]


def test_si_el_ejemplo_cambia_de_forma_no_escribe_una_ficha_a_medias():
    with pytest.raises(ins.ErrorInstalacion):
        ins.crear_ficha('[proyecto]\nnombre = "x"\n[avisos]\ncanal = "archivo"\n', "x", "https://github.com/a/b", "main", "archivo")


def test_la_ficha_de_ejemplo_dice_la_version_que_se_instala():
    agentes = tomllib.loads(EJEMPLO.read_text(encoding="utf-8"))["agente"]
    assert {a["version_opencode"] for a in agentes if a["herramienta"] == "opencode"} == {ins.OPENCODE}


def test_elige_el_programa_de_cada_maquina():
    assert ins.plataforma("aarch64") == "linux-arm64"
    assert ins.plataforma("x86_64", "flags : sse avx2 fma") == "linux-x64"
    assert ins.plataforma("x86_64", "flags : sse avx") == "linux-x64-baseline"
    with pytest.raises(ins.ErrorInstalacion):
        ins.plataforma("armv7l")


def _paquete() -> bytes:
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        info = tarfile.TarInfo("package/bin/opencode")
        info.size = 5
        t.addfile(info, io.BytesIO(b"hola\n"))
    return b.getvalue()


def test_solo_instala_opencode_si_la_huella_coincide(tmp_path):
    paquete, destino = _paquete(), tmp_path / "opencode"
    abrir = lambda url, timeout: io.BytesIO(paquete)
    with pytest.raises(ins.ErrorInstalacion, match="huella"):
        ins.bajar_opencode(destino, "linux-arm64", abrir)
    assert not destino.exists()
    huella = base64.b64encode(hashlib.sha512(paquete).digest()).decode()
    ins.bajar_opencode(destino, "linux-arm64", abrir, {"linux-arm64": huella})
    assert destino.read_bytes() == b"hola\n" and destino.stat().st_mode & 0o777 == 0o755


def test_solo_instala_node_si_la_huella_coincide(tmp_path):
    b, destino, pedidas = io.BytesIO(), tmp_path / "node", []
    nombre = f"node-v{ins.NODE}-linux-x64"
    with tarfile.open(fileobj=b, mode="w:xz") as t:
        info = tarfile.TarInfo(f"{nombre}/bin/node")
        info.size = 5
        t.addfile(info, io.BytesIO(b"hola\n"))

    def abrir(url, timeout):
        pedidas.append(url)
        return io.BytesIO(b.getvalue())
    with pytest.raises(ins.ErrorInstalacion, match="huella"):
        ins.bajar_node(destino, "linux-x64-baseline", abrir)
    assert not destino.exists()
    ins.bajar_node(destino, "linux-x64-baseline", abrir, {"linux-x64": hashlib.sha256(b.getvalue()).hexdigest()})
    assert destino.read_bytes() == b"hola\n" and destino.stat().st_mode & 0o777 == 0o755
    assert set(pedidas) == {f"https://nodejs.org/dist/v{ins.NODE}/{nombre}.tar.xz"}


def test_las_llaves_de_github_quedan_como_las_pide_ssh():
    def abrir(url, timeout):
        return io.BytesIO(json.dumps({"ssh_keys": ["ssh-ed25519 AAAA+/=", "raro\notro host"]}).encode())
    assert ins.llaves_github(abrir) == ["github.com ssh-ed25519 AAAA+/="]


def test_los_errores_salen_sin_rastro(capsys):
    assert ins.main(["revisar", "Mal Nombre", "x", "main"]) == 1
    assert capsys.readouterr().err.startswith("ERROR  ")
