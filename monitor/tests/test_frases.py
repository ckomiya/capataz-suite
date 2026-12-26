"""Pruebas de las frases de la historia."""
import re
from pathlib import Path

from monitor.frases import frase, historia
from monitor.pizarra import leer_pizarra

DATOS = Path(__file__).parent / "datos"
DOCUMENTO = (Path(__file__).parent.parent / "docs" / "pizarra.md").read_text(encoding="utf-8")


def eventos_documentados():
    """Nombres de evento de la tabla de registro.jsonl en docs/pizarra.md."""
    seccion = DOCUMENTO.split("## `registro.jsonl`", 1)[1].split("## `cuota.json`", 1)[0]
    nombres = []
    for linea in seccion.splitlines():
        if not linea.startswith("| `"):
            continue
        celda = linea.split("|")[1]
        nombres.extend(re.findall(r"`([^`]+)`", celda))
    return nombres


def test_ejemplos_exactos():
    assert frase({"evento": "tarea_lanzada", "tarea": "T2"}) == "Entregó T2 al worker"
    assert (
        frase({"evento": "revision", "tarea": "T2", "decision": "fallo_pruebas"})
        == "La compuerta rechazó T2: fallaron las pruebas"
    )
    assert (
        frase({"evento": "revision", "tarea": "T2", "decision": "rechazo_compuerta", "motivo": "falta el informe"})
        == "La compuerta rechazó T2: falta el informe"
    )
    assert (
        frase({"evento": "revision", "tarea": "T2", "decision": "aprobado"})
        == "El revisor aprobó T2"
    )
    assert (
        frase({"evento": "revision", "tarea": "T2", "decision": "escalar", "motivo": "no se cumple el criterio"})
        == "El revisor escaló T2: no se cumple el criterio"
    )
    assert (
        frase({"evento": "revision", "tarea": "T2", "decision": "pausa_cupo"})
        == "El revisor se quedó sin cupo en T2"
    )


def test_todos_los_eventos_documentados_tienen_frase_propia():
    nombres = eventos_documentados()
    assert "lote_iniciado" in nombres
    assert "lote_terminado" in nombres
    for nombre in nombres:
        assert frase({"evento": nombre}) != nombre, nombre


def test_evento_desconocido_se_muestra_tal_cual():
    assert frase({"evento": "algo_nuevo"}) == "algo_nuevo"


def test_sin_tarea_ni_motivo_no_aparece_none_ni_cero():
    for nombre in ("tarea_lanzada", "revision", "intento_fallido", "revisor_sin_respuesta", "pausa_por_cupo", "lote_iniciado"):
        texto = frase({"evento": nombre})
        assert "None" not in texto
        assert "0" not in texto
        assert "  " not in texto
    assert frase({"evento": "revision", "decision": "escalar", "motivo": None}) == "El revisor escaló"


def test_evento_sin_nombre():
    assert frase({}) == "evento sin nombre"
    assert frase({"evento": ""}) == "evento sin nombre"
    assert frase({"evento": "   "}) == "evento sin nombre"
    assert frase("no es un evento") == "evento sin nombre"


def test_los_eventos_de_pausa_parada_y_subida_tienen_frases_distintas():
    nombres = [
        "pausa_por_cupo",
        "pausa_sesion_vieja",
        "lote_parado",
        "lote_reanudado_tras_parar",
        "rama_subida",
        "subida_fallida",
        "lote_terminado",
    ]
    frases = [frase({"evento": nombre, "tarea": "T1"}) for nombre in nombres]
    assert len(set(frases)) == len(frases)


def test_los_textos_se_devuelven_tal_cual():
    motivo = "<script>alert(1)</script> & más"
    texto = frase({"evento": "revision", "decision": "escalar", "motivo": motivo})
    assert texto == f"El revisor escaló: {motivo}"


def test_historia_en_vivo_va_de_lo_mas_nuevo_a_lo_mas_viejo():
    p = leer_pizarra(DATOS / "en-vivo-revisor")
    h = historia(p["eventos"])
    assert len(h) == len(p["eventos"])
    assert h[0]["evento"] == "revisor_lanzado"
    assert h[-1]["evento"] == "lote_iniciado"
    for fila in h:
        assert set(fila) == {"hora", "evento", "frase"}
        assert isinstance(fila["frase"], str) and fila["frase"]


def test_historia_vacia():
    assert historia([]) == []


def test_historia_no_reordena_por_hora():
    eventos = [
        {"hora": "2026-02-01T10:00:00+00:00", "evento": "lote_iniciado"},
        {"hora": "2026-02-01T09:00:00+00:00", "evento": "reanudado"},
    ]
    assert [fila["evento"] for fila in historia(eventos)] == ["reanudado", "lote_iniciado"]


def test_historia_hora_invalida_o_ausente_es_none():
    h = historia([{"evento": "reanudado", "hora": "ayer"}, {"evento": "lote_parado"}])
    assert [fila["hora"] for fila in h] == [None, None]


def test_historia_conserva_la_hora_original():
    h = historia([{"evento": "lote_iniciado", "hora": "2026-02-01T10:00:00Z"}])
    assert h == [
        {"hora": "2026-02-01T10:00:00Z", "evento": "lote_iniciado", "frase": "Empezó un lote"}
    ]


def test_frases_de_la_pausa_por_cupo():
    assert frase({"evento": "pregunta_enviada"}) == "El capataz preguntó por Telegram qué hacer"
    assert frase({"evento": "respuesta_recibida", "respuesta": "esperar"}) == "Respondiste: Esperar"
    assert frase({"evento": "pausa_espera"}) == "El lote quedó esperando a que vuelva el cupo"


def test_respuesta_recibida_habla_de_tu():
    assert frase({"evento": "respuesta_recibida", "respuesta": "otro_modelo"}) == "Respondiste: Usar otro modelo"


def test_agente_elegido_habla_de_tu():
    assert frase({"evento": "agente_elegido", "quien": "worker", "agente": "w2"}) == "Elegiste el worker w2"


def test_lote_parado_habla_de_tu():
    assert frase({"evento": "lote_parado"}) == "Mandaste parar el lote"


def test_lote_reanudado_tras_parar_habla_de_tu():
    assert frase({"evento": "lote_reanudado_tras_parar"}) == "Mandaste seguir el lote"
