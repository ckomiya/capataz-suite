"""Pruebas del lector del equipo configurado."""
import json
import os
from pathlib import Path

from monitor.equipo import listar_equipos


def escribir(raiz, nombre, dato):
    ruta = raiz / nombre
    ruta.write_text(json.dumps(dato), encoding="utf-8")
    return ruta


def agente(**cambios):
    base = {
        "nombre": "pi-worker",
        "herramienta": "opencode",
        "version": "1.0.0",
        "modelo": "opencode/modelo-a-free",
        "maquina": "pi",
        "sistema": "linux",
        "estado": "activo",
    }
    base.update(cambios)
    return base


def test_dos_equipos_salen_por_nombre_con_agentes_en_orden(tmp_path):
    escribir(
        tmp_path,
        "equipo-beta.json",
        {
            "proyecto": "beta",
            "actualizado": "2026-01-15T15:00:00+00:00",
            "roles": {
                "worker": [agente(nombre="w1"), agente(nombre="w2")],
                "revisor": [agente(nombre="r1")],
            },
        },
    )
    escribir(
        tmp_path,
        "equipo-alfa.json",
        {"proyecto": "alfa", "roles": {"worker": [agente(nombre="aw")]}},
    )
    equipos = listar_equipos(tmp_path)
    assert [equipo["archivo"] for equipo in equipos] == [
        "equipo-alfa.json",
        "equipo-beta.json",
    ]
    beta = equipos[1]
    assert beta["proyecto"] == "beta"
    assert beta["actualizado"] == "2026-01-15T15:00:00+00:00"
    assert [a["nombre"] for a in beta["roles"]["worker"]] == ["w1", "w2"]
    assert [a["nombre"] for a in beta["roles"]["revisor"]] == ["r1"]
    assert equipos[0]["roles"]["revisor"] == []


def test_clave_extra_de_agente_no_se_copia(tmp_path):
    escribir(tmp_path, "equipo-x.json", {"roles": {"worker": [agente(api="secreta")]}})
    [equipo] = listar_equipos(tmp_path)
    leido = equipo["roles"]["worker"][0]
    assert "api" not in leido
    assert set(leido) == {
        "nombre",
        "alias",
        "herramienta",
        "version",
        "modelo",
        "maquina",
        "sistema",
        "estado",
        "grupo",
    }


def test_campo_ausente_o_que_no_es_texto_sale_none(tmp_path):
    incompleto = {"nombre": "solo-nombre", "version": 3, "modelo": None}
    escribir(tmp_path, "equipo-x.json", {"roles": {"worker": [incompleto]}})
    [equipo] = listar_equipos(tmp_path)
    leido = equipo["roles"]["worker"][0]
    assert leido["nombre"] == "solo-nombre"
    for campo in ("herramienta", "version", "modelo", "maquina", "sistema", "estado"):
        assert leido[campo] is None, campo


def test_archivo_roto_sale_ilegible_y_los_demas_siguen(tmp_path):
    (tmp_path / "equipo-roto.json").write_text("{ no es json", encoding="utf-8")
    (tmp_path / "equipo-lista.json").write_text("[1, 2]", encoding="utf-8")
    escribir(tmp_path, "equipo-bueno.json", {"proyecto": "bueno"})
    equipos = {equipo["archivo"]: equipo for equipo in listar_equipos(tmp_path)}
    assert equipos["equipo-bueno.json"]["ilegible"] is False
    assert equipos["equipo-bueno.json"]["proyecto"] == "bueno"
    for roto in ("equipo-roto.json", "equipo-lista.json"):
        assert equipos[roto]["ilegible"] is True
        assert equipos[roto]["proyecto"] is None
        assert equipos[roto]["actualizado"] is None
        assert equipos[roto]["roles"] == {"worker": [], "revisor": []}


def test_rol_que_falta_o_no_es_lista_y_elemento_no_objeto(tmp_path):
    escribir(
        tmp_path,
        "equipo-x.json",
        {
            "roles": {
                "worker": ["texto", agente(nombre="vale")],
                "revisor": "no-es-lista",
            },
            "otro": [agente()],
        },
    )
    [equipo] = listar_equipos(tmp_path)
    assert [a["nombre"] for a in equipo["roles"]["worker"]] == ["vale"]
    assert equipo["roles"]["revisor"] == []
    assert set(equipo) == {"archivo", "ilegible", "proyecto", "actualizado", "roles"}


def test_se_ignoran_otros_nombres_carpeta_y_enlace_afuera(tmp_path, monkeypatch):
    raiz = tmp_path / "raiz"
    raiz.mkdir()
    escribir(raiz, "equipo-bueno.json", {"proyecto": "bueno"})
    escribir(raiz, "otro.json", {"proyecto": "otro"})
    (raiz / "equipo-carpeta.json").mkdir()
    afuera = tmp_path / "afuera.json"
    afuera.write_text(json.dumps({"proyecto": "afuera"}), encoding="utf-8")
    enlace = raiz / "equipo-enlace.json"
    try:
        os.symlink(afuera, enlace)
    except OSError:
        original = Path.resolve

        def falso(self, *args, **kwargs):
            if self == enlace:
                return original(afuera, *args, **kwargs)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", falso)
    assert [equipo["archivo"] for equipo in listar_equipos(raiz)] == [
        "equipo-bueno.json"
    ]


def test_archivo_demasiado_grande_sale_ilegible(tmp_path):
    grande = tmp_path / "equipo-grande.json"
    grande.write_text(
        json.dumps({"proyecto": "demo", "relleno": "a" * 100_001}),
        encoding="utf-8",
    )
    [equipo] = listar_equipos(tmp_path)
    assert equipo["archivo"] == "equipo-grande.json"
    assert equipo["ilegible"] is True
    assert equipo["proyecto"] is None


def test_raiz_inexistente_da_lista_vacia_y_se_puede_pasar_a_json(tmp_path):
    assert listar_equipos(tmp_path / "no-existe") == []
    escribir(tmp_path, "equipo-x.json", {"roles": {"worker": [agente()]}})
    equipos = listar_equipos(tmp_path)
    assert json.loads(json.dumps(equipos)) == equipos


def test_no_cambia_los_archivos(tmp_path):
    escribir(tmp_path, "equipo-x.json", {"roles": {"worker": [agente()]}})
    antes = {p.name: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    listar_equipos(tmp_path)
    despues = {p.name: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    assert despues == antes
