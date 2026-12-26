"""Rendimiento de cada modelo como worker y como revisor.

Suma lo ocurrido en varios lotes a partir de sus estados y registros. Tolera
datos incompletos o mal formados y nunca convierte un dato ausente en 0.
"""
from pathlib import Path

from monitor.consumo import sumar
from monitor.lotes import resolver_carpeta
from monitor.pizarra import leer_hora, leer_pizarra

ROLES = ("worker", "revisor")
ESTADOS_SIN_RESPUESTA = frozenset({
    "sin_actividad",
    "tiempo_agotado",
    "sin_conexion",
    "error",
})


def _texto(valor):
    return valor if isinstance(valor, str) else None


def _numero(valor):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return valor


def _clave_tarea(evento):
    valor = evento.get("tarea")
    if isinstance(valor, (str, int)) and not isinstance(valor, bool):
        return valor
    return None


def _fila(filas, rol, modelo):
    clave = (rol, modelo)
    fila = filas.get(clave)
    if fila is None:
        fila = {
            "rol": rol,
            "modelo": modelo,
            "agentes": set(),
            "usos": 0,
            "tareas": set(),
            "aprobadas": 0,
            "a_la_primera": 0 if rol == "worker" else None,
            "rechazos": 0 if rol == "revisor" else None,
            "sin_respuesta": 0,
            "sin_cupo": 0,
            "segundos": [],
            "tokens": [],
        }
        filas[clave] = fila
    return fila


def _alias(estado, rol, nombre):
    lista = estado.get("agentes")
    if isinstance(lista, list):
        elegido = None
        for dato in lista:
            if not isinstance(dato, dict) or dato.get("nombre") != nombre:
                continue
            if dato.get("rol") == rol:
                elegido = dato
                break
            if elegido is None:
                elegido = dato
        if isinstance(elegido, dict):
            alias = elegido.get("alias")
            if isinstance(alias, str) and alias:
                return alias
    return nombre


def _anotar_agente(fila, evento, estado, rol):
    nombre = _texto(evento.get("agente"))
    if nombre:
        fila["agentes"].add(_alias(estado, rol, nombre))


def _cerrar(abiertos, evento, tarea):
    if "tarea" in evento and evento.get("tarea") is not None:
        return abiertos.pop(tarea, None)
    if not abiertos:
        return None
    ultima = next(reversed(abiertos))
    return abiertos.pop(ultima)


def _segundos_entre(desde, hasta):
    inicio = leer_hora(desde)
    fin = leer_hora(hasta)
    if inicio is None or fin is None:
        return None
    return (fin - inicio).total_seconds()


def _tokens(totales):
    if totales is not None and all(valor is None for valor in totales.values()):
        return None
    return totales


def _anotar_revision(fila, abierto, evento):
    fila["tokens"].append(evento.get("tokens"))
    segundos = _segundos_entre(abierto.get("hora"), evento.get("hora"))
    if segundos is not None:
        fila["segundos"].append(segundos)


def _procesar_lote(filas, indice, estado, eventos):
    estado = estado if isinstance(estado, dict) else {}
    if not isinstance(eventos, (list, tuple)):
        eventos = []
    abiertos_worker = {}
    abiertos_revisor = {}
    ultimo_lanzamiento = {}
    tareas_con_fallo = set()

    for evento in eventos:
        if not isinstance(evento, dict):
            continue
        tipo = evento.get("evento")
        tarea = _clave_tarea(evento)

        if tipo == "tarea_lanzada":
            modelo = _texto(evento.get("modelo"))
            fila = _fila(filas, "worker", modelo)
            fila["usos"] += 1
            fila["tareas"].add((indice, tarea))
            _anotar_agente(fila, evento, estado, "worker")
            ultimo_lanzamiento[tarea] = modelo
            abiertos_worker[tarea] = {"modelo": modelo}

        elif tipo == "worker_termino":
            modelo = _texto(evento.get("modelo"))
            fila = _fila(filas, "worker", modelo)
            _anotar_agente(fila, evento, estado, "worker")
            fila["tokens"].append(evento.get("tokens"))
            estado_termino = evento.get("estado")
            if estado_termino == "terminada":
                segundos = _numero(evento.get("segundos"))
                if segundos is not None:
                    fila["segundos"].append(segundos)
            abierto = _cerrar(abiertos_worker, evento, tarea)
            if abierto is not None:
                salida = _fila(filas, "worker", abierto["modelo"])
                if estado_termino == "limite_cupo":
                    salida["sin_cupo"] += 1
                elif estado_termino in ESTADOS_SIN_RESPUESTA:
                    salida["sin_respuesta"] += 1

        elif tipo == "agente_cambiado" and evento.get("quien") == "worker":
            abierto = _cerrar(abiertos_worker, evento, tarea)
            if abierto is not None:
                fila = _fila(filas, "worker", abierto["modelo"])
                _anotar_agente(fila, evento, estado, "worker")
                motivo = evento.get("motivo")
                if isinstance(motivo, str) and "cupo" in motivo.lower():
                    fila["sin_cupo"] += 1
                else:
                    fila["sin_respuesta"] += 1

        elif tipo == "tarea_aprobada":
            if tarea in ultimo_lanzamiento:
                fila = _fila(filas, "worker", ultimo_lanzamiento[tarea])
                fila["aprobadas"] += 1
                if tarea not in tareas_con_fallo:
                    fila["a_la_primera"] += 1
                _anotar_agente(fila, evento, estado, "worker")

        elif tipo == "intento_fallido":
            tareas_con_fallo.add(tarea)

        elif tipo == "revisor_lanzado":
            modelo = _texto(evento.get("modelo"))
            fila = _fila(filas, "revisor", modelo)
            fila["usos"] += 1
            fila["tareas"].add((indice, tarea))
            _anotar_agente(fila, evento, estado, "revisor")
            abiertos_revisor[tarea] = {
                "modelo": modelo,
                "hora": evento.get("hora"),
            }

        elif tipo == "revisor_sin_respuesta":
            abierto = _cerrar(abiertos_revisor, evento, tarea)
            if abierto is not None:
                fila = _fila(filas, "revisor", abierto["modelo"])
                _anotar_agente(fila, evento, estado, "revisor")
                fila["sin_respuesta"] += 1

        elif tipo == "agente_cambiado" and evento.get("quien") == "revisor":
            abierto = _cerrar(abiertos_revisor, evento, tarea)
            if abierto is not None:
                fila = _fila(filas, "revisor", abierto["modelo"])
                _anotar_agente(fila, evento, estado, "revisor")
                motivo = evento.get("motivo")
                if isinstance(motivo, str) and "cupo" in motivo.lower():
                    fila["sin_cupo"] += 1
                else:
                    fila["sin_respuesta"] += 1

        elif tipo == "revision":
            decision = evento.get("decision")
            if decision in ("pausa_cupo", "aprobado", "escalar"):
                abierto = _cerrar(abiertos_revisor, evento, tarea)
                if abierto is not None:
                    fila = _fila(filas, "revisor", abierto["modelo"])
                    _anotar_agente(fila, evento, estado, "revisor")
                    if decision == "pausa_cupo":
                        fila["sin_cupo"] += 1
                    elif decision == "aprobado":
                        fila["aprobadas"] += 1
                        _anotar_revision(fila, abierto, evento)
                    else:
                        fila["rechazos"] += 1
                        _anotar_revision(fila, abierto, evento)


def calcular_rendimiento(pizarras: list) -> list:
    """Rendimiento por rol y modelo sumando todos los lotes recibidos."""
    filas = {}
    if not isinstance(pizarras, (list, tuple)):
        return []
    for indice, par in enumerate(pizarras):
        if not isinstance(par, (list, tuple)) or len(par) < 2:
            continue
        _procesar_lote(filas, indice, par[0], par[1])

    ordenadas = sorted(
        filas.values(),
        key=lambda fila: (
            ROLES.index(fila["rol"]),
            -fila["usos"],
            fila["modelo"] is None,
            fila["modelo"] or "",
        ),
    )
    resultado = []
    for fila in ordenadas:
        segundos = fila["segundos"]
        medio = round(sum(segundos) / len(segundos), 1) if segundos else None
        resultado.append({
            "rol": fila["rol"],
            "modelo": fila["modelo"],
            "agentes": sorted(fila["agentes"]),
            "usos": fila["usos"],
            "tareas": len(fila["tareas"]),
            "aprobadas": fila["aprobadas"],
            "a_la_primera": fila["a_la_primera"],
            "rechazos": fila["rechazos"],
            "sin_respuesta": fila["sin_respuesta"],
            "sin_cupo": fila["sin_cupo"],
            "segundos_medio": medio,
            "tokens": _tokens(sumar(fila["tokens"])),
        })
    return resultado


def rendimiento_de(raiz) -> dict:
    """Rendimiento sumado de todas las pizarras legibles dentro de ``raiz``."""
    raiz = Path(raiz)
    try:
        hijos = list(raiz.iterdir())
    except OSError:
        return {"lotes": 0, "filas": []}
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
        pizarras.append((pizarra.get("estado"), pizarra.get("eventos")))
    return {"lotes": len(pizarras), "filas": calcular_rendimiento(pizarras)}
