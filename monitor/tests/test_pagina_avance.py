"""Pruebas de la franja «Avance» de la página."""
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


def test_la_franja_va_en_la_tarjeta_de_la_posta():
    texto = leer_pagina()
    posicion = texto.index('id="avance-tareas"')
    assert texto.index('id="posta-de"') < posicion < texto.index('id="posta-proyecto"')
    assert "Avance: sin datos" in texto


def test_cubre_los_estados_de_la_pizarra():
    texto = leer_pagina()
    bloque = texto[texto.index("var ESTADOS_AVANCE"):texto.index("function pintarPosta")]
    for estado in ("pendiente", "en_curso", "aprobada_sin_integrar", "aprobada", "escalada", "bloqueada"):
        assert estado + ": [" in bloque, estado
    assert "hasOwnProperty" in bloque


def test_la_franja_se_pinta_con_las_tareas_del_detalle():
    texto = leer_pagina()
    assert "pintarAvance(detalle.tareas, loteDetenido)" in texto
    assert '"Avance: " + aprobadas + " de " + lista.length' in texto
