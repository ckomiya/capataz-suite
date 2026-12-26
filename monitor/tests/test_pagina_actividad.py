"""Pruebas de la actividad del agente en la tarjeta de la posta."""
import re
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


def test_las_filas_de_actividad_estan_en_la_posta_y_empiezan_ocultas():
    texto = leer_pagina()
    for necesario in (
        "Haciendo",
        "posta-haciendo",
        "posta-pasos",
        "actividad",
        '<div id="fila-haciendo" hidden><dt>Haciendo</dt><dd id="posta-haciendo"></dd></div>',
        '<div id="fila-pasos" hidden><dt>Actividad</dt><dd id="posta-pasos"></dd></div>',
    ):
        assert necesario in texto, necesario
    assert texto.index('id="posta-tarea"') < texto.index('id="fila-haciendo"')
    assert texto.index('id="fila-pasos"') < texto.index('id="fila-nombre"')


def test_la_actividad_muestra_accion_archivo_pasos_y_tiempo():
    texto = leer_pagina()
    for necesario in (
        "detalle.actividad",
        "detalle.ahora",
        'haciendo += " " + actividad.archivo',
        '"1 paso" : pasos + " pasos"',
        'SIN_DATOS',
        '" · último hace " + duracion(segundos)',
        'pintarActividad(detalle.actividad, detalle.ahora)',
    ):
        assert necesario in texto, necesario


def test_sin_actividad_o_detenido_las_filas_quedan_ocultas():
    texto = leer_pagina()
    inicio = texto.index("function pintarActividad(")
    bloque = texto[inicio:texto.index("function agregarCelda", inicio)]
    assert "!loteDetenido" in bloque
    assert "filaHaciendo.hidden = !visible" in bloque
    assert "filaPasos.hidden = !visible" in bloque
    detenido = texto[texto.index("function pintarDetenido("):]
    assert 'porId("fila-haciendo").hidden = true' in detenido
    assert 'porId("fila-pasos").hidden = true' in detenido


def test_un_archivo_largo_se_parte_sin_desplazamiento_horizontal():
    texto = leer_pagina()
    assert "#posta-haciendo, #posta-pasos { min-width: 0; overflow-wrap: anywhere; }" in texto


def test_solo_usa_text_content_y_ningun_recurso_externo():
    texto = leer_pagina()
    inicio = texto.index("function pintarActividad(")
    bloque = texto[inicio:texto.index("function agregarCelda", inicio)]
    assert "textContent" in bloque
    for prohibido in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "http://",
        "https://",
        "<link",
        "<img",
        "<script src",
    ):
        assert prohibido not in texto, prohibido
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
