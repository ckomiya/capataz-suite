"""Pruebas del lector de actividad del agente."""
import json
import os
import shutil
from datetime import timedelta
from pathlib import Path

from monitor.actividad import leer_actividad
from monitor.lotes import detalle_lote
from monitor.pizarra import leer_hora, leer_pizarra

DATOS = Path(__file__).parent / "datos"
POSTA = {"tarea": "T2", "de": "worker"}
HORA = "2026-01-10T12:00:00+00:00"


def ejemplo(**cambios):
    dato = {
        "hora": HORA,
        "tarea": "T2",
        "quien": "worker",
        "agente": "w-uno",
        "accion": "leyendo",
        "archivo": "gastos/cli.py",
        "pasos": 4,
    }
    dato.update(cambios)
    return dato


def escribir(carpeta, dato):
    (carpeta / "actividad.json").write_text(
        dato if isinstance(dato, str) else json.dumps(dato),
        encoding="utf-8",
    )


def test_actividad_valida_devuelve_cuatro_campos(tmp_path):
    escribir(tmp_path, ejemplo())
    assert leer_actividad(tmp_path, POSTA) == {
        "accion": "leyendo",
        "archivo": "gastos/cli.py",
        "pasos": 4,
        "hora": HORA,
    }


def test_actividad_de_otro_rol_o_tarea_da_none(tmp_path):
    escribir(tmp_path, ejemplo())
    assert leer_actividad(tmp_path, {"tarea": "T2", "de": "revisor"}) is None
    assert leer_actividad(tmp_path, {"tarea": "T3", "de": "worker"}) is None


def test_quien_desconocido_da_none(tmp_path):
    escribir(tmp_path, ejemplo(quien="capataz"))
    assert leer_actividad(tmp_path, {"tarea": "T2", "de": "capataz"}) is None


def test_archivo_inexistente_da_none_y_no_lo_crea(tmp_path):
    assert leer_actividad(tmp_path, POSTA) is None
    assert not (tmp_path / "actividad.json").exists()


def test_json_cortado_o_invalido_da_none(tmp_path):
    escribir(tmp_path, '{"hora": "2026-01-10T12:00:00+00:00", "tarea": "T2"')
    assert leer_actividad(tmp_path, POSTA) is None
    escribir(tmp_path, "{ roto")
    assert leer_actividad(tmp_path, POSTA) is None


def test_json_que_no_es_objeto_da_none(tmp_path):
    escribir(tmp_path, [1, 2])
    assert leer_actividad(tmp_path, POSTA) is None


def test_mas_de_4000_bytes_da_none(tmp_path):
    dato = ejemplo(accion="leyendo " + "x" * 5000)
    escribir(tmp_path, dato)
    assert leer_actividad(tmp_path, POSTA) is None


def test_accion_vacia_o_ausente_da_none(tmp_path):
    escribir(tmp_path, ejemplo(accion=""))
    assert leer_actividad(tmp_path, POSTA) is None
    dato = ejemplo()
    del dato["accion"]
    escribir(tmp_path, dato)
    assert leer_actividad(tmp_path, POSTA) is None
    escribir(tmp_path, ejemplo(accion=3))
    assert leer_actividad(tmp_path, POSTA) is None


def test_campos_opcionales_invalidos_quedan_none(tmp_path):
    escribir(tmp_path, ejemplo(archivo="", pasos=True, hora="no es hora"))
    assert leer_actividad(tmp_path, POSTA) == {
        "accion": "leyendo",
        "archivo": None,
        "pasos": None,
        "hora": None,
    }
    escribir(tmp_path, ejemplo(archivo=None, pasos=-1, hora=None))
    assert leer_actividad(tmp_path, POSTA) == {
        "accion": "leyendo",
        "archivo": None,
        "pasos": None,
        "hora": None,
    }


def test_no_copia_claves_extra(tmp_path):
    dato = ejemplo(extra="no vale", agente="otro")
    escribir(tmp_path, dato)
    assert set(leer_actividad(tmp_path, POSTA)) == {"accion", "archivo", "pasos", "hora"}


def test_enlace_que_sale_de_las_pizarras_da_none(tmp_path, monkeypatch):
    carpeta = tmp_path / "pizarra"
    carpeta.mkdir()
    afuera = tmp_path / "afuera.json"
    afuera.write_text(json.dumps(ejemplo()), encoding="utf-8")
    enlace = carpeta / "actividad.json"
    try:
        os.symlink(afuera, enlace)
    except OSError:
        original = Path.resolve

        def falso(self, *args, **kwargs):
            if self == enlace:
                return original(afuera, *args, **kwargs)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", falso)
    assert leer_actividad(carpeta, POSTA) is None


def test_detalle_incluye_actividad_y_sin_archivo_es_none(tmp_path):
    shutil.copytree(DATOS / "en-vivo-revisor", tmp_path / "lote")
    eventos = leer_pizarra(tmp_path / "lote")["eventos"]
    ultima = next(e["hora"] for e in reversed(eventos) if e.get("hora"))
    ahora = leer_hora(ultima) + timedelta(minutes=41)
    assert detalle_lote(tmp_path, "lote", ahora)["actividad"] is None
    escribir(tmp_path / "lote", ejemplo(tarea="T2", quien="revisor"))
    detalle = detalle_lote(tmp_path, "lote", ahora)
    assert detalle["posta"]["de"] == "revisor"
    assert detalle["posta"]["tarea"] == "T2"
    assert detalle["actividad"] == {
        "accion": "leyendo",
        "archivo": "gastos/cli.py",
        "pasos": 4,
        "hora": HORA,
    }


def test_leer_no_modifica_la_actividad(tmp_path):
    escribir(tmp_path, ejemplo())
    ruta = tmp_path / "actividad.json"
    antes = (ruta.read_bytes(), ruta.stat().st_mtime_ns)
    leer_actividad(tmp_path, POSTA)
    assert (ruta.read_bytes(), ruta.stat().st_mtime_ns) == antes
