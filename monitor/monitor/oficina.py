"""Estado de los agentes de la oficina para la escena animada.

Recibe datos ya leídos y no toca archivos: traduce lo que hace cada worker y
cada revisor a los estados de la oficina. Un dato que falta queda en None.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from monitor.ahora import _eventos as _eventos_ahora, _lote as _lote_ahora
from monitor.capataz_equipos import estado_de_equipos, leer_equipos
from monitor.lotes import resolver_carpeta
from monitor.pizarra import leer_hora, leer_pizarra

CLAVES_AGENTE = (
    "id",
    "estado",
    "nombre",
    "maquina",
    "modelo",
    "proyecto",
    "lote",
    "tarea",
    "titulo",
    "desde",
    "reintento",
    "aviso",
)
LIMITE_FESTEJO = timedelta(seconds=60)
LIMITE_ESCALADA = timedelta(hours=24)
LIMA = timezone(timedelta(hours=-5))


def _texto(valor):
    return valor if isinstance(valor, str) and valor.strip() else None


def _objetos(valor):
    return [x for x in valor if isinstance(x, dict)] if isinstance(valor, list) else []


def _estado_lote(lote):
    estado = lote.get("estado") if isinstance(lote, dict) else None
    return estado if isinstance(estado, dict) else {}


def _posta(lote):
    posta = lote.get("posta") if isinstance(lote, dict) else None
    return posta if isinstance(posta, dict) else {}


def _eventos(lote):
    eventos = lote.get("eventos") if isinstance(lote, dict) else None
    return eventos if isinstance(eventos, list) else []


def _lote_por_carpeta(lotes, carpeta):
    if not isinstance(carpeta, str) or not carpeta:
        return None
    for lote in lotes:
        if isinstance(lote, dict) and lote.get("carpeta") == carpeta:
            return lote
    return None


def _agente_en_uso(estado, rol):
    agentes = [a for a in _objetos(estado.get("agentes")) if a.get("rol") == rol]
    en_uso = estado.get(f"agente_{rol}")
    agente = next((a for a in agentes if a.get("nombre") == en_uso), None)
    if agente is None and agentes:
        agente = agentes[0]
    return agente or {}


def _nombre_en_lote(estado, rol):
    return _texto(_agente_en_uso(estado, rol).get("alias"))


def _aprobacion(lotes, ahora):
    if not isinstance(ahora, datetime):
        return None
    elegido = None
    elegido_hora = None
    for lote in lotes:
        for evento in _eventos(lote):
            if not isinstance(evento, dict) or evento.get("evento") != "tarea_aprobada":
                continue
            hora = leer_hora(evento.get("hora"))
            if hora is None:
                continue
            try:
                diferencia = ahora - hora
            except TypeError:
                continue
            if diferencia < timedelta(0) or diferencia > LIMITE_FESTEJO:
                continue
            if elegido_hora is None or hora >= elegido_hora:
                elegido = (lote, _texto(evento.get("tarea")))
                elegido_hora = hora
    return elegido


def _titulo(lote, tarea):
    if lote is None or tarea is None:
        return None
    tareas = _estado_lote(lote).get("tareas")
    if not isinstance(tareas, list):
        return None
    for elemento in tareas:
        if isinstance(elemento, dict) and elemento.get("id") == tarea:
            return _texto(elemento.get("titulo"))
    return None


def _base(agente_id, fila):
    return {
        "id": agente_id,
        "estado": None,
        "nombre": _texto(fila.get("nombre")),
        "maquina": _texto(fila.get("maquina")),
        "modelo": _texto(fila.get("modelo")),
        "proyecto": None,
        "lote": None,
        "tarea": None,
        "titulo": None,
        "desde": None,
        "reintento": None,
        "aviso": None,
    }


def _con_trabajo(agente, fila, lote, tarea):
    agente["proyecto"] = _texto(fila.get("proyecto"))
    agente["lote"] = _texto(fila.get("lote"))
    agente["tarea"] = tarea
    agente["titulo"] = _titulo(lote, tarea)
    posta = _posta(lote)
    agente["desde"] = _texto(posta.get("desde"))
    agente["reintento"] = _texto(posta.get("reintento"))
    agente["aviso"] = _texto(posta.get("que_hacer"))
    return agente


def _worker(agente_id, fila, lotes, ahora):
    agente = _base(agente_id, fila)
    nombre = _texto(fila.get("nombre"))
    lote = _lote_por_carpeta(lotes, fila.get("carpeta"))
    posta = _posta(lote)
    de = _texto(posta.get("de"))
    estado_fila = fila.get("estado")
    haciendo = fila.get("haciendo")
    detenido = False

    if estado_fila == "trabajando":
        if haciendo == "programando" and de not in ("compuerta", "revisor"):
            estado = "programando"
        else:
            estado = "libre"
    elif estado_fila == "pausado":
        estado = "esperando"
    elif estado_fila in ("parado", "libre"):
        estado = "libre"
    elif estado_fila == "detenido":
        estado = "libre"
        detenido = True
    else:
        estado = None

    lote_trabajo = lote
    tarea_especial = None
    if estado not in ("esperando", None) and not detenido:
        if lote is not None:
            festejo = _aprobacion([lote], ahora)
        elif nombre is not None:
            candidatos = [
                x for x in lotes
                if isinstance(x, dict) and _nombre_en_lote(_estado_lote(x), "worker") == nombre
            ]
            festejo = _aprobacion(candidatos, ahora)
        else:
            festejo = None
        if festejo is not None:
            lote_trabajo, tarea_especial = festejo
            estado = "festejando"

    agente["estado"] = estado
    if detenido:
        tarea = _texto(fila.get("tarea"))
        agente["proyecto"] = _texto(fila.get("proyecto"))
        agente["lote"] = _texto(fila.get("lote"))
        agente["tarea"] = tarea
        agente["titulo"] = _titulo(lote, tarea)
        agente["aviso"] = "Parece detenido"
        return agente
    if estado in ("libre", None):
        return agente
    tarea = tarea_especial if estado == "festejando" else _texto(fila.get("tarea"))
    return _con_trabajo(agente, fila, lote_trabajo, tarea)


def _revisor(agente_id, fila, lotes):
    agente = _base(agente_id, fila)
    lote = _lote_por_carpeta(lotes, fila.get("carpeta"))
    posta = _posta(lote)
    de = _texto(posta.get("de"))
    estado_fila = fila.get("estado")

    if estado_fila == "ocupado":
        if de == "revisor":
            estado = "revisando"
        elif de == "compuerta":
            estado = "libre"
        else:
            estado = None
    elif estado_fila == "libre":
        estado = "libre"
    else:
        estado = None

    agente["estado"] = estado
    if estado in ("libre", None):
        return agente
    return _con_trabajo(agente, fila, lote, _texto(fila.get("tarea")))


def _datos_lote(lote, tarea):
    estado = _estado_lote(lote)
    posta = _posta(lote)
    return {
        "proyecto": _texto(estado.get("proyecto")),
        "lote": _texto(estado.get("lote")),
        "tarea": tarea,
        "titulo": _titulo(lote, tarea),
        "desde": _texto(posta.get("desde")),
        "reintento": _texto(posta.get("reintento")),
        "aviso": _texto(posta.get("que_hacer")),
    }


def _carpeta(lote):
    carpeta = lote.get("carpeta") if isinstance(lote, dict) else None
    return carpeta if isinstance(carpeta, str) else ""


def _orden_candidato(lote):
    hora = leer_hora(_posta(lote).get("desde"))
    return (hora is not None, hora.timestamp() if hora is not None else float("-inf"), _carpeta(lote))


def _capataz(lotes):
    agente = _base("capataz", {})
    candidatos = []
    for lote in lotes:
        if not isinstance(lote, dict) or lote.get("situacion") != "en_curso":
            continue
        if _posta(lote).get("sin_senales"):
            continue
        candidatos.append(lote)
    compuerta = [lote for lote in candidatos if _texto(_posta(lote).get("de")) == "compuerta"]
    if compuerta:
        estado = "probando"
        grupo = compuerta
    elif candidatos:
        estado = "coordinando"
        grupo = candidatos
    else:
        agente["estado"] = "libre"
        return agente
    elegido = max(grupo, key=_orden_candidato)
    agente["estado"] = estado
    agente.update(_datos_lote(elegido, _texto(_posta(elegido).get("tarea"))))
    return agente


def _primera_escalada(lote):
    tareas = _estado_lote(lote).get("tareas")
    if isinstance(tareas, list):
        for tarea in tareas:
            if isinstance(tarea, dict) and tarea.get("estado") == "escalada":
                return True, _texto(tarea.get("id"))
    return False, None


def _analista(lotes, ahora):
    agente = _base("analista", {})
    if not isinstance(ahora, datetime):
        agente["estado"] = "libre"
        return agente
    elegido = None
    elegida_clave = None
    tarea_elegida = None
    for lote in lotes:
        if not isinstance(lote, dict):
            continue
        tiene_escalada, tarea = _primera_escalada(lote)
        if not tiene_escalada:
            continue
        for evento in _eventos(lote):
            if not isinstance(evento, dict) or evento.get("evento") != "lote_terminado":
                continue
            hora = leer_hora(evento.get("hora"))
            if hora is None:
                continue
            try:
                diferencia = ahora - hora
            except TypeError:
                continue
            if diferencia < timedelta(0) or diferencia > LIMITE_ESCALADA:
                continue
            clave = (hora, _carpeta(lote))
            if elegida_clave is None or clave > elegida_clave:
                elegido = lote
                elegida_clave = clave
                tarea_elegida = tarea
    if elegido is None:
        agente["estado"] = "libre"
        return agente
    agente["estado"] = "atendiendo"
    agente.update(_datos_lote(elegido, tarea_elegida))
    return agente


def _aprobadas_hoy(lotes, ahora):
    if not isinstance(ahora, datetime) or ahora.tzinfo is None:
        return 0
    try:
        dia = ahora.astimezone(LIMA).date()
    except (ValueError, OSError):
        return 0
    total = 0
    for lote in lotes:
        for evento in _eventos(lote):
            if not isinstance(evento, dict) or evento.get("evento") != "tarea_aprobada":
                continue
            hora = leer_hora(evento.get("hora"))
            if hora is None:
                continue
            try:
                if hora.astimezone(LIMA).date() == dia:
                    total += 1
            except (ValueError, OSError):
                continue
    return total


def calcular_oficina(equipo, lotes, ahora):
    """Agentes de la oficina con su estado actual y los que quedan fuera."""
    lotes = lotes if isinstance(lotes, list) else []
    filas_workers = []
    filas_revisores = []
    if isinstance(equipo, dict):
        workers = equipo.get("workers")
        revisores = equipo.get("revisores")
        filas_workers = workers if isinstance(workers, list) else []
        filas_revisores = revisores if isinstance(revisores, list) else []

    agentes = []
    indices = list(range(len(filas_workers)))
    con_trabajo = [
        indice for indice in indices
        if isinstance(filas_workers[indice], dict)
        and filas_workers[indice].get("estado") in ("trabajando", "pausado")
    ]
    sin_trabajo = [indice for indice in indices if indice not in con_trabajo]
    elegidos = sorted((con_trabajo + sin_trabajo)[:3])
    for posicion, indice in enumerate(elegidos, start=1):
        fila = filas_workers[indice]
        fila = fila if isinstance(fila, dict) else {}
        agentes.append(_worker(f"w{posicion}", fila, lotes, ahora))
    agentes.append(_capataz(lotes))
    agentes.append(_analista(lotes, ahora))
    for indice, fila in enumerate(filas_revisores[:3], start=1):
        fila = fila if isinstance(fila, dict) else {}
        agentes.append(_revisor(f"r{indice}", fila, lotes))

    fuera = {
        "workers": max(len(filas_workers) - 3, 0),
        "revisores": max(len(filas_revisores) - 3, 0),
    }
    return {
        "agentes": agentes,
        "fuera": fuera,
        "aprobadas_hoy": _aprobadas_hoy(lotes, ahora),
        "v": 1,
    }


def _hora_utc(ahora):
    if not isinstance(ahora, datetime) or ahora.tzinfo is None:
        return None
    try:
        return ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, OSError):
        return None


def oficina_de(raiz, ahora: datetime) -> dict:
    """Datos de la oficina leídos de las pizarras de ``raiz``."""
    raiz = Path(raiz)
    try:
        hijos = list(raiz.iterdir())
    except OSError:
        hijos = []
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
        pizarras.append((carpeta.name, pizarra.get("estado"), pizarra.get("eventos")))

    lotes = []
    for carpeta, estado, eventos in pizarras:
        lote = _lote_ahora(carpeta, estado, eventos, ahora)
        lote["eventos"] = _eventos_ahora(eventos)
        lotes.append(lote)

    equipos = leer_equipos(raiz)
    equipo = estado_de_equipos(equipos, lotes) if equipos is not None else None
    resultado = calcular_oficina(equipo, lotes, ahora)
    resultado["hora"] = _hora_utc(ahora)
    return resultado
