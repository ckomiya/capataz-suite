"""Pruebas de los relevos en el detalle del lote y en las frases."""
import json
from pathlib import Path

from monitor.frases import frase
from monitor.lotes import detalle_lote
from monitor.pizarra import leer_hora

AHORA = leer_hora("2026-02-01T10:06:00+00:00")
DOCUMENTO = (Path(__file__).parent.parent / "docs" / "pizarra.md").read_text(encoding="utf-8")


def crear_lote(raiz, estado, eventos=()):
    carpeta = raiz / "lote"
    carpeta.mkdir()
    (carpeta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    (carpeta / "registro.jsonl").write_text(
        "".join(json.dumps(evento) + "\n" for evento in eventos),
        encoding="utf-8",
    )
    return carpeta


def evento_cambio(quien="worker", de="w1", a="w2", motivo="sin cupo", tarea="T1"):
    return {
        "hora": "2026-02-01T10:05:00+00:00",
        "evento": "agente_cambiado",
        "quien": quien,
        "de": de,
        "a": a,
        "motivo": motivo,
        "tarea": tarea,
    }


def test_detalle_con_cambio_trae_equipos_y_cambio(tmp_path):
    estado = {
        "agentes": [
            {"rol": "worker", "nombre": "w1", "modelo": "m1"},
            {"rol": "worker", "nombre": "w2", "modelo": "m2"},
        ],
        "agente_worker": "w2",
    }
    crear_lote(tmp_path, estado, [evento_cambio()])
    detalle = detalle_lote(tmp_path, "lote", AHORA)
    assert detalle["relevos"]["equipos"] == [
        {
            "rol": "worker",
            "grupo": 1,
            "agentes": [
                {
                    "nombre": "w1",
                    "alias": None,
                    "herramienta": None,
                    "modelo": "m1",
                    "situacion": "fuera",
                    "desde": "2026-02-01T10:05:00+00:00",
                    "motivo": "sin cupo",
                },
                {
                    "nombre": "w2",
                    "alias": None,
                    "herramienta": None,
                    "modelo": "m2",
                    "situacion": "en_uso",
                    "desde": "2026-02-01T10:05:00+00:00",
                    "motivo": None,
                },
            ],
        }
    ]
    assert detalle["relevos"]["cambio"] == {
        "rol": "worker",
        "de": "w1",
        "a": "w2",
        "hora": "2026-02-01T10:05:00+00:00",
        "motivo": "sin cupo",
    }


def test_detalle_sin_agentes_trae_relevos_vacios(tmp_path):
    crear_lote(tmp_path, {"lote": "L-1"})
    detalle = detalle_lote(tmp_path, "lote", AHORA)
    assert detalle["relevos"] == {"equipos": [], "cambio": None}


def test_frase_completa_de_worker_y_revisor():
    assert (
        frase(evento_cambio())
        == "El worker cambió de w1 a w2: sin cupo"
    )
    assert (
        frase(evento_cambio(quien="revisor", de="r1", a="r2", motivo="agotado"))
        == "El revisor cambió de r1 a r2: agotado"
    )


def test_frase_sin_motivo_no_lleva_dos_puntos():
    assert (
        frase(evento_cambio(motivo=None))
        == "El worker cambió de w1 a w2"
    )
    assert (
        frase(evento_cambio(quien="revisor", de="r1", a="r2", motivo=" "))
        == "El revisor cambió de r1 a r2"
    )


def test_frase_sin_de_o_sin_a_dice_cambio_de_agente():
    assert frase(evento_cambio(de=None, a="w2", motivo="sin cupo")) == (
        "El worker cambió de agente: sin cupo"
    )
    assert frase(evento_cambio(quien="revisor", de="r1", a=None, motivo=None)) == (
        "El revisor cambió de agente"
    )


def test_agente_cambiado_figura_en_la_documentacion():
    assert "| `agente_cambiado` | `quien`, `de`, `a`, `motivo`, `tarea` |" in DOCUMENTO
