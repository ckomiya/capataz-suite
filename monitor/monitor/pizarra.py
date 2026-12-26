"""Lector tolerante de carpetas de pizarra.

Solo lee: nunca escribe en la carpeta. Datos incompletos no son errores: la
última línea del registro puede estar cortada, un archivo puede faltar y un
JSON inválido se devuelve como ausente.
"""
import json
from datetime import datetime
from pathlib import Path


def leer_hora(texto):
    """Convierte una hora ISO 8601 (acepta sufijo Z) en datetime con zona.

    Devuelve None si falta, no es texto, no trae zona o es inválida.
    """
    if not isinstance(texto, str):
        return None
    valor = texto.strip()
    if not valor:
        return None
    if valor[-1] in ("Z", "z"):
        valor = valor[:-1] + "+00:00"
    try:
        hora = datetime.fromisoformat(valor)
    except ValueError:
        return None
    if hora.tzinfo is None:
        return None
    return hora


def _leer_objeto(ruta):
    """Lee un archivo JSON que debe contener un objeto: (valor, ilegible)."""
    try:
        dato = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, True
    if not isinstance(dato, dict):
        return None, True
    return dato, False


def _leer_eventos(ruta):
    """Eventos del registro en orden, saltando líneas vacías o que no sean objeto."""
    try:
        texto = ruta.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return []
    eventos = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea:
            continue
        try:
            evento = json.loads(linea)
        except ValueError:
            continue
        if isinstance(evento, dict):
            eventos.append(evento)
    return eventos


def leer_pizarra(carpeta):
    """Devuelve estado, eventos y cuota de una pizarra, o None si no lo es."""
    carpeta = Path(carpeta)
    ruta_estado = carpeta / "estado.json"
    if not ruta_estado.exists():
        return None
    estado, ilegible = _leer_objeto(ruta_estado)
    cuota, _ = _leer_objeto(carpeta / "cuota.json")
    return {
        "estado": estado,
        "eventos": _leer_eventos(carpeta / "registro.jsonl"),
        "cuota": cuota,
        "ilegible": ilegible,
    }
