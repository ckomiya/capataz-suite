"""Pruebas de la tarjeta «Rendimiento» de la página."""
import re
from html.parser import HTMLParser
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


class _Anidamiento(HTMLParser):
    """Guarda, para cada id, los ids de los elementos que lo contienen."""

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
            self.padres[identificador] = [
                padre for _, padre in self.pila if padre
            ]
        self.pila.append((tag, identificador))

    def handle_endtag(self, tag):
        while self.pila:
            actual, _ = self.pila.pop()
            if actual == tag:
                break


def encabezados(texto, id_cuerpo):
    inicio = texto.index('<tbody id="%s">' % id_cuerpo)
    tabla = texto[texto.rindex("<table>", 0, inicio):texto.index("</table>", inicio)]
    return re.findall(r"<th>(.*?)</th>", tabla)


def test_la_tarjeta_rendimiento_tiene_textos_y_columnas():
    texto = leer_pagina()
    for necesario in (
        "<h2>Rendimiento</h2>",
        "Como worker",
        "Como revisor",
        "Aprobadas a la primera",
        "Sin respuesta",
        "Sin cupo",
        "Sumado de ",
        "lotes guardados",
        "/api/rendimiento",
    ):
        assert necesario in texto, necesario
    assert encabezados(texto, "tabla-rendimiento-worker") == [
        "Modelo",
        "Usos",
        "Tareas",
        "Aprobadas a la primera",
        "Aprobadas",
        "Sin respuesta",
        "Sin cupo",
        "Tiempo medio",
        "Tokens (entrada / salida)",
    ]
    assert encabezados(texto, "tabla-rendimiento-revisor") == [
        "Modelo",
        "Usos",
        "Tareas",
        "Aprobó",
        "Pidió revisar",
        "Sin respuesta",
        "Sin cupo",
        "Tiempo medio",
        "Tokens (entrada / salida)",
    ]


def test_rendimiento_va_fuera_de_detalle_lote():
    analizador = _Anidamiento()
    analizador.feed(leer_pagina())
    assert analizador.padres["tabla-tareas"] == ["detalle-lote"]
    assert analizador.padres["rendimiento"] == []
    assert "detalle-lote" not in analizador.padres["rendimiento"]


def test_las_dos_tablas_van_en_envoltura_y_con_subtitulos():
    texto = leer_pagina()
    inicio = texto.index('<section id="rendimiento"')
    seccion = texto[inicio:texto.index("</section>", inicio)]
    assert seccion.count('class="tabla-envoltura"') == 2
    assert seccion.count("<table>") == 2
    assert seccion.index("Como worker") < seccion.index("Como revisor")
    assert ".tabla-envoltura { overflow-x: auto; max-width: 100%; }" in texto
    assert "#rendimiento { min-width: 0; }" in texto


def test_el_modelo_se_muestra_sin_proveedor_ni_free_y_con_agentes():
    texto = leer_pagina()
    for necesario in (
        "function modeloRendimiento(",
        "-free",
        ":free",
        'valor.split("/")',
        "rendimiento-modelo",
        "rendimiento-agentes suave",
        'nombres.join(", ")',
        "function aLaPrimera(",
        'return datos.a_la_primera + " de " + datos.tareas;',
    ):
        assert necesario in texto, necesario


def test_los_datos_faltantes_son_sin_datos_y_los_ceros_son_cero():
    texto = leer_pagina()
    assert "function numero(valor)" in texto
    assert "if (!esNumero(valor)) return SIN_DATOS;" in texto
    assert "filaSimple(9, SIN_DATOS)" in texto
    assert 'return numero(tokens.entrada) + " / " + numero(tokens.salida);' in texto
    assert "duracion(datos.segundos_medio)" in texto


def test_rendimiento_usa_solo_text_content_sin_html_peligroso_ni_recursos():
    texto = leer_pagina()
    for prohibido in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
        "http://",
        "https://",
        "<link",
        "<img",
        "<script src",
    ):
        assert prohibido not in texto, prohibido
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
    assert "textContent" in texto
    assert "createTextNode" in texto or "textContent" in texto


def test_rendimiento_se_consulta_en_el_ciclo_y_conserva_lo_mostrado():
    texto = leer_pagina()
    assert 'traerJson("/api/rendimiento")' in texto
    assert "pintarRendimiento(rendimiento)" in texto
    assert re.search(r"setInterval\(ciclo, 5000\)", texto)
    inicio = texto.index("async function ciclo()")
    bloque = texto[inicio:texto.index("var CLAVE_TEMA", inicio)]
    patron = re.compile(
        r'try\s*\{\s*var rendimiento = await traerJson\("/api/rendimiento"\);\s*'
        r"pintarRendimiento\(rendimiento\);\s*\}\s*catch \(error\) \{\s*"
        r"fallo = true;\s*\}",
        re.S,
    )
    assert patron.search(bloque)
