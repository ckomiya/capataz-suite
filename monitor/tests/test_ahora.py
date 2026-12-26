"""Pruebas de qué está haciendo cada máquina."""
from monitor.ahora import calcular_ahora
from monitor.pizarra import leer_hora

AHORA = leer_hora("2026-02-01T12:00:00+00:00")


def agente(nombre="w", maquina="pi", rol="worker"):
    return {"rol": rol, "nombre": nombre, "maquina": maquina}


def lotes_estado(lote="L-1", maquina="pi", nombre="w", **extra):
    estado = {
        "lote": lote,
        "proyecto": "demo",
        "agente_worker": nombre,
        "agentes": [agente(nombre, maquina)],
    }
    estado.update(extra)
    return estado


def evento(hora, nombre, **extra):
    datos = {"hora": hora, "evento": nombre}
    datos.update(extra)
    return datos


def prueba_por_maquina(filas):
    return {fila["maquina"]: fila for fila in filas}


def test_listas_vacias_devuelven_lista_vacia():
    assert calcular_ahora([], [], AHORA) == []


def test_dos_lotes_en_maquinas_distintas_dan_dos_filas():
    pizarras = [
        ("en-pi", lotes_estado("L-1", "pi"), [
            evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
        ]),
        ("en-laptop", lotes_estado("L-2", "laptop"), [
            evento("2026-02-01T10:05:00+00:00", "lote_iniciado"),
        ]),
    ]
    filas = calcular_ahora(pizarras, ["pi", "laptop"], AHORA)
    assert [fila["maquina"] for fila in filas] == ["pi", "laptop"]
    por_maquina = prueba_por_maquina(filas)
    assert por_maquina["pi"]["lote"] == "L-1"
    assert por_maquina["pi"]["carpeta"] == "en-pi"
    assert por_maquina["laptop"]["lote"] == "L-2"
    assert por_maquina["laptop"]["carpeta"] == "en-laptop"
    assert por_maquina["pi"]["proyecto"] == "demo"


def test_lote_viejo_reanudado_gana_al_nuevo_terminado():
    pizarras = [
        ("viejo", lotes_estado("L-1", "pi"), [
            evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
            evento("2026-02-01T11:30:00+00:00", "reanudado"),
        ]),
        ("nuevo", lotes_estado("L-2", "pi"), [
            evento("2026-02-01T10:30:00+00:00", "lote_iniciado"),
            evento("2026-02-01T11:00:00+00:00", "lote_terminado"),
        ]),
    ]
    [fila] = calcular_ahora(pizarras, ["pi"], AHORA)
    assert fila["maquina"] == "pi"
    assert fila["carpeta"] == "viejo"
    assert fila["lote"] == "L-1"
    assert fila["situacion"] == "en_curso"
    assert fila["ultima_senal"] == "2026-02-01T11:30:00+00:00"


def test_maquina_conocida_sin_lotes_sale_libre_sin_datos():
    [fila] = calcular_ahora([], ["laptop"], AHORA)
    assert fila == {
        "maquina": "laptop",
        "carpeta": None,
        "proyecto": None,
        "lote": None,
        "situacion": "libre",
        "posta": None,
        "aprobadas": None,
        "total": None,
        "espera_turno": False,
        "ultima_senal": None,
    }


def test_lote_terminado_es_libre_pero_conserva_lote_y_avance():
    estado = lotes_estado("L-9", "pi", tareas=[
        {"id": "T1", "estado": "aprobada"},
        {"id": "T2", "estado": "escalada"},
    ])
    pizarras = [("fin", estado, [
        evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
        evento("2026-02-01T11:00:00+00:00", "lote_terminado"),
    ])]
    [fila] = calcular_ahora(pizarras, ["pi"], AHORA)
    assert fila["situacion"] == "libre"
    assert fila["carpeta"] == "fin"
    assert fila["lote"] == "L-9"
    assert fila["aprobadas"] == 1
    assert fila["total"] == 2
    assert fila["ultima_senal"] == "2026-02-01T11:00:00+00:00"
    assert fila["posta"]["de"] == "persona"


def test_orden_pi_primero_y_resto_alfabetico_sin_repetir():
    pizarras = [
        ("lote-beta", lotes_estado("L-2", "beta"), [
            evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
        ]),
        ("lote-pi", lotes_estado("L-1", "pi"), [
            evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
        ]),
    ]
    maquinas = ["zeta", "pi", "alfa", "beta", "pi"]
    filas = calcular_ahora(pizarras, maquinas, AHORA)
    assert [fila["maquina"] for fila in filas] == ["pi", "alfa", "beta", "zeta"]
    assert len(filas) == 4


def test_pausa_manda_sobre_terminado_y_avisa_en_telegram():
    estado = lotes_estado("L-1", "pi", pausa={
        "tarea": "T1", "quien": "worker", "motivo": "sin cupo",
    })
    eventos = [
        evento("2026-02-01T10:00:00+00:00", "pausa_sesion_vieja", tarea="T1"),
        evento("2026-02-01T10:01:00+00:00", "lote_terminado"),
    ]
    [fila] = calcular_ahora([("pausado", estado, eventos)], ["pi"], AHORA)
    assert fila["situacion"] == "pausado"
    assert fila["posta"]["de"] == "persona"
    assert "Escribí /reanudar en Telegram para continuar." in fila["posta"]["que_hacer"]


def test_parado_sale_parado():
    estado = lotes_estado("L-1", "pi", parado=True)
    eventos = [
        evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
        evento("2026-02-01T10:05:00+00:00", "lote_parado"),
    ]
    [fila] = calcular_ahora([("parado", estado, eventos)], ["pi"], AHORA)
    assert fila["situacion"] == "parado"
    assert fila["posta"]["de"] == "persona"


def test_avance_con_y_sin_lista_de_tareas():
    pizarras = [
        ("con", lotes_estado("L-1", "a", tareas=[
            {"id": "T1", "estado": "aprobada"},
            {"id": "T2", "estado": "en_curso"},
            {"id": "T3", "estado": "aprobada"},
            "no-es-tarea",
        ]), []),
        ("vacia", lotes_estado("L-2", "b", tareas=[]), []),
        ("sin", lotes_estado("L-3", "c"), []),
    ]
    filas = prueba_por_maquina(calcular_ahora(pizarras, [], AHORA))
    assert filas["a"]["aprobadas"] == 2
    assert filas["a"]["total"] == 3
    assert filas["b"]["aprobadas"] == 0
    assert filas["b"]["total"] == 0
    assert filas["c"]["aprobadas"] is None
    assert filas["c"]["total"] is None


def test_espera_turno_solo_en_curso_y_ultimo_evento():
    pizarras = [
        ("espera", lotes_estado("L-1", "a"), [
            evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
            evento("2026-02-01T10:05:00+00:00", "turno_revisor_espera"),
        ]),
        ("despues", lotes_estado("L-2", "b"), [
            evento("2026-02-01T10:05:00+00:00", "turno_revisor_espera"),
            evento("2026-02-01T10:06:00+00:00", "revisor_lanzado"),
        ]),
        ("parado", lotes_estado("L-3", "c", parado=True), [
            evento("2026-02-01T10:05:00+00:00", "turno_revisor_espera"),
        ]),
        ("libre", lotes_estado("L-4", "d"), [
            evento("2026-02-01T10:05:00+00:00", "turno_revisor_espera"),
            evento("2026-02-01T10:06:00+00:00", "lote_terminado"),
        ]),
    ]
    filas = prueba_por_maquina(calcular_ahora(pizarras, [], AHORA))
    assert filas["a"]["espera_turno"] is True
    assert filas["b"]["espera_turno"] is False
    assert filas["c"]["espera_turno"] is False
    assert filas["d"]["espera_turno"] is False


def test_maquina_sale_del_worker_activo_o_del_primero_con_maquina():
    activo = {
        "lote": "L-1",
        "agente_worker": "w2",
        "agentes": [
            agente("lider", "otra", rol="lider"),
            agente("w1", None),
            agente("w2", "laptop"),
            agente("w3", "pi"),
        ],
    }
    respaldo = {
        "lote": "L-2",
        "agente_worker": "w1",
        "agentes": [
            agente("lider", "otra", rol="lider"),
            agente("w1", None),
            agente("w2", "pi"),
        ],
    }
    sin_maquina = {
        "lote": "L-3",
        "agentes": [agente("lider", "otra", rol="lider"), agente("w", None)],
    }
    pizarras = [
        ("activo", activo, [evento("2026-02-01T10:00:00+00:00", "lote_iniciado")]),
        ("respaldo", respaldo, [evento("2026-02-01T10:01:00+00:00", "lote_iniciado")]),
        ("ignorado", sin_maquina, [evento("2026-02-01T10:02:00+00:00", "lote_iniciado")]),
    ]
    filas = prueba_por_maquina(calcular_ahora(pizarras, ["laptop"], AHORA))
    assert filas["laptop"]["carpeta"] == "activo"
    assert filas["pi"]["carpeta"] == "respaldo"
    assert "otra" not in filas


def test_respaldo_se_usa_cuando_el_activo_no_tiene_maquina():
    estado = {
        "lote": "L-2",
        "agente_worker": "w1",
        "agentes": [agente("w1", None), agente("w2", "laptop")],
    }
    [fila] = calcular_ahora([("r", estado, [])], ["laptop"], AHORA)
    assert fila["maquina"] == "laptop"
    assert fila["carpeta"] == "r"


def test_empate_de_senal_gana_carpeta_mayor_y_sin_hora_pierde():
    con_hora = evento("2026-02-01T10:00:00+00:00", "lote_iniciado")
    pizarras = [
        ("a", lotes_estado("L-1", "empate"), [con_hora]),
        ("b", lotes_estado("L-2", "empate"), [con_hora]),
        ("sin", lotes_estado("L-3", "mixta"), []),
        ("con", lotes_estado("L-4", "mixta"), [
            evento("2026-02-01T09:00:00+00:00", "lote_iniciado"),
        ]),
        ("z-sin", lotes_estado("L-5", "vacia"), []),
        ("m-sin", lotes_estado("L-6", "vacia"), []),
    ]
    filas = prueba_por_maquina(calcular_ahora(pizarras, [], AHORA))
    assert filas["empate"]["carpeta"] == "b"
    assert filas["mixta"]["carpeta"] == "con"
    assert filas["vacia"]["carpeta"] == "z-sin"


def test_datos_incompletos_no_lanzan():
    pizarras = [
        ("sin-estado", None, [None, "texto", {"evento": "raro"}]),
        ("roto", 42, 7),
        ("corto",),
        ("valido", {
            "agentes": [agente("w", "pi")],
        }, [
            None,
            3,
            {"evento": "sin_hora"},
            evento("2026-02-01T10:00:00+00:00", "turno_revisor_espera"),
        ]),
    ]
    [fila] = calcular_ahora(pizarras, [None, "", 7, "pi"], AHORA)
    assert fila["maquina"] == "pi"
    assert fila["carpeta"] == "valido"
    assert fila["lote"] is None
    assert fila["proyecto"] is None
    assert fila["aprobadas"] is None
    assert fila["total"] is None
    assert fila["situacion"] == "en_curso"
    assert fila["espera_turno"] is True


def test_nombres_de_maquina_invalidos_se_ignoran():
    estado = lotes_estado("L-1", " ")
    filas = calcular_ahora([("vacio", estado, [])], ["", "   ", 5, None], AHORA)
    assert filas == []


def test_ultima_senal_es_la_hora_mas_alta_aunque_el_orden_no_lo_sea():
    eventos = [
        evento("2026-02-01T10:00:00+00:00", "lote_iniciado"),
        evento("2026-02-01T11:30:00+00:00", "reanudado"),
        evento("2026-02-01T11:00:00+00:00", "evento_viejo"),
        evento("no-es-hora", "evento_roto"),
    ]
    [fila] = calcular_ahora([("lote", lotes_estado("L-1", "pi"), eventos)], [], AHORA)
    assert fila["ultima_senal"] == "2026-02-01T11:30:00+00:00"
    assert fila["situacion"] == "en_curso"


def test_parado_desde_una_pausa_sale_parado_con_la_respuesta():
    estado = lotes_estado("L-1", "pi", parado=True, pausa={
        "tarea": "T1", "quien": "worker", "motivo": "sin cupo", "evento": "pausa_por_cupo",
    })
    eventos = [
        evento("2026-02-01T10:00:00+00:00", "pausa_por_cupo", tarea="T1"),
        evento("2026-02-01T10:01:00+00:00", "respuesta_recibida", respuesta="parar"),
        evento("2026-02-01T10:01:01+00:00", "lote_parado", tarea="T1"),
    ]
    [fila] = calcular_ahora([("parado", estado, eventos)], ["pi"], AHORA)
    assert fila["situacion"] == "parado"
    assert fila["posta"]["que_hacer"].startswith("Paraste el lote.")
    assert fila["posta"]["respuesta"] == {"texto": "Respondiste: Parar el lote",
                                          "hora": "2026-02-01T10:01:00+00:00"}
