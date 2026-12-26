"""Pruebas de los agentes «a pedido» en la página."""
import re
from pathlib import Path

import monitor

PAGINA = Path(monitor.__file__).parent / "pagina.html"
PROHIBIDOS = (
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
)


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


def entre(texto, inicio, fin):
    posicion = texto.index(inicio)
    return texto[posicion:texto.index(fin, posicion)]


def funcion(texto, nombre, siguiente):
    return entre(texto, "function " + nombre + "(", "function " + siguiente + "(")


def test_relevos_situacion_pedido_muestra_marca_suave():
    texto = leer_pagina()
    assert 'pedido: "a pedido"' in texto
    assert 'pedido: "relevo-pedido"' in texto
    bloque = funcion(texto, "filaRelevo", "bloqueRelevo")
    assert 'situacion === "pedido"' in bloque
    assert "MARCAS_RELEVO[situacion]" in bloque
    assert "CLASES_RELEVO[situacion]" in bloque
    assert ".relevo-pedido { color: var(--suave); }" in texto
    assert "relevo-marca suave" in bloque


def test_pagina_usa_texto_seguro_sin_recursos_externos_y_cabe_en_390():
    texto = leer_pagina()
    for necesario in ("a pedido", "textContent"):
        assert necesario in texto, necesario
    for prohibido in PROHIBIDOS:
        assert prohibido not in texto, prohibido
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
    assert texto.count("<script") == 1
    assert texto.count("<style") == 1
    assert 'name="viewport"' in texto
    assert ".tabla-envoltura { overflow-x: auto" in texto
    assert "@media (max-width: 640px)" in texto
    assert "min-width: 0" in texto
