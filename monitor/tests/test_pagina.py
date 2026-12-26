"""Pruebas de la página del monitor."""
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


def test_no_tiene_recursos_externos():
    texto = leer_pagina()
    for prohibido in ("http://", "https://", "//cdn", "<link", "<img", "<script src", "@import"):
        assert prohibido not in texto, prohibido


def test_no_usa_html_peligroso_ni_eval():
    texto = leer_pagina()
    for prohibido in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
    ):
        assert prohibido not in texto, prohibido


def test_no_tiene_atributos_de_evento():
    texto = leer_pagina()
    assert re.search(r"\son[a-z]+\s*=", texto, re.IGNORECASE) is None


def test_tiene_text_content_y_actualizacion_cada_cinco_segundos():
    texto = leer_pagina()
    assert "textContent" in texto
    assert re.search(r"set(?:Interval|Timeout)\([^)]*\b5000\b", texto)


def test_tiene_viewport_y_tema_claro_y_oscuro():
    texto = leer_pagina()
    assert 'name="viewport"' in texto
    assert "prefers-color-scheme: dark" in texto


def test_tiene_los_textos_de_datos_faltantes_y_la_ruta_del_api():
    texto = leer_pagina()
    for necesario in ("sin datos", "estimado", "incompleto", "sin señales", "/api/lotes"):
        assert necesario in texto, necesario


def test_un_solo_script_y_un_solo_style_en_linea():
    texto = leer_pagina()
    assert texto.count("<script") == 1
    assert texto.count("</script>") == 1
    assert texto.count("<style") == 1
    assert texto.count("</style>") == 1
    assert re.search(r"<script(?![^>]*\bsrc=)", texto)


def test_usa_rutas_relativas_y_codifica_el_nombre():
    texto = leer_pagina()
    assert '"/api/lotes"' in texto
    assert '"/api/lotes/" + encodeURIComponent' in texto


def test_no_recarga_la_pagina():
    texto = leer_pagina()
    assert "location.reload" not in texto
    assert "location.href" not in texto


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
        assert respuesta.getheader("Content-Type") == "text/html; charset=utf-8"
        assert cuerpo == PAGINA.read_bytes()
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join(5)


def test_nombres_posta_usa_persona_con_texto_tu_y_ningun_nombre_propio():
    texto = leer_pagina()
    assert 'persona: "Tú"' in texto
    assert "fulano" not in texto.lower()


def test_nombres_de_maquina_son_genericos():
    texto = leer_pagina()
    assert 'pi: "Raspberry Pi"' in texto
    assert 'laptop: "Laptop"' in texto
    assert "PI 5" not in texto


def test_textos_del_monitor_y_pizarra_sin_nombre_propio():
    raiz = PAGINA.parent.parent
    for ruta in list(PAGINA.parent.glob("*")) + [raiz / "docs" / "pizarra.md"]:
        if ruta.is_file():
            assert "fulano" not in ruta.read_text(encoding="utf-8").lower(), ruta.name
