"""Pruebas de los estados de la oficina con datos inventados."""
import copy
import json
from datetime import datetime, timezone

from monitor.capataz_equipos import estado_de_equipos
from monitor.oficina import calcular_oficina
from monitor.pizarra import leer_hora

HORA = "2026-02-01T12:00:00+00:00"
AHORA = datetime(2026, 2, 1, 12, 1, 0, tzinfo=timezone.utc)
CLAVES = {
    "id", "estado", "nombre", "maquina", "modelo", "proyecto", "lote",
    "tarea", "titulo", "desde", "reintento", "aviso",
}
TRABAJO = ("proyecto", "lote", "tarea", "titulo", "desde", "reintento", "aviso")
EQUIPOS = {
    "workers": [
        {"nombre": "UNO", "miembros": [{"maquina": "pi", "programa": "opencode", "modelo": "m/a", "modo": "solo"}]},
        {"nombre": "DOS", "miembros": [{"maquina": "laptop", "programa": "opencode", "modelo": "m/b", "modo": "solo"}]},
    ],
    "revisores": [
        {"nombre": "JUEZ", "maquina": "pi", "programa": "opencode", "modelo": "m/c"},
        {"nombre": "OTRO", "maquina": "pi", "programa": "opencode", "modelo": "m/d"},
    ],
    "proyectos": [],
}


def _estado(tareas=None):
    return {
        "proyecto": "demo",
        "lote": "L-1",
        "agentes": [
            {"rol": "worker", "nombre": "w", "alias": "UNO", "maquina": "pi", "modelo": "m/a"},
            {"rol": "revisor", "nombre": "r", "alias": "JUEZ", "maquina": "pi", "modelo": "m/c"},
        ],
        "agente_worker": "w",
        "agente_revisor": "r",
        "tareas": tareas if tareas is not None else [
            {"id": "T1", "titulo": "Hacer uno"},
            {"id": "T2", "titulo": "Hacer dos"},
        ],
    }


def _lote(carpeta="uno", de="worker", tarea="T1", eventos=None, situacion="en_curso",
          posta=None, estado=None, hora=HORA):
    if eventos is None:
        eventos = [{"hora": HORA, "evento": "tarea_lanzada", "tarea": tarea, "modelo": "m/a"}]
    if posta is None:
        posta = {"de": de, "tarea": tarea, "desde": HORA, "reintento": None,
                 "que_hacer": None, "sin_senales": False}
    return {
        "carpeta": carpeta,
        "estado": estado if estado is not None else _estado(),
        "eventos": eventos,
        "posta": posta,
        "situacion": situacion,
        "hora": leer_hora(hora) if hora else None,
    }


def _fila_worker(**cambios):
    fila = {
        "nombre": "UNO",
        "maquina": "pi",
        "modelo": "m/a",
        "estado": "trabajando",
        "haciendo": "programando",
        "carpeta": "uno",
        "proyecto": "demo",
        "lote": "L-1",
        "tarea": "T1",
    }
    fila.update(cambios)
    return fila


def _agente(equipo, lotes, agente_id, ahora=AHORA):
    return next(a for a in calcular_oficina(equipo, lotes, ahora)["agentes"] if a["id"] == agente_id)


def test_sin_equipo_no_hay_agentes_ni_fuera():
    resultado = calcular_oficina(None, [_lote()], AHORA)
    assert [a["id"] for a in resultado["agentes"]] == ["capataz", "analista"]
    assert all(a["nombre"] is None and a["maquina"] is None and a["modelo"] is None
               for a in resultado["agentes"])
    assert resultado["fuera"] == {"workers": 0, "revisores": 0}
    assert resultado["aprobadas_hoy"] == 0
    assert resultado["v"] == 1


def test_worker_programando_con_campos_de_la_tarea_y_la_posta():
    posta = {"de": "worker", "tarea": "T1", "desde": HORA, "reintento": None,
             "que_hacer": "Seguí con T1."}
    lote = _lote(posta=posta)
    equipo = {"workers": [_fila_worker()], "revisores": []}
    w1 = _agente(equipo, [lote], "w1")
    assert w1 == {
        "id": "w1",
        "estado": "programando",
        "nombre": "UNO",
        "maquina": "pi",
        "modelo": "m/a",
        "proyecto": "demo",
        "lote": "L-1",
        "tarea": "T1",
        "titulo": "Hacer uno",
        "desde": HORA,
        "reintento": None,
        "aviso": "Seguí con T1.",
    }


def test_con_la_posta_en_compuerta_worker_y_revisor_quedan_libres():
    lote = _lote(de="compuerta")
    equipo = estado_de_equipos(EQUIPOS, [lote])
    resultado = calcular_oficina(equipo, [lote], AHORA)
    worker, revisor = _agente(equipo, [lote], "w1"), _agente(equipo, [lote], "r1")
    assert worker["estado"] == "libre"
    assert revisor["estado"] == "libre"
    assert all(worker[clave] is None for clave in TRABAJO)
    assert all(revisor[clave] is None for clave in TRABAJO)


def test_con_la_posta_en_revisor_el_worker_queda_libre_y_el_revisor_revisa():
    lote = _lote(de="revisor")
    equipo = estado_de_equipos(EQUIPOS, [lote])
    resultado = calcular_oficina(equipo, [lote], AHORA)
    worker, revisor = _agente(equipo, [lote], "w1"), _agente(equipo, [lote], "r1")
    assert worker["estado"] == "libre"
    assert all(worker[clave] is None for clave in TRABAJO)
    assert revisor["estado"] == "revisando"
    assert (revisor["proyecto"], revisor["lote"], revisor["tarea"]) == ("demo", "L-1", "T1")
    assert revisor["titulo"] == "Hacer uno"
    assert revisor["desde"] == HORA


def test_worker_que_dice_programar_pero_la_posta_es_de_compuerta_queda_libre():
    lote = _lote(de="compuerta")
    equipo = {"workers": [_fila_worker(haciendo="programando")], "revisores": []}
    worker = _agente(equipo, [lote], "w1")
    assert worker["estado"] == "libre"
    assert all(worker[clave] is None for clave in TRABAJO)


def test_una_pausa_da_esperando_con_reintento_y_aviso_de_la_posta():
    posta = {
        "de": "persona",
        "tarea": "T2",
        "desde": "2026-02-01T11:55:00+00:00",
        "reintento": "2026-02-01T12:03:00+00:00",
        "que_hacer": "Pausa: sin cupo. Escribí /reanudar en Telegram para continuar.",
    }
    lote = _lote(tarea="T2", situacion="pausado", posta=posta)
    fila = _fila_worker(estado="pausado", haciendo=None, tarea="T2")
    worker = _agente({"workers": [fila], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "esperando"
    assert worker["tarea"] == "T2"
    assert worker["titulo"] == "Hacer dos"
    assert worker["reintento"] == "2026-02-01T12:03:00+00:00"
    assert worker["aviso"] == posta["que_hacer"]
    assert worker["desde"] == posta["desde"]


def test_aprobacion_de_hace_sesenta_segundos_festeja():
    eventos = [{"hora": "2026-02-01T12:00:00+00:00", "evento": "tarea_aprobada", "tarea": "T1"}]
    lote = _lote(eventos=eventos)
    worker = _agente({"workers": [_fila_worker()], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "festejando"
    assert worker["tarea"] == "T1"
    assert worker["titulo"] == "Hacer uno"


def test_aprobacion_de_hace_sesenta_y_un_segundos_no_festeja():
    eventos = [{"hora": "2026-02-01T11:59:59+00:00", "evento": "tarea_aprobada", "tarea": "T1"}]
    lote = _lote(eventos=eventos)
    worker = _agente({"workers": [_fila_worker()], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "programando"


def test_aprobacion_con_hora_futura_no_festeja():
    eventos = [{"hora": "2026-02-01T12:01:01+00:00", "evento": "tarea_aprobada", "tarea": "T1"}]
    lote = _lote(eventos=eventos)
    worker = _agente({"workers": [_fila_worker()], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "programando"


def test_lote_terminado_busca_el_festejo_por_el_alias():
    estado = _estado()
    eventos = [{"hora": "2026-02-01T12:00:30+00:00", "evento": "tarea_aprobada", "tarea": "T2"}]
    lote = _lote(estado=estado, eventos=eventos, situacion="libre", posta={"de": "nadie"})
    fila = {"nombre": "UNO", "maquina": "pi", "modelo": "m/a", "estado": "libre", "carpeta": None,
            "proyecto": None, "lote": None, "tarea": None}
    worker = _agente({"workers": [fila], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "festejando"
    assert worker["tarea"] == "T2"
    assert worker["titulo"] == "Hacer dos"


def test_esperando_no_festeja_aunque_haya_aprobacion_reciente():
    eventos = [{"hora": "2026-02-01T12:00:50+00:00", "evento": "tarea_aprobada", "tarea": "T1"}]
    lote = _lote(eventos=eventos, situacion="pausado", posta={"de": "persona", "reintento": HORA})
    fila = _fila_worker(estado="pausado", haciendo=None)
    worker = _agente({"workers": [fila], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "esperando"


def test_detenido_o_sin_estado_quedan_en_none_y_no_festejan():
    eventos = [{"hora": "2026-02-01T12:00:50+00:00", "evento": "tarea_aprobada", "tarea": "T1"}]
    lote = _lote(eventos=eventos)
    equipo = {
        "workers": [
            _fila_worker(estado="detenido", haciendo=None),
            {"nombre": "DOS"},
        ],
        "revisores": [],
    }
    primero, segundo = _agente(equipo, [lote], "w1"), _agente(equipo, [lote], "w2")
    assert primero["estado"] == "libre"
    assert (primero["proyecto"], primero["lote"], primero["tarea"]) == ("demo", "L-1", "T1")
    assert primero["titulo"] == "Hacer uno"
    assert primero["desde"] is None and primero["reintento"] is None
    assert primero["aviso"] == "Parece detenido"
    assert segundo["estado"] is None
    assert all(segundo[clave] is None for clave in TRABAJO)


def test_detenido_queda_libre_con_lote_tarea_y_aviso():
    lote = _lote(tarea="T2")
    fila = _fila_worker(estado="detenido", haciendo=None, tarea="T2")
    worker = _agente({"workers": [fila], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "libre"
    assert worker["proyecto"] == "demo"
    assert worker["lote"] == "L-1"
    assert worker["tarea"] == "T2"
    assert worker["titulo"] == "Hacer dos"
    assert worker["desde"] is None
    assert worker["reintento"] is None
    assert worker["aviso"] == "Parece detenido"


def test_detenido_con_aprobacion_reciente_no_festeja():
    eventos = [{"hora": "2026-02-01T12:00:59+00:00", "evento": "tarea_aprobada", "tarea": "T1"}]
    lote = _lote(eventos=eventos)
    fila = _fila_worker(estado="detenido", haciendo=None)
    worker = _agente({"workers": [fila], "revisores": []}, [lote], "w1")
    assert worker["estado"] == "libre"
    assert worker["aviso"] == "Parece detenido"


def test_sin_estado_o_estado_desconocido_siguen_en_none():
    equipo = {
        "workers": [
            {"nombre": "SIN", "carpeta": "uno"},
            _fila_worker(nombre="RARO", estado="desconocido"),
        ],
        "revisores": [],
    }
    lote = _lote()
    for agente_id in ("w1", "w2"):
        agente = _agente(equipo, [lote], agente_id)
        assert agente["estado"] is None
        assert all(agente[clave] is None for clave in TRABAJO)


def test_cinco_workers_y_cuatro_revisores_dejan_seis_agentes_y_fuera():
    workers = [{"nombre": f"W{i}", "estado": "libre"} for i in range(1, 6)]
    revisores = [{"nombre": f"R{i}", "estado": "libre"} for i in range(1, 5)]
    resultado = calcular_oficina({"workers": workers, "revisores": revisores}, [], AHORA)
    assert [a["id"] for a in resultado["agentes"]] == [
        "w1", "w2", "w3", "capataz", "analista", "r1", "r2", "r3",
    ]
    assert resultado["fuera"] == {"workers": 2, "revisores": 1}
    assert all(set(a) == CLAVES and len(a) == 12 for a in resultado["agentes"])


def test_todos_los_agentes_tienen_exactamente_las_claves_esperadas():
    lote = _lote(de="revisor")
    equipo = estado_de_equipos(EQUIPOS, [lote])
    resultado = calcular_oficina(equipo, [lote], AHORA)
    assert len(resultado["agentes"]) == 6
    assert all(set(agente) == CLAVES for agente in resultado["agentes"])
    assert all(len(agente) == len(CLAVES) for agente in resultado["agentes"])


def test_datos_incompletos_no_lanzan():
    lote_uno = {
        "carpeta": "uno",
        "estado": {"tareas": "no es lista", "agentes": "no es lista"},
        "eventos": [{"evento": "tarea_aprobada", "hora": "ilegible", "tarea": "T1"}],
        "posta": None,
        "situacion": "en_curso",
    }
    lote_raro = {"carpeta": "raro", "estado": None, "posta": "no es dict", "situacion": "en_curso"}
    equipo = {
        "workers": [
            {"nombre": "UNO", "estado": "trabajando", "haciendo": "programando", "carpeta": "uno"},
            {"nombre": "DOS", "estado": "trabajando", "haciendo": "programando", "carpeta": "raro"},
        ],
        "revisores": [{"nombre": "JUEZ", "estado": "ocupado", "carpeta": "uno"}],
    }
    resultado = calcular_oficina(equipo, [lote_uno, lote_raro, "no-es-lote"], AHORA)
    primero = _agente(equipo, [lote_uno, lote_raro, "no-es-lote"], "w1")
    segundo = _agente(equipo, [lote_uno, lote_raro, "no-es-lote"], "w2")
    revisor = _agente(equipo, [lote_uno, lote_raro, "no-es-lote"], "r1")
    assert primero["estado"] == "programando"
    assert primero["titulo"] is None
    assert primero["desde"] is None
    assert primero["reintento"] is None
    assert primero["aviso"] is None
    assert segundo["estado"] == "programando"
    assert segundo["titulo"] is None
    assert revisor["estado"] is None
    assert all(set(a) == CLAVES for a in resultado["agentes"])


def test_no_modifica_los_argumentos():
    lote = _lote()
    equipo = {"workers": [_fila_worker()], "revisores": [{"nombre": "JUEZ", "estado": "libre"}]}
    copia_equipo = copy.deepcopy(equipo)
    copia_lotes = copy.deepcopy([lote])
    calcular_oficina(equipo, [lote], AHORA)
    assert equipo == copia_equipo
    assert [lote] == copia_lotes
    assert json.dumps(equipo, sort_keys=True) == json.dumps(copia_equipo, sort_keys=True)


def _cinco_workers(estados):
    return [
        _fila_worker(nombre=f"W{i}", estado=estado, carpeta=None, proyecto=None,
                     lote=None, tarea=None)
        for i, estado in enumerate(estados, start=1)
    ]


def test_solo_el_cuarto_trabajando_ocupa_lugar_entre_los_tres_primeros():
    equipo = {
        "workers": _cinco_workers(["libre", "libre", "libre", "trabajando", "libre"]),
        "revisores": [],
    }
    resultado = calcular_oficina(equipo, [], AHORA)
    workers = [a for a in resultado["agentes"] if a["id"].startswith("w")]
    assert [(a["id"], a["nombre"]) for a in workers] == [
        ("w1", "W1"), ("w2", "W2"), ("w3", "W4"),
    ]
    assert resultado["fuera"] == {"workers": 2, "revisores": 0}


def test_pausado_y_trabajando_se_muestran_en_orden_configurado():
    equipo = {
        "workers": _cinco_workers(["libre", "pausado", "libre", "trabajando", "trabajando"]),
        "revisores": [],
    }
    resultado = calcular_oficina(equipo, [], AHORA)
    workers = [a for a in resultado["agentes"] if a["id"].startswith("w")]
    assert [(a["id"], a["nombre"]) for a in workers] == [
        ("w1", "W2"), ("w2", "W4"), ("w3", "W5"),
    ]


def test_con_cuatro_o_mas_trabajando_se_muestran_los_tres_primeros_que_trabajan():
    equipo = {
        "workers": _cinco_workers(["trabajando", "trabajando", "trabajando", "trabajando", "trabajando"]),
        "revisores": [],
    }
    resultado = calcular_oficina(equipo, [], AHORA)
    workers = [a for a in resultado["agentes"] if a["id"].startswith("w")]
    assert [(a["id"], a["nombre"]) for a in workers] == [
        ("w1", "W1"), ("w2", "W2"), ("w3", "W3"),
    ]
    assert resultado["fuera"]["workers"] == 2


def test_worker_trabajando_con_posta_en_revisor_conserva_su_escritorio():
    lote = _lote(carpeta="cuatro", de="revisor")
    equipo = {
        "workers": _cinco_workers(["libre", "libre", "libre", "trabajando", "libre"]),
        "revisores": [],
    }
    equipo["workers"][3]["carpeta"] = "cuatro"
    resultado = calcular_oficina(equipo, [lote], AHORA)
    workers = [a for a in resultado["agentes"] if a["id"].startswith("w")]
    assert [a["nombre"] for a in workers] == ["W1", "W2", "W4"]
    assert next(a for a in workers if a["nombre"] == "W4")["estado"] == "libre"


def test_detenido_parado_y_libre_no_dan_prioridad():
    equipo = {
        "workers": _cinco_workers(["libre", "parado", "detenido", "trabajando", "trabajando"]),
        "revisores": [],
    }
    resultado = calcular_oficina(equipo, [], AHORA)
    workers = [a for a in resultado["agentes"] if a["id"].startswith("w")]
    assert [(a["id"], a["nombre"]) for a in workers] == [
        ("w1", "W1"), ("w2", "W4"), ("w3", "W5"),
    ]


def test_con_tres_workers_no_cambia_y_no_modifica_argumentos():
    equipo = {
        "workers": _cinco_workers(["libre", "pausado", "trabajando"])[:3],
        "revisores": [{"nombre": "JUEZ", "estado": "libre"}],
    }
    copia = copy.deepcopy(equipo)
    resultado = calcular_oficina(equipo, [], AHORA)
    workers = [a for a in resultado["agentes"] if a["id"].startswith("w")]
    assert [(a["id"], a["nombre"]) for a in workers] == [
        ("w1", "W1"), ("w2", "W2"), ("w3", "W3"),
    ]
    assert resultado["fuera"] == {"workers": 0, "revisores": 0}
    assert equipo == copia
