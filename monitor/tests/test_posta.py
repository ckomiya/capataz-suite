"""Pruebas de la posta de un lote."""
from datetime import timedelta
from pathlib import Path

from monitor.pizarra import leer_hora, leer_pizarra
from monitor.posta import UMBRAL_SIN_SENALES, calcular_posta, esta_terminado

DATOS = Path(__file__).parent / "datos"


def cargar(nombre):
    return leer_pizarra(DATOS / nombre)


def ahora_tras(eventos, minutos):
    """Hora fija: la última señal del registro más los minutos pedidos."""
    ultima = next(e["hora"] for e in reversed(eventos) if e.get("hora"))
    return leer_hora(ultima) + timedelta(minutes=minutos)


def en_curso():
    return [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        {"hora": "2026-02-01T10:01:00+00:00", "evento": "tarea_lanzada", "tarea": "T1", "modelo": "m/x"},
    ]


def test_umbral_es_de_cuarenta_minutos():
    assert UMBRAL_SIN_SENALES == timedelta(minutes=40)


def test_esta_terminado():
    assert esta_terminado([]) is False
    assert esta_terminado([{"evento": "lote_iniciado"}]) is False
    assert esta_terminado([{"evento": "lote_terminado"}]) is True


def test_en_vivo_la_posta_es_del_revisor():
    p = cargar("en-vivo-revisor")
    posta = calcular_posta(p["estado"], p["eventos"], ahora_tras(p["eventos"], 1))
    assert posta["de"] == "revisor"
    assert posta["tarea"] == "T2"
    assert posta["modelo"] == "opencode/modelo-b-free"
    assert posta["desde"] == "2026-01-15T15:04:02+00:00"
    assert posta["que_hacer"] is None


def test_pausa_por_cupo_espera_y_no_pide_relanzar():
    p = cargar("pausado-por-cupo")
    posta = calcular_posta(p["estado"], p["eventos"], ahora_tras(p["eventos"], 1))
    assert posta["de"] == "capataz"
    assert posta["tarea"] == "T1"
    assert "OpenCode avisó de un límite de cupo" in posta["que_hacer"]
    assert "No hace falta relanzar" in posta["que_hacer"]
    assert posta["reintento"] == "2026-01-15T21:00:21+00:00"
    assert posta["desde"] == "2026-01-15T15:00:21+00:00"


def test_pausa_por_cupo_muestra_el_modelo_agotado():
    pausa = {"tarea": "T2", "quien": "revisor", "motivo": "sin cupo", "modelo": "opencode/ejemplo-free"}
    posta = calcular_posta({"pausa": pausa}, [], leer_hora("2026-02-01T10:06:00+00:00"))
    assert posta["modelo"] == "opencode/ejemplo-free"


def _pausa_cupo(*despues):
    eventos = [{"hora": "2026-02-01T10:00:00+00:00", "evento": "pausa_por_cupo", "tarea": "T2"}]
    eventos += [{"hora": "2026-02-01T10:00:05+00:00", "evento": nombre} for nombre in despues]
    pausa = {"tarea": "T2", "quien": "revisor", "motivo": "sin cupo", "evento": "pausa_por_cupo",
             "renueva": leer_hora("2026-02-01T11:00:00+00:00").timestamp()}
    return {"pausa": pausa}, eventos


def test_pausa_por_cupo_con_pregunta_abierta_es_de_la_persona():
    estado, eventos = _pausa_cupo("pregunta_enviada")
    posta = calcular_posta(estado, eventos, leer_hora("2026-02-01T10:01:00+00:00"))
    assert posta["de"] == "persona"
    assert "Telegram" in posta["que_hacer"]
    assert posta["reintento"] == "2026-02-01T11:02:00+00:00"


def test_tras_responder_esperar_la_posta_es_del_capataz():
    estado, eventos = _pausa_cupo("pregunta_enviada", "respuesta_recibida", "pausa_espera")
    posta = calcular_posta(estado, eventos, leer_hora("2026-02-01T10:01:00+00:00"))
    assert posta["de"] == "capataz"
    assert posta["reintento"] == "2026-02-01T11:02:00+00:00"


def test_reintento_atrasado_avisa():
    estado, eventos = _pausa_cupo()
    posta = calcular_posta(estado, eventos, leer_hora("2026-02-01T11:30:00+00:00"))
    assert posta["de"] == "persona"
    assert "journalctl" in posta["que_hacer"]


def test_reintento_atrasado_nombra_la_maquina_generica():
    estado, eventos = _pausa_cupo()
    posta = calcular_posta(estado, eventos, leer_hora("2026-02-01T11:30:00+00:00"))
    assert "Raspberry Pi" in posta["que_hacer"]
    assert "PI 5" not in posta["que_hacer"]


def test_terminado_con_escalada_es_de_la_persona():
    p = cargar("terminado-con-escalada")
    posta = calcular_posta(p["estado"], p["eventos"], ahora_tras(p["eventos"], 1))
    assert posta["de"] == "persona"
    assert posta["tarea"] == "T2"
    assert "T2" in posta["que_hacer"]
    assert "Claude Code" in posta["que_hacer"]
    assert posta["desde"] == "2026-01-15T15:07:34+00:00"


def test_formato_viejo_terminado_es_de_nadie():
    p = cargar("formato-viejo")
    posta = calcular_posta(p["estado"], p["eventos"], ahora_tras(p["eventos"], 1))
    assert posta["de"] == "nadie"
    assert posta["tarea"] is None
    assert posta["que_hacer"] is None


def test_parado_sin_pausa_es_de_la_persona():
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        {"hora": "2026-02-01T10:05:00+00:00", "evento": "lote_parado"},
    ]
    posta = calcular_posta({"parado": True}, eventos, leer_hora("2026-02-01T10:06:00+00:00"))
    assert posta["de"] == "persona"
    assert posta["desde"] == "2026-02-01T10:05:00+00:00"
    assert "Escribí /reanudar en Telegram para continuar." in posta["que_hacer"]


def test_pausa_sin_evento_usa_el_ultimo_evento():
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        {"hora": "2026-02-01T10:05:00+00:00", "evento": "otro_cualquiera"},
    ]
    pausa = {"tarea": "T2", "quien": "worker", "motivo": "corte de luz"}
    posta = calcular_posta({"pausa": pausa}, eventos, leer_hora("2026-02-01T10:06:00+00:00"))
    assert posta["de"] == "persona"
    assert posta["tarea"] == "T2"
    assert posta["desde"] == "2026-02-01T10:05:00+00:00"
    assert "corte de luz" in posta["que_hacer"]


def test_sin_senales_justo_antes_del_umbral():
    eventos = en_curso()
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:40:00+00:00"))
    assert posta["sin_senales"] is False


def test_sin_senales_en_el_limite_exacto_es_falso():
    eventos = en_curso()
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:41:00+00:00"))
    assert posta["sin_senales"] is False


def test_sin_senales_pasado_el_umbral_conserva_la_posta():
    eventos = en_curso()
    antes = calcular_posta({}, eventos, leer_hora("2026-02-01T10:40:00+00:00"))
    despues = calcular_posta({}, eventos, leer_hora("2026-02-01T10:42:00+00:00"))
    assert antes["sin_senales"] is False
    assert despues["sin_senales"] is True
    assert despues["de"] == antes["de"] == "worker"
    assert despues["tarea"] == antes["tarea"] == "T1"


def test_lote_terminado_nunca_es_sin_senales():
    p = cargar("formato-viejo")
    ahora = ahora_tras(p["eventos"], 24 * 60)
    assert calcular_posta(p["estado"], p["eventos"], ahora)["sin_senales"] is False


def test_evento_desconocido_al_final_no_cambia_la_posta():
    p = cargar("en-vivo-revisor")
    eventos = p["eventos"] + [{"hora": "2026-01-15T15:10:00+00:00", "evento": "evento_nuevo"}]
    antes = calcular_posta(p["estado"], p["eventos"], leer_hora("2026-01-15T15:05:00+00:00"))
    despues = calcular_posta(p["estado"], eventos, leer_hora("2026-01-15T15:05:00+00:00"))
    assert despues["de"] == antes["de"] == "revisor"
    assert despues["tarea"] == "T2"
    assert despues["ultima_senal"] == "2026-01-15T15:10:00+00:00"


def test_rama_subida_tras_lote_terminado_sigue_nadie():
    p = cargar("formato-viejo")
    eventos = p["eventos"] + [
        {"hora": "2026-01-15T15:10:00+00:00", "evento": "rama_subida", "rama": "lote-L-000"}
    ]
    posta = calcular_posta(p["estado"], eventos, leer_hora("2026-01-15T15:11:00+00:00"))
    assert posta["de"] == "nadie"
    assert posta["desde"] == "2026-01-15T15:02:32+00:00"


def test_registro_vacio_es_capataz_sin_datos():
    posta = calcular_posta({}, [], leer_hora("2026-02-01T10:00:00+00:00"))
    assert posta == {
        "de": "capataz",
        "tarea": None,
        "desde": None,
        "modelo": None,
        "que_hacer": None,
        "reintento": None,
        "sin_senales": False,
        "ultima_senal": None,
    }


def test_sesion_worker_deja_la_posta_al_worker():
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "tarea_lanzada", "tarea": "T3", "modelo": "m/a"},
        {"hora": "2026-02-01T10:00:05+00:00", "evento": "sesion_worker", "tarea": "T3"},
    ]
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:01:00+00:00"))
    assert posta["de"] == "worker"
    assert posta["tarea"] == "T3"
    assert posta["modelo"] == "m/a"
    assert posta["desde"] == "2026-02-01T10:00:00+00:00"


def test_compuerta_en_curso():
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "tarea_lanzada", "tarea": "T1", "modelo": "m/a"},
        {"hora": "2026-02-01T10:05:00+00:00", "evento": "compuerta_iniciada", "tarea": "T1"},
    ]
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:06:00+00:00"))
    assert posta["de"] == "compuerta"
    assert posta["tarea"] == "T1"
    assert posta["modelo"] is None
    assert posta["desde"] == "2026-02-01T10:05:00+00:00"


def test_worker_termino_devuelve_la_posta_al_capataz():
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "revisor_lanzado", "tarea": "T1", "modelo": "m/b"},
        {"hora": "2026-02-01T10:05:00+00:00", "evento": "worker_termino", "tarea": "T1"},
    ]
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:06:00+00:00"))
    assert posta["de"] == "capataz"
    assert posta["tarea"] == "T1"
    assert posta["modelo"] is None
    assert posta["desde"] == "2026-02-01T10:05:00+00:00"


def test_eventos_sin_hora_no_rompen():
    eventos = [{"evento": "tarea_lanzada", "tarea": "T1"}, {"evento": "cosa_rara"}]
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:00:00+00:00"))
    assert posta["de"] == "worker"
    assert posta["desde"] is None
    assert posta["ultima_senal"] is None
    assert posta["sin_senales"] is False


def test_estado_sin_tareas_no_rompe():
    eventos = [{"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_terminado", "estados": {}}]
    posta = calcular_posta({}, eventos, leer_hora("2026-02-01T10:01:00+00:00"))
    assert posta["de"] == "nadie"
    assert posta["que_hacer"] is None


def test_pausa_parado_y_terminado_con_pendientes_son_de_persona():
    pausa = {"tarea": "T1", "quien": "worker", "motivo": "sin cupo"}
    de_pausa = calcular_posta({"pausa": pausa}, [], leer_hora("2026-02-01T10:00:00+00:00"))
    eventos_parado = [{"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_parado"}]
    de_parado = calcular_posta({"parado": True}, eventos_parado, leer_hora("2026-02-01T10:01:00+00:00"))
    eventos_terminado = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_terminado"},
    ]
    estado_terminado = {"tareas": [{"id": "T1", "estado": "escalada"}]}
    de_terminado = calcular_posta(estado_terminado, eventos_terminado, leer_hora("2026-02-01T10:01:00+00:00"))
    assert de_pausa["de"] == "persona"
    assert de_parado["de"] == "persona"
    assert de_terminado["de"] == "persona"
