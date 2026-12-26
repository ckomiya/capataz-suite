"""Pruebas del API del equipo configurado y de los agentes en uso."""
import http.client
import json
import threading

import pytest

from monitor.equipo import listar_equipos
from monitor.lotes import detalle_lote
from monitor.pizarra import leer_hora
from monitor.servidor import crear_servidor

AHORA_FIJA = leer_hora("2026-01-15T15:45:00+00:00")


def ahora_fija():
    return AHORA_FIJA


@pytest.fixture
def raiz(tmp_path):
    carpeta = tmp_path / "pizarras"
    carpeta.mkdir()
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


def pedir(servidor, ruta="/", metodo="GET", host_cabecera="127.0.0.1"):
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


def escribir_equipo(raiz, nombre="equipo-demo.json", proyecto="demo"):
    ruta = raiz / nombre
    ruta.write_text(
        json.dumps(
            {
                "proyecto": proyecto,
                "actualizado": "2026-01-15T15:00:00+00:00",
                "roles": {"worker": [{"nombre": "pi-worker"}], "revisor": []},
            }
        ),
        encoding="utf-8",
    )
    return ruta


def crear_lote(raiz, nombre, estado):
    carpeta = raiz / nombre
    carpeta.mkdir()
    (carpeta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    return carpeta


def test_api_equipos_sirve_el_equipo_configurado(servidor, raiz):
    escribir_equipo(raiz)
    respuesta, cuerpo = pedir(servidor, "/api/equipos")
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "application/json; charset=utf-8"
    datos = json.loads(cuerpo)
    assert datos == listar_equipos(raiz)
    assert datos[0]["archivo"] == "equipo-demo.json"
    assert datos[0]["proyecto"] == "demo"


def test_api_equipos_sin_archivos_da_lista_vacia(servidor):
    respuesta, cuerpo = pedir(servidor, "/api/equipos")
    assert respuesta.status == 200
    assert json.loads(cuerpo) == []


def test_el_archivo_de_equipo_no_aparece_en_api_lotes(servidor, raiz):
    crear_lote(raiz, "lote-uno", {"lote": "L-100"})
    escribir_equipo(raiz)
    respuesta, cuerpo = pedir(servidor, "/api/lotes")
    assert respuesta.status == 200
    assert [entrada["carpeta"] for entrada in json.loads(cuerpo)] == ["lote-uno"]


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def test_equipos_solo_admite_get(servidor, metodo):
    respuesta, _ = pedir(servidor, "/api/equipos", metodo=metodo)
    assert respuesta.status == 405
    assert respuesta.getheader("Allow") == "GET"


def test_equipos_con_host_ajeno_da_403(servidor):
    respuesta, _ = pedir(servidor, "/api/equipos", host_cabecera="ejemplo.com")
    assert respuesta.status == 403


@pytest.mark.parametrize("ruta", ["/api/equipos/", "/api/equipos/x", "/api/equipos/x/y"])
def test_rutas_de_equipos_mal_formadas_dan_404(servidor, ruta):
    respuesta, cuerpo = pedir(servidor, ruta)
    assert respuesta.status == 404
    assert cuerpo


def test_api_equipos_lleva_cabeceras_de_seguridad(servidor):
    respuesta, _ = pedir(servidor, "/api/equipos")
    assert respuesta.getheader("Cache-Control") == "no-store"
    assert respuesta.getheader("X-Content-Type-Options") == "nosniff"
    politica = respuesta.getheader("Content-Security-Policy")
    assert "default-src 'none'" in politica
    assert "connect-src 'self'" in politica


def test_detalle_activos_con_agente_worker_y_revisor(tmp_path):
    crear_lote(
        tmp_path,
        "lote",
        {"agente_worker": "pi-worker", "agente_revisor": "pi-revisor"},
    )
    detalle = detalle_lote(tmp_path, "lote", AHORA_FIJA)
    assert detalle["activos"] == {"worker": "pi-worker", "revisor": "pi-revisor"}


@pytest.mark.parametrize(
    "estado",
    [
        {},
        {"agente_worker": 3, "agente_revisor": ["x"]},
        {"agente_worker": "", "agente_revisor": None},
        {"agente_worker": True, "agente_revisor": ""},
    ],
)
def test_detalle_activos_sin_campos_validos_son_none(tmp_path, estado):
    crear_lote(tmp_path, "lote", estado)
    detalle = detalle_lote(tmp_path, "lote", AHORA_FIJA)
    assert detalle["activos"] == {"worker": None, "revisor": None}


def test_detalle_por_http_incluye_activos(servidor, raiz):
    crear_lote(raiz, "lote", {"agente_worker": "pi-worker"})
    respuesta, cuerpo = pedir(servidor, "/api/lotes/lote")
    assert respuesta.status == 200
    assert json.loads(cuerpo)["activos"] == {"worker": "pi-worker", "revisor": None}
