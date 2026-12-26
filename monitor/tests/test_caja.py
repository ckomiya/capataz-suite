"""El monitor dice cuándo las pruebas corren (o corrieron) encerradas en la caja."""
from datetime import datetime, timezone
from pathlib import Path

import pytest

import monitor
from monitor.frases import historia
from monitor.posta import calcular_posta

AHORA = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _evento(nombre, **datos):
    return {"evento": nombre, "tarea": "T1", "ts": "2026-01-01T00:00:00+00:00", **datos}


def test_posta_en_la_compuerta_con_caja():
    posta = calcular_posta({}, [_evento("compuerta_iniciada", caja=True)], AHORA)
    assert posta["de"] == "compuerta" and posta["caja"] is True


def test_sin_el_dato_no_se_supone_la_caja():
    assert "caja" not in calcular_posta({}, [_evento("compuerta_iniciada")], AHORA)
    assert "caja" not in historia([_evento("revision", decision="aprobado")])[0]["frase"]


@pytest.mark.parametrize("decision, final", [("aprobado", "pruebas pasadas en la caja"),
                                             ("fallo_pruebas", "pruebas corridas en la caja")])
def test_historial_dice_que_fue_en_la_caja(decision, final):
    assert final in historia([_evento("revision", decision=decision, en_caja=True)])[0]["frase"]


def test_la_pagina_lo_muestra():
    texto = (Path(monitor.__file__).parent / "pagina.html").read_text(encoding="utf-8")
    assert "probando en la caja" in texto
