"""Pruebas del selector de tema (Auto, Claro y Oscuro) de la página."""
import re
from html.parser import HTMLParser
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


class _Botones(HTMLParser):
    def __init__(self):
        super().__init__()
        self.botones = []

    def handle_starttag(self, tag, attrs):
        if tag != "button":
            return
        datos = dict(attrs)
        opcion = datos.get("data-opcion-tema")
        if opcion is not None:
            self.botones.append((opcion, datos.get("aria-pressed")))


def test_la_cabecera_tiene_los_tres_botones_con_auto_pulsado_por_defecto():
    texto = leer_pagina()
    cabecera = texto[texto.index("<header"):texto.index("</header>")]
    analizador = _Botones()
    analizador.feed(cabecera)
    assert analizador.botones == [
        ("auto", "true"),
        ("claro", "false"),
        ("oscuro", "false"),
    ]
    for etiqueta in (">Auto<", ">Claro<", ">Oscuro<"):
        assert etiqueta in cabecera, etiqueta


def test_los_colores_oscuros_respetan_data_tema_y_claro_nunca_es_oscuro():
    texto = leer_pagina()
    assert 'data-tema="oscuro"' in texto
    assert ':root:not([data-tema="claro"])' in texto
    media = texto.index("@media (prefers-color-scheme: dark)")
    bloque = texto[media:texto.index("}", texto.index("--principal-revisor", media)) + 1]
    assert ':root:not([data-tema="claro"])' in bloque
    assert "--fondo: #15151a" in bloque
    antes = texto[:media]
    assert ':root[data-tema="oscuro"]' in antes
    assert "prefers-color-scheme: dark" in texto


def test_la_eleccion_se_guarda_y_se_lee_con_localstorage_protegido():
    texto = leer_pagina()
    assert "localStorage" in texto
    assert "data-tema" in texto
    assert "TEMAS.indexOf(valor) >= 0 ? valor : \"auto\"" in texto
    assert re.search(r'try\s*\{[^}]*localStorage\.getItem', texto, re.S)
    assert re.search(r'try\s*\{[^}]*localStorage\.setItem', texto, re.S)
    assert "addEventListener(\"click\"" in texto
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
    assert "document.documentElement.removeAttribute(\"data-tema\")" in texto
