"""Pruebas de la tarjeta «Ahora» de la página."""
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


def test_la_tarjeta_ahora_va_antes_del_detalle_y_fuera_de_el():
    texto = leer_pagina()
    assert texto.index('<section id="ahora"') < texto.index('<div id="detalle-lote"')
    analizador = _Anidamiento()
    analizador.feed(texto)
    assert "detalle-lote" not in analizador.padres["ahora"]
    assert "aviso-ilegible" not in analizador.padres["ahora"]
    assert "ahora" not in analizador.padres["detalle-lote"]
    assert "<h2>Ahora</h2>" in texto
    assert "/api/ahora" in texto


def test_muestra_los_estados_de_cada_maquina():
    texto = leer_pagina()
    for necesario in (
        "La posta: ",
        "Espera turno del revisor (",
        "En pausa (",
        '"Parado"',
        '"Libre"',
        "Último: ",
        "sin señales",
        "Avance ",
        "nombrePosta(posta.de)",
        "tiempoDesdeSenal(fila.ultima_senal)",
    ):
        assert necesario in texto, necesario


def test_un_bloque_con_lote_es_boton_y_elige_el_lote():
    texto = leer_pagina()
    for necesario in (
        'document.createElement(carpeta ? "button" : "div")',
        'bloque.type = "button"',
        'bloque.addEventListener("click"',
        "seleccionarLote(carpeta)",
        "selector.value = carpeta",
        'traerJson("/api/lotes/" + encodeURIComponent(carpeta))',
        "pintarDetalle(detalle)",
    ):
        assert necesario in texto, necesario


def test_los_datos_faltantes_se_muestran_como_sin_datos():
    texto = leer_pagina()
    assert 'texto(fila.proyecto) + " · " + texto(fila.lote)' in texto
    assert '"Avance " + numero(fila.aprobadas) + " de " + numero(fila.total)' in texto
    assert 'if (!segundos' not in texto
    assert 'return "hace " + SIN_DATOS;' in texto
    assert '"hace " + duracion(segundos)' in texto
    inicio = texto.index("function pintarAhora(")
    bloque = texto[inicio:texto.index("function pintarAvisoRelevos", inicio)]
    assert "SIN_DATOS" in bloque
    assert "textContent" in bloque


def test_se_consulta_en_el_ciclo_y_conserva_lo_mostrado_si_falla():
    texto = leer_pagina()
    assert re.search(r"setInterval\(ciclo, 5000\)", texto)
    inicio = texto.index("async function ciclo()")
    bloque = texto[inicio:texto.index("var CLAVE_TEMA", inicio)]
    patron = re.compile(
        r'try\s*\{\s*var ahoraDatos = await traerJson\("/api/ahora"\);\s*'
        r"pintarAhora\(ahoraDatos\);\s*\}\s*catch \(error\) \{\s*"
        r"fallo = true;\s*\}",
        re.S,
    )
    assert patron.search(bloque)
    assert "pintarAhora(" in texto


def test_es_responsive_y_no_usa_html_peligroso_ni_recursos_externos():
    texto = leer_pagina()
    assert "#ahora { min-width: 0; }" in texto
    assert "grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr));" in texto
    assert "#ahora .ahora-maquinas { grid-template-columns: minmax(0, 1fr); }" in texto
    assert "overflow-wrap: anywhere;" in texto
    for prohibido in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "http://",
        "https://",
    ):
        assert prohibido not in texto, prohibido
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
