"""Pruebas de la página cuando un lote lleva mucho sin señales."""
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


def test_sin_senales_no_le_da_la_posta_a_nadie():
    texto = leer_pagina()
    assert "loteDetenido = posta.sin_senales === true" in texto
    assert "if (loteDetenido) pintarDetenido();" in texto
    assert '"Parece detenido"' in texto
    assert "relanzá el lote con el mismo comando" in texto


def test_la_franja_y_los_relevos_tampoco_muestran_a_nadie_trabajando():
    texto = leer_pagina()
    assert 'detenido && estado === "en_curso"' in texto
    assert '"sin actividad"' in texto
    assert '"Último en uso"' in texto
