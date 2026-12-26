"""Pruebas del consumo de tokens."""
from pathlib import Path

from monitor.consumo import CAMPOS, calcular_consumo, sumar
from monitor.pizarra import leer_pizarra

DATOS = Path(__file__).parent / "datos"


def ejemplo(nombre):
    """Estado y cuota de un ejemplo inventado de tests/datos."""
    pizarra = leer_pizarra(DATOS / nombre)
    return pizarra["estado"], pizarra["cuota"]


def valores(dato):
    """Todos los valores hoja de una estructura, para buscar ceros inventados."""
    if isinstance(dato, dict):
        for valor in dato.values():
            yield from valores(valor)
    elif isinstance(dato, list):
        for valor in dato:
            yield from valores(valor)
    else:
        yield dato


def test_sumar_lista_vacia_o_solo_nulos_es_none():
    assert sumar([]) is None
    assert sumar([None, None]) is None
    assert sumar([None, "x"]) is None


def test_sumar_campo_por_campo_sin_mezclar():
    total = sumar([{"entrada": 1}, {"entrada": 2, "salida": 3}])
    assert total == {
        "entrada": 3,
        "salida": 3,
        "razonamiento": None,
        "cache_lectura": None,
        "cache_escritura": None,
    }
    assert tuple(total) == CAMPOS


def test_sumar_nunca_inventa_ceros():
    total = sumar([{"entrada": 5}])
    assert total["entrada"] == 5
    assert total["salida"] is None
    assert sumar([{}]) == dict.fromkeys(CAMPOS)
    assert sumar([{"entrada": 0}])["entrada"] == 0


def test_sumar_ignora_valores_que_no_son_numeros():
    assert sumar("no es una lista") is None
    total = sumar([None, "x", {"entrada": "mucho"}, {"entrada": 2, "salida": True}])
    assert total["entrada"] == 2
    assert total["salida"] is None


def test_terminado_con_escalada_suma_worker_y_lote():
    estado, cuota = ejemplo("terminado-con-escalada")
    consumo = calcular_consumo(estado, cuota)
    worker = consumo["agentes"]["worker"]
    assert worker["entrada"] == 13000
    assert worker["salida"] == 1500
    assert worker["cache_lectura"] == 20000
    assert consumo["lote"] == {
        "entrada": 21010,
        "salida": 11100,
        "razonamiento": 0,
        "cache_lectura": 320000,
        "cache_escritura": 36000,
    }
    assert consumo["incompleto"] is False
    assert consumo["motivos_incompleto"] == []


def test_terminado_con_escalada_sin_cuota_marca_incompleto():
    estado, _ = ejemplo("terminado-con-escalada")
    consumo = calcular_consumo(estado, None)
    assert consumo["agentes"]["lider"] == {
        "tokens": None,
        "ponderado": None,
        "sin_cache": None,
        "estimado": True,
    }
    assert consumo["incompleto"] is True
    assert "sin datos del analista" in consumo["motivos_incompleto"]


def test_en_vivo_lider_traduce_los_nombres_de_claude():
    estado, cuota = ejemplo("en-vivo-revisor")
    lider = calcular_consumo(estado, cuota)["agentes"]["lider"]
    assert lider["tokens"] == {
        "entrada": 10,
        "salida": 9000,
        "razonamiento": None,
        "cache_lectura": 300000,
        "cache_escritura": 36000,
    }
    assert lider["ponderado"] == 120000
    assert lider["sin_cache"] == 45000
    assert lider["estimado"] is True


def test_en_vivo_tarea_aprobada_sin_revisor_marca_incompleto():
    estado, cuota = ejemplo("en-vivo-revisor")
    consumo = calcular_consumo(estado, cuota)
    assert consumo["tareas"]["T1"] == {
        "worker": {
            "entrada": 5000,
            "salida": 900,
            "razonamiento": 0,
            "cache_lectura": 20000,
            "cache_escritura": 0,
        },
        "revisor": None,
    }
    assert consumo["tareas"]["T3"] == {"worker": None, "revisor": None}
    assert consumo["incompleto"] is True
    assert "T1: sin tokens del revisor" in consumo["motivos_incompleto"]


def test_tarea_sin_tokens_no_se_convierte_en_cero():
    estado = {
        "tareas": [
            {"id": "T1", "estado": "en_curso", "intentos": 1, "tokens_worker": {"entrada": 7}},
        ]
    }
    consumo = calcular_consumo(estado, None)
    worker = consumo["tareas"]["T1"]["worker"]
    assert worker["entrada"] == 7
    assert worker["salida"] is None
    assert worker["razonamiento"] is None
    assert worker["cache_lectura"] is None
    assert worker["cache_escritura"] is None
    assert consumo["lote"]["salida"] is None


def test_worker_sin_tokens_con_intentos_marca_incompleto():
    estado, cuota = ejemplo("pausado-por-cupo")
    consumo = calcular_consumo(estado, cuota)
    assert "T1: sin tokens del worker" in consumo["motivos_incompleto"]


def test_formato_viejo_no_lanza_y_todo_es_none():
    estado, cuota = ejemplo("formato-viejo")
    consumo = calcular_consumo(estado, cuota)
    assert consumo["tareas"] == {"T1": {"worker": None, "revisor": None}}
    assert consumo["agentes"]["worker"] is None
    assert consumo["agentes"]["revisor"] is None
    assert consumo["agentes"]["lider"]["tokens"] is None
    assert consumo["lote"] is None
    assert consumo["incompleto"] is True
    ceros = [valor for valor in valores(consumo) if valor == 0 and not isinstance(valor, bool)]
    assert ceros == []


def test_lote_completo_armado_da_incompleto_falso():
    estado = {
        "tareas": [
            {
                "id": "T1",
                "estado": "aprobada",
                "intentos": 1,
                "tokens_worker": {
                    "entrada": 100,
                    "salida": 10,
                    "razonamiento": 0,
                    "cache_lectura": 5,
                    "cache_escritura": 1,
                },
                "tokens_revisor": {"entrada": 50, "salida": 5},
            },
            {"id": "T2", "estado": "pendiente", "intentos": 0},
        ]
    }
    cuota = {
        "anotaciones": [
            {
                "tokens": {"input_tokens": 10, "output_tokens": 2},
                "ponderado": 100,
                "sin_cache": 50,
            },
            {"tokens": {"input_tokens": 5}, "ponderado": 20, "sin_cache": 5},
        ]
    }
    consumo = calcular_consumo(estado, cuota)
    assert consumo["incompleto"] is False
    assert consumo["motivos_incompleto"] == []
    assert consumo["agentes"]["lider"]["tokens"]["entrada"] == 15
    assert consumo["agentes"]["lider"]["ponderado"] == 120
    assert consumo["agentes"]["lider"]["sin_cache"] == 55


def test_cuota_sin_tokens_deja_none():
    consumo = calcular_consumo({"tareas": []}, {"anotaciones": [{}]})
    assert consumo["agentes"]["lider"]["tokens"] is None
    assert consumo["agentes"]["lider"]["ponderado"] is None
    assert consumo["agentes"]["lider"]["sin_cache"] is None
    assert consumo["incompleto"] is True


def test_estado_vacio_no_falla():
    consumo = calcular_consumo({}, None)
    assert consumo["tareas"] == {}
    assert consumo["agentes"]["worker"] is None
    assert consumo["agentes"]["revisor"] is None
    assert consumo["lote"] is None
    assert consumo["incompleto"] is True
