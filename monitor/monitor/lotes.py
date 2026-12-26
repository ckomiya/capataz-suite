"""Lista y detalle de los lotes de una carpeta de pizarras.

Junta el lector, la posta, la historia y el consumo en las estructuras que
sirve el monitor. Solo lee: nunca escribe en la carpeta de pizarras.
"""
from datetime import datetime
from pathlib import Path, PureWindowsPath

from monitor.actividad import leer_actividad
from monitor.consumo import calcular_consumo
from monitor.frases import historia
from monitor.pizarra import leer_hora, leer_pizarra
from monitor.posta import calcular_posta, esta_terminado
from monitor.relevos import calcular_relevos


def resolver_carpeta(raiz, nombre):
    """Ruta de ``nombre`` dentro de ``raiz``, o None si no es una carpeta válida.

    El nombre debe ser un único componente y la carpeta, ya resueltos los
    enlaces, debe quedar dentro de la raíz. Un enlace que apunta afuera no vale.
    """
    if not isinstance(nombre, str) or not nombre:
        return None
    if nombre in (".", "..") or "/" in nombre or "\\" in nombre or "\0" in nombre:
        return None
    if Path(nombre).is_absolute() or PureWindowsPath(nombre).drive:
        return None
    raiz = Path(raiz)
    carpeta = raiz / nombre
    try:
        destino = carpeta.resolve()
        base = raiz.resolve()
    except (OSError, RuntimeError):
        return None
    if not destino.is_dir() or not destino.is_relative_to(base):
        return None
    return carpeta


def _hora_evento(evento):
    """Texto ISO original de la hora del evento, o None si falta o no vale."""
    if not isinstance(evento, dict):
        return None
    texto = evento.get("hora")
    return texto if leer_hora(texto) is not None else None


def _primera_hora(eventos):
    """Hora del primer evento con hora válida, o None."""
    for evento in eventos:
        hora = _hora_evento(evento)
        if hora is not None:
            return hora
    return None


def _hora_de(eventos, nombre):
    """Hora del último evento con ese nombre, o None."""
    for evento in reversed(eventos):
        if isinstance(evento, dict) and evento.get("evento") == nombre:
            hora = _hora_evento(evento)
            if hora is not None:
                return hora
    return None


def _tareas(estado):
    """Tareas del estado como lista de objetos; vacía si falta o no vale."""
    tareas = estado.get("tareas")
    if not isinstance(tareas, list):
        return []
    return [tarea for tarea in tareas if isinstance(tarea, dict)]


def _resultado(estado, eventos):
    """Uno de en_curso, pausado, parado, aprobado o con_pendientes."""
    if estado.get("parado"):
        return "parado"
    if estado.get("pausa") is not None:
        return "pausado"
    if esta_terminado(eventos):
        if all(tarea.get("estado") == "aprobada" for tarea in _tareas(estado)):
            return "aprobado"
        return "con_pendientes"
    return "en_curso"


def _entrada(carpeta, pizarra):
    """Resumen de una pizarra ya leída."""
    estado = pizarra.get("estado")
    estado = estado if isinstance(estado, dict) else {}
    eventos = pizarra.get("eventos") or []
    ilegible = bool(pizarra.get("ilegible"))
    return {
        "carpeta": carpeta.name,
        "proyecto": estado.get("proyecto"),
        "lote": estado.get("lote"),
        "inicio": _primera_hora(eventos),
        "fin": _hora_de(eventos, "lote_terminado"),
        "resultado": "ilegible" if ilegible else _resultado(estado, eventos),
        "ilegible": ilegible,
    }


def _entrada_ilegible(nombre):
    """Resumen de una carpeta que no se pudo leer."""
    return {
        "carpeta": nombre,
        "proyecto": None,
        "lote": None,
        "inicio": None,
        "fin": None,
        "resultado": "ilegible",
        "ilegible": True,
    }


def listar_lotes(raiz, ahora):
    """Resumen de cada pizarra dentro de ``raiz``, la más nueva primero.

    Las carpetas sin estado.json se ignoran. Una carpeta dañada aparece como
    ilegible y no impide listar las demás. ``ahora`` se recibe por uniformidad
    con el resto del API.
    """
    raiz = Path(raiz)
    try:
        hijos = list(raiz.iterdir())
    except OSError:
        return []
    lotes = []
    for hijo in hijos:
        carpeta = resolver_carpeta(raiz, hijo.name)
        if carpeta is None:
            continue
        try:
            pizarra = leer_pizarra(carpeta)
            if pizarra is None:
                continue
            lotes.append(_entrada(carpeta, pizarra))
        except Exception:
            lotes.append(_entrada_ilegible(hijo.name))
    lotes.sort(key=lambda entrada: entrada["carpeta"])
    con_hora = [entrada for entrada in lotes if leer_hora(entrada["inicio"]) is not None]
    sin_hora = [entrada for entrada in lotes if leer_hora(entrada["inicio"]) is None]
    con_hora.sort(key=lambda entrada: leer_hora(entrada["inicio"]), reverse=True)
    return con_hora + sin_hora


def _tareas_con_consumo(estado, consumo):
    """Tareas del estado con el consumo de cada una y los campos viejos en None."""
    por_tarea = consumo.get("tareas") if isinstance(consumo, dict) else None
    if not isinstance(por_tarea, dict):
        por_tarea = {}
    tareas = []
    for tarea in _tareas(estado):
        copia = dict(tarea)
        clave = copia.get("id")
        if isinstance(clave, (str, int)) and not isinstance(clave, bool):
            copia["consumo"] = por_tarea.get(clave)
        else:
            copia["consumo"] = None
        copia["titulo"] = copia.get("titulo")
        copia["depende_de"] = copia.get("depende_de")
        copia["motivos"] = copia.get("fallos")
        tareas.append(copia)
    return tareas


def _agentes(estado):
    """Lista de agentes del estado, o None si falta o no es una lista."""
    agentes = estado.get("agentes")
    return agentes if isinstance(agentes, list) else None


def _activo(estado, campo):
    """Nombre del agente en uso, o None si falta, no es texto o está vacío."""
    valor = estado.get(campo)
    return valor if isinstance(valor, str) and valor else None


def detalle_lote(raiz, nombre, ahora):
    """Detalle completo de una pizarra, o None si la carpeta no es válida."""
    raiz = Path(raiz)
    carpeta = resolver_carpeta(raiz, nombre)
    if carpeta is None:
        return None
    pizarra = leer_pizarra(carpeta)
    if pizarra is None:
        return None
    if pizarra["ilegible"]:
        return {"carpeta": nombre, "ilegible": True}
    estado = pizarra["estado"]
    estado = estado if isinstance(estado, dict) else {}
    eventos = pizarra["eventos"]
    consumo = calcular_consumo(estado, pizarra["cuota"])
    posta = calcular_posta(estado, eventos, ahora)
    return {
        "carpeta": nombre,
        "ilegible": False,
        "proyecto": estado.get("proyecto"),
        "lote": estado.get("lote"),
        "posta": posta,
        "resultado": _resultado(estado, eventos),
        "actividad": leer_actividad(carpeta, posta),
        "agentes": _agentes(estado),
        "relevos": calcular_relevos(estado, eventos, ahora),
        "activos": {
            "worker": _activo(estado, "agente_worker"),
            "revisor": _activo(estado, "agente_revisor"),
        },
        "tareas": _tareas_con_consumo(estado, consumo),
        "historia": historia(eventos),
        "consumo": consumo,
        "ahora": ahora.isoformat() if isinstance(ahora, datetime) else None,
    }
