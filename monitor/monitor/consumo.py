"""Consumo de tokens por tarea, por agente y por lote.

Junta los tokens que el capataz anotó en estado.json con lo que gastó el
analista (antes «líder») en cuota.json. Nunca convierte un dato ausente en 0 y nunca lanza por
datos incompletos.
"""
CAMPOS = ("entrada", "salida", "razonamiento", "cache_lectura", "cache_escritura")

_TRADUCCION = {
    "input_tokens": "entrada",
    "output_tokens": "salida",
    "cache_read_input_tokens": "cache_lectura",
    "cache_creation_input_tokens": "cache_escritura",
}


def _numero(valor):
    """Valor numérico usable, o None (los booleanos y el texto no cuentan)."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return valor


def sumar(lista):
    """Suma campo por campo los diccionarios no nulos de la lista.

    Devuelve siempre las cinco claves de CAMPOS: un campo queda en None si
    ningún diccionario lo trae. Devuelve None si no hay ningún diccionario.
    """
    if not isinstance(lista, list):
        return None
    totales = dict.fromkeys(CAMPOS)
    hay_diccionario = False
    for dato in lista:
        if not isinstance(dato, dict):
            continue
        hay_diccionario = True
        for campo in CAMPOS:
            valor = _numero(dato.get(campo))
            if valor is None:
                continue
            totales[campo] = valor if totales[campo] is None else totales[campo] + valor
    return totales if hay_diccionario else None


def _tareas(estado):
    """Tareas del estado como lista de objetos; vacía si falta o no vale."""
    tareas = estado.get("tareas")
    if not isinstance(tareas, list):
        return []
    return [tarea for tarea in tareas if isinstance(tarea, dict)]


def _tokens_lider(anotacion):
    """Tokens de una anotación con los nombres de Claude traducidos."""
    tokens = anotacion.get("tokens")
    if not isinstance(tokens, dict):
        return None
    traducido = {destino: tokens.get(origen) for origen, destino in _TRADUCCION.items()}
    traducido["razonamiento"] = None
    return traducido


def _sumar_anotaciones(anotaciones, campo):
    """Suma un campo numérico de las anotaciones; None si ninguna lo trae."""
    total = None
    for anotacion in anotaciones:
        valor = _numero(anotacion.get(campo))
        if valor is None:
            continue
        total = valor if total is None else total + valor
    return total


def _sin_datos(tokens):
    """True si no hay ningún token útil: falta, no es objeto o todo es None."""
    if not isinstance(tokens, dict):
        return True
    return all(valor is None for valor in tokens.values())


def _intentos(tarea):
    valor = _numero(tarea.get("intentos"))
    return valor if valor is not None else 0


def _etiqueta(tarea):
    clave = tarea.get("id")
    return "sin id" if clave is None else str(clave)


def calcular_consumo(estado, cuota):
    """Consumo por tarea, por agente y por lote, marcando lo incompleto."""
    estado = estado if isinstance(estado, dict) else {}
    tareas = _tareas(estado)

    por_tarea = {}
    for tarea in tareas:
        clave = tarea.get("id")
        if isinstance(clave, (str, int)) and not isinstance(clave, bool):
            por_tarea[clave] = {
                "worker": sumar([tarea.get("tokens_worker")]),
                "revisor": sumar([tarea.get("tokens_revisor")]),
            }

    agente_worker = sumar([tarea.get("tokens_worker") for tarea in tareas])
    agente_revisor = sumar([tarea.get("tokens_revisor") for tarea in tareas])

    anotaciones = cuota.get("anotaciones") if isinstance(cuota, dict) else None
    if not isinstance(anotaciones, list):
        anotaciones = []
    anotaciones = [anotacion for anotacion in anotaciones if isinstance(anotacion, dict)]

    lider = {
        "tokens": sumar([_tokens_lider(anotacion) for anotacion in anotaciones]),
        "ponderado": _sumar_anotaciones(anotaciones, "ponderado"),
        "sin_cache": _sumar_anotaciones(anotaciones, "sin_cache"),
        "estimado": True,
    }

    motivos = []
    if _sin_datos(lider["tokens"]):
        motivos.append("sin datos del analista")
    for tarea in tareas:
        etiqueta = _etiqueta(tarea)
        if _intentos(tarea) > 0 and _sin_datos(tarea.get("tokens_worker")):
            motivos.append(f"{etiqueta}: sin tokens del worker")
        if tarea.get("estado") in ("aprobada", "aprobada_sin_integrar") and _sin_datos(
            tarea.get("tokens_revisor")
        ):
            motivos.append(f"{etiqueta}: sin tokens del revisor")

    return {
        "tareas": por_tarea,
        "agentes": {"lider": lider, "worker": agente_worker, "revisor": agente_revisor},
        "lote": sumar([lider["tokens"], agente_worker, agente_revisor]),
        "incompleto": bool(motivos),
        "motivos_incompleto": motivos,
    }
