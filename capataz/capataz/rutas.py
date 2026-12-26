"""Dónde están las fichas de la persona: aparte del programa, para que una actualización no las toque.

En orden: la carpeta de la variable CAPATAZ_FICHAS, `fichas/` dentro del capataz (git no la sigue) y `ejemplos/pi/`.
"""
from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "ejemplos" / "pi"


def carpeta_fichas(raiz: Path = RAIZ) -> Path:
    elegida = os.environ.get("CAPATAZ_FICHAS")
    if elegida and Path(elegida).expanduser().is_dir():
        return Path(elegida).expanduser().resolve()
    propia = Path(raiz) / "fichas"
    return propia if propia.is_dir() else Path(raiz) / "ejemplos" / "pi"


def junto_a(carpeta: Path, nombre: str) -> Path:
    """`reglas.toml` o `bolsas.toml` de esa carpeta; si no lo tiene, el de ejemplo."""
    propio = Path(carpeta) / nombre
    return propio if propio.exists() or not (EJEMPLOS / nombre).exists() else EJEMPLOS / nombre
