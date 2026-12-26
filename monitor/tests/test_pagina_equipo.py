"""Pruebas del agente en uso y de la seguridad de la página."""
import http.client
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import monitor
from monitor.servidor import crear_servidor

PAGINA = Path(monitor.__file__).parent / "pagina.html"


def leer_pagina():
    return PAGINA.read_text(encoding="utf-8")


def test_ya_no_esta_la_seccion_de_equipo_configurado():
    texto = leer_pagina()
    for quitado in ("Equipo configurado", "equipo-configurado", "lista-equipos", "/api/equipos"):
        assert quitado not in texto, quitado


def test_la_tabla_de_agentes_tiene_la_columna_en_uso():
    texto = leer_pagina()
    inicio = texto.index('<tbody id="tabla-agentes">')
    tabla = texto[texto.rindex("<table>", 0, inicio):texto.index("</table>", inicio)]
    assert "En uso" in re.findall(r"<th>(.*?)</th>", tabla)


def test_sin_html_peligroso_recursos_externos_ni_atributos_de_evento():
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
    ):
        assert prohibido not in texto, prohibido
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None
    assert texto.count("<script") == 1
    assert texto.count("<style") == 1


def test_el_servidor_sirve_exactamente_la_pagina(tmp_path):
    ahora = lambda: datetime(2026, 1, 15, 15, 41, tzinfo=timezone.utc)
    servidor = crear_servidor(tmp_path, puerto=0, ahora=ahora)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        direccion, puerto = servidor.server_address[:2]
        conexion = http.client.HTTPConnection(direccion, puerto, timeout=5)
        conexion.request("GET", "/", headers={"Host": "127.0.0.1"})
        respuesta = conexion.getresponse()
        cuerpo = respuesta.read()
        conexion.close()
        assert respuesta.status == 200
        assert cuerpo == PAGINA.read_bytes()
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)
