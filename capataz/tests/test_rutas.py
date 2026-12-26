"""La carpeta de fichas de la persona y lo que se usa cuando no la hay."""
from pathlib import Path

import pytest

from capataz.ficha import validar_ficha, validar_reglas
from capataz.rutas import EJEMPLOS, carpeta_fichas, junto_a


def test_orden_de_las_carpetas(tmp_path, monkeypatch):
    monkeypatch.delenv("CAPATAZ_FICHAS", raising=False)
    assert carpeta_fichas(tmp_path) == tmp_path / "ejemplos" / "pi"
    (tmp_path / "fichas").mkdir()
    assert carpeta_fichas(tmp_path) == tmp_path / "fichas"
    elegida = tmp_path / "mias"
    monkeypatch.setenv("CAPATAZ_FICHAS", str(elegida))
    assert carpeta_fichas(tmp_path) == tmp_path / "fichas"   # la elegida no existe
    elegida.mkdir()
    assert carpeta_fichas(tmp_path) == elegida


def test_lo_que_falta_sale_de_los_ejemplos(tmp_path):
    assert junto_a(tmp_path, "reglas.toml") == EJEMPLOS / "reglas.toml"
    (tmp_path / "reglas.toml").touch()
    assert junto_a(tmp_path, "reglas.toml") == tmp_path / "reglas.toml"
    assert junto_a(tmp_path, "otro.toml") == tmp_path / "otro.toml"


@pytest.mark.parametrize("ficha", sorted(EJEMPLOS.glob("ficha*.toml")), ids=lambda p: Path(p).name)
def test_las_fichas_del_repositorio_son_validas(ficha):
    assert validar_ficha(ficha, {"alias": {}, "fichas": {}}).errores == []


def test_las_reglas_del_repositorio_son_validas():
    assert validar_reglas(EJEMPLOS / "reglas.toml").errores == []
