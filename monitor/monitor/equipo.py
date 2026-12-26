"""Lector del equipo configurado de cada proyecto.

Lee los archivos ``equipo-<proyecto>.json`` de la raíz de las pizarras. Solo
lee: nunca escribe en la carpeta. Un archivo roto no impide leer los demás.
"""
import json
from pathlib import Path

LIMITE_BYTES = 100_000
CAMPOS_AGENTE = ("nombre", "alias", "herramienta", "version", "modelo", "maquina", "sistema", "estado")
ROLES = ("worker", "revisor")


def _texto(valor):
    """El valor si es texto; si falta o no lo es, None."""
    return valor if isinstance(valor, str) else None


def _grupo(valor):
    """Número de grupo (cada grupo tiene su principal); 1 si falta o no vale."""
    return valor if type(valor) is int and valor >= 1 else 1


def _agente(dato):
    """Agente con solo los campos conocidos; los demás no se copian."""
    agente = {campo: _texto(dato.get(campo)) for campo in CAMPOS_AGENTE}
    agente["grupo"] = _grupo(dato.get("grupo"))
    if dato.get("a_pedido") is True:
        agente["a_pedido"] = True
    return agente


def _rol(valor):
    """Lista de agentes de un rol; vacía si falta o no es lista."""
    if not isinstance(valor, list):
        return []
    return [_agente(elemento) for elemento in valor if isinstance(elemento, dict)]


def _entrada(ruta, ilegible, dato=None):
    """Elemento del resultado para un archivo de equipo."""
    dato = dato if isinstance(dato, dict) else {}
    roles = dato.get("roles")
    roles = roles if isinstance(roles, dict) else {}
    return {
        "archivo": ruta.name,
        "ilegible": ilegible,
        "proyecto": _texto(dato.get("proyecto")),
        "actualizado": _texto(dato.get("actualizado")),
        "roles": {rol: _rol(roles.get(rol)) for rol in ROLES},
    }


def _leer(ruta):
    """Entrada de un archivo de equipo, ilegible si no se puede leer entero."""
    try:
        if ruta.stat().st_size > LIMITE_BYTES:
            return _entrada(ruta, True)
        dato = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _entrada(ruta, True)
    if not isinstance(dato, dict):
        return _entrada(ruta, True)
    return _entrada(ruta, False, dato)


def _dentro(ruta, base):
    """True si la ruta, ya resueltos los enlaces, queda dentro de la raíz."""
    try:
        return ruta.resolve().is_relative_to(base)
    except (OSError, RuntimeError):
        return False


def listar_equipos(raiz):
    """Equipo configurado de cada proyecto en la raíz, por nombre de archivo.

    Solo mira archivos de la raíz llamados ``equipo-*.json``. Un enlace que
    apunta afuera de la raíz se ignora. Si la raíz no existe, devuelve [].
    """
    raiz = Path(raiz)
    try:
        hijos = list(raiz.iterdir())
        base = raiz.resolve()
    except OSError:
        return []
    equipos = []
    for hijo in hijos:
        nombre = hijo.name
        if not nombre.startswith("equipo-") or not nombre.endswith(".json"):
            continue
        if not _dentro(hijo, base) or not hijo.is_file():
            continue
        equipos.append(_leer(hijo))
    equipos.sort(key=lambda entrada: entrada["archivo"])
    return equipos
