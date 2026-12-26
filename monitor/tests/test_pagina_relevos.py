"""Pruebas de la tarjeta «Relevos» de la página."""
import re
from html.parser import HTMLParser
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


class _Anidamiento(HTMLParser):
    """Guarda, para cada id, los elementos que lo contienen."""

    VACIOS = {"meta", "link", "br", "hr", "img", "input"}

    def __init__(self):
        super().__init__()
        self.pila = []
        self.padres = {}

    def handle_starttag(self, tag, attrs):
        if tag in self.VACIOS:
            return
        identificador = dict(attrs).get("id")
        if identificador:
            self.padres[identificador] = [nombre for nombre, _ in self.pila]
        self.pila.append((tag, identificador))

    def handle_endtag(self, tag):
        while self.pila:
            actual, _ = self.pila.pop()
            if actual == tag:
                break


def test_la_tarjeta_relevos_tiene_sus_textos():
    texto = leer_pagina()
    for necesario in ("<h2>Relevos</h2>", "En uso", "Sigue", "Fuera", "En espera", "Ver todos los datos"):
        assert necesario in texto, necesario


def test_relevos_va_antes_de_agentes_y_la_tabla_queda_en_un_details():
    texto = leer_pagina()
    assert texto.index("<h2>Relevos</h2>") < texto.index("<h2>Agentes</h2>")
    analizador = _Anidamiento()
    analizador.feed(texto)
    assert "details" in analizador.padres["tabla-agentes"]
    inicio = texto.index("<details>", texto.index("<h2>Agentes</h2>"))
    fin = texto.index("</details>", inicio)
    bloque = texto[inicio:fin]
    assert "<summary>Ver todos los datos</summary>" in bloque
    assert 'id="tabla-agentes"' in bloque
    assert "<details open" not in bloque


def test_el_aviso_de_cambio_usa_el_modelo_y_los_minutos():
    texto = leer_pagina()
    for necesario in ("El revisor", "El worker", "cambió:", "→", "hace ", "min"):
        assert necesario in texto, necesario
    assert "relevos.cambio" in texto
    assert "relevos.equipos" in texto


def test_los_relevos_usan_text_content_y_los_campos_del_detalle():
    texto = leer_pagina()
    for necesario in (
        "detalle.relevos",
        "relevo-en_uso",
        "relevo-sigue",
        "relevo-fuera",
        "(Kilo)",
        "(OpenRouter)",
        "-free",
        ":free",
        "grupo ",
    ):
        assert necesario in texto, necesario
    assert "relevos.innerHTML" not in texto


def test_la_tarjeta_relevos_no_usa_html_peligroso_ni_recursos_externos():
    texto = leer_pagina()
    for prohibido in (
        "http://",
        "https://",
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
        "<link",
        "<img",
        "<script src",
    ):
        assert prohibido not in texto, prohibido
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
