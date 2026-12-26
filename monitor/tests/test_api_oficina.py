"""Pruebas de la ruta que sirve los datos de la oficina."""
import http.client
import json
import os
import shutil
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from monitor.oficina import oficina_de
from monitor.pizarra import leer_hora, leer_pizarra
from monitor.servidor import crear_servidor

DATOS = Path(__file__).parent / "datos"
EJEMPLOS = ["en-vivo-revisor", "formato-viejo", "pausado-por-cupo", "terminado-con-escalada"]
EQUIPOS = {
    "workers": [
        {"nombre": "UNO", "miembros": [{"maquina": "pi", "programa": "opencode", "modelo": "m/a", "modo": "solo"}]},
        {"nombre": "DOS", "miembros": [{"maquina": "laptop", "programa": "opencode", "modelo": "m/b", "modo": "solo"}]},
    ],
    "revisores": [
        {"nombre": "JUEZ", "maquina": "pi", "programa": "opencode", "modelo": "m/c"},
    ],
    "proyectos": [],
}


def _ahora_fija():
    eventos = leer_pizarra(DATOS / "en-vivo-revisor")["eventos"]
    ultima = next(
        evento["hora"]
        for evento in reversed(eventos)
        if isinstance(evento, dict) and leer_hora(evento.get("hora")) is not None
    )
    return leer_hora(ultima) + timedelta(minutes=41)


AHORA = _ahora_fija()


def pizarras_copiadas(tmp_path):
    raiz = tmp_path / "pizarras"
    raiz.mkdir()
    for nombre in EJEMPLOS:
        shutil.copytree(DATOS / nombre, raiz / nombre)
    return raiz


def escribir_equipos(raiz):
    (raiz / "equipos.json").write_text(json.dumps(EQUIPOS), encoding="utf-8")


def crear_pizarra(carpeta, estado, eventos=()):
    carpeta.mkdir()
    (carpeta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    lineas = [json.dumps(evento) for evento in eventos]
    (carpeta / "registro.jsonl").write_text("\n".join(lineas) + "\n", encoding="utf-8")


@pytest.fixture
def raiz(tmp_path):
    raiz = pizarras_copiadas(tmp_path)
    escribir_equipos(raiz)
    return raiz


@pytest.fixture
def servidor(raiz):
    servidor = crear_servidor(raiz, puerto=0, ahora=lambda: AHORA)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        yield servidor
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)


def pedir(servidor, ruta="/api/oficina", metodo="GET", host_cabecera="127.0.0.1"):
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


def test_oficina_con_datos_y_equipos_devuelve_las_claves_esperadas(raiz):
    datos = oficina_de(raiz, AHORA)
    assert {"v", "hora", "agentes", "fuera", "aprobadas_hoy"} <= set(datos)
    assert datos["v"] == 1
    assert datos["hora"].endswith("Z")
    assert datos["fuera"] == {"workers": 0, "revisores": 0}
    assert [agente["id"] for agente in datos["agentes"]] == [
        "w1", "w2", "capataz", "analista", "r1",
    ]


def test_hora_termina_en_z_aunque_ahora_venga_en_otra_zona(tmp_path):
    raiz = pizarras_copiadas(tmp_path)
    ahora_lima = datetime(2026, 1, 15, 10, 45, tzinfo=timezone(timedelta(hours=-5)))
    datos = oficina_de(raiz, ahora_lima)
    assert datos["hora"] == "2026-01-15T15:45:00Z"


def test_sin_equipos_json_responde_200_con_solo_capataz_y_analista(tmp_path):
    raiz = pizarras_copiadas(tmp_path)
    servidor = crear_servidor(raiz, puerto=0, ahora=lambda: AHORA)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        respuesta, cuerpo = pedir(servidor)
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)
    assert respuesta.status == 200
    datos = json.loads(cuerpo)
    assert [agente["id"] for agente in datos["agentes"]] == ["capataz", "analista"]


def test_carpeta_inexistente_responde_200_y_cero_aprobadas(tmp_path):
    raiz = tmp_path / "no-existe"
    servidor = crear_servidor(raiz, puerto=0, ahora=lambda: AHORA)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        respuesta, cuerpo = pedir(servidor)
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)
    assert respuesta.status == 200
    datos = json.loads(cuerpo)
    assert datos["aprobadas_hoy"] == 0
    assert [agente["id"] for agente in datos["agentes"]] == ["capataz", "analista"]


def test_api_oficina_responde_igual_que_la_funcion(servidor, raiz):
    respuesta, cuerpo = pedir(servidor)
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "application/json; charset=utf-8"
    assert json.loads(cuerpo) == oficina_de(raiz, AHORA)


def test_api_oficina_con_host_no_permitido_da_403(servidor):
    respuesta, _ = pedir(servidor, host_cabecera="ejemplo.com")
    assert respuesta.status == 403


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def test_api_oficina_solo_admite_get(servidor, metodo):
    respuesta, _ = pedir(servidor, metodo=metodo)
    assert respuesta.status == 405
    assert respuesta.getheader("Allow") == "GET"


def test_consultar_oficina_no_crea_ni_modifica_archivos(servidor, raiz):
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


def test_ignora_carpetas_danadas_y_enlaces_que_salen_de_la_raiz(tmp_path, monkeypatch):
    raiz = tmp_path / "pizarras"
    raiz.mkdir()
    escribir_equipos(raiz)
    rota = raiz / "rota"
    rota.mkdir()
    (rota / "estado.json").write_text("{ no es json", encoding="utf-8")
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    (afuera / "estado.json").write_text(json.dumps({
        "proyecto": "afuera",
        "lote": "L-9",
        "tareas": [{"id": "T1", "titulo": "Fuera", "estado": "aprobada"}],
    }), encoding="utf-8")
    (afuera / "registro.jsonl").write_text(
        json.dumps({"hora": AHORA.isoformat(), "evento": "tarea_aprobada", "tarea": "T1"}) + "\n",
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
    datos = oficina_de(raiz, AHORA)
    assert datos["aprobadas_hoy"] == 0
    assert all(agente["lote"] is None for agente in datos["agentes"])


def test_documentacion_tiene_la_seccion_datos_de_la_oficina():
    documento = (Path(__file__).parent.parent / "docs" / "pizarra.md").read_text(encoding="utf-8")
    assert "## Datos de la oficina" in documento
    assert "/api/oficina" in documento
