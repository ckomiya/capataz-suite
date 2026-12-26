"""Envía a PERLA, la oficina pública, un resumen mínimo de lo que muestra el monitor.

Lee ``/api/oficina`` del monitor (solo en 127.0.0.1) y arma un resumen nuevo copiando únicamente palabras de listas
cerradas, el nombre del agente si son de 2 a 14 letras y un número de proyecto. Ningún texto del monitor (tareas,
títulos, modelos, máquinas, avisos) sale de la Pi. No abre puertos: solo hace un PUT por HTTPS a la dirección dada.
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

IDS = ("w1", "w2", "w3", "capataz", "analista", "r1", "r2", "r3")
ESTADOS = ("programando", "revisando", "probando", "coordinando", "atendiendo", "esperando", "festejando", "libre")
MAX_PROYECTOS = 6
# KV gratis admite 1000 escrituras al día: un cambio como mucho cada 2 minutos y un latido cada 5 dan 720.
ENTRE_CAMBIOS = 120
LATIDO = 300
PAUSA = 20
AGENTE = "capataz-perla/1"  # Cloudflare rechaza el que pone urllib por defecto


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_abrir = urllib.request.build_opener(_SinRedireccion).open


def _programa(modelo):
    if not isinstance(modelo, str) or "/" not in modelo:
        return None
    proveedor = modelo.split("/", 1)[0]
    return proveedor if proveedor in ("kilo", "claude") else "opencode"


def numero_de(proyectos, nombre, ahora):
    """Número del 1 al 6 que PERLA cambia por un nombre ficticio. ``proyectos``: {nombre: [número, visto]}."""
    if nombre not in proyectos:
        libres = set(range(1, MAX_PROYECTOS + 1)) - {n for n, _ in proyectos.values()}
        if libres:
            numero = min(libres)
        else:  # el proyecto que hace más tiempo no aparece cede su número
            viejo = min(proyectos, key=lambda p: proyectos[p][1])
            numero = proyectos.pop(viejo)[0]
        proyectos[nombre] = [numero, ahora]
    proyectos[nombre][1] = ahora
    return proyectos[nombre][0]


def resumir(oficina, proyectos, ahora):
    """El resumen público sin la hora, o None si la respuesta del monitor no sirve."""
    if not isinstance(oficina, dict) or oficina.get("v") != 1 or not isinstance(oficina.get("agentes"), list):
        return None
    agentes = []
    for dato in oficina["agentes"]:
        if not isinstance(dato, dict) or dato.get("id") not in IDS or dato.get("estado") not in ESTADOS:
            continue
        ficha = {"id": dato["id"], "estado": dato["estado"]}
        nombre = dato.get("nombre")
        if isinstance(nombre, str) and 2 <= len(nombre) <= 14 and nombre.isalpha():
            ficha["nombre"] = nombre
        if ficha["id"][0] in "wr" and len(ficha["id"]) == 2 and _programa(dato.get("modelo")):
            ficha["programa"] = _programa(dato.get("modelo"))
        proyecto = dato.get("proyecto")
        if ficha["estado"] != "libre" and isinstance(proyecto, str) and proyecto:
            ficha["proyecto"] = numero_de(proyectos, proyecto, ahora)
        agentes.append(ficha)
    return {"v": 1, "agentes": agentes}


def toca_enviar(resumen, ultimo, hace):
    """``ultimo``: lo último enviado (o None); ``hace``: segundos desde entonces."""
    if ultimo is None:
        return True
    return hace >= LATIDO or (resumen != ultimo and hace >= ENTRE_CAMBIOS)


def leer_monitor(url):
    with _abrir(url, timeout=10) as r:
        return json.load(r)


def enviar(destino, clave, resumen, ahora):
    hora = datetime.fromtimestamp(ahora, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pedido = urllib.request.Request(
        destino, data=json.dumps({**resumen, "hora": hora}, ensure_ascii=False).encode(), method="PUT",
        headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json", "User-Agent": AGENTE})
    with _abrir(pedido, timeout=15):
        pass


def _leer_proyectos(ruta):
    try:
        dato = json.loads(ruta.read_text(encoding="utf-8"))
        return {p: [int(n), float(v)] for p, (n, v) in dato.items() if 1 <= int(n) <= MAX_PROYECTOS}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


class Emisor:
    def __init__(self, monitor, destino, clave, estado, leer=leer_monitor, mandar=enviar, reloj=time.time):
        self.monitor, self.destino, self.clave = monitor, destino, clave
        self.archivo = Path(estado) / "proyectos.json"
        self.leer, self.mandar, self.reloj = leer, mandar, reloj
        self.proyectos = _leer_proyectos(self.archivo)
        self.ultimo, self.cuando, self.fallo = None, None, None

    def paso(self):
        """Una vuelta. Si el monitor no responde no se envía nada: PERLA se queda con la hora detenida."""
        ahora = self.reloj()
        try:
            antes = {p: n for p, (n, _) in self.proyectos.items()}
            resumen = resumir(self.leer(self.monitor), self.proyectos, ahora)
            if resumen is None:
                raise ValueError("respuesta del monitor sin agentes")
            if {p: n for p, (n, _) in self.proyectos.items()} != antes:
                self.archivo.write_text(json.dumps(self.proyectos), encoding="utf-8")
            hace = float("inf") if self.cuando is None else ahora - self.cuando
            if hace >= ENTRE_CAMBIOS and toca_enviar(resumen, self.ultimo, hace):
                self.cuando = ahora  # aun si falla: un error no debe gastar el cupo reintentando
                self.mandar(self.destino, self.clave, resumen, ahora)
                self.ultimo = resumen
                self._avisar(None)  # solo un envío logrado cuenta como restablecido
        except Exception as e:  # el servicio sigue; se anota la clase del error, nunca su contenido
            self._avisar(f"{type(e).__name__} {getattr(e, 'code', '')}".strip())

    def _avisar(self, fallo):
        if fallo != self.fallo:
            print(f"perla: {fallo or 'envío restablecido'}", file=sys.stderr, flush=True)
        self.fallo = fallo


def main(argv=None):
    p = argparse.ArgumentParser(prog="capataz.perla", description="Envía el resumen público a PERLA.")
    p.add_argument("--destino", required=True, help="dirección https de PERLA, terminada en /estado")
    p.add_argument("--clave-archivo", required=True, type=Path)
    p.add_argument("--estado", required=True, type=Path, help="carpeta donde recordar el número de cada proyecto")
    p.add_argument("--monitor", default="http://127.0.0.1:8090/api/oficina")
    a = p.parse_args(argv)
    if urllib.parse.urlsplit(a.destino).scheme != "https":
        p.error("--destino debe empezar con https://")
    clave = a.clave_archivo.read_text(encoding="utf-8").strip()
    emisor = Emisor(a.monitor, a.destino, clave, a.estado)
    while True:
        emisor.paso()
        time.sleep(PAUSA)


if __name__ == "__main__":
    sys.exit(main())
