"""Un lote terminado se ve como «Terminado», no como «la posta la tiene… nadie»."""
from pathlib import Path

import monitor

TEXTO = (Path(monitor.__file__).parent / "pagina.html").read_text(encoding="utf-8")


def test_la_pagina_dice_como_acabo_el_lote():
    assert "pintarFinal(detalle.resultado);" in TEXTO
    assert '"✓ Terminado"' in TEXTO and '"Terminado con pendientes"' in TEXTO
    assert 'final ? "Lote" : "La posta la tiene…"' in TEXTO
