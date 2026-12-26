"""De quién es la posta de un lote.

Combina el estado, el registro y la hora actual para responder quién tiene la
posta, desde cuándo, qué conviene hacer y si el lote lleva demasiado tiempo
sin señales. Nunca lanza por datos incompletos.
"""
from datetime import datetime, timedelta, timezone

from monitor.frases import historia
from monitor.pizarra import leer_hora

UMBRAL_SIN_SENALES = timedelta(minutes=40)

# Cómo reintenta el capataz una pausa por cupo (su servicio): un poco después de la
# hora de renovación, o 6 horas más tarde si no la anotó.
MARGEN_RENOVACION = timedelta(minutes=2)
ESPERA_SIN_HORA = timedelta(hours=6)
MARGEN_ATRASO = timedelta(minutes=10)

EVENTOS_CONOCIDOS = frozenset({
    "lote_iniciado",
    "tarea_lanzada",
    "sesion_worker",
    "worker_termino",
    "cambios_recogidos",
    "compuerta_iniciada",
    "revisor_lanzado",
    "revision",
    "intento_fallido",
    "tarea_aprobada",
    "tarea_escalada",
    "tarea_bloqueada",
    "worker_sin_respuesta",
    "revisor_sin_respuesta",
    "pausa_por_cupo",
    "pausa_sesion_vieja",
    "reanudado",
    "intento_repetido_tras_corte",
    "lote_parado",
    "lote_reanudado_tras_parar",
    "rama_subida",
    "subida_fallida",
    "lote_terminado",
})


def esta_terminado(eventos):
    """True si el registro ya tiene un evento lote_terminado."""
    for evento in eventos or []:
        if isinstance(evento, dict) and evento.get("evento") == "lote_terminado":
            return True
    return False


def _hora(evento):
    """Texto ISO original de la hora del evento, o None si falta o no vale."""
    if not isinstance(evento, dict):
        return None
    texto = evento.get("hora")
    return texto if leer_hora(texto) is not None else None


def _ultimo_evento(eventos, nombre):
    """Último evento con ese nombre, o None."""
    if not isinstance(nombre, str):
        return None
    for evento in reversed(eventos):
        if evento.get("evento") == nombre:
            return evento
    return None


def _ultima_senal(eventos):
    """Hora ISO del último evento con hora válida, o None."""
    for evento in reversed(eventos):
        hora = _hora(evento)
        if hora is not None:
            return hora
    return None


def _sin_senales(ultima_senal, ahora):
    """True solo si la última señal supera el umbral, estrictamente."""
    ultima = leer_hora(ultima_senal)
    if ultima is None or not isinstance(ahora, datetime):
        return False
    try:
        return ahora - ultima > UMBRAL_SIN_SENALES
    except TypeError:
        return False


def _tareas(estado):
    """Tareas del estado como lista de objetos; vacía si falta o no vale."""
    tareas = estado.get("tareas")
    if not isinstance(tareas, list):
        return []
    return [tarea for tarea in tareas if isinstance(tarea, dict)]


def _sin_contestar(eventos):
    """True si la última pregunta de la pausa por Telegram sigue sin respuesta."""
    abierta = False
    for evento in eventos:
        nombre = evento.get("evento")
        if nombre == "pregunta_enviada":
            abierta = True
        elif nombre in ("respuesta_recibida", "pregunta_sin_respuesta", "pausa_por_cupo"):
            abierta = False
    return abierta


def _reintento(pausa, eventos, preguntando):
    """Momento (datetime con zona) en que el capataz vuelve a probar, o None si no se sabe."""
    renueva = pausa.get("renueva")
    if isinstance(renueva, (int, float)) and not isinstance(renueva, bool) and renueva > 0:
        try:
            return datetime.fromtimestamp(renueva, timezone.utc) + MARGEN_RENOVACION
        except (OverflowError, OSError, ValueError):
            return None
    if preguntando:  # sin hora de renovación, primero espera la respuesta
        return None
    ultima = leer_hora(_ultima_senal(eventos))
    return ultima + ESPERA_SIN_HORA if ultima is not None else None


def _marcar_cupo(posta, eventos, pausa, motivo, ahora):
    """Pausa por cupo: el capataz reintenta solo, no hay que relanzar."""
    preguntando = _sin_contestar(eventos)
    reintento = _reintento(pausa, eventos, preguntando)
    atrasado = False
    if reintento is not None:
        posta["reintento"] = reintento.isoformat()
        try:
            atrasado = ahora - reintento > MARGEN_ATRASO
        except TypeError:
            pass
    if atrasado:
        texto = ("El capataz ya debía haber vuelto a probar. Si no avanza, mirá en la Raspberry Pi: "
                 "journalctl -u capataz-lote.")
    elif preguntando:
        texto = "El capataz preguntó por Telegram qué hacer. Si no respondés, vuelve a probar solo."
    else:
        posta["de"] = "capataz"
        texto = "Esperando cupo: el capataz vuelve a probar solo. No hace falta relanzar."
    posta["que_hacer"] = f"Pausa: {motivo} {texto}"


def _marcar_persona(posta, eventos, pausa, ahora, parado):
    """Pausa o lote parado: la posta es de la persona, salvo que solo se espere cupo."""
    posta["de"] = "persona"
    if pausa is not None:
        motivo = None
        nombre = None
        if isinstance(pausa, dict):
            posta["tarea"] = pausa.get("tarea")
            nombre = pausa.get("evento")
            motivo = pausa.get("motivo")
            modelo = pausa.get("modelo")  # el que se quedó sin cupo, si la pizarra lo trae
            posta["modelo"] = modelo if isinstance(modelo, str) and modelo.strip() else None
        evento = _ultimo_evento(eventos, nombre)
        if evento is None and eventos:
            evento = eventos[-1]
        posta["desde"] = _hora(evento) if evento is not None else None
        if not (isinstance(motivo, str) and motivo.strip()):
            motivo = "sin datos"
        motivo = motivo.strip().rstrip(".") + "."
        if parado:
            _marcar_parado(posta, eventos)
            return
        if nombre == "pausa_por_cupo":
            _marcar_cupo(posta, eventos, pausa, motivo, ahora)
            return
        posta["que_hacer"] = f"Pausa: {motivo} Escribí /reanudar en Telegram para continuar."
        return
    _marcar_parado(posta, eventos)


def _marcar_parado(posta, eventos):
    evento = _ultimo_evento(eventos, "lote_parado")
    posta["desde"] = _hora(evento) if evento is not None else None
    posta["que_hacer"] = "Paraste el lote. Escribí /reanudar en Telegram para continuar."


def _marcar_terminado(posta, estado, eventos):
    """Lote terminado: nadie si todo está aprobado, la persona si quedan pendientes."""
    terminado = _ultimo_evento(eventos, "lote_terminado")
    posta["desde"] = _hora(terminado) if terminado is not None else None
    tareas = _tareas(estado)
    pendientes = [tarea for tarea in tareas if tarea.get("estado") != "aprobada"]
    if not pendientes:
        posta["de"] = "nadie"
        return
    posta["de"] = "persona"
    escaladas = [
        str(tarea.get("id"))
        for tarea in tareas
        if tarea.get("estado") == "escalada" and tarea.get("id") is not None
    ]
    if escaladas:
        posta["tarea"] = escaladas[0]
        posta["que_hacer"] = (
            "Abrí Claude Code para el cierre del lote. "
            f"Tareas escaladas: {', '.join(escaladas)}."
        )
    else:
        posta["que_hacer"] = "Abrí Claude Code para el cierre del lote."


def _marcar_en_curso(posta, eventos):
    """La posta la fija el último evento conocido que cambia de manos."""
    decisor = None
    for evento in eventos:
        if evento.get("evento") in EVENTOS_CONOCIDOS:
            decisor = evento
    if decisor is None:
        return
    nombre = decisor.get("evento")
    posta["tarea"] = decisor.get("tarea")
    if nombre in ("tarea_lanzada", "sesion_worker"):
        lanzada = _ultimo_evento(eventos, "tarea_lanzada")
        posta["de"] = "worker"
        posta["modelo"] = lanzada.get("modelo") if lanzada is not None else None
        posta["desde"] = _hora(lanzada) if lanzada is not None else None
    elif nombre == "compuerta_iniciada":
        posta["de"] = "compuerta"
        if decisor.get("caja") is True:
            posta["caja"] = True
        posta["desde"] = _hora(decisor)
    elif nombre == "revisor_lanzado":
        posta["de"] = "revisor"
        posta["desde"] = _hora(decisor)
        posta["modelo"] = decisor.get("modelo")
    else:
        posta["de"] = "capataz"
        posta["desde"] = _hora(decisor)


def ultima_respuesta(eventos):
    """{texto, hora} de lo último que la persona contestó a una pregunta del capataz, o None."""
    for evento in reversed(eventos):
        nombre = evento.get("evento")
        respuesta = str(evento.get("respuesta") or "")
        # «elegir», «volver» y «agenteN» son pasos del menú: lo que cuenta es el agente elegido.
        if nombre == "respuesta_recibida" and (respuesta in ("elegir", "volver") or respuesta.startswith("agente")):
            continue
        if nombre in ("respuesta_recibida", "agente_elegido"):
            return {"texto": historia([evento])[0]["frase"], "hora": _hora(evento)}
    return None


def calcular_posta(estado, eventos, ahora):
    """Decide de quién es la posta de un lote en el momento ``ahora``."""
    estado = estado if isinstance(estado, dict) else {}
    eventos = [evento for evento in eventos if isinstance(evento, dict)] if eventos else []
    posta = {
        "de": "capataz",
        "tarea": None,
        "desde": None,
        "modelo": None,
        "que_hacer": None,
        "reintento": None,
        "sin_senales": False,
        "ultima_senal": _ultima_senal(eventos),
    }

    dicho = ultima_respuesta(eventos)
    if dicho:  # solo está si la persona contestó algo
        posta["respuesta"] = dicho

    pausa = estado.get("pausa")
    if pausa is not None or estado.get("parado"):
        _marcar_persona(posta, eventos, pausa, ahora, bool(estado.get("parado")))
        return posta

    if esta_terminado(eventos):
        _marcar_terminado(posta, estado, eventos)
        return posta

    _marcar_en_curso(posta, eventos)
    posta["sin_senales"] = _sin_senales(posta["ultima_senal"], ahora)
    return posta
