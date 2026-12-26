"""Servidor HTTP de solo lectura del monitor.

Sirve la página y el API en 127.0.0.1 con ``http.server``. Nunca escribe en la
carpeta de pizarras, no lanza procesos y no usa la red salvo para escuchar en
esa dirección local.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from monitor.ahora import ahora_de
from monitor.equipo import listar_equipos
from monitor.lotes import detalle_lote, listar_lotes, resolver_carpeta
from monitor.oficina import oficina_de
from monitor.rendimiento import rendimiento_de

CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; connect-src 'self'"
)
CSP_OFICINA = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
)
TEXTO = "text/plain; charset=utf-8"
JSON = "application/json; charset=utf-8"
HTML = "text/html; charset=utf-8"
TIPOS_OFICINA = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


def _host_valido(valor, permitidos=()):
    """True si la cabecera Host nombra a 127.0.0.1, localhost o un nombre permitido, con o sin puerto."""
    if not isinstance(valor, str):
        return False
    nombre = valor.strip().lower()
    if not nombre:
        return False
    if nombre.startswith("["):
        fin = nombre.find("]")
        if fin == -1:
            return False
        nombre = nombre[1:fin]
    elif ":" in nombre:
        nombre = nombre.rsplit(":", 1)[0]
    return nombre in ("127.0.0.1", "localhost") or nombre.rstrip(".") in permitidos


class _Manejador(BaseHTTPRequestHandler):
    """Atiende cada pedido: Host, método y ruta, en ese orden."""

    def log_message(self, format, *args):
        pass

    def _enviar(self, codigo, cuerpo, tipo, extra=None, csp=CSP):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", csp)
        for clave, valor in (extra or {}).items():
            self.send_header(clave, valor)
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            self.wfile.write(cuerpo)
        except OSError:
            pass

    def _json(self, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self._enviar(200, cuerpo, JSON)

    def _oficina(self, ruta):
        carpeta = self.server.oficina
        if carpeta is None:
            self._enviar(404, b"No encontrado\n", TEXTO, csp=CSP_OFICINA)
            return
        if ruta == "/oficina":
            self._enviar(301, b"", TEXTO, {"Location": "/oficina/"}, csp=CSP_OFICINA)
            return
        relativa = unquote(ruta[len("/oficina/"):])
        if not relativa:
            relativa = "privada.html"
        partes = relativa.split("/")
        if any(
            not parte or parte.startswith(".") or "\\" in parte or ":" in parte or "\x00" in parte
            for parte in partes
        ):
            self._enviar(404, b"No encontrado\n", TEXTO, csp=CSP_OFICINA)
            return
        tipo = TIPOS_OFICINA.get(Path(relativa).suffix.lower())
        if tipo is None:
            self._enviar(404, b"No encontrado\n", TEXTO, csp=CSP_OFICINA)
            return
        try:
            base = carpeta.resolve()
            archivo = (base / relativa).resolve()
            if not archivo.is_relative_to(base) or not archivo.is_file():
                self._enviar(404, b"No encontrado\n", TEXTO, csp=CSP_OFICINA)
                return
            contenido = archivo.read_bytes()
        except OSError:
            self._enviar(404, b"No encontrado\n", TEXTO, csp=CSP_OFICINA)
            return
        self._enviar(200, contenido, tipo, csp=CSP_OFICINA)

    def _ruta(self):
        ruta = self.path.split("?", 1)[0].split("#", 1)[0]
        raiz = self.server.raiz
        try:
            ahora = self.server.ahora()
            if ruta == "/oficina" or ruta.startswith("/oficina/"):
                self._oficina(ruta)
            elif ruta == "/":
                pagina = (Path(__file__).parent / "pagina.html").read_bytes()
                self._enviar(200, pagina, HTML)
            elif ruta == "/api/lotes":
                self._json(listar_lotes(raiz, ahora))
            elif ruta.startswith("/api/lotes/"):
                nombre = unquote(ruta[len("/api/lotes/"):])
                if not nombre or "/" in nombre or resolver_carpeta(raiz, nombre) is None:
                    self._enviar(404, b"No encontrado\n", TEXTO)
                    return
                detalle = detalle_lote(raiz, nombre, ahora)
                if detalle is None:
                    self._enviar(404, b"No encontrado\n", TEXTO)
                    return
                self._json(detalle)
            elif ruta == "/api/equipos":
                self._json(listar_equipos(raiz))
            elif ruta == "/api/rendimiento":
                self._json(rendimiento_de(raiz))
            elif ruta == "/api/ahora":
                self._json(ahora_de(raiz, ahora))
            elif ruta == "/api/oficina":
                self._json(oficina_de(raiz, ahora))
            else:
                self._enviar(404, b"No encontrado\n", TEXTO)
        except Exception:
            self._enviar(500, b"Error interno\n", TEXTO)

    def _atender(self):
        if not _host_valido(self.headers.get("Host"), self.server.permitidos):
            self._enviar(403, b"Prohibido\n", TEXTO)
            return
        if self.command != "GET":
            ruta = self.path.split("?", 1)[0].split("#", 1)[0]
            es_oficina = ruta == "/oficina" or ruta.startswith("/oficina/")
            if not (self.command == "HEAD" and es_oficina):
                self._enviar(405, b"Metodo no permitido\n", TEXTO, {"Allow": "GET"})
                return
        self._ruta()

    do_GET = _atender
    do_HEAD = _atender
    do_POST = _atender
    do_PUT = _atender
    do_DELETE = _atender
    do_PATCH = _atender
    do_OPTIONS = _atender


class _Servidor(ThreadingHTTPServer):
    """Servidor enhebrado que guarda la raíz de pizarras y la hora actual."""

    daemon_threads = True

    def __init__(self, direccion, raiz, ahora, permitidos, oficina):
        super().__init__(direccion, _Manejador)
        self.raiz = raiz
        self.ahora = ahora
        self.permitidos = permitidos
        self.oficina = oficina


def crear_servidor(raiz: Path, puerto: int = 8090, ahora=None, permitidos=(), oficina=None) -> ThreadingHTTPServer:
    """Servidor de solo lectura escuchando en 127.0.0.1."""
    if ahora is None:
        ahora = lambda: datetime.now(timezone.utc)
    nombres = frozenset(n.strip().lower().rstrip(".") for n in permitidos if n.strip().rstrip("."))
    carpeta = Path(oficina) if oficina is not None else None
    return _Servidor(("127.0.0.1", puerto), Path(raiz), ahora, nombres, carpeta)


def leer_argumentos(argv: list[str]) -> argparse.Namespace:
    """Lee --pizarras (obligatorio), --puerto (8090 por defecto), --host-permitido (repetible) y --oficina."""
    analizador = argparse.ArgumentParser(
        prog="monitor",
        description="Monitor de solo lectura de los lotes del capataz.",
    )
    analizador.add_argument("--pizarras", required=True)
    analizador.add_argument("--puerto", type=int, default=8090)
    analizador.add_argument("--host-permitido", action="append", default=[], metavar="NOMBRE",
                            help="nombre extra aceptado en la cabecera Host, p. ej. el de Tailscale")
    analizador.add_argument("--oficina", default=None, metavar="CARPETA",
                            help="carpeta de la escena privada que se sirve en /oficina/")
    return analizador.parse_args(argv)


def main(argv=None) -> int:
    """Arranca el servidor hasta Ctrl+C y devuelve 0."""
    args = leer_argumentos(sys.argv[1:] if argv is None else argv)
    extra = {}
    if args.host_permitido:
        extra["permitidos"] = args.host_permitido
    if args.oficina:
        extra["oficina"] = Path(args.oficina)
    servidor = crear_servidor(Path(args.pizarras), puerto=args.puerto, **extra)
    puerto = servidor.server_address[1]
    print(f"Monitor en http://127.0.0.1:{puerto}/")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0
