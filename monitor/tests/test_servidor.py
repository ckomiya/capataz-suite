"""Pruebas del servidor de solo lectura y del arranque."""
import http.client
import json
import os
import shutil
import threading
from datetime import timedelta
from pathlib import Path

import pytest

import monitor.servidor as servidor_mod
from monitor.lotes import listar_lotes
from monitor.pizarra import leer_hora, leer_pizarra
from monitor.servidor import crear_servidor, leer_argumentos

DATOS = Path(__file__).parent / "datos"
EJEMPLOS = ["en-vivo-revisor", "formato-viejo", "pausado-por-cupo", "terminado-con-escalada"]


def _ahora_fija():
    eventos = leer_pizarra(DATOS / "en-vivo-revisor")["eventos"]
    ultima = next(
        evento["hora"]
        for evento in reversed(eventos)
        if isinstance(evento, dict) and leer_hora(evento.get("hora")) is not None
    )
    return leer_hora(ultima) + timedelta(minutes=41)


AHORA_FIJA = _ahora_fija()


@pytest.fixture
def raiz(tmp_path):
    carpeta = tmp_path / "pizarras"
    carpeta.mkdir()
    for nombre in EJEMPLOS:
        shutil.copytree(DATOS / nombre, carpeta / nombre)
    return carpeta


@pytest.fixture
def servidor(raiz):
    servidor = crear_servidor(raiz, puerto=0, ahora=lambda: AHORA_FIJA)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        yield servidor
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)


def pedir(servidor, ruta="/", metodo="GET", host_cabecera="127.0.0.1", cabeceras=None):
    direccion, puerto = servidor.server_address[:2]
    conexion = http.client.HTTPConnection(direccion, puerto, timeout=5)
    conexion.putrequest(metodo, ruta, skip_host=True, skip_accept_encoding=True)
    if host_cabecera is not None:
        conexion.putheader("Host", host_cabecera)
    for clave, valor in (cabeceras or {}).items():
        conexion.putheader(clave, valor)
    if metodo in ("POST", "PUT", "PATCH"):
        conexion.putheader("Content-Length", "0")
    conexion.endheaders()
    respuesta = conexion.getresponse()
    cuerpo = respuesta.read()
    conexion.close()
    return respuesta, cuerpo


def test_get_raiz_sirve_la_pagina(servidor):
    respuesta, cuerpo = pedir(servidor, "/")
    pagina = (Path(servidor_mod.__file__).parent / "pagina.html").read_bytes()
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "text/html; charset=utf-8"
    assert cuerpo == pagina


def test_api_lotes_lista_en_el_orden_de_listar_lotes(servidor, raiz):
    respuesta, cuerpo = pedir(servidor, "/api/lotes")
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "application/json; charset=utf-8"
    datos = json.loads(cuerpo)
    esperado = [entrada["carpeta"] for entrada in listar_lotes(raiz, AHORA_FIJA)]
    assert [entrada["carpeta"] for entrada in datos] == esperado
    assert esperado == EJEMPLOS


def test_api_detalle_en_vivo_revisor(servidor):
    respuesta, cuerpo = pedir(servidor, "/api/lotes/en-vivo-revisor")
    assert respuesta.status == 200
    assert json.loads(cuerpo)["posta"]["de"] == "revisor"


def test_se_ignora_el_query_string(servidor):
    respuesta, _ = pedir(servidor, "/api/lotes?x=1&y=2")
    assert respuesta.status == 200


@pytest.mark.parametrize(
    "ruta",
    [
        "/api/lotes/..",
        "/api/lotes/%2e%2e",
        "/api/lotes/%2e%2e%2fotra",
        "/api/lotes/a/b",
        "/api/lotes/inexistente",
        "/api/lotes/",
        "/otra",
    ],
)
def test_rutas_invalidas_dan_404(servidor, ruta):
    respuesta, cuerpo = pedir(servidor, ruta)
    assert respuesta.status == 404
    assert cuerpo


def test_enlace_que_apunta_afuera_da_404(servidor, raiz, tmp_path, monkeypatch):
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    (afuera / "estado.json").write_text("{}", encoding="utf-8")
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
    respuesta, _ = pedir(servidor, "/api/lotes/enlace")
    assert respuesta.status == 404


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def test_metodos_distintos_de_get_dan_405(servidor, metodo):
    respuesta, _ = pedir(servidor, "/api/lotes", metodo=metodo)
    assert respuesta.status == 405
    assert respuesta.getheader("Allow") == "GET"


@pytest.mark.parametrize("host", ["ejemplo.com", "127.0.0.1.evil.com", None])
def test_host_invalido_da_403(servidor, host):
    respuesta, _ = pedir(servidor, "/api/lotes", host_cabecera=host)
    assert respuesta.status == 403


@pytest.mark.parametrize("host", ["localhost:8090", "127.0.0.1:1234", "LOCALHOST"])
def test_host_valido_da_200(servidor, host):
    respuesta, _ = pedir(servidor, "/api/lotes", host_cabecera=host)
    assert respuesta.status == 200


def test_carpeta_danada_aparece_ilegible_y_las_otras_siguen(servidor, raiz):
    rota = raiz / "rota"
    rota.mkdir()
    (rota / "estado.json").write_text("{ no es json", encoding="utf-8")
    respuesta, cuerpo = pedir(servidor, "/api/lotes")
    assert respuesta.status == 200
    datos = {entrada["carpeta"]: entrada for entrada in json.loads(cuerpo)}
    assert datos["rota"]["ilegible"] is True
    assert datos["rota"]["resultado"] == "ilegible"
    for nombre in EJEMPLOS:
        assert nombre in datos


def test_cabeceras_de_seguridad(servidor):
    for ruta in ("/", "/api/lotes", "/no-existe"):
        respuesta, _ = pedir(servidor, ruta)
        assert respuesta.getheader("Cache-Control") == "no-store"
        assert respuesta.getheader("X-Content-Type-Options") == "nosniff"
        politica = respuesta.getheader("Content-Security-Policy")
        assert "default-src 'none'" in politica
        assert "connect-src 'self'" in politica


def test_escucha_solo_en_127_0_0_1(servidor):
    assert servidor.server_address[0] == "127.0.0.1"


def test_leer_argumentos_puerto_por_defecto():
    args = leer_argumentos(["--pizarras", "x"])
    assert args.puerto == 8090
    assert args.pizarras == "x"


def test_leer_argumentos_exige_pizarras():
    with pytest.raises(SystemExit):
        leer_argumentos([])


def test_main_arranca_imprime_y_devuelve_cero(monkeypatch, capsys, tmp_path):
    class FalsoServidor:
        server_address = ("127.0.0.1", 8090)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    monkeypatch.setattr(
        servidor_mod,
        "crear_servidor",
        lambda raiz, puerto=8090, ahora=None: FalsoServidor(),
    )
    assert servidor_mod.main(["--pizarras", str(tmp_path)]) == 0
    assert "http://127.0.0.1:8090/" in capsys.readouterr().out


def test_error_interno_da_500_sin_detalle_y_el_servidor_sigue(servidor, monkeypatch):
    def romper(raiz, ahora):
        raise RuntimeError("detalle secreto")

    monkeypatch.setattr(servidor_mod, "listar_lotes", romper)
    respuesta, cuerpo = pedir(servidor, "/api/lotes")
    assert respuesta.status == 500
    assert b"detalle secreto" not in cuerpo
    otra, _ = pedir(servidor, "/")
    assert otra.status == 200


def test_no_cambia_la_carpeta_de_pizarras(servidor, raiz):
    antes = {ruta: ruta.read_bytes() for ruta in raiz.rglob("*") if ruta.is_file()}
    for ruta in ("/", "/api/lotes", "/api/lotes/en-vivo-revisor"):
        pedir(servidor, ruta)
    despues = {ruta: ruta.read_bytes() for ruta in raiz.rglob("*") if ruta.is_file()}
    assert despues == antes


def test_host_se_comprueba_antes_del_metodo(servidor):
    respuesta, _ = pedir(servidor, "/api/lotes", metodo="POST", host_cabecera="ejemplo.com")
    assert respuesta.status == 403


def test_metodo_se_comprueba_antes_de_la_ruta(servidor):
    respuesta, _ = pedir(servidor, "/no-existe", metodo="POST")
    assert respuesta.status == 405


def test_un_nombre_permitido_se_acepta_y_los_demas_no(raiz):
    servidor = crear_servidor(raiz, puerto=0, ahora=_ahora_fija, permitidos=["Pi.ejemplo.ts.net.", " "])
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        for host, codigo in [("pi.ejemplo.ts.net:8090", 200), ("PI.EJEMPLO.TS.NET.", 200), ("localhost", 200),
                             ("otro.ejemplo.ts.net", 403), ("pi.ejemplo.ts.net.evil.com", 403), ("", 403)]:
            assert pedir(servidor, "/api/lotes", host_cabecera=host)[0].status == codigo, host
    finally:
        servidor.shutdown()
        servidor.server_close()


def test_host_permitido_es_repetible():
    args = leer_argumentos(["--pizarras", "x", "--host-permitido", "a", "--host-permitido", "b"])
    assert args.host_permitido == ["a", "b"]
    assert leer_argumentos(["--pizarras", "x"]).host_permitido == []
