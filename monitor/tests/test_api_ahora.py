"""Pruebas del API que resume qué hace cada máquina."""
import http.client
import json
import os
import threading
from pathlib import Path

import pytest

from monitor.ahora import ahora_de
from monitor.pizarra import leer_hora
from monitor.servidor import crear_servidor

AHORA = leer_hora("2026-01-15T15:45:00+00:00")


def agente(nombre="w", maquina="pi", rol="worker", estado="activo"):
    return {
        "nombre": nombre,
        "rol": rol,
        "maquina": maquina,
        "estado": estado,
        "modelo": "modelo-demo",
    }


def escribir_equipo(raiz, workers):
    ruta = raiz / "equipo-demo.json"
    ruta.write_text(
        json.dumps({
            "proyecto": "demo",
            "actualizado": "2026-01-15T15:00:00+00:00",
            "roles": {"worker": workers, "revisor": []},
        }),
        encoding="utf-8",
    )


def escribir_pizarra(raiz, nombre, estado, eventos):
    carpeta = raiz / nombre
    carpeta.mkdir()
    (carpeta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    lineas = [json.dumps(evento) for evento in eventos]
    (carpeta / "registro.jsonl").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def por_maquina(datos):
    return {fila["maquina"]: fila for fila in datos["maquinas"]}


@pytest.fixture
def raiz(tmp_path):
    carpeta = tmp_path / "pizarras"
    carpeta.mkdir()
    return carpeta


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


def pedir(servidor, ruta="/api/ahora", metodo="GET", host_cabecera="127.0.0.1"):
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


def test_equipo_con_workers_en_pi_y_laptop_sin_lotes_los_da_libres(raiz):
    escribir_equipo(raiz, [
        agente("w-pi", "pi"),
        agente("w-laptop", "laptop"),
        agente("w-viejo", "otra", estado="inactivo"),
    ])
    datos = ahora_de(raiz, AHORA)
    assert [fila["maquina"] for fila in datos["maquinas"]] == ["pi", "laptop"]
    filas = por_maquina(datos)
    for nombre in ("pi", "laptop"):
        assert filas[nombre]["situacion"] == "libre"
        assert filas[nombre]["carpeta"] is None
        assert filas[nombre]["lote"] is None
        assert filas[nombre]["posta"] is None
        assert filas[nombre]["aprobadas"] is None
        assert filas[nombre]["total"] is None
    assert "otra" not in filas


def test_carpeta_con_estado_roto_no_impide_las_demas(raiz):
    escribir_equipo(raiz, [agente("w-pi", "pi"), agente("w-laptop", "laptop")])
    rota = raiz / "rota"
    rota.mkdir()
    (rota / "estado.json").write_text("{ no es json", encoding="utf-8")
    (raiz / "sin-estado").mkdir()
    escribir_pizarra(
        raiz,
        "buena",
        {
            "lote": "L-1",
            "proyecto": "demo",
            "agente_worker": "w-laptop",
            "agentes": [agente("w-laptop", "laptop")],
            "tareas": [],
        },
        [{"hora": "2026-01-15T15:00:00+00:00", "evento": "lote_iniciado"}],
    )
    filas = por_maquina(ahora_de(raiz, AHORA))
    assert filas["laptop"]["carpeta"] == "buena"
    assert filas["laptop"]["lote"] == "L-1"
    assert filas["laptop"]["situacion"] == "en_curso"
    assert filas["pi"]["situacion"] == "libre"


def test_raiz_inexistente_devuelve_maquinas_vacias(tmp_path):
    assert ahora_de(tmp_path / "no-existe", AHORA) == {"maquinas": []}


def test_api_ahora_devuelve_las_maquinas(servidor, raiz):
    escribir_equipo(raiz, [agente("w-pi", "pi"), agente("w-laptop", "laptop")])
    respuesta, cuerpo = pedir(servidor)
    assert respuesta.status == 200
    assert respuesta.getheader("Content-Type") == "application/json; charset=utf-8"
    assert json.loads(cuerpo) == ahora_de(raiz, AHORA)


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
def test_api_ahora_solo_admite_get(servidor, metodo):
    respuesta, _ = pedir(servidor, metodo=metodo)
    assert respuesta.status == 405
    assert respuesta.getheader("Allow") == "GET"


def test_api_ahora_con_host_ajeno_da_403(servidor):
    respuesta, _ = pedir(servidor, host_cabecera="ejemplo.com")
    assert respuesta.status == 403


def test_consultar_ahora_no_crea_ni_modifica_archivos(servidor, raiz):
    escribir_equipo(raiz, [agente("w-pi", "pi")])
    escribir_pizarra(
        raiz,
        "lote-uno",
        {
            "lote": "L-1",
            "proyecto": "demo",
            "agente_worker": "w-pi",
            "agentes": [agente("w-pi", "pi")],
            "tareas": [],
        },
        [{"hora": "2026-01-15T15:00:00+00:00", "evento": "lote_iniciado"}],
    )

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


def test_enlace_que_apunta_afuera_se_ignora(raiz, tmp_path, monkeypatch):
    escribir_equipo(raiz, [agente("w-laptop", "laptop")])
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    (afuera / "estado.json").write_text(
        json.dumps({
            "lote": "L-9",
            "proyecto": "afuera",
            "agente_worker": "w-laptop",
            "agentes": [agente("w-laptop", "laptop")],
            "tareas": [],
        }),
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
    filas = por_maquina(ahora_de(raiz, AHORA))
    assert filas["laptop"]["situacion"] == "libre"
    assert filas["laptop"]["carpeta"] is None
    assert filas["laptop"]["lote"] is None
