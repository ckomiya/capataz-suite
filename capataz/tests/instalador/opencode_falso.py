#!/usr/bin/python3
"""OpenCode de mentira para probar la instalación sin gastar cupo: hace siempre la misma tarea y siempre la aprueba.

En el puerto 4096 es el worker (escribe `resta` y sus pruebas en la carpeta actual); en otro, el revisor.
"""
import base64
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.19.6"
MODELOS = ("deepseek-v4.1-flash-free", "mimo-v2.6-flash-free")
CODIGO = "\n\ndef resta(a, b):\n    return a - b\n"
PRUEBAS = ("from calculo import resta\n\n\ndef test_resta():\n    assert resta(5, 3) == 2\n\n\n"
           "def test_resta_negativa():\n    assert resta(3, 5) == -2\n")
puerto = 0
mensajes: dict[str, list] = {}


def trabajar(sid: str) -> None:
    if puerto == 4096:
        archivo = Path("calculo.py")
        if "def resta" not in archivo.read_text(encoding="utf-8"):
            archivo.write_text(archivo.read_text(encoding="utf-8").rstrip("\n") + CODIGO, encoding="utf-8")
        Path("tests/test_resta.py").write_text(PRUEBAS, encoding="utf-8")
        texto = "Listo."
    else:
        texto = "Cumple los criterios.\nVEREDICTO: APROBADO"
    mensajes[sid].append({"info": {"role": "assistant", "tokens": {"input": 10, "output": 5}},
                          "parts": [{"type": "text", "text": texto}]})


class Api(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, dato, codigo=200):
        cuerpo = json.dumps(dato).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def atender(self):
        cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        esperado = base64.b64encode(f"opencode:{os.environ['OPENCODE_SERVER_PASSWORD']}".encode()).decode()
        if self.headers.get("Authorization") != "Basic " + esperado:
            return self.responder({}, 401)
        partes = self.path.strip("/").split("/")
        if self.path == "/global/health":
            return self.responder({"healthy": True, "version": VERSION})
        if self.path in ("/config/providers", "/provider"):
            return self.responder({"providers": [{"id": "opencode", "models": {m: {} for m in MODELOS}}]})
        if self.path == "/session/status":
            return self.responder({})
        if self.path == "/session" and self.command == "POST":
            sid = f"ses_{len(mensajes) + 1}"
            mensajes[sid] = []
            return self.responder({"id": sid})
        if len(partes) == 3 and partes[1] in mensajes:
            if partes[2] == "prompt_async":
                json.loads(cuerpo)
                trabajar(partes[1])
                return self.responder({})
            if partes[2] == "message":
                return self.responder(mensajes[partes[1]])
            if partes[2] == "abort":
                return self.responder(True)
        return self.responder({}, 404)

    do_GET = do_POST = atender


if __name__ == "__main__":
    if "--version" in sys.argv:
        print(VERSION)
    elif sys.argv[1:2] == ["models"]:
        print("\n".join("opencode/" + m for m in MODELOS))
    elif sys.argv[1:2] == ["serve"]:
        os.umask(0)
        puerto = int(sys.argv[sys.argv.index("--port") + 1])
        ThreadingHTTPServer(("127.0.0.1", puerto), Api).serve_forever()
