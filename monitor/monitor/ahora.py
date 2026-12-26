"""Qué hace cada máquina ahora mismo.

Para cada máquina elige el lote con la señal más reciente y resume su estado,
la posta y el avance. Nunca lanza por datos incompletos.
"""
from pathlib import Path

from monitor.capataz_equipos import estado_de_equipos, leer_equipos
from monitor.equipo import listar_equipos
from monitor.lotes import resolver_carpeta
from monitor.pizarra import leer_hora, leer_pizarra
from monitor.posta import calcular_posta, esta_terminado


def _nombre(valor):
    """El texto si no está vacío; si no, None."""
    if isinstance(valor, str) and valor.strip():
        return valor
    return None


def _eventos(valor):
    """Eventos como lista de objetos; vacía si falta o no es lista."""
    if not isinstance(valor, (list, tuple)):
        return []
    return [evento for evento in valor if isinstance(evento, dict)]


def _maquina_lote(estado, agente_worker):
    """Máquina del lote según sus agentes, o None si no se puede saber."""
    agentes = estado.get("agentes")
    if not isinstance(agentes, list):
        return None
    activo = _nombre(agente_worker)
    respaldo = None
    for agente in agentes:
        if not isinstance(agente, dict) or agente.get("rol") != "worker":
            continue
        maquina = _nombre(agente.get("maquina"))
        if maquina is None:
            continue
        if activo is not None and agente.get("nombre") == activo:
            return maquina
        if respaldo is None:
            respaldo = maquina
    return respaldo


def _senal(eventos):
    """(datetime, texto ISO) de la hora válida más alta, o (None, None)."""
    mejor = None
    texto = None
    for evento in eventos:
        valor = evento.get("hora")
        hora = leer_hora(valor)
        if hora is None:
            continue
        if mejor is None or hora > mejor:
            mejor = hora
            texto = valor
    return mejor, texto


def _gana(nuevo, actual):
    """True si el lote ``nuevo`` tiene señal más reciente que ``actual``."""
    nueva_hora = nuevo["hora"]
    actual_hora = actual["hora"]
    if (nueva_hora is not None) != (actual_hora is not None):
        return nueva_hora is not None
    if nueva_hora is not None and actual_hora is not None:
        if nueva_hora != actual_hora:
            return nueva_hora > actual_hora
    return nuevo["carpeta"] > actual["carpeta"]


def _situacion(estado, eventos):
    if estado.get("parado"):
        return "parado"
    if estado.get("pausa") is not None:
        return "pausado"
    if esta_terminado(eventos):
        return "libre"
    return "en_curso"


def _avance(estado):
    """(aprobadas, total), o (None, None) si no hay lista de tareas."""
    tareas = estado.get("tareas")
    if not isinstance(tareas, list):
        return None, None
    validas = [tarea for tarea in tareas if isinstance(tarea, dict)]
    aprobadas = sum(1 for tarea in validas if tarea.get("estado") == "aprobada")
    return aprobadas, len(validas)


def _fila(maquina, lote, ahora):
    """Fila de una máquina con lote o sin él."""
    if lote is None:
        return {
            "maquina": maquina,
            "carpeta": None,
            "proyecto": None,
            "lote": None,
            "situacion": "libre",
            "posta": None,
            "aprobadas": None,
            "total": None,
            "espera_turno": False,
            "ultima_senal": None,
        }
    estado = lote["estado"]
    eventos = lote["eventos"]
    situacion = _situacion(estado, eventos)
    aprobadas, total = _avance(estado)
    espera = (
        situacion == "en_curso"
        and bool(eventos)
        and eventos[-1].get("evento") == "turno_revisor_espera"
    )
    return {
        "maquina": maquina,
        "carpeta": lote["carpeta"],
        "proyecto": estado.get("proyecto"),
        "lote": estado.get("lote"),
        "situacion": situacion,
        "posta": calcular_posta(estado, eventos, ahora),
        "aprobadas": aprobadas,
        "total": total,
        "espera_turno": espera,
        "ultima_senal": lote["ultima_senal"],
    }


def calcular_ahora(pizarras, maquinas, ahora):
    """Fila por máquina con el lote más reciente y su posta."""
    pizarras = pizarras if isinstance(pizarras, (list, tuple)) else []
    maquinas = maquinas if isinstance(maquinas, (list, tuple)) else []

    conocidas = set()
    for maquina in maquinas:
        nombre = _nombre(maquina)
        if nombre is not None:
            conocidas.add(nombre)

    por_maquina = {}
    for trio in pizarras:
        if not isinstance(trio, (list, tuple)) or len(trio) < 3:
            continue
        carpeta, estado, eventos = trio[0], trio[1], trio[2]
        if not isinstance(carpeta, str) or not carpeta:
            continue
        estado = estado if isinstance(estado, dict) else {}
        eventos = _eventos(eventos)
        maquina = _maquina_lote(estado, estado.get("agente_worker"))
        if maquina is None:
            continue
        conocidas.add(maquina)
        hora, texto = _senal(eventos)
        candidato = {
            "carpeta": carpeta,
            "estado": estado,
            "eventos": eventos,
            "hora": hora,
            "ultima_senal": texto,
        }
        actual = por_maquina.get(maquina)
        if actual is None or _gana(candidato, actual):
            por_maquina[maquina] = candidato

    orden = sorted(conocidas)
    if "pi" in conocidas:
        orden.remove("pi")
        orden.insert(0, "pi")
    return [_fila(maquina, por_maquina.get(maquina), ahora) for maquina in orden]


def _maquinas_activas(raiz):
    """Máquinas de los workers activos del equipo configurado."""
    maquinas = []
    for equipo in listar_equipos(raiz):
        for agente in equipo["roles"]["worker"]:
            if agente.get("estado") != "activo":
                continue
            maquina = _nombre(agente.get("maquina"))
            if maquina is not None:
                maquinas.append(maquina)
    return maquinas


def ahora_de(raiz, ahora) -> dict:
    """Qué hace cada máquina ahora, a partir de las pizarras de ``raiz``."""
    raiz = Path(raiz)
    try:
        hijos = list(raiz.iterdir())
    except OSError:
        return {"maquinas": []}
    pizarras = []
    for hijo in hijos:
        carpeta = resolver_carpeta(raiz, hijo.name)
        if carpeta is None:
            continue
        try:
            pizarra = leer_pizarra(carpeta)
        except Exception:
            continue
        if pizarra is None or pizarra.get("ilegible"):
            continue
        pizarras.append((
            carpeta.name,
            pizarra.get("estado"),
            pizarra.get("eventos"),
        ))
    maquinas = _maquinas_activas(raiz)
    res = {"maquinas": calcular_ahora(pizarras, maquinas, ahora)}
    equipos = leer_equipos(raiz)
    if equipos is not None:
        res.update(estado_de_equipos(equipos, [_lote(c, e, v, ahora) for c, e, v in pizarras]))
    return res


def _lote(carpeta, estado, eventos, ahora):
    estado = estado if isinstance(estado, dict) else {}
    eventos = _eventos(eventos)
    return {"carpeta": carpeta, "estado": estado, "posta": calcular_posta(estado, eventos, ahora),
            "situacion": _situacion(estado, eventos), "hora": _senal(eventos)[0]}
