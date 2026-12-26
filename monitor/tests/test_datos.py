"""Los ejemplos de tests/datos siguen docs/pizarra.md: las demás pruebas parten de ellos."""
import json
from pathlib import Path

import pytest

DATOS = Path(__file__).parent / "datos"
CARPETAS = sorted(p.name for p in DATOS.iterdir())
DOCUMENTO = (Path(__file__).parent.parent / "docs" / "pizarra.md").read_text(encoding="utf-8")


def eventos(carpeta):
    """Eventos de un registro. Solo la última línea puede estar cortada."""
    lineas = (DATOS / carpeta / "registro.jsonl").read_text(encoding="utf-8").split("\n")
    return [json.loads(x) for x in lineas[:-1]]


def test_estan_los_cuatro_casos():
    assert {"en-vivo-revisor", "formato-viejo", "pausado-por-cupo", "terminado-con-escalada"} <= set(CARPETAS)


@pytest.mark.parametrize("carpeta", CARPETAS)
def test_cada_ejemplo_usa_lo_documentado(carpeta):
    estado = json.loads((DATOS / carpeta / "estado.json").read_text(encoding="utf-8"))
    registro = eventos(carpeta)
    ids = {t["id"] for t in estado["tareas"]}
    assert registro[0]["evento"] == "lote_iniciado" and registro[0]["lote"] == estado["lote"]
    assert [e["hora"] for e in registro] == sorted(e["hora"] for e in registro)
    for e in registro:
        assert f"`{e['evento']}`" in DOCUMENTO
        assert e.get("tarea") is None or e["tarea"] in ids
    for t in estado["tareas"]:
        assert f"`{t['estado']}`" in DOCUMENTO
        assert t["intentos"] == sum(e["evento"] == "tarea_lanzada" and e["tarea"] == t["id"] for e in registro)


def test_en_vivo_la_posta_la_tiene_el_revisor_y_la_ultima_linea_esta_cortada():
    assert eventos("en-vivo-revisor")[-1]["evento"] == "revisor_lanzado"
    assert not (DATOS / "en-vivo-revisor" / "registro.jsonl").read_text(encoding="utf-8").endswith("\n")
