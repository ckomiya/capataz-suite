"""Workers y equipo de revisores del capataz, y en qué está cada uno.

Lee ``equipos.json`` de la raíz de las pizarras, que escribe la web de configuración del capataz. Solo lee. Sin ese
archivo (o roto) no hay vista por workers: el monitor sigue mostrando las máquinas.
"""
import json
from pathlib import Path

LIMITE_BYTES = 200_000
ARCHIVO = "equipos.json"


def _texto(valor):
    return valor if isinstance(valor, str) and valor.strip() else None


def _objetos(valor):
    return [x for x in valor if isinstance(x, dict)] if isinstance(valor, list) else []


def _nombres(valor):
    return [x for x in valor if _texto(x)] if isinstance(valor, list) else []


def _miembro(dato):
    return {campo: _texto(dato.get(campo)) for campo in ("maquina", "programa", "modelo", "modo")}


def leer_equipos(raiz):
    """{workers, revisores, proyectos} con solo los campos conocidos, o None."""
    ruta = Path(raiz) / ARCHIVO
    try:
        if not ruta.resolve().is_relative_to(Path(raiz).resolve()) or ruta.stat().st_size > LIMITE_BYTES:
            return None
        dato = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError, RuntimeError):
        return None
    if not isinstance(dato, dict):
        return None
    return {
        "workers": [{"nombre": w["nombre"], "miembros": [_miembro(m) for m in _objetos(w.get("miembros"))]}
                    for w in _objetos(dato.get("workers")) if _texto(w.get("nombre"))],
        "revisores": [{"nombre": r["nombre"], **{k: _texto(r.get(k)) for k in ("maquina", "programa", "modelo")}}
                      for r in _objetos(dato.get("revisores")) if _texto(r.get("nombre"))],
        "proyectos": [{"proyecto": p["proyecto"], "workers": _nombres(p.get("workers")),
                       "excluidos": _nombres(p.get("excluidos"))}
                      for p in _objetos(dato.get("proyectos")) if _texto(p.get("proyecto"))],
    }


def _agente_en_uso(estado, rol):
    agentes = [a for a in _objetos(estado.get("agentes")) if a.get("rol") == rol]
    en_uso = estado.get(f"agente_{rol}")
    agente = next((a for a in agentes if a.get("nombre") == en_uso), None)
    if agente is None and agentes:
        agente = agentes[0]
    return agente or {}


def _nombre_en_lote(estado, rol):
    """El nombre visible (worker o revisor) del agente en uso de ese rol en un lote."""
    return _texto(_agente_en_uso(estado, rol).get("alias"))


def _resumen(lote):
    return {"carpeta": lote["carpeta"], "proyecto": _texto(lote["estado"].get("proyecto")),
            "lote": _texto(lote["estado"].get("lote")), "tarea": _texto((lote["posta"] or {}).get("tarea"))}


def _orden(lote):
    """Primero lo que está en marcha; entre iguales, la señal más reciente."""
    peso = {"en_curso": 2, "pausado": 1, "parado": 1}.get(lote["situacion"], 0)
    hora = lote["hora"].timestamp() if lote["hora"] is not None else 0.0
    return (peso, hora, lote["carpeta"])


HACIENDO = {"worker": "programando", "compuerta": "probando", "revisor": "en revisión"}


def estado_de_equipos(equipos, lotes):
    """Cada worker y cada revisor con lo que hace ahora. ``lotes``: [{carpeta, estado, posta, situacion, hora}]."""
    ordenados = sorted(lotes, key=_orden, reverse=True)
    workers = []
    for w in equipos["workers"]:
        suyo = next((x for x in ordenados if _nombre_en_lote(x["estado"], "worker") == w["nombre"]), None)
        principal = w["miembros"][0] if w["miembros"] else {}
        fila = {**w, "estado": "libre", "carpeta": None, "proyecto": None, "lote": None, "tarea": None,
                "haciendo": None, "maquina": principal.get("maquina"), "modelo": principal.get("modelo")}
        if suyo and suyo["situacion"] != "libre":
            posta = suyo["posta"] or {}
            estado = {"pausado": "pausado", "parado": "parado"}.get(suyo["situacion"], "trabajando")
            if estado == "trabajando" and posta.get("sin_senales"):
                estado = "detenido"
            en_uso = _agente_en_uso(suyo["estado"], "worker")   # puede ser un respaldo
            fila.update(_resumen(suyo), estado=estado, haciendo=HACIENDO.get(posta.get("de")),
                        maquina=_texto(en_uso.get("maquina")), modelo=_texto(en_uso.get("modelo")))
        workers.append(fila)
    revisores = []
    for r in equipos["revisores"]:
        fila = {**r, "estado": "libre", "carpeta": None, "proyecto": None, "lote": None, "tarea": None}
        for x in ordenados:
            posta = x["posta"] or {}
            # el turno del revisor cubre las pruebas y la revisión
            if (x["situacion"] == "en_curso" and not posta.get("sin_senales")
                    and posta.get("de") in ("compuerta", "revisor")
                    and _nombre_en_lote(x["estado"], "revisor") == r["nombre"]):
                fila.update(_resumen(x), estado="ocupado")
                break
        revisores.append(fila)
    return {"workers": workers, "revisores": revisores, "proyectos": equipos["proyectos"]}
