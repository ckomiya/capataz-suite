"""Lee lo que está haciendo el agente que tiene la posta.

Lee ``actividad.json`` de una carpeta de pizarra sin escribir ni lanzar nada.
Un archivo ausente, cortado o de otro turno no es un error: devuelve None.
"""
import json
from pathlib import Path

from monitor.pizarra import leer_hora

LIMITE_BYTES = 4000
QUIENES = ("worker", "revisor")


def _texto_no_vacio(valor):
    return valor if isinstance(valor, str) and valor.strip() else None


def _pasos(valor):
    if type(valor) is int and valor >= 0:
        return valor
    return None


def _hora(valor):
    return valor if leer_hora(valor) is not None else None


def _dentro(ruta, base):
    try:
        return ruta.resolve().is_relative_to(base)
    except (OSError, RuntimeError):
        return False


def leer_actividad(carpeta, posta: dict) -> dict | None:
    """Actividad válida del agente de la posta, o None."""
    if not isinstance(posta, dict):
        return None
    carpeta = Path(carpeta)
    ruta = carpeta / "actividad.json"
    try:
        base = carpeta.resolve()
    except (OSError, RuntimeError):
        return None
    if not _dentro(ruta, base):
        return None
    try:
        if ruta.stat().st_size > LIMITE_BYTES:
            return None
        dato = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError, RuntimeError):
        return None
    if not isinstance(dato, dict):
        return None
    quien = dato.get("quien")
    if dato.get("tarea") != posta.get("tarea") or quien != posta.get("de"):
        return None
    if quien not in QUIENES:
        return None
    accion = _texto_no_vacio(dato.get("accion"))
    if accion is None:
        return None
    return {
        "accion": accion,
        "archivo": _texto_no_vacio(dato.get("archivo")),
        "pasos": _pasos(dato.get("pasos")),
        "hora": _hora(dato.get("hora")),
    }
