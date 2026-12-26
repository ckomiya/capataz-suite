"""Pruebas del rendimiento por modelo y rol."""
from monitor.rendimiento import calcular_rendimiento


def test_dos_lotes_mismo_modelo_suman_una_fila_y_dos_tareas_distintas():
    eventos_uno = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "opencode/a-free"},
        {"evento": "worker_termino", "tarea": "T1", "estado": "terminada",
         "segundos": 10.0, "modelo": "opencode/a-free", "tokens": {"entrada": 5}},
        {"evento": "tarea_aprobada", "tarea": "T1"},
    ]
    eventos_dos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "opencode/a-free"},
        {"evento": "worker_termino", "tarea": "T1", "estado": "terminada",
         "segundos": 20.0, "modelo": "opencode/a-free",
         "tokens": {"entrada": 7, "salida": 3}},
        {"evento": "tarea_aprobada", "tarea": "T1"},
    ]
    filas = calcular_rendimiento([({}, eventos_uno), ({}, eventos_dos)])
    assert len(filas) == 1
    fila = filas[0]
    assert fila == {
        "rol": "worker",
        "modelo": "opencode/a-free",
        "agentes": [],
        "usos": 2,
        "tareas": 2,
        "aprobadas": 2,
        "a_la_primera": 2,
        "rechazos": None,
        "sin_respuesta": 0,
        "sin_cupo": 0,
        "segundos_medio": 15.0,
        "tokens": {
            "entrada": 12,
            "salida": 3,
            "razonamiento": None,
            "cache_lectura": None,
            "cache_escritura": None,
        },
    }


def test_el_mismo_modelo_como_worker_y_como_revisor_da_dos_filas():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "mismo"},
        {"evento": "revisor_lanzado", "tarea": "T1", "modelo": "mismo",
         "hora": "2026-02-01T10:00:00+00:00"},
        {"evento": "revision", "tarea": "T1", "decision": "aprobado",
         "hora": "2026-02-01T10:01:00+00:00"},
    ]
    filas = calcular_rendimiento([({}, eventos)])
    assert [(fila["rol"], fila["modelo"]) for fila in filas] == [
        ("worker", "mismo"),
        ("revisor", "mismo"),
    ]
    worker, revisor = filas
    assert worker["a_la_primera"] == 0
    assert revisor["a_la_primera"] is None
    assert revisor["aprobadas"] == 1
    assert revisor["segundos_medio"] == 60.0


def test_aprobada_al_segundo_intento_suma_aprobadas_y_no_a_la_primera():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "intento": 1, "modelo": "m"},
        {"evento": "intento_fallido", "tarea": "T1", "intento": 1},
        {"evento": "tarea_lanzada", "tarea": "T1", "intento": 2, "modelo": "m"},
        {"evento": "tarea_aprobada", "tarea": "T1"},
    ]
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["usos"] == 2
    assert fila["tareas"] == 1
    assert fila["aprobadas"] == 1
    assert fila["a_la_primera"] == 0


def test_worker_mudo_y_agente_cambiado_suman_sin_respuesta_una_sola_vez():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "m"},
        {"evento": "agente_cambiado", "quien": "worker", "tarea": "T1",
         "motivo": "no respondió"},
        {"evento": "worker_termino", "tarea": "T1", "estado": "sin_actividad",
         "modelo": "m"},
    ]
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["sin_respuesta"] == 1
    assert fila["sin_cupo"] == 0
    assert fila["tokens"] is None
    assert fila["segundos_medio"] is None


def test_cambio_de_agente_por_cupo_suma_sin_cupo_y_no_sin_respuesta():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "m"},
        {"evento": "agente_cambiado", "quien": "worker", "tarea": "T1",
         "motivo": "Se agotó el CUPO del modelo"},
    ]
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["sin_cupo"] == 1
    assert fila["sin_respuesta"] == 0


def test_worker_termino_cuenta_cupo_respuesta_y_tiempo_solo_si_corresponde():
    eventos = []
    for tarea, estado in (
        ("T1", "limite_cupo"),
        ("T2", "sin_actividad"),
        ("T3", "tiempo_agotado"),
        ("T4", "sin_conexion"),
        ("T5", "error"),
        ("T6", "terminada"),
    ):
        eventos.append({"evento": "tarea_lanzada", "tarea": tarea, "modelo": "m"})
        termino = {"evento": "worker_termino", "tarea": tarea,
                   "estado": estado, "modelo": "m"}
        if estado == "terminada":
            termino["segundos"] = 12.0
        eventos.append(termino)
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["usos"] == 6
    assert fila["tareas"] == 6
    assert fila["sin_cupo"] == 1
    assert fila["sin_respuesta"] == 4
    assert fila["segundos_medio"] == 12.0
    assert fila["tokens"] is None


def test_revisor_sin_respuesta_y_luego_revision_escalar_no_suma_rechazos():
    eventos = [
        {"evento": "revisor_lanzado", "tarea": "T1", "modelo": "r",
         "hora": "2026-02-01T10:00:00+00:00"},
        {"evento": "revisor_sin_respuesta", "tarea": "T1", "modelo": "r"},
        {"evento": "revision", "tarea": "T1", "decision": "escalar",
         "hora": "2026-02-01T10:01:00+00:00",
         "tokens": {"entrada": 50}},
    ]
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["usos"] == 1
    assert fila["tareas"] == 1
    assert fila["sin_respuesta"] == 1
    assert fila["rechazos"] == 0
    assert fila["aprobadas"] == 0
    assert fila["segundos_medio"] is None
    assert fila["tokens"] is None


def test_revisor_aprobado_y_escalar_suman_tokens_y_segundos_medio():
    eventos = [
        {"evento": "revisor_lanzado", "tarea": "T1", "modelo": "r",
         "hora": "2026-02-01T10:00:00+00:00"},
        {"evento": "revision", "tarea": "T1", "decision": "aprobado",
         "hora": "2026-02-01T10:01:00+00:00",
         "tokens": {"entrada": 10, "salida": 2}},
        {"evento": "revisor_lanzado", "tarea": "T2", "modelo": "r",
         "hora": "2026-02-01T10:02:00+00:00"},
        {"evento": "revision", "tarea": "T2", "decision": "escalar",
         "hora": "2026-02-01T10:02:30+00:00",
         "tokens": {"entrada": 5}},
        {"evento": "revisor_lanzado", "tarea": "T3", "modelo": "r",
         "hora": "2026-02-01T10:03:00+00:00"},
        {"evento": "revision", "tarea": "T3", "decision": "pausa_cupo",
         "hora": "2026-02-01T10:04:00+00:00",
         "tokens": {"entrada": 999}},
    ]
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["usos"] == 3
    assert fila["tareas"] == 3
    assert fila["aprobadas"] == 1
    assert fila["rechazos"] == 1
    assert fila["sin_cupo"] == 1
    assert fila["sin_respuesta"] == 0
    assert fila["segundos_medio"] == 45.0
    assert fila["tokens"] == {
        "entrada": 15,
        "salida": 2,
        "razonamiento": None,
        "cache_lectura": None,
        "cache_escritura": None,
    }


def test_revision_sin_lanzamiento_abierto_no_cuenta_nada():
    eventos = [
        {"evento": "revision", "tarea": "T1", "decision": "rechazo_compuerta"},
        {"evento": "revision", "tarea": "T1", "decision": "fallo_pruebas"},
        {"evento": "revision", "tarea": "T1", "decision": "aprobado",
         "tokens": {"entrada": 10}},
        {"evento": "revision", "tarea": "T1", "decision": "pausa_cupo"},
    ]
    assert calcular_rendimiento([({}, eventos)]) == []


def test_agentes_usan_alias_si_existe_y_su_nombre_si_falta():
    estado = {
        "agentes": [
            {"rol": "worker", "nombre": "w1", "alias": "alfa"},
            {"rol": "worker", "nombre": "w2", "alias": None},
            {"rol": "worker", "nombre": "w3", "alias": 7},
            {"rol": "revisor", "nombre": "r1", "alias": "beta"},
        ]
    }
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "m", "agente": "w1"},
        {"evento": "tarea_lanzada", "tarea": "T2", "modelo": "m", "agente": "w2"},
        {"evento": "tarea_lanzada", "tarea": "T3", "modelo": "m", "agente": "w1"},
        {"evento": "tarea_lanzada", "tarea": "T4", "modelo": "m", "agente": "w3"},
        {"evento": "revisor_lanzado", "tarea": "T1", "modelo": "m", "agente": "r1"},
    ]
    filas = calcular_rendimiento([(estado, eventos)])
    worker, revisor = filas
    assert worker["agentes"] == ["alfa", "w2", "w3"]
    assert revisor["agentes"] == ["beta"]


def test_registro_viejo_sin_agente_deja_agentes_vacio_y_tokens_none():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "viejo"},
        {"evento": "worker_termino", "tarea": "T1", "estado": "terminada",
         "segundos": 30.0, "modelo": "viejo"},
    ]
    fila = calcular_rendimiento([({}, eventos)])[0]
    assert fila["modelo"] == "viejo"
    assert fila["agentes"] == []
    assert fila["tokens"] is None
    assert fila["segundos_medio"] == 30.0


def test_datos_vacios_o_eventos_invalidos_no_lanzan():
    assert calcular_rendimiento([]) == []
    assert calcular_rendimiento([(None, [None, 3, "x", {}, {"evento": "desconocido"}])]) == []


def test_campos_ausentes_no_lanzan_y_dejan_defaults():
    eventos = [
        {"evento": "tarea_lanzada"},
        {"evento": "worker_termino"},
        {"evento": "revisor_lanzado"},
        {"evento": "revision"},
        {"evento": "agente_cambiado", "quien": "worker"},
        {"evento": "agente_cambiado", "quien": "revisor"},
    ]
    filas = calcular_rendimiento([(None, eventos)])
    assert [(fila["rol"], fila["modelo"]) for fila in filas] == [
        ("worker", None),
        ("revisor", None),
    ]
    worker, revisor = filas
    assert worker["usos"] == 1
    assert worker["tareas"] == 1
    assert worker["tokens"] is None
    assert worker["segundos_medio"] is None
    assert revisor["usos"] == 1
    assert revisor["sin_respuesta"] == 1


def test_modelo_ausente_o_no_texto_es_none_y_va_al_final_entre_empates():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "m"},
        {"evento": "tarea_lanzada", "tarea": "T2", "modelo": 123},
    ]
    filas = calcular_rendimiento([({}, eventos)])
    assert [fila["modelo"] for fila in filas] == ["m", None]
    assert filas[1]["modelo"] is None


def test_orden_por_usos_y_luego_por_modelo_y_worker_antes_de_revisor():
    eventos = [
        {"evento": "tarea_lanzada", "tarea": "T1", "modelo": "m1"},
        {"evento": "tarea_lanzada", "tarea": "T2", "modelo": "m1"},
        {"evento": "tarea_lanzada", "tarea": "T3", "modelo": "m2"},
        {"evento": "tarea_lanzada", "tarea": "T4", "modelo": None},
        {"evento": "revisor_lanzado", "tarea": "T1", "modelo": "m1"},
        {"evento": "revisor_lanzado", "tarea": "T2", "modelo": "m1"},
        {"evento": "revisor_lanzado", "tarea": "T3", "modelo": "m2"},
    ]
    filas = calcular_rendimiento([({}, eventos)])
    assert [(fila["rol"], fila["modelo"]) for fila in filas] == [
        ("worker", "m1"),
        ("worker", "m2"),
        ("worker", None),
        ("revisor", "m1"),
        ("revisor", "m2"),
    ]
