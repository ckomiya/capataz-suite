import json

from monitor.equipo import listar_equipos


def test_el_grupo_es_un_entero_desde_1_y_si_no_vale_es_1(tmp_path):
    agentes = [{"nombre": "a"}, {"nombre": "b", "grupo": 2}, {"nombre": "c", "grupo": "2"},
               {"nombre": "d", "grupo": 0}, {"nombre": "e", "grupo": True}]
    datos = {"proyecto": "demo", "roles": {"worker": agentes}}
    (tmp_path / "equipo-demo.json").write_text(json.dumps(datos), encoding="utf-8")
    (equipo,) = listar_equipos(tmp_path)
    assert [a["grupo"] for a in equipo["roles"]["worker"]] == [1, 2, 1, 1, 1]
