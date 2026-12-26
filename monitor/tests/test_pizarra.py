"""Pruebas del lector tolerante de pizarras."""
from datetime import datetime, timezone
from pathlib import Path

from monitor.pizarra import leer_hora, leer_pizarra

DATOS = Path(__file__).parent / "datos"
EJEMPLOS = ["en-vivo-revisor", "formato-viejo", "pausado-por-cupo", "terminado-con-escalada"]


def test_carpeta_sin_estado_no_es_pizarra(tmp_path):
    assert leer_pizarra(tmp_path) is None


def test_los_cuatro_ejemplos_se_leen():
    for nombre in EJEMPLOS:
        pizarra = leer_pizarra(DATOS / nombre)
        assert pizarra is not None
        assert pizarra["ilegible"] is False
        assert isinstance(pizarra["estado"], dict)
        assert isinstance(pizarra["eventos"], list)


def test_en_vivo_la_ultima_linea_cortada_se_descarta_y_hay_cuota():
    pizarra = leer_pizarra(DATOS / "en-vivo-revisor")
    assert pizarra["eventos"][-1]["evento"] == "revisor_lanzado"
    assert pizarra["cuota"] is not None


def test_formato_viejo_no_tiene_cuota():
    assert leer_pizarra(DATOS / "formato-viejo")["cuota"] is None


def test_estado_roto_no_lanza(tmp_path):
    (tmp_path / "estado.json").write_text("{ no es json", encoding="utf-8")
    pizarra = leer_pizarra(tmp_path)
    assert pizarra["ilegible"] is True
    assert pizarra["estado"] is None


def test_estado_que_no_es_objeto_es_ilegible(tmp_path):
    (tmp_path / "estado.json").write_text("[1, 2]", encoding="utf-8")
    pizarra = leer_pizarra(tmp_path)
    assert pizarra["ilegible"] is True
    assert pizarra["estado"] is None


def test_registro_ausente_da_lista_vacia(tmp_path):
    (tmp_path / "estado.json").write_text('{"lote": "L-001"}', encoding="utf-8")
    pizarra = leer_pizarra(tmp_path)
    assert pizarra["estado"] == {"lote": "L-001"}
    assert pizarra["eventos"] == []


def test_linea_intermedia_rota_se_ignora(tmp_path):
    (tmp_path / "estado.json").write_text("{}", encoding="utf-8")
    lineas = [
        '{"evento": "uno"}',
        "",
        "{ roto",
        "[1, 2]",
        '{"evento": "dos"}',
    ]
    (tmp_path / "registro.jsonl").write_text("\n".join(lineas), encoding="utf-8")
    eventos = leer_pizarra(tmp_path)["eventos"]
    assert [e["evento"] for e in eventos] == ["uno", "dos"]


def test_leer_hora_con_z_y_con_offset():
    con_z = leer_hora("2026-01-15T15:00:00Z")
    con_offset = leer_hora("2026-01-15T15:00:00+00:00")
    assert con_z == con_offset == datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
    assert con_z.tzinfo is not None


def test_leer_hora_invalida():
    assert leer_hora(None) is None
    assert leer_hora("x") is None
    assert leer_hora("") is None


def test_leer_no_cambia_los_archivos():
    carpeta = DATOS / "en-vivo-revisor"

    def foto():
        return {
            p.name: (p.read_bytes(), p.stat().st_mtime_ns)
            for p in carpeta.iterdir()
            if p.is_file()
        }

    antes = foto()
    leer_pizarra(carpeta)
    assert foto() == antes
