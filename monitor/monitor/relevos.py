"""Cálculo de los relevos de un lote.

Dice en qué situación está cada agente de cada rol y grupo, desde cuándo y por
qué salió el anterior, y cuál fue el último cambio reciente. Solo lee los datos
que recibe y tolera campos ausentes o mal formados.
"""
from datetime import datetime, timedelta

from monitor.pizarra import leer_hora

ROLES = ("worker", "revisor")
ROLES_AGENTE = frozenset(ROLES)
EVENTOS_QUE_REINICIAN = frozenset({
    "lote_iniciado",
    "reanudado",
    "lote_reanudado_tras_parar",
})
EVENTO_LANZAMIENTO = {
    "worker": "tarea_lanzada",
    "revisor": "revisor_lanzado",
}
CAMBIO_RECIENTE = timedelta(minutes=10)


def _texto(valor):
    """El valor si es texto; si falta o no lo es, None."""
    return valor if isinstance(valor, str) else None


def _grupo(valor):
    """Número de grupo (entero desde 1); 1 si falta o no vale."""
    return valor if type(valor) is int and valor >= 1 else 1


def _hora_texto(evento):
    """Texto ISO original de la hora del evento, o None si falta o no vale."""
    texto = _texto(evento.get("hora"))
    return texto if leer_hora(texto) is not None else None


def _eventos_validos(eventos):
    """Eventos como diccionarios, conservando el orden."""
    if not isinstance(eventos, (list, tuple)):
        return []
    return [evento for evento in eventos if isinstance(evento, dict)]


def _eventos_actuales(eventos):
    """Eventos posteriores al último reinicio de la corrida; todos si no hay."""
    inicio = None
    for indice, evento in enumerate(eventos):
        if evento.get("evento") in EVENTOS_QUE_REINICIAN:
            inicio = indice
    if inicio is None:
        return list(eventos)
    return eventos[inicio + 1:]


def _cambios(eventos):
    """Eventos agente_cambiado de la corrida actual en orden."""
    return [evento for evento in eventos if evento.get("evento") == "agente_cambiado"]


def _agentes_por_rol_grupo(estado):
    """Agrupa los agentes del estado por rol y grupo, conservando su orden."""
    lista = estado.get("agentes")
    if not isinstance(lista, list):
        return {}
    grupos = {}
    for dato in lista:
        if not isinstance(dato, dict):
            continue
        rol = dato.get("rol")
        if rol not in ROLES_AGENTE:
            continue
        grupo = _grupo(dato.get("grupo"))
        agente = {
            "nombre": _texto(dato.get("nombre")),
            "alias": _texto(dato.get("alias")),
            "herramienta": _texto(dato.get("herramienta")),
            "modelo": _texto(dato.get("modelo")),
        }
        if _texto(dato.get("maquina")):
            agente["maquina"] = dato["maquina"]
        if dato.get("a_pedido") is True:
            agente["a_pedido"] = True
        grupos.setdefault((rol, grupo), []).append(agente)
    return grupos


def _en_uso(estado, rol):
    """Nombre del agente en uso del rol, o None si falta o no es texto."""
    campo = "agente_worker" if rol == "worker" else "agente_revisor"
    return _texto(estado.get(campo))


def _modelo_de_lanzamiento(eventos_actuales, rol, nombre):
    """Modelo del último lanzamiento de ese agente en la corrida actual."""
    if nombre is None:
        return None
    tipo = EVENTO_LANZAMIENTO[rol]
    for evento in reversed(eventos_actuales):
        if evento.get("evento") == tipo and evento.get("agente") == nombre:
            return _texto(evento.get("modelo"))
    return None


def _ultimo_cambio(cambios, predicado):
    """Último cambio que cumple el predicado, o None."""
    for evento in reversed(cambios):
        if predicado(evento):
            return evento
    return None


def _situaciones(agentes, uso):
    """Situación de cada agente del grupo según el que está en uso."""
    indice_uso = None
    if uso is not None:
        for indice, agente in enumerate(agentes):
            if agente["nombre"] is not None and agente["nombre"] == uso:
                indice_uso = indice
                break
    cadena = [indice for indice, agente in enumerate(agentes) if not agente.get("a_pedido")]
    if indice_uso is not None and agentes[indice_uso].get("a_pedido"):
        return [
            "en_uso" if indice == indice_uso
            else "pedido" if agente.get("a_pedido")
            else "espera"
            for indice, agente in enumerate(agentes)
        ]
    posicion_cadena = None
    if indice_uso is not None:
        posicion_cadena = cadena.index(indice_uso)
    situaciones = []
    for indice, agente in enumerate(agentes):
        if agente.get("a_pedido"):
            situaciones.append("pedido")
        elif posicion_cadena is None:
            situaciones.append(None)
        else:
            posicion = cadena.index(indice)
            if posicion < posicion_cadena:
                situaciones.append("fuera")
            elif posicion == posicion_cadena:
                situaciones.append("en_uso")
            elif posicion == posicion_cadena + 1:
                situaciones.append("sigue")
            else:
                situaciones.append("espera")
    return situaciones


def _agente_salida(agente, rol, situacion, cambios, eventos_actuales):
    """Agente de salida con su situación, desde, motivo y modelo."""
    nombre = agente["nombre"]
    desde = None
    motivo = None
    modelo = agente["modelo"]

    if situacion == "fuera":
        if nombre is not None:
            cambio = _ultimo_cambio(
                cambios,
                lambda evento: evento.get("quien") == rol and evento.get("de") == nombre,
            )
            if cambio is not None:
                desde = _hora_texto(cambio)
                motivo = _texto(cambio.get("motivo"))
    elif situacion == "en_uso":
        if nombre is not None:
            cambio = _ultimo_cambio(
                cambios,
                lambda evento: evento.get("a") == nombre,
            )
            if cambio is not None:
                desde = _hora_texto(cambio)
            if modelo is None:
                modelo = _modelo_de_lanzamiento(eventos_actuales, rol, nombre)

    salida = {
        "nombre": nombre,
        "alias": agente["alias"],
        "herramienta": agente["herramienta"],
        "modelo": modelo,
        "situacion": situacion,
        "desde": desde,
        "motivo": motivo,
    }
    if agente.get("maquina"):
        salida["maquina"] = agente["maquina"]
    if agente.get("a_pedido"):
        salida["a_pedido"] = True
    return salida


def _cambio_reciente(cambios, ahora):
    """Último cambio si su hora es válida y tiene 10 minutos o menos."""
    if not cambios:
        return None
    evento = cambios[-1]
    hora_texto = _hora_texto(evento)
    hora = leer_hora(hora_texto)
    if hora is None:
        return None
    try:
        reciente = ahora - hora <= CAMBIO_RECIENTE
    except TypeError:
        return None
    if not reciente:
        return None
    return {
        "rol": _texto(evento.get("quien")),
        "de": _texto(evento.get("de")),
        "a": _texto(evento.get("a")),
        "hora": hora_texto,
        "motivo": _texto(evento.get("motivo")),
    }


def calcular_relevos(estado, eventos, ahora: datetime) -> dict:
    """Situación de los agentes por rol y grupo, y último cambio reciente."""
    estado = estado if isinstance(estado, dict) else {}
    eventos = _eventos_validos(eventos)
    actuales = _eventos_actuales(eventos)
    cambios = _cambios(actuales)
    agrupados = _agentes_por_rol_grupo(estado)

    equipos = []
    for rol in ROLES:
        grupos = sorted(grupo for (r, grupo) in agrupados if r == rol)
        uso = _en_uso(estado, rol)
        for grupo in grupos:
            agentes = agrupados[(rol, grupo)]
            situaciones = _situaciones(agentes, uso)
            salida = [
                _agente_salida(agente, rol, situacion, cambios, actuales)
                for agente, situacion in zip(agentes, situaciones)
            ]
            equipos.append({"rol": rol, "grupo": grupo, "agentes": salida})

    return {"equipos": equipos, "cambio": _cambio_reciente(cambios, ahora)}
