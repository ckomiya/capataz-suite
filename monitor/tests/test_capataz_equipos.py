"""Workers y equipo de revisores (equipos.json), con datos inventados."""
import json
from datetime import datetime, timezone
from pathlib import Path

from monitor.ahora import ahora_de
from monitor.capataz_equipos import leer_equipos

AHORA = datetime(2026, 1, 10, 12, 0, 30, tzinfo=timezone.utc)
HORA = "2026-01-10T12:00:00+00:00"
EQUIPOS = {
    "workers": [
        {"nombre": "UNO", "miembros": [{"maquina": "pi", "programa": "opencode", "modelo": "m/a", "modo": "solo"}]},
        {"nombre": "DOS", "miembros": [{"maquina": "laptop", "programa": "opencode", "modelo": "m/b"}]},
    ],
    "revisores": [{"nombre": "JUEZ", "maquina": "pi", "programa": "opencode", "modelo": "m/c", "clave": "secreta"},
                  {"nombre": "OTRA", "maquina": "pi", "programa": "opencode", "modelo": "m/d"}],
    "proyectos": [{"proyecto": "demo", "workers": ["UNO", "DOS"], "excluidos": []}],
}


def _lote(raiz: Path, carpeta: str, evento: str, revisor: str = "JUEZ"):
    ruta = raiz / carpeta
    ruta.mkdir()
    estado = {"proyecto": "demo", "lote": "L-1", "estado": "en_curso",
              "agentes": [{"rol": "worker", "nombre": "w", "alias": "UNO", "maquina": "pi", "modelo": "m/a"},
                          {"rol": "revisor", "nombre": "r", "alias": revisor}],
              "agente_worker": "w", "agente_revisor": "r",
              "tareas": [{"id": "T1", "estado": "en_curso"}]}
    (ruta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    (ruta / "registro.jsonl").write_text(json.dumps({"hora": HORA, "evento": evento, "tarea": "T1"}) + "\n",
                                         encoding="utf-8")


def _publicar(raiz: Path, datos=EQUIPOS):
    (raiz / "equipos.json").write_text(json.dumps(datos), encoding="utf-8")


def test_sin_archivo_o_roto_no_hay_vista_por_workers(tmp_path):
    assert "workers" not in ahora_de(tmp_path, AHORA)
    (tmp_path / "equipos.json").write_text("{roto", encoding="utf-8")
    assert "workers" not in ahora_de(tmp_path, AHORA)


def test_solo_pasan_los_campos_conocidos(tmp_path):
    _publicar(tmp_path)
    assert "secreta" not in json.dumps(leer_equipos(tmp_path))


def test_worker_trabajando_y_los_demas_libres(tmp_path):
    _publicar(tmp_path)
    _lote(tmp_path, "uno", "tarea_iniciada")
    datos = ahora_de(tmp_path, AHORA)
    uno, dos = datos["workers"]
    assert (uno["estado"], uno["lote"], uno["carpeta"]) == ("trabajando", "L-1", "uno")
    assert (dos["estado"], dos["lote"], dos["maquina"]) == ("libre", None, "laptop")
    assert [r["estado"] for r in datos["revisores"]] == ["libre", "libre"]


def test_revisor_ocupado_mientras_dura_su_turno(tmp_path):
    _publicar(tmp_path)
    _lote(tmp_path, "uno", "compuerta_iniciada", revisor="OTRA")
    juez, otra = ahora_de(tmp_path, AHORA)["revisores"]
    assert (juez["estado"], otra["estado"], otra["lote"], otra["tarea"]) == ("libre", "ocupado", "L-1", "T1")
