"""Pruebas de los archivos de la escena servidos en /oficina/."""
import http.client
import os
import threading
from pathlib import Path

import pytest

import monitor.servidor as servidor_mod
from monitor.servidor import crear_servidor, leer_argumentos

CSP_OFICINA = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
)


def _crear_escena(tmp_path):
    carpeta = tmp_path / "oficina"
    (carpeta / "js").mkdir(parents=True)
    (carpeta / "privada.html").write_text("<!doctype html><p>escena inventada</p>", encoding="utf-8")
    (carpeta / "estilos.css").write_text("body { color: #123; }", encoding="utf-8")
    (carpeta / "js" / "uno.js").write_text("console.log('uno');", encoding="utf-8")
    (carpeta / "datos.json").write_text("{}", encoding="utf-8")
    (carpeta / ".oculto.js").write_text("console.log('oculto');", encoding="utf-8")
    return carpeta


@pytest.fixture
def escena(tmp_path):
    return _crear_escena(tmp_path)


@pytest.fixture
def raiz(tmp_path):
    carpeta = tmp_path / "pizarras"
    carpeta.mkdir()
    return carpeta


def _arrancar(raiz, oficina=None):
    servidor = crear_servidor(raiz, puerto=0, oficina=oficina)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    return servidor, hilo


def _detener(servidor, hilo):
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)


@pytest.fixture
def servidor(raiz, escena):
    servidor, hilo = _arrancar(raiz, escena)
    try:
        yield servidor
    finally:
        _detener(servidor, hilo)


def pedir(servidor, ruta="/oficina/", metodo="GET", host_cabecera="127.0.0.1"):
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


def test_oficina_sin_barra_redirige_con_301(servidor):
    respuesta, _ = pedir(servidor, "/oficina")
    assert respuesta.status == 301
    assert respuesta.getheader("Location") == "/oficina/"
    assert respuesta.getheader("Content-Security-Policy") == CSP_OFICINA


def test_oficina_raiz_sirve_privada_html(servidor, escena):
    respuesta, cuerpo = pedir(servidor, "/oficina/")
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "text/html; charset=utf-8"
    assert cuerpo == (escena / "privada.html").read_bytes()


def test_oficina_sirve_js_con_su_tipo(servidor, escena):
    respuesta, cuerpo = pedir(servidor, "/oficina/js/uno.js")
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "text/javascript; charset=utf-8"
    assert cuerpo == (escena / "js" / "uno.js").read_bytes()


def test_oficina_sirve_css_con_su_tipo(servidor, escena):
    respuesta, cuerpo = pedir(servidor, "/oficina/estilos.css")
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "text/css; charset=utf-8"
    assert cuerpo == (escena / "estilos.css").read_bytes()


@pytest.mark.parametrize(
    "ruta",
    [
        "/oficina/../secreto.js",
        "/oficina/%2e%2e/secreto.js",
        "/oficina/%252e%252e/secreto.js",
        "/oficina/js%5cuno.js",
        "/oficina//js/uno.js",
        "/oficina/.oculto.js",
        "/oficina/datos.json",
        "/oficina/js",
        "/oficina/js/",
        "/oficina/a:b.js",
        "/oficina/a%00.js",
        "/oficina/inexistente.js",
    ],
)
def test_oficina_rutas_invalidas_dan_404(servidor, ruta):
    respuesta, _ = pedir(servidor, ruta)
    assert respuesta.status == 404


def test_oficina_enlace_afuera_da_404(servidor, escena, tmp_path, monkeypatch):
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    archivo_afuera = afuera / "secreto.js"
    archivo_afuera.write_text("console.log('fuera');", encoding="utf-8")
    enlace = escena / "enlace.js"
    try:
        os.symlink(archivo_afuera, enlace)
    except OSError:
        original = Path.resolve

        def falso(self, *args, **kwargs):
            if self == enlace:
                return original(archivo_afuera, *args, **kwargs)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", falso)
    respuesta, _ = pedir(servidor, "/oficina/enlace.js")
    assert respuesta.status == 404


def test_sin_oficina_configurada_todo_oficina_da_404(raiz):
    servidor, hilo = _arrancar(raiz, None)
    try:
        for ruta in ("/oficina", "/oficina/", "/oficina/js/uno.js"):
            respuesta, _ = pedir(servidor, ruta)
            assert respuesta.status == 404, ruta
    finally:
        _detener(servidor, hilo)


def test_csp_de_oficina_es_distinta_de_la_raiz(servidor):
    raiz, _ = pedir(servidor, "/")
    oficina, _ = pedir(servidor, "/oficina/")
    assert raiz.getheader("Content-Security-Policy") != CSP_OFICINA
    assert "unsafe-inline" in raiz.getheader("Content-Security-Policy")
    assert oficina.getheader("Content-Security-Policy") == CSP_OFICINA


def test_oficina_conserva_las_demas_cabeceras(servidor):
    respuesta, _ = pedir(servidor, "/oficina/")
    assert respuesta.getheader("Cache-Control") == "no-store"
    assert respuesta.getheader("X-Content-Type-Options") == "nosniff"


def test_head_oficina_responde_sin_cuerpo(servidor):
    respuesta, cuerpo = pedir(servidor, "/oficina/", metodo="HEAD")
    assert respuesta.status == 200
    assert cuerpo == b""


def test_post_oficina_da_405(servidor):
    respuesta, _ = pedir(servidor, "/oficina/", metodo="POST")
    assert respuesta.status == 405
    assert respuesta.getheader("Allow") == "GET"


def test_host_no_permitido_en_oficina_da_403(servidor):
    respuesta, _ = pedir(servidor, "/oficina/", host_cabecera="ejemplo.com")
    assert respuesta.status == 403


def test_oficina_no_modifica_archivos(servidor, escena):
    antes = {
        ruta.relative_to(escena): ruta.read_bytes()
        for ruta in escena.rglob("*")
        if ruta.is_file()
    }
    for ruta in ("/oficina", "/oficina/", "/oficina/js/uno.js", "/oficina/estilos.css"):
        pedir(servidor, ruta)
    despues = {
        ruta.relative_to(escena): ruta.read_bytes()
        for ruta in escena.rglob("*")
        if ruta.is_file()
    }
    assert despues == antes


def test_leer_argumentos_oficina_por_defecto_es_none():
    args = leer_argumentos(["--pizarras", "x"])
    assert args.oficina is None


def test_leer_argumentos_acepta_oficina():
    args = leer_argumentos(["--pizarras", "x", "--oficina", "/ruta/escena"])
    assert args.oficina == "/ruta/escena"


def test_main_no_pasa_oficina_si_no_se_da(monkeypatch, capsys, tmp_path):
    class FalsoServidor:
        server_address = ("127.0.0.1", 8090)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def falso_crear(raiz, puerto=8090, ahora=None):
        return FalsoServidor()

    monkeypatch.setattr(servidor_mod, "crear_servidor", falso_crear)
    assert servidor_mod.main(["--pizarras", str(tmp_path)]) == 0
    capsys.readouterr()


def test_main_pasa_oficina_si_se_da(monkeypatch, capsys, tmp_path):
    capturado = {}

    class FalsoServidor:
        server_address = ("127.0.0.1", 8090)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def falso_crear(raiz, puerto=8090, ahora=None, **extra):
        capturado.update(extra)
        return FalsoServidor()

    monkeypatch.setattr(servidor_mod, "crear_servidor", falso_crear)
    escena = tmp_path / "escena"
    assert servidor_mod.main(["--pizarras", str(tmp_path), "--oficina", str(escena)]) == 0
    assert capturado["oficina"] == escena
    capsys.readouterr()
