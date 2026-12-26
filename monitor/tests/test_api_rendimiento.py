"""Pruebas del API de rendimiento sumado de todas las pizarras."""
import http.client
import json
import os
import shutil
import threading
from pathlib import Path

import pytest

from monitor.pizarra import leer_hora
from monitor.rendimiento import rendimiento_de
from monitor.servidor import crear_servidor

DATOS = Path(__file__).parent / "datos"
EJEMPLOS = ["en-vivo-revisor", "formato-viejo", "pausado-por-cupo", "terminado-con-escalada"]
AHORA_FIJA = "2026-01-15T15:45:00+00:00"


def ahora_fija():
    return leer_hora(AHORA_FIJA)


@pytest.fixture
def raiz(tmp_path):
    carpeta = tmp_path / "pizarras"
    carpeta.mkdir()
    for nombre in EJEMPLOS:
        shutil.copytree(DATOS / nombre, carpeta / nombre)
    return carpeta


@pytest.fixture
def servidor(raiz):
    servidor = crear_servidor(raiz, puerto=0, ahora=ahora_fija)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        yield servidor
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)


def pedir(servidor, ruta="/api/rendimiento", metodo="GET", host_cabecera="127.0.0.1"):
    direccion, puerto = servidor.server_address[:2]
    conexion = http.client.HTTPConnection(direccion, puerto, timeout=5)
    conexion.putrequest(metodo, ruta, skip_host=True, skip_accept_encoding=True)
    if host_cabecera is not None:
        conexion.putheader("Host", host_cabecera)
    if metodo in ("POST", "PUT", "PATCH"):
        conexion.putheader("Content-Length", "0")
    conexion.endheaders()
    respuesta = conexion.getresponse()
    cuerpo = respuesta.read()
    conexion.close()
    return respuesta, cuerpo


def test_api_rendimiento_suma_los_cuatro_ejemplos(servidor, raiz):
    respuesta, cuerpo = pedir(servidor)
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "application/json; charset=utf-8"
    datos = json.loads(cuerpo)
    assert datos == rendimiento_de(raiz)
    assert datos["lotes"] == 4
    assert datos["filas"]


def test_carpeta_con_estado_roto_no_impide_las_demas(servidor, raiz):
    rota = raiz / "rota"
    rota.mkdir()
    (rota / "estado.json").write_text("{ no es json", encoding="utf-8")
    carpeta = raiz / "sin-estado"
    carpeta.mkdir()
    respuesta, cuerpo = pedir(servidor)
    assert respuesta.status == 200
    datos = json.loads(cuerpo)
    assert datos["lotes"] == 4
    assert len(datos["filas"]) == len(rendimiento_de(raiz)["filas"])


def test_raiz_inexistente_da_cero_lotes(tmp_path):
    respuesta, cuerpo = pedir_servidor(tmp_path / "no-existe")
    assert respuesta.status == 200
    assert json.loads(cuerpo) == {"lotes": 0, "filas": []}
    assert rendimiento_de(tmp_path / "no-existe") == {"lotes": 0, "filas": []}


def pedir_servidor(raiz):
    servidor = crear_servidor(raiz, puerto=0, ahora=ahora_fija)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        return pedir(servidor)
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def test_rendimiento_solo_admite_get(servidor, metodo):
    respuesta, _ = pedir(servidor, metodo=metodo)
    assert respuesta.status == 405
    assert respuesta.getheader("Allow") == "GET"


def test_rendimiento_con_host_ajeno_da_403(servidor):
    respuesta, _ = pedir(servidor, host_cabecera="ejemplo.com")
    assert respuesta.status == 403


def test_consultar_no_crea_ni_modifica_archivos(servidor, raiz):
    def foto():
        rutas = sorted(ruta.relative_to(raiz) for ruta in raiz.rglob("*"))
        archivos = {
            ruta.relative_to(raiz): ruta.read_bytes()
            for ruta in raiz.rglob("*")
            if ruta.is_file()
        }
        return rutas, archivos

    antes = foto()
    respuesta, _ = pedir(servidor)
    assert respuesta.status == 200
    assert foto() == antes


def test_enlace_que_apunta_afuera_se_ignora(servidor, raiz, tmp_path, monkeypatch):
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    (afuera / "estado.json").write_text("{}", encoding="utf-8")
    (afuera / "registro.jsonl").write_text(
        json.dumps({"evento": "tarea_lanzada", "tarea": "T1", "modelo": "afuera"}) + "\n",
        encoding="utf-8",
    )
    enlace = raiz / "enlace"
    try:
        os.symlink(afuera, enlace, target_is_directory=True)
    except OSError:
        original = Path.resolve

        def falso(self, *args, **kwargs):
            if self == enlace:
                return original(afuera, *args, **kwargs)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", falso)
    respuesta, cuerpo = pedir(servidor)
    assert respuesta.status == 200
    assert json.loads(cuerpo)["lotes"] == 4
