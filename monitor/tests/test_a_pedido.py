"""Pruebas de los agentes «a pedido» en el equipo y en los relevos."""
import json

from monitor.equipo import listar_equipos
from monitor.pizarra import leer_hora
from monitor.relevos import calcular_relevos


def hora(texto):
    return leer_hora(f"2026-02-01T{texto}+00:00")


def agente(nombre, rol="worker", **cambios):
    base = {
        "rol": rol,
        "nombre": nombre,
        "alias": f"alias-{nombre}",
        "herramienta": "opencode",
        "modelo": f"modelo/{nombre}",
    }
    base.update(cambios)
    return base


def cambio(hora_iso, de, a, motivo="motivo", quien="worker"):
    return {
        "hora": f"2026-02-01T{hora_iso}+00:00",
        "evento": "agente_cambiado",
        "quien": quien,
        "de": de,
        "a": a,
        "motivo": motivo,
    }


def equipo(resultado, rol="worker", grupo=1):
    return next(
        elemento
        for elemento in resultado["equipos"]
        if elemento["rol"] == rol and elemento["grupo"] == grupo
    )


def test_equipo_marca_a_pedido_solo_con_el_booleano_true(tmp_path):
    agentes = [
        {"nombre": "w1", "a_pedido": True},
        {"nombre": "w2"},
        {"nombre": "w3", "a_pedido": False},
        {"nombre": "w4", "a_pedido": "true"},
        {"nombre": "w5", "a_pedido": 1},
    ]
    datos = {"proyecto": "demo", "roles": {"worker": agentes}}
    (tmp_path / "equipo-demo.json").write_text(json.dumps(datos), encoding="utf-8")
    (equipo_leido,) = listar_equipos(tmp_path)
    salida = equipo_leido["roles"]["worker"]
    assert [a["nombre"] for a in salida] == ["w1", "w2", "w3", "w4", "w5"]
    assert salida[0]["a_pedido"] is True
    for leido in salida[1:]:
        assert "a_pedido" not in leido


def test_relevos_marca_a_pedido_solo_con_true_y_conserva_orden():
    estado = {
        "agentes": [
            agente("w1"),
            agente("w2", a_pedido=True),
            agente("w3"),
            agente("w4", a_pedido="true"),
        ],
        "agente_worker": "w1",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["nombre"] for a in salida] == ["w1", "w2", "w3", "w4"]
    assert salida[1]["a_pedido"] is True
    for leido in (salida[0], salida[2], salida[3]):
        assert "a_pedido" not in leido


def test_cadena_de_dos_y_un_a_pedido_con_el_primero_en_uso():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("p1", a_pedido=True)],
        "agente_worker": "w1",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in salida] == ["en_uso", "sigue", "pedido"]
    pedido = salida[2]
    assert pedido["a_pedido"] is True
    assert pedido["desde"] is None
    assert pedido["motivo"] is None


def test_ultimo_de_la_cadena_en_uso_con_un_a_pedido_detras_no_deja_sigue():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("p1", a_pedido=True)],
        "agente_worker": "w2",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in salida] == ["fuera", "en_uso", "pedido"]
    assert all(a["situacion"] != "sigue" for a in salida)


def test_a_pedido_entre_dos_de_la_cadena_no_cambia_cual_sigue():
    estado = {
        "agentes": [
            agente("w1"),
            agente("p1", a_pedido=True),
            agente("w2"),
            agente("w3"),
        ],
        "agente_worker": "w1",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in salida] == [
        "en_uso",
        "pedido",
        "sigue",
        "espera",
    ]


def test_a_pedido_en_uso_deja_la_cadena_en_espera_y_trae_su_desde():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("p1", a_pedido=True)],
        "agente_worker": "p1",
    }
    eventos = [cambio("10:05:00", "w2", "p1", "elegido por la persona")]
    resultado = calcular_relevos(estado, eventos, hora("10:06:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in salida] == ["espera", "espera", "en_uso"]
    assert salida[2]["a_pedido"] is True
    assert salida[2]["desde"] == "2026-02-01T10:05:00+00:00"
    assert salida[2]["motivo"] is None
    assert all(a["situacion"] != "fuera" for a in salida)
    assert resultado["cambio"]["a"] == "p1"


def test_a_pedido_en_uso_sin_cambio_tiene_desde_none():
    estado = {
        "agentes": [agente("w1"), agente("p1", a_pedido=True)],
        "agente_worker": "p1",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in salida] == ["espera", "en_uso"]
    assert salida[1]["desde"] is None
    assert salida[1]["motivo"] is None


def test_a_pedido_texto_o_uno_sigue_siendo_de_la_cadena():
    for valor in ("true", 1):
        estado = {
            "agentes": [agente("w1"), agente("w2", a_pedido=valor)],
            "agente_worker": "w2",
        }
        resultado = calcular_relevos(estado, [], hora("10:00:00"))
        salida = equipo(resultado)["agentes"]
        assert [a["situacion"] for a in salida] == ["fuera", "en_uso"]
        assert "a_pedido" not in salida[1]


def test_sin_agente_en_uso_la_cadena_queda_none_y_el_pedido_pedido():
    estado = {"agentes": [agente("w1"), agente("p1", a_pedido=True)]}
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    salida = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in salida] == [None, "pedido"]
    assert salida[1]["desde"] is None
    assert salida[1]["motivo"] is None


def test_a_pedido_en_otro_grupo_no_afecta_la_cadena_del_primero():
    estado = {
        "agentes": [
            agente("w1"),
            agente("w2"),
            agente("p2", a_pedido=True, grupo=2),
            agente("w3", grupo=2),
        ],
        "agente_worker": "w1",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    grupo1 = equipo(resultado, grupo=1)["agentes"]
    grupo2 = equipo(resultado, grupo=2)["agentes"]
    assert [a["situacion"] for a in grupo1] == ["en_uso", "sigue"]
    assert [a["situacion"] for a in grupo2] == ["pedido", None]
