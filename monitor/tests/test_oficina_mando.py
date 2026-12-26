"""Pruebas del capataz, el analista y las aprobaciones de hoy en la oficina."""
from datetime import datetime, timedelta, timezone

from monitor.oficina import calcular_oficina

HORA = "2026-02-01T12:00:00+00:00"
AHORA = datetime(2026, 2, 1, 15, 0, tzinfo=timezone.utc)
CLAVES = {
    "id", "estado", "nombre", "maquina", "modelo", "proyecto", "lote",
    "tarea", "titulo", "desde", "reintento", "aviso",
}
TRABAJO = ("proyecto", "lote", "tarea", "titulo", "desde", "reintento", "aviso")


def _estado(proyecto="demo", lote="L-1", tareas=None):
    return {
        "proyecto": proyecto,
        "lote": lote,
        "agentes": [],
        "tareas": tareas if tareas is not None else [
            {"id": "T1", "titulo": "Hacer uno", "estado": "en_curso"},
        ],
    }


def _lote(carpeta="uno", situacion="en_curso", de="worker", tarea="T1", desde=HORA,
          sin_senales=False, proyecto="demo", lote="L-1", tareas=None, eventos=None,
          que_hacer=None, reintento=None):
    posta = {
        "de": de,
        "tarea": tarea,
        "desde": desde,
        "reintento": reintento,
        "que_hacer": que_hacer,
        "sin_senales": sin_senales,
    }
    return {
        "carpeta": carpeta,
        "estado": _estado(proyecto=proyecto, lote=lote, tareas=tareas),
        "eventos": eventos if eventos is not None else [],
        "posta": posta,
        "situacion": situacion,
    }


def _agente(resultado, agente_id):
    return next(a for a in resultado["agentes"] if a["id"] == agente_id)


def test_capataz_probando_con_posta_en_compuerta():
    lote = _lote(
        carpeta="compuerta", de="compuerta", tarea="T2", proyecto="demo", lote="L-7",
        que_hacer="Corriendo pruebas.",
        tareas=[{"id": "T2", "titulo": "Probar dos", "estado": "en_curso"}],
    )
    capataz = _agente(calcular_oficina(None, [lote], AHORA), "capataz")
    assert capataz == {
        "id": "capataz",
        "estado": "probando",
        "nombre": None,
        "maquina": None,
        "modelo": None,
        "proyecto": "demo",
        "lote": "L-7",
        "tarea": "T2",
        "titulo": "Probar dos",
        "desde": HORA,
        "reintento": None,
        "aviso": "Corriendo pruebas.",
    }


def test_capataz_coordinando_con_posta_del_worker():
    lote = _lote(de="worker", tarea="T1")
    capataz = _agente(calcular_oficina(None, [lote], AHORA), "capataz")
    assert capataz["estado"] == "coordinando"
    assert (capataz["proyecto"], capataz["lote"], capataz["tarea"]) == ("demo", "L-1", "T1")
    assert capataz["titulo"] == "Hacer uno"


def test_capataz_libre_sin_lotes_en_curso():
    lotes = [
        _lote(carpeta="pausa", situacion="pausado", de="persona"),
        _lote(carpeta="fin", situacion="libre", de="nadie"),
    ]
    capataz = _agente(calcular_oficina(None, lotes, AHORA), "capataz")
    assert capataz["estado"] == "libre"
    assert all(capataz[clave] is None for clave in TRABAJO)


def test_capataz_prioriza_compuerta_aunque_el_worker_sea_mas_reciente():
    programando = _lote(carpeta="uno", de="worker", lote="L-W",
                        desde="2026-02-01T14:00:00+00:00")
    compuerta = _lote(carpeta="dos", de="compuerta", lote="L-C",
                      desde="2026-02-01T10:00:00+00:00")
    capataz = _agente(calcular_oficina(None, [programando, compuerta], AHORA), "capataz")
    assert capataz["estado"] == "probando"
    assert capataz["lote"] == "L-C"


def test_capataz_ignora_lote_en_curso_sin_senales():
    lote = _lote(de="compuerta", sin_senales=True)
    capataz = _agente(calcular_oficina(None, [lote], AHORA), "capataz")
    assert capataz["estado"] == "libre"
    assert all(capataz[clave] is None for clave in TRABAJO)


def test_capataz_elige_el_desde_mas_reciente():
    viejo = _lote(carpeta="z", de="worker", lote="L-VIEJO",
                  desde="2026-02-01T10:00:00+00:00")
    nuevo = _lote(carpeta="a", de="worker", lote="L-NUEVO",
                  desde="2026-02-01T13:00:00+00:00")
    capataz = _agente(calcular_oficina(None, [viejo, nuevo], AHORA), "capataz")
    assert capataz["estado"] == "coordinando"
    assert capataz["lote"] == "L-NUEVO"


def test_capataz_sin_hora_valida_va_ultimo_y_empate_decide_carpeta_mayor():
    sin_hora = _lote(carpeta="z", de="worker", lote="L-SIN", desde="ilegible")
    con_hora = _lote(carpeta="a", de="worker", lote="L-CON",
                     desde="2026-02-01T09:00:00+00:00")
    capataz = _agente(calcular_oficina(None, [sin_hora, con_hora], AHORA), "capataz")
    assert capataz["lote"] == "L-CON"

    otra_sin_hora = _lote(carpeta="a", de="worker", lote="L-A", desde=None)
    capataz = _agente(calcular_oficina(None, [otra_sin_hora, sin_hora], AHORA), "capataz")
    assert capataz["lote"] == "L-SIN"


def test_analista_atendiendo_con_escalada_de_hace_veinticuatro_horas():
    hora = (AHORA - timedelta(hours=24)).isoformat()
    lote = _lote(
        carpeta="terminado", situacion="libre", de="persona", tarea="T2",
        proyecto="demo", lote="L-9", que_hacer="Abrí Claude Code.",
        tareas=[
            {"id": "T1", "titulo": "Hacer uno", "estado": "aprobada"},
            {"id": "T2", "titulo": "Hacer dos", "estado": "escalada"},
            {"id": "T3", "titulo": "Hacer tres", "estado": "escalada"},
        ],
        eventos=[{"hora": hora, "evento": "lote_terminado", "estados": {}}],
    )
    analista = _agente(calcular_oficina(None, [lote], AHORA), "analista")
    assert analista["estado"] == "atendiendo"
    assert (analista["proyecto"], analista["lote"], analista["tarea"]) == ("demo", "L-9", "T2")
    assert analista["titulo"] == "Hacer dos"
    assert analista["aviso"] == "Abrí Claude Code."


def test_analista_libre_a_las_veinticuatro_horas_y_un_segundo():
    hora = (AHORA - timedelta(hours=24) - timedelta(seconds=1)).isoformat()
    lote = _lote(
        carpeta="terminado", situacion="libre", de="persona",
        tareas=[{"id": "T1", "titulo": "Hacer uno", "estado": "escalada"}],
        eventos=[{"hora": hora, "evento": "lote_terminado"}],
    )
    analista = _agente(calcular_oficina(None, [lote], AHORA), "analista")
    assert analista["estado"] == "libre"
    assert all(analista[clave] is None for clave in TRABAJO)


def test_analista_ignora_lote_terminado_sin_tareas_escaladas():
    hora = (AHORA - timedelta(hours=1)).isoformat()
    lote = _lote(
        carpeta="terminado", situacion="libre", de="nadie",
        tareas=[{"id": "T1", "titulo": "Hacer uno", "estado": "aprobada"}],
        eventos=[{"hora": hora, "evento": "lote_terminado"}],
    )
    analista = _agente(calcular_oficina(None, [lote], AHORA), "analista")
    assert analista["estado"] == "libre"


def test_analista_elige_el_terminado_mas_reciente():
    tareas = [{"id": "T1", "titulo": "Hacer uno", "estado": "escalada"}]
    viejo = _lote(
        carpeta="uno", situacion="libre", de="persona", lote="L-VIEJO", tareas=tareas,
        eventos=[{"hora": (AHORA - timedelta(hours=3)).isoformat(), "evento": "lote_terminado"}],
    )
    nuevo = _lote(
        carpeta="dos", situacion="libre", de="persona", lote="L-NUEVO", tareas=tareas,
        eventos=[{"hora": (AHORA - timedelta(hours=1)).isoformat(), "evento": "lote_terminado"}],
    )
    analista = _agente(calcular_oficina(None, [viejo, nuevo], AHORA), "analista")
    assert analista["estado"] == "atendiendo"
    assert analista["lote"] == "L-NUEVO"


def test_analista_ignora_terminado_con_hora_futura():
    hora = (AHORA + timedelta(minutes=1)).isoformat()
    lote = _lote(
        carpeta="terminado", situacion="libre", de="persona",
        tareas=[{"id": "T1", "titulo": "Hacer uno", "estado": "escalada"}],
        eventos=[{"hora": hora, "evento": "lote_terminado"}],
    )
    analista = _agente(calcular_oficina(None, [lote], AHORA), "analista")
    assert analista["estado"] == "libre"


def test_aprobadas_hoy_usa_el_dia_de_lima():
    ayer_lima = {"hora": "2026-02-01T04:30:00+00:00", "evento": "tarea_aprobada", "tarea": "T1"}
    hoy_lima = {"hora": "2026-02-01T05:10:00+00:00", "evento": "tarea_aprobada", "tarea": "T2"}
    otro_hoy = {"hora": "2026-02-01T14:00:00+00:00", "evento": "tarea_aprobada", "tarea": "T3"}
    lotes = [
        _lote(carpeta="uno", eventos=[ayer_lima, hoy_lima]),
        _lote(carpeta="dos", eventos=[otro_hoy]),
    ]
    resultado = calcular_oficina(None, lotes, AHORA)
    assert resultado["aprobadas_hoy"] == 2
    assert resultado["v"] == 1


def test_aprobadas_hoy_ignora_eventos_sin_hora_o_ilegibles():
    eventos = [
        {"evento": "tarea_aprobada", "tarea": "T1"},
        {"hora": "ilegible", "evento": "tarea_aprobada", "tarea": "T2"},
        {"hora": "2026-02-01T05:10:00", "evento": "tarea_aprobada", "tarea": "T3"},
        {"hora": "2026-02-01T05:10:00+00:00", "evento": "tarea_aprobada", "tarea": "T4"},
    ]
    lotes = [_lote(carpeta="uno", eventos=eventos), "no-es-lote"]
    resultado = calcular_oficina(None, lotes, AHORA)
    assert resultado["aprobadas_hoy"] == 1


def test_capataz_y_analista_estan_siempre_con_equipo_none():
    resultado = calcular_oficina(None, [], AHORA)
    assert [a["id"] for a in resultado["agentes"]] == ["capataz", "analista"]
    for agente in resultado["agentes"]:
        assert set(agente) == CLAVES and len(agente) == 12
        assert agente["nombre"] is None
        assert agente["maquina"] is None
        assert agente["modelo"] is None
        assert agente["estado"] == "libre"
        assert all(agente[clave] is None for clave in TRABAJO)


def test_orden_completo_con_capataz_y_analista_entre_workers_y_revisores():
    equipo = {
        "workers": [{"nombre": f"W{i}", "estado": "libre"} for i in range(1, 4)],
        "revisores": [{"nombre": f"R{i}", "estado": "libre"} for i in range(1, 4)],
    }
    resultado = calcular_oficina(equipo, [], AHORA)
    assert [a["id"] for a in resultado["agentes"]] == [
        "w1", "w2", "w3", "capataz", "analista", "r1", "r2", "r3",
    ]
    assert resultado["fuera"] == {"workers": 0, "revisores": 0}
