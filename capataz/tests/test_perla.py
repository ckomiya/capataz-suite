"""PERLA: lo que sale de la Pi hacia la página pública. Datos inventados."""
import json

import pytest

from capataz import perla

SECRETO = "dato-inventado-secreto"


def agente(id="w1", estado="programando", **extra):
    return {"id": id, "estado": estado, "nombre": "UNO", "maquina": SECRETO, "modelo": "proveedor/" + SECRETO,
            "proyecto": "tienda-demo", "lote": SECRETO, "tarea": SECRETO, "titulo": SECRETO, "desde": SECRETO,
            "reintento": SECRETO, "aviso": SECRETO, **extra}


def oficina(*agentes):
    return {"v": 1, "agentes": list(agentes), "aprobadas_hoy": 3, "hora": "x"}


def test_solo_sale_lo_permitido():
    r = perla.resumir(oficina(agente()), {}, 0)
    assert SECRETO not in json.dumps(r) and "tienda" not in json.dumps(r)
    assert r == {"v": 1, "agentes": [{"id": "w1", "estado": "programando", "nombre": "UNO",
                                      "programa": "opencode", "proyecto": 1}]}


def test_nombres_raros_ids_y_estados_desconocidos_se_descartan():
    for nombre in ("A", "A" * 15, "UNO DOS", "10.0.0.1", "a/b", "PI2", None, 5):
        assert "nombre" not in perla.resumir(oficina(agente(nombre=nombre)), {}, 0)["agentes"][0]
    assert perla.resumir(oficina(agente(id=SECRETO), agente(estado=SECRETO), None), {}, 0)["agentes"] == []


def test_programa_segun_el_proveedor_y_nunca_en_capataz_ni_analista():
    def programa(id, modelo):
        return perla.resumir(oficina(agente(id=id, modelo=modelo)), {}, 0)["agentes"][0].get("programa")

    assert [programa("w1", "kilo/x/y"), programa("r1", "claude/x"), programa("w2", "openrouter/x")] == ["kilo", "claude", "opencode"]
    assert programa("w1", None) is None and programa("capataz", "kilo/x") is None


def test_quien_esta_libre_no_lleva_proyecto():
    assert "proyecto" not in perla.resumir(oficina(agente(estado="libre")), {}, 0)["agentes"][0]


def test_cada_proyecto_conserva_su_numero_y_el_mas_viejo_cede_el_suyo():
    proyectos = {}
    assert [perla.numero_de(proyectos, f"p{i}", i) for i in range(6)] == [1, 2, 3, 4, 5, 6]
    assert perla.numero_de(proyectos, "p0", 10) == 1
    assert perla.numero_de(proyectos, "nuevo", 11) == 2
    assert "p1" not in proyectos


def test_respuesta_que_no_sirve():
    for dato in (None, [], {}, {"v": 2, "agentes": []}, {"v": 1}):
        assert perla.resumir(dato, {}, 0) is None


def test_ritmo_de_envio():
    a, b = {"x": 1}, {"x": 2}
    assert perla.toca_enviar(a, None, 0)
    assert not perla.toca_enviar(b, a, perla.ENTRE_CAMBIOS - 1) and perla.toca_enviar(b, a, perla.ENTRE_CAMBIOS)
    assert not perla.toca_enviar(a, a, perla.LATIDO - 1) and perla.toca_enviar(a, a, perla.LATIDO)
    assert 86400 / perla.ENTRE_CAMBIOS <= 1000


def emisor(tmp_path, respuestas, mandar, horas):
    horas = iter(horas)

    def leer(_):
        r = respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    return perla.Emisor("m", "d", "clave", tmp_path, leer=leer, mandar=mandar, reloj=lambda: next(horas))


def test_sin_monitor_no_se_envia_y_el_error_no_muestra_contenido(tmp_path, capsys):
    enviados = []
    e = emisor(tmp_path, [OSError(SECRETO), oficina(agente())], lambda *a: enviados.append(a), [1000, 1020])
    e.paso()
    assert enviados == []
    e.paso()
    assert len(enviados) == 1
    salida = capsys.readouterr().err
    assert "OSError" in salida and SECRETO not in salida and "clave" not in salida


def test_un_envio_fallido_no_se_reintenta_enseguida(tmp_path):
    intentos = []

    def mandar(*a):
        intentos.append(a)
        raise OSError

    e = emisor(tmp_path, [oficina(agente())] * 3, mandar, [1000, 1020, 1000 + perla.LATIDO])
    for _ in range(3):
        e.paso()
    assert len(intentos) == 1 + 1


def test_no_dice_restablecido_hasta_que_un_envio_sale(tmp_path, capsys):
    fallar = [True, False]

    def mandar(*a):
        if fallar.pop(0):
            raise OSError

    e = emisor(tmp_path, [oficina(agente())] * 3, mandar, [1000, 1020, 1000 + perla.LATIDO])
    e.paso()
    e.paso()
    assert "restablecido" not in capsys.readouterr().err
    e.paso()
    assert "restablecido" in capsys.readouterr().err


def test_recuerda_los_numeros_entre_arranques(tmp_path):
    emisor(tmp_path, [oficina(agente())], lambda *a: None, [1000]).paso()
    otro = perla.Emisor("m", "d", "c", tmp_path)
    assert perla.numero_de(otro.proyectos, "tienda-demo", 2000) == 1


def test_destino_sin_https(tmp_path):
    with pytest.raises(SystemExit):
        perla.main(["--destino", "http://x", "--clave-archivo", str(tmp_path / "c"), "--estado", str(tmp_path)])
