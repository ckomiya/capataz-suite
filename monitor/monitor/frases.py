"""Frases cortas en español para la historia de un lote.

Cada evento del registro se convierte en una frase en pasado, con la tarea
cuando exista. Los textos de la pizarra se devuelven tal cual: son datos y
escaparlos le corresponde a la página.
"""
from monitor.pizarra import leer_hora


def _texto(valor):
    """Texto usable de un campo: None si falta, está vacío o vale cero."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return str(valor) if valor else None
    if isinstance(valor, str):
        valor = valor.strip()
        return valor or None
    return None


def _tarea(evento):
    return _texto(evento.get("tarea"))


def _motivo(evento):
    return _texto(evento.get("motivo"))


def _con_dato(texto, dato):
    return f"{texto} {dato}" if dato else texto


def _de_tarea(texto, tarea):
    return f"{texto} de {tarea}" if tarea else texto


def _en_tarea(texto, tarea):
    return f"{texto} en {tarea}" if tarea else texto


def _con_motivo(texto, motivo):
    return f"{texto}: {motivo}" if motivo else texto


def _lote_iniciado(evento):
    lote = _texto(evento.get("lote"))
    return f"Empezó el lote {lote}" if lote else "Empezó un lote"


def _tarea_lanzada(evento):
    tarea = _tarea(evento)
    return f"Entregó {tarea} al worker" if tarea else "Entregó la tarea al worker"


def _sesion_worker(evento):
    return _en_tarea("El worker abrió su sesión", _tarea(evento))


def _worker_termino(evento):
    base = _con_dato("El worker terminó", _tarea(evento))
    estado = _texto(evento.get("estado"))
    return f"{base} ({estado})" if estado else base


def _cambios_recogidos(evento):
    archivos = evento.get("archivos")
    if isinstance(archivos, list) and archivos:
        cuantos = len(archivos)
        nombre = "archivo" if cuantos == 1 else "archivos"
        base = f"El capataz recogió {cuantos} {nombre}"
    else:
        base = "El capataz recogió los cambios"
    return _de_tarea(base, _tarea(evento))


def _compuerta_iniciada(evento):
    return _con_dato("La compuerta empezó a revisar", _tarea(evento))


def _revisor_lanzado(evento):
    return _con_dato("El revisor empezó a revisar", _tarea(evento))


def _revision(evento):
    frase = _veredicto(evento)
    if evento.get("en_caja") is not True:
        return frase
    # Si el revisor llegó a juzgar, la compuerta ya había dado las pruebas por buenas.
    pasaron = _texto(evento.get("decision")) in ("aprobado", "escalar")
    return frase + (" · pruebas pasadas en la caja" if pasaron else " · pruebas corridas en la caja")


def _veredicto(evento):
    tarea = _tarea(evento)
    decision = _texto(evento.get("decision"))
    motivo = _motivo(evento)
    if decision == "aprobado":
        return _con_dato("El revisor aprobó", tarea)
    if decision == "escalar":
        return _con_motivo(_con_dato("El revisor escaló", tarea), motivo)
    if decision == "rechazo_compuerta":
        return _con_motivo(_con_dato("La compuerta rechazó", tarea), motivo)
    if decision == "fallo_pruebas":
        return _con_motivo(_con_dato("La compuerta rechazó", tarea), "fallaron las pruebas")
    if decision == "pausa_cupo":
        return _en_tarea("El revisor se quedó sin cupo", tarea)
    return _con_dato("El revisor revisó", tarea)


def _intento_fallido(evento):
    intento = _texto(evento.get("intento"))
    base = f"Falló el intento {intento}" if intento else "Falló un intento"
    return _con_motivo(_de_tarea(base, _tarea(evento)), _motivo(evento))


def _tarea_aprobada(evento):
    return _con_dato("La tarea", _tarea(evento)) + " entró en la rama del lote"


def _tarea_escalada(evento):
    return _con_dato("La tarea", _tarea(evento)) + " se escaló a Claude"


def _tarea_bloqueada(evento):
    base = _con_dato("La tarea", _tarea(evento)) + " quedó bloqueada"
    depende = evento.get("depende_de")
    if isinstance(depende, str):
        depende = [depende]
    if not isinstance(depende, list):
        return base
    nombres = [texto for texto in (_texto(x) for x in depende) if texto]
    return f"{base} por {', '.join(nombres)}" if nombres else base


def _worker_sin_respuesta(evento):
    base = _en_tarea("El worker no respondió", _tarea(evento))
    return _con_motivo(base, _motivo(evento))


def _revisor_sin_respuesta(evento):
    base = _en_tarea("El revisor no respondió", _tarea(evento))
    return _con_motivo(base, _motivo(evento))


def _reanudado(evento):
    return "Se reanudó el lote"


def _intento_repetido_tras_corte(evento):
    intento = _texto(evento.get("intento"))
    base = f"Se repitió el intento {intento}" if intento else "Se repitió el intento"
    return _de_tarea(base, _tarea(evento)) + " tras un corte"


def _pausa_por_cupo(evento):
    return _en_tarea("Pausa por cupo", _tarea(evento))


def _pausa_sesion_vieja(evento):
    return _en_tarea("Pausa por sesión vieja", _tarea(evento))


def _pregunta_enviada(evento):
    if evento.get("reenviada") is True:
        return "El capataz volvió a preguntar por Telegram qué hacer"
    return "El capataz preguntó por Telegram qué hacer"


_RESPUESTAS = {"esperar": "Esperar", "reintentar": "Reintentar ahora", "otro_modelo": "Usar otro modelo",
               "elegir": "Elegir agente", "volver": "Volver", "parar": "Parar el lote"}


def _respuesta_recibida(evento):
    respuesta = _texto(evento.get("respuesta"))
    return _con_motivo("Respondiste", _RESPUESTAS.get(respuesta, respuesta))


def _pregunta_sin_respuesta(evento):
    return "Nadie respondió la pregunta"


def _pausa_espera(evento):
    return "El lote quedó esperando a que vuelva el cupo"


def _modelo_cambiado_por_decision(evento):
    return _con_dato("Se cambió de modelo", _texto(evento.get("nuevo_modelo")))


def _agente_elegido(evento):
    quien = "revisor" if evento.get("quien") == "revisor" else "worker"
    return _con_dato(f"Elegiste el {quien}", _texto(evento.get("agente")))


def _aviso_fallido(evento):
    return "No se pudo hablar con Telegram"


def _lote_parado(evento):
    return "Mandaste parar el lote"


def _lote_reanudado_tras_parar(evento):
    return "Mandaste seguir el lote"


def _rama_subida(evento):
    return _con_dato("Se subió la rama", _texto(evento.get("rama")))


def _subida_fallida(evento):
    return _con_dato("Falló la subida de la rama", _texto(evento.get("rama")))


def _agente_cambiado(evento):
    quien = "El revisor" if evento.get("quien") == "revisor" else "El worker"
    de = _texto(evento.get("de"))
    a = _texto(evento.get("a"))
    if de and a:
        base = f"{quien} cambió de {de} a {a}"
    else:
        base = f"{quien} cambió de agente"
    return _con_motivo(base, _motivo(evento))


def _lote_terminado(evento):
    return "Terminó el lote"


_PLANTILLAS = {
    "lote_iniciado": _lote_iniciado,
    "tarea_lanzada": _tarea_lanzada,
    "sesion_worker": _sesion_worker,
    "worker_termino": _worker_termino,
    "cambios_recogidos": _cambios_recogidos,
    "compuerta_iniciada": _compuerta_iniciada,
    "revisor_lanzado": _revisor_lanzado,
    "revision": _revision,
    "intento_fallido": _intento_fallido,
    "tarea_aprobada": _tarea_aprobada,
    "tarea_escalada": _tarea_escalada,
    "tarea_bloqueada": _tarea_bloqueada,
    "worker_sin_respuesta": _worker_sin_respuesta,
    "revisor_sin_respuesta": _revisor_sin_respuesta,
    "pausa_por_cupo": _pausa_por_cupo,
    "pausa_sesion_vieja": _pausa_sesion_vieja,
    "reanudado": _reanudado,
    "intento_repetido_tras_corte": _intento_repetido_tras_corte,
    "pregunta_enviada": _pregunta_enviada,
    "respuesta_recibida": _respuesta_recibida,
    "pregunta_sin_respuesta": _pregunta_sin_respuesta,
    "pausa_espera": _pausa_espera,
    "modelo_cambiado_por_decision": _modelo_cambiado_por_decision,
    "aviso_fallido": _aviso_fallido,
    "lote_parado": _lote_parado,
    "agente_elegido": _agente_elegido,
    "lote_reanudado_tras_parar": _lote_reanudado_tras_parar,
    "rama_subida": _rama_subida,
    "subida_fallida": _subida_fallida,
    "agente_cambiado": _agente_cambiado,
    "lote_terminado": _lote_terminado,
}


def frase(evento):
    """Frase corta en español para un evento del registro."""
    if not isinstance(evento, dict):
        return "evento sin nombre"
    nombre = evento.get("evento")
    if not isinstance(nombre, str) or not nombre.strip():
        return "evento sin nombre"
    plantilla = _PLANTILLAS.get(nombre)
    if plantilla is None:
        return nombre
    return plantilla(evento)


def historia(eventos):
    """Frase y hora de cada evento, lo más nuevo primero (orden del registro)."""
    if not eventos:
        return []
    resultado = []
    for evento in reversed(eventos):
        if isinstance(evento, dict):
            nombre = evento.get("evento")
            if not isinstance(nombre, str) or not nombre.strip():
                nombre = None
            hora = evento.get("hora")
            if leer_hora(hora) is None:
                hora = None
        else:
            nombre = None
            hora = None
        resultado.append({"hora": hora, "evento": nombre, "frase": frase(evento)})
    return resultado
