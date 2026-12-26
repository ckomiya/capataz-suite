"""Demostración de capataz-suite con datos inventados: sin Raspberry Pi, sin claves y sin modelos de IA.

    python3 demo.py

Hace de capataz: escribe lotes inventados en una carpeta temporal, con el mismo formato que el de verdad, y abre el
monitor y la oficina para mirarlos. Va unas cinco veces más rápido que un lote real. Ctrl+C la termina y borra la carpeta.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VELOCIDAD = 5
DESCANSO_S = 400   # entre un lote y el siguiente, antes de acelerar

EQUIPO = {
    "workers": [
        {"nombre": "BRUNO", "miembros": [{"maquina": "pi", "programa": "opencode", "modelo": "opencode/modelo-a-free"}]},
        {"nombre": "TEO", "miembros": [{"maquina": "laptop", "programa": "opencode", "modelo": "opencode/modelo-b-free"}]},
        {"nombre": "LEO", "miembros": [{"maquina": "mini-pc", "programa": "kilo", "modelo": "kilo/modelo-c-free"}]},
    ],
    "revisores": [
        {"nombre": "VERA", "maquina": "pi", "programa": "opencode", "modelo": "opencode/modelo-d-free"},
        {"nombre": "NOA", "maquina": "pi", "programa": "kilo", "modelo": "kilo/modelo-e-free"},
        {"nombre": "IRIS", "maquina": "pi", "programa": "opencode", "modelo": "openrouter/modelo-f-free"},
    ],
    "proyectos": [
        {"proyecto": "tienda-demo", "workers": ["BRUNO"], "excluidos": []},
        {"proyecto": "biblioteca-demo", "workers": ["TEO"], "excluidos": []},
        {"proyecto": "recetas-demo", "workers": ["LEO"], "excluidos": []},
    ],
}
ENCARGOS = {
    "tienda-demo": [("Guardar productos", "productos"), ("Buscar por nombre o código", "buscar"),
                    ("Avisar cuando queda poco stock", "stock"), ("Exportar el inventario a CSV", "exportar"),
                    ("Aplicar descuentos por cantidad", "descuentos")],
    "biblioteca-demo": [("Registrar préstamos", "prestamos"), ("Calcular multas por atraso", "multas"),
                        ("Reservar un libro prestado", "reservas"), ("Listar los libros más pedidos", "ranking")],
    "recetas-demo": [("Leer recetas en Markdown", "lector"), ("Escalar porciones", "porciones"),
                     ("Armar la lista de compras", "compras")],
}


def _escribir(ruta: Path, dato: dict) -> None:
    """De una sola vez, para que el monitor nunca lea un archivo a medias."""
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def _agente(rol: str, nombre: str, dato: dict) -> dict:
    return {"rol": rol, "nombre": nombre.lower(), "alias": nombre, "herramienta": dato["programa"], "version": None,
            "modelo": dato["modelo"], "maquina": dato["maquina"], "sistema": "linux"}


class Lote:
    """Un lote inventado. ``vida`` lo recorre paso a paso y va soltando cuántos segundos dura cada uno."""

    def __init__(self, raiz: Path, proyecto: str, numero: int, ocupados: set[str], escala: bool = False):
        self.proyecto, self.numero, self.ocupados, self.escala = proyecto, numero, ocupados, escala
        self.id = f"L-{numero:03d}"
        self.carpeta = raiz / f"{proyecto}-{self.id}"
        self.azar = random.Random(f"{proyecto}{numero}")
        self.reloj = lambda: datetime.now(timezone.utc)
        self.ultima = datetime.min.replace(tzinfo=timezone.utc)
        dueno = next(p for p in EQUIPO["proyectos"] if p["proyecto"] == proyecto)["workers"][0]
        worker = next(w for w in EQUIPO["workers"] if w["nombre"] == dueno)
        self.modelo = worker["miembros"][0]["modelo"]
        self.revisores = [r for r in EQUIPO["revisores"] if r["modelo"] != self.modelo]
        self.tareas = [{"id": f"T{n}", "titulo": titulo, "depende_de": [], "estado": "pendiente", "fallos": [],
                        "commit": None, "intentos": 0, "modelo_worker": None, "segundos_worker": 0.0,
                        "segundos_revisor": 0.0, "tokens_worker": None, "tokens_revisor": None}
                       for n, (titulo, _) in enumerate(ENCARGOS[proyecto], start=1)]
        self.estado = {
            "lote": self.id, "proyecto": proyecto, "rama": f"lote-{self.id}", "pausa": None, "tareas": self.tareas,
            "agentes": [_agente("worker", dueno, worker["miembros"][0]),
                        *(_agente("revisor", r["nombre"], r) for r in self.revisores)],
            "agente_worker": dueno.lower(), "agente_revisor": self.revisores[0]["nombre"].lower(),
        }

    def _hora(self) -> str:
        return self.reloj().isoformat(timespec="seconds")

    def _hora_de(self, evento: str) -> str:
        """La oficina festeja una aprobación durante un minuto: a esta velocidad taparía la tarea siguiente. Por eso
        el veredicto se anota un poco antes, sin adelantarse a lo ya escrito."""
        hora = self.reloj()
        if evento in ("revision", "tarea_aprobada"):
            hora = max(self.ultima, hora - timedelta(seconds=45))
        self.ultima = hora
        return hora.isoformat(timespec="seconds")

    def anotar(self, evento: str, **campos) -> None:
        _escribir(self.carpeta / "estado.json", self.estado)
        with (self.carpeta / "registro.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"hora": self._hora_de(evento), "evento": evento, **campos}, ensure_ascii=False) + "\n")

    def _actividad(self, tarea: str, quien: str, agente: str, accion: str, archivo: str | None, pasos: int) -> None:
        _escribir(self.carpeta / "actividad.json", {"hora": self._hora(), "tarea": tarea, "quien": quien,
                                                    "agente": agente, "accion": accion, "archivo": archivo, "pasos": pasos})

    def _tokens(self, tarea: dict, rol: str, entrada: tuple[int, int], salida: tuple[int, int]) -> dict:
        nuevos = {"entrada": self.azar.randint(*entrada), "salida": self.azar.randint(*salida), "razonamiento": 0,
                  "cache_lectura": self.azar.randint(20_000, 90_000), "cache_escritura": 0}
        antes = tarea[f"tokens_{rol}"] or {}
        tarea[f"tokens_{rol}"] = {k: antes.get(k, 0) + v for k, v in nuevos.items()}
        return nuevos

    def _trabajar(self, tarea: dict, quien: str, agente: str, segundos: float, acciones: list[tuple[str, str]]):
        for paso, (accion, archivo) in enumerate(acciones, start=1):
            self._actividad(tarea["id"], quien, agente, accion, archivo, paso * 3)
            yield segundos / len(acciones)
        (self.carpeta / "actividad.json").unlink(missing_ok=True)

    def _intento(self, tarea: dict, archivo: str, intento: int, rechazo: str | None):
        codigo, prueba = f"app/{archivo}.py", f"tests/test_{archivo}.py"
        tarea.update(estado="en_curso", intentos=intento, modelo_worker=self.modelo)
        self.anotar("tarea_lanzada", tarea=tarea["id"], intento=intento, modelo=self.modelo)
        segundos = float(self.azar.randint(200, 420))
        yield from self._trabajar(tarea, "worker", self.estado["agente_worker"], segundos, [
            ("leyendo", codigo), ("editando", codigo), ("editando", prueba), ("ejecutando", prueba)])
        tarea["segundos_worker"] += segundos
        self.anotar("worker_termino", tarea=tarea["id"], estado="terminada", segundos=segundos, modelo=self.modelo,
                    tokens=self._tokens(tarea, "worker", (9_000, 24_000), (1_500, 5_000)))
        self.anotar("cambios_recogidos", tarea=tarea["id"], archivos=[codigo, prueba], commit=f"{self.azar.getrandbits(160):040x}")
        self.anotar("compuerta_iniciada", tarea=tarea["id"], caja=True)
        yield 60.0
        while not (libres := [r for r in self.revisores if r["nombre"] not in self.ocupados]):
            yield 20.0
        revisor = self.azar.choice(libres)
        self.ocupados.add(revisor["nombre"])
        self.estado["agente_revisor"] = revisor["nombre"].lower()
        self.anotar("revisor_lanzado", tarea=tarea["id"], modelo=revisor["modelo"])
        segundos = float(self.azar.randint(120, 260))
        yield from self._trabajar(tarea, "revisor", self.estado["agente_revisor"], segundos,
                                  [("leyendo", codigo), ("leyendo", prueba)])
        self.ocupados.discard(revisor["nombre"])
        tarea["segundos_revisor"] += segundos
        self.anotar("revision", tarea=tarea["id"], decision="escalar" if rechazo else "aprobado", motivo=rechazo or "",
                    intentos_revisor=1, segundos=segundos, en_caja=True,
                    tokens=self._tokens(tarea, "revisor", (5_000, 14_000), (300, 1_200)))
        if rechazo:
            tarea["fallos"].append(rechazo)
            self.anotar("intento_fallido", tarea=tarea["id"], intento=intento, motivo=rechazo)
        else:
            tarea.update(estado="aprobada", commit=f"{self.azar.getrandbits(160):040x}")
            self.anotar("tarea_aprobada", tarea=tarea["id"], commit=tarea["commit"])
        yield 15.0

    def vida(self):
        self.carpeta.mkdir(parents=True)
        inicio = self.reloj() - timedelta(minutes=9)
        _escribir(self.carpeta / "cuota.json", {"lote": self.id, "anotaciones": [{
            "tipo": "pedido", "sesiones": ["sesion-inventada"], "ponderado": 96_000, "sin_cache": 41_000,
            "tokens": {"input_tokens": 60, "output_tokens": 11_000, "cache_read_input_tokens": 180_000,
                       "cache_creation_input_tokens": 18_000},
            "modelos": ["claude-modelo"], "inicio": inicio.isoformat(), "fin": (inicio + timedelta(minutes=6)).isoformat()}]})
        self.anotar("lote_iniciado", lote=self.id, base="a" * 40)
        yield 5.0
        dificil = self.azar.randrange(len(self.tareas))
        for n, tarea in enumerate(self.tareas):
            archivo = ENCARGOS[self.proyecto][n][1]
            motivos = []
            if n == dificil:
                motivos = ["Falta probar qué pasa con una lista vacía."]
                if self.escala:
                    motivos += ["El mensaje de error no dice qué dato falta."]
            for intento, motivo in enumerate(motivos, start=1):
                yield from self._intento(tarea, archivo, intento, motivo)
            if len(motivos) == 2:
                tarea["estado"] = "escalada"
                self.anotar("tarea_escalada", tarea=tarea["id"], fallos=2)
            else:
                yield from self._intento(tarea, archivo, len(motivos) + 1, None)
        self.anotar("lote_terminado", estados={t["id"]: t["estado"] for t in self.tareas})


class Simulacion:
    """Lotes ya terminados y uno en marcha por worker, que al acabar deja paso al siguiente."""

    def __init__(self, raiz: Path):
        self.raiz, self.ocupados = raiz, set()
        ahora = datetime.now(timezone.utc)
        _escribir(raiz / "equipos.json", EQUIPO)
        for p in EQUIPO["proyectos"]:
            lote = Lote(raiz, p["proyecto"], 1, set())
            por_rol = {rol: [{**a, "estado": "activo"} for a in lote.estado["agentes"] if a["rol"] == rol]
                       for rol in ("worker", "revisor")}
            _escribir(raiz / f"equipo-{p['proyecto']}.json",
                      {"proyecto": p["proyecto"], "actualizado": ahora.isoformat(), "roles": por_rol})
        for proyecto, numero, horas, escala in (("recetas-demo", 1, 30, False), ("tienda-demo", 1, 27, False),
                                                ("biblioteca-demo", 1, 7, False), ("tienda-demo", 2, 5, False),
                                                ("recetas-demo", 2, 3, True)):
            self._adelantar(Lote(raiz, proyecto, numero, set(), escala), ahora - timedelta(hours=horas))
        # Dos lotes a medias, cada uno en un momento distinto, y un tercero que empieza ahora.
        self.marcha = {
            "tienda-demo": self._a_medias("tienda-demo", 3, "tarea_aprobada", 2, ahora),
            "biblioteca-demo": self._a_medias("biblioteca-demo", 2, "revisor_lanzado", 2, ahora),
            "recetas-demo": Lote(raiz, "recetas-demo", 3, self.ocupados).vida(),
        }
        self.numeros = {"tienda-demo": 3, "biblioteca-demo": 2, "recetas-demo": 3}
        self.turnos = {p: 0.0 for p in self.marcha}

    @staticmethod
    def _adelantar(lote: Lote, inicio: datetime) -> None:
        pasado = [0.0]
        lote.reloj = lambda: inicio + timedelta(seconds=pasado[0])
        for segundos in lote.vida():
            pasado[0] += segundos

    def _a_medias(self, proyecto: str, numero: int, evento: str, veces: int, ahora: datetime):
        """El lote avanzado hasta la vez pedida de ese evento, que acaba de ocurrir."""
        with tempfile.TemporaryDirectory() as ensayo:   # primero se mide cuánto tarda en llegar
            duracion = sum(self._hasta(Lote(Path(ensayo), proyecto, numero, set()), evento, veces)[1])
        lote = Lote(self.raiz, proyecto, numero, self.ocupados)
        pasado = [ahora - timedelta(seconds=duracion)]
        lote.reloj = lambda: pasado[0]
        vida, _ = self._hasta(lote, evento, veces, pasado)
        lote.reloj = lambda: datetime.now(timezone.utc)
        return vida

    @staticmethod
    def _hasta(lote: Lote, evento: str, veces: int, pasado: list | None = None):
        vida, pasos = lote.vida(), []
        vistos = 0
        anotar = lote.anotar

        def contar(nombre, **campos):
            nonlocal vistos
            vistos += nombre == evento
            anotar(nombre, **campos)
        lote.anotar = contar
        for segundos in vida:
            if vistos >= veces:
                break
            pasos.append(segundos)
            if pasado:
                pasado[0] += timedelta(seconds=segundos)
        lote.anotar = anotar
        return vida, pasos

    def avanzar(self, ahora: float) -> None:
        """Da el siguiente paso de cada lote al que ya le toca."""
        for proyecto, turno in self.turnos.items():
            if ahora < turno:
                continue
            segundos = next(self.marcha[proyecto], None)
            if segundos is None:
                self.numeros[proyecto] += 1
                self.marcha[proyecto] = Lote(self.raiz, proyecto, self.numeros[proyecto], self.ocupados).vida()
                segundos = DESCANSO_S
            self.turnos[proyecto] = ahora + segundos / VELOCIDAD


def comprobar(direccion: str) -> list[str]:
    """Pide las páginas y los datos, como haría el navegador. Devuelve lo que falla."""
    fallas = []
    for ruta in ("/", "/oficina/", "/oficina/index.html", "/oficina/js/ajustes.js", "/api/lotes", "/api/ahora",
                 "/api/rendimiento", "/api/oficina"):
        try:
            with urllib.request.urlopen(direccion + ruta, timeout=10) as r:
                cuerpo = r.read()
        except OSError as e:
            fallas.append(f"{ruta}: {e}")
            continue
        if ruta == "/api/oficina":
            estados = {a["id"]: a["estado"] for a in json.loads(cuerpo)["agentes"]}
            if len(estados) != 8 or estados["w1"] == "libre" or estados["w2"] is None:
                fallas.append(f"{ruta}: la oficina no muestra trabajo: {estados}")
    return fallas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Monitor y oficina con datos inventados.")
    p.add_argument("--puerto", type=int, default=8090)
    p.add_argument("--comprobar", action="store_true", help="arranca, pide cada página una vez y termina")
    a = p.parse_args(argv)
    if sys.version_info < (3, 11):
        print("Hace falta Python 3.11 o más nuevo.")
        return 2
    sys.path.insert(0, str(RAIZ / "monitor"))
    from monitor.servidor import crear_servidor

    with tempfile.TemporaryDirectory(prefix="capataz-demo-") as carpeta:
        simulacion = Simulacion(Path(carpeta))
        try:
            servidor = crear_servidor(Path(carpeta), puerto=0 if a.comprobar else a.puerto, oficina=RAIZ / "oficina")
        except OSError:
            print(f"El puerto {a.puerto} está ocupado. Prueba con otro: python3 demo.py --puerto 8099")
            return 1
        direccion = f"http://127.0.0.1:{servidor.server_address[1]}"
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            if a.comprobar:
                fallas = comprobar(direccion)
                print("\n".join(fallas) or "La demostración funciona.")
                return 1 if fallas else 0
            print(f"Datos inventados, unas {VELOCIDAD} veces más rápido que un lote real.\n\n"
                  f"  Monitor          {direccion}/\n"
                  f"  Oficina privada  {direccion}/oficina/\n"
                  f"  Oficina pública  {direccion}/oficina/index.html\n\nCtrl+C para terminar.", flush=True)
            while True:
                simulacion.avanzar(time.monotonic())
                time.sleep(0.5)
        except KeyboardInterrupt:
            print()
            return 0
        finally:
            servidor.shutdown()
            servidor.server_close()


if __name__ == "__main__":
    sys.exit(main())
