"""Pruebas del cálculo de relevos de un lote."""
from datetime import timedelta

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


def cambio(hora_iso, de, a, motivo, quien="worker"):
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


def test_sin_cambios_el_primero_esta_en_uso_el_segundo_sigue_y_el_resto_espera():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("w3")],
        "agente_worker": "w1",
    }
    resultado = calcular_relevos(estado, [], hora("10:06:00"))
    agentes = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in agentes] == ["en_uso", "sigue", "espera"]
    assert all(a["desde"] is None for a in agentes)
    assert all(a["motivo"] is None for a in agentes)
    assert resultado["cambio"] is None
    assert agentes[0]["modelo"] == "modelo/w1"


def test_cambio_del_revisor_deja_fuera_al_anterior_y_no_toca_al_worker():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("r1", "revisor"), agente("r2", "revisor")],
        "agente_worker": "w1",
        "agente_revisor": "r2",
    }
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        cambio("10:05:00", "r1", "r2", "sin cupo", quien="revisor"),
    ]
    resultado = calcular_relevos(estado, eventos, hora("10:06:00"))
    workers = equipo(resultado)["agentes"]
    revisores = equipo(resultado, "revisor")["agentes"]
    assert [a["situacion"] for a in workers] == ["en_uso", "sigue"]
    assert revisores[0]["situacion"] == "fuera"
    assert revisores[0]["desde"] == "2026-02-01T10:05:00+00:00"
    assert revisores[0]["motivo"] == "sin cupo"
    assert revisores[1]["situacion"] == "en_uso"
    assert revisores[1]["desde"] == "2026-02-01T10:05:00+00:00"
    assert revisores[1]["motivo"] is None
    assert resultado["cambio"] == {
        "rol": "revisor",
        "de": "r1",
        "a": "r2",
        "hora": "2026-02-01T10:05:00+00:00",
        "motivo": "sin cupo",
    }


def test_salto_sin_evento_propio_tambien_queda_fuera_con_desde_y_motivo_none():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("w3")],
        "agente_worker": "w3",
    }
    eventos = [
        {"hora": "2026-02-01T10:01:00+00:00", "evento": "tarea_lanzada", "modelo": "m/x"},
        cambio("10:02:00", "w1", "w3", "cambio directo"),
    ]
    resultado = calcular_relevos(estado, eventos, hora("10:03:00"))
    agentes = equipo(resultado)["agentes"]
    assert [a["situacion"] for a in agentes] == ["fuera", "fuera", "en_uso"]
    assert agentes[0]["desde"] == "2026-02-01T10:02:00+00:00"
    assert agentes[0]["motivo"] == "cambio directo"
    assert agentes[1]["desde"] is None
    assert agentes[1]["motivo"] is None
    assert agentes[2]["desde"] == "2026-02-01T10:02:00+00:00"


def test_cambio_anterior_a_un_reanudado_no_aparece():
    for reinicio in ("reanudado", "lote_reanudado_tras_parar"):
        estado = {
            "agentes": [agente("w1"), agente("w2")],
            "agente_worker": "w2",
        }
        eventos = [
            {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
            cambio("10:02:00", "w1", "w2", "motivo viejo"),
            {"hora": "2026-02-01T10:05:00+00:00", "evento": reinicio},
        ]
        resultado = calcular_relevos(estado, eventos, hora("10:06:00"))
        agentes = equipo(resultado)["agentes"]
        assert [a["situacion"] for a in agentes] == ["fuera", "en_uso"]
        assert agentes[0]["desde"] is None
        assert agentes[0]["motivo"] is None
        assert agentes[1]["desde"] is None
        assert resultado["cambio"] is None


def test_cambio_posterior_al_ultimo_reinicio_si_cuenta():
    estado = {
        "agentes": [agente("w1"), agente("w2"), agente("w3")],
        "agente_worker": "w3",
    }
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        cambio("10:01:00", "w1", "w2", "viejo"),
        {"hora": "2026-02-01T10:05:00+00:00", "evento": "lote_reanudado_tras_parar"},
        cambio("10:06:00", "w2", "w3", "nuevo"),
    ]
    resultado = calcular_relevos(estado, eventos, hora("10:07:00"))
    agentes = equipo(resultado)["agentes"]
    assert agentes[0]["desde"] is None
    assert agentes[0]["motivo"] is None
    assert agentes[1]["desde"] == "2026-02-01T10:06:00+00:00"
    assert agentes[1]["motivo"] == "nuevo"
    assert agentes[2]["desde"] == "2026-02-01T10:06:00+00:00"
    assert resultado["cambio"]["motivo"] == "nuevo"


def test_dos_grupos_de_worker_salen_como_dos_equipos_cada_uno_aparte():
    estado = {
        "agentes": [
            {"rol": "lider", "nombre": "lider"},
            agente("w1"),
            agente("w2", grupo=2),
            agente("w3"),
            agente("w4", grupo=2),
            "no es objeto",
        ],
        "agente_worker": "w3",
    }
    resultado = calcular_relevos(estado, [], hora("10:06:00"))
    assert [(e["rol"], e["grupo"]) for e in resultado["equipos"]] == [
        ("worker", 1),
        ("worker", 2),
    ]
    grupo1 = equipo(resultado, grupo=1)["agentes"]
    grupo2 = equipo(resultado, grupo=2)["agentes"]
    assert [a["nombre"] for a in grupo1] == ["w1", "w3"]
    assert [a["situacion"] for a in grupo1] == ["fuera", "en_uso"]
    assert [a["nombre"] for a in grupo2] == ["w2", "w4"]
    assert [a["situacion"] for a in grupo2] == [None, None]


def test_modelo_del_en_uso_sale_del_ultimo_lanzamiento_si_falta():
    estado = {
        "agentes": [
            agente("w1", modelo=None),
            agente("w2"),
            agente("r1", "revisor", modelo=None),
        ],
        "agente_worker": "w1",
        "agente_revisor": "r1",
    }
    eventos = [
        {"hora": "2026-02-01T10:01:00+00:00", "evento": "tarea_lanzada",
         "agente": "w1", "modelo": "modelo/viejo"},
        {"hora": "2026-02-01T10:02:00+00:00", "evento": "tarea_lanzada",
         "agente": "w1", "modelo": "modelo/nuevo"},
        {"hora": "2026-02-01T10:03:00+00:00", "evento": "revisor_lanzado",
         "agente": "r1", "modelo": "modelo/revisor"},
        {"hora": "2026-02-01T10:04:00+00:00", "evento": "tarea_lanzada",
         "agente": "w2", "modelo": "modelo/otro"},
    ]
    resultado = calcular_relevos(estado, eventos, hora("10:05:00"))
    workers = equipo(resultado)["agentes"]
    revisores = equipo(resultado, "revisor")["agentes"]
    assert workers[0]["modelo"] == "modelo/nuevo"
    assert workers[1]["modelo"] == "modelo/w2"
    assert revisores[0]["modelo"] == "modelo/revisor"


def test_cambio_aparece_a_los_10_minutos_y_no_a_los_10_minutos_y_1_segundo():
    estado = {"agentes": [agente("w1"), agente("w2")], "agente_worker": "w2"}
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        cambio("10:05:00", "w1", "w2", "motivo"),
    ]
    justo = calcular_relevos(
        estado, eventos, hora("10:05:00") + timedelta(minutes=10)
    )
    tarde = calcular_relevos(
        estado, eventos, hora("10:05:00") + timedelta(minutes=10, seconds=1)
    )
    assert justo["cambio"] is not None
    assert justo["cambio"]["hora"] == "2026-02-01T10:05:00+00:00"
    assert tarde["cambio"] is None


def test_cambio_con_hora_invalida_no_es_cambio_reciente():
    estado = {"agentes": [agente("w1"), agente("w2")], "agente_worker": "w2"}
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        {"hora": "no-es-hora", "evento": "agente_cambiado", "quien": "worker",
         "de": "w1", "a": "w2", "motivo": "motivo"},
    ]
    resultado = calcular_relevos(estado, eventos, hora("10:05:00"))
    assert resultado["cambio"] is None
    assert equipo(resultado)["agentes"][1]["desde"] is None


def test_estado_vacio_none_o_eventos_vacios_no_lanzan():
    for estado, eventos in (
        ({}, []),
        (None, []),
        ({}, None),
        ({}, [None, 3, "x", {"evento": "desconocido"}]),
        ({"agentes": "no es lista"}, [{"evento": "agente_cambiado"}]),
    ):
        assert calcular_relevos(estado, eventos, hora("10:00:00")) == {
            "equipos": [],
            "cambio": None,
        }
    # se comprueba aparte que ahora no sea datetime tampoco lanza con un cambio
    estado = {"agentes": [agente("w1")], "agente_worker": "w1"}
    eventos = [cambio("10:00:00", "w0", "w1", "motivo")]
    assert calcular_relevos(estado, eventos, None)["cambio"] is None


def test_campos_ausentes_o_que_no_son_texto_salen_none():
    estado = {
        "agentes": [
            {"rol": "worker", "nombre": "w1", "alias": 7, "herramienta": None,
             "modelo": ["no"], "grupo": True},
            {"rol": "worker", "nombre": None, "alias": "sin-nombre"},
        ],
        "agente_worker": "w1",
    }
    resultado = calcular_relevos(estado, [], hora("10:00:00"))
    assert len(resultado["equipos"]) == 1
    primero, segundo = equipo(resultado)["agentes"]
    assert primero == {
        "nombre": "w1",
        "alias": None,
        "herramienta": None,
        "modelo": None,
        "situacion": "en_uso",
        "desde": None,
        "motivo": None,
    }
    assert segundo["nombre"] is None
    assert segundo["alias"] == "sin-nombre"
    assert segundo["situacion"] == "sigue"
