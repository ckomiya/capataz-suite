"""Avisos por Telegram (paso 6e): el capataz avisa y, si el cupo se agota, pregunta con botones.

Solo biblioteca estándar. El token se lee del archivo de la ficha en cada llamada: no se guarda en el objeto, no se
imprime y ningún mensaje de error lleva la dirección (que lo contiene). Un fallo de Telegram nunca cambia el
resultado de un lote.

Preguntas (T6): cada una lleva un número y se anota en estado.json ANTES de enviarla. Al tocar un botón se guarda la
respuesta, después se avanza el offset de getUpdates y solo entonces se actúa. Al reiniciar, una pregunta sin
respuesta se vuelve a hacer con el mismo número. Solo se atiende el chat de la ficha. El configurador (a través del
lanzador) y `capataz responder` añaden la respuesta a respuestas.jsonl en la pizarra (un archivo aparte, para no pisar
estado.json). Vale la primera respuesta que registra el lote, venga de donde venga; al cerrarse la pregunta, el mensaje
de Telegram pierde los botones y dice qué se eligió, a qué hora y desde dónde. Un toque tardío recibe lo mismo.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from contextlib import nullcontext, suppress
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

from .servicio import Detenido

ETIQUETAS = {"esperar": "Esperar", "reintentar": "Reintentar ahora", "otro_modelo": "Usar otro modelo aprobado",
             "elegir": "Elegir agente", "volver": "Volver", "parar": "Parar el lote"}
ORIGENES = {"telegram": "Telegram", "configurador": "el configurador", "terminal": "la terminal",
            "archivo": "la terminal"}
ESPERA_MAX_S = 12 * 3600


class ErrorAvisos(Exception):
    pass


class Telegram:
    def __init__(self, token_archivo: str | Path, chat_id: int, url: str = "https://api.telegram.org",
                 abrir=None, tiempo_s: float = 15.0):
        self.token_archivo, self.chat_id, self.url = Path(token_archivo).expanduser(), int(chat_id), url.rstrip("/")
        self.abrir, self.tiempo_s = abrir or urllib.request.urlopen, tiempo_s

    def __repr__(self) -> str:
        return f"Telegram(chat={self.chat_id})"

    def _token(self) -> str:
        try:
            token = self.token_archivo.read_text(encoding="utf-8").strip()
        except OSError as e:
            raise ErrorAvisos(f"no se pudo leer el archivo del token ({self.token_archivo}): {type(e).__name__}") from None
        if not token:
            raise ErrorAvisos(f"el archivo del token está vacío ({self.token_archivo})")
        return token

    def _llamar(self, metodo: str, datos: dict, tiempo_s: float):
        req = urllib.request.Request(f"{self.url}/bot{self._token()}/{metodo}", data=json.dumps(datos).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            with self.abrir(req, timeout=tiempo_s) as r:
                cuerpo = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise ErrorAvisos(f"Telegram respondió {e.code} a {metodo}") from None
        except (urllib.error.URLError, OSError, ValueError) as e:  # `from None`: la excepción original lleva la dirección
            raise ErrorAvisos(f"sin respuesta válida de Telegram en {metodo} ({type(e).__name__})") from None
        if not isinstance(cuerpo, dict) or not cuerpo.get("ok"):
            descripcion = str(cuerpo.get("description", "")) if isinstance(cuerpo, dict) else ""
            raise ErrorAvisos(f"Telegram rechazó {metodo}: {descripcion[:120]}")
        return cuerpo.get("result")

    def enviar(self, texto: str, botones: list[tuple[str, str]] | None = None) -> int:
        """botones = [(dato, etiqueta)], uno por fila. Devuelve el id del mensaje."""
        datos: dict = {"chat_id": self.chat_id, "text": texto[:3900], "disable_web_page_preview": True}
        if botones:
            datos["reply_markup"] = {"inline_keyboard": [[{"text": e, "callback_data": d}] for d, e in botones]}
        r = self._llamar("sendMessage", datos, self.tiempo_s)
        try:
            return int(r["message_id"])
        except (KeyError, TypeError, ValueError):
            raise ErrorAvisos("Telegram no devolvió el id del mensaje") from None

    def cerrar_mensaje(self, mensaje: int, texto: str) -> None:
        """Cambia el texto de una pregunta y le quita los botones. Si falla no importa: un toque ya no hace nada."""
        with suppress(ErrorAvisos, OSError):
            self._llamar("editMessageText", {"chat_id": self.chat_id, "message_id": mensaje, "text": texto[:3900],
                                             "disable_web_page_preview": True}, self.tiempo_s)

    def actualizaciones(self, offset: int, espera_s: float) -> list[dict]:
        r = self._llamar("getUpdates", {"offset": offset, "timeout": int(espera_s),
                                        "allowed_updates": ["callback_query", "message"]}, espera_s + self.tiempo_s)
        return r if isinstance(r, list) else []

    def confirmar_toque(self, id_toque: str, texto: str) -> None:
        try:
            self._llamar("answerCallbackQuery", {"callback_query_id": id_toque, "text": texto[:150]}, self.tiempo_s)
        except ErrorAvisos:
            pass  # solo quita el relojito del botón: si falla no importa

    def es_mi_chat(self, update: dict) -> bool:
        cb = update.get("callback_query")
        mensaje = (cb or {}).get("message") or update.get("message") or {}
        return (mensaje.get("chat") or {}).get("id") == self.chat_id


def canal_desde_ficha(avisos: dict | None, abrir=None) -> tuple[Telegram | None, str]:
    """(canal, aviso). Canal None si la ficha no usa Telegram o falta el chat; el aviso dice por qué."""
    avisos = avisos or {}
    if avisos.get("canal") != "telegram":
        return None, ""
    chat = avisos.get("chat_id")
    if chat is None and avisos.get("chat_id_archivo"):
        try:
            chat = int(Path(avisos["chat_id_archivo"]).expanduser().read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return None, "no se pudo leer un número en chat_id_archivo: no habrá avisos por Telegram"
    if not isinstance(chat, int) or isinstance(chat, bool):
        return None, "la ficha no trae chat_id ni chat_id_archivo: no habrá avisos por Telegram"
    return Telegram(avisos["token_archivo"], chat, abrir=abrir), ""


MAX_ENLACE = 1800  # el enlace viaja dentro de un aviso de Telegram, que se corta a los 3900 caracteres


def enlace_comparar(remoto: str | None, principal: str, rama: str, titulo: str = "",
                    lineas: list[str] | tuple = ()) -> str | None:
    """Enlace de GitHub para abrir el PR de la rama del lote, o None si el remoto no es de GitHub.

    Con `titulo` y `lineas`, el PR se abre con esos campos ya escritos. Si el enlace queda muy largo se quitan
    líneas del final.
    """
    m = re.fullmatch(r"(?:git@github\.com:|https://github\.com/)([\w.-]+)/([\w.-]+?)(?:\.git)?", remoto or "")
    if not m:
        return None
    enlace = f"https://github.com/{m.group(1)}/{m.group(2)}/compare/{principal}...{rama}?expand=1"
    if not titulo:
        return enlace
    quedan = list(lineas)
    while True:
        cuerpo = "\n".join(quedan + (["(resto en informe.md)"] if len(quedan) < len(lineas) else []))
        completo = enlace + "&" + urlencode({"title": titulo, "body": cuerpo}, quote_via=quote)
        if len(completo) <= MAX_ENLACE or not quedan:
            return completo
        quedan.pop()


# --- respuestas por archivo (configurador, terminal o el toque que leyó otro lote) ----------------------
def guardar_respuesta_archivo(carpeta: Path, pregunta: int, respuesta: str, ahora: str,
                              origen: str = "terminal") -> None:
    ruta = Path(carpeta) / "respuestas.jsonl"
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps({"hora": ahora, "pregunta": pregunta, "respuesta": respuesta, "origen": origen},
                           ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def leer_respuesta_archivo(carpeta: Path, pregunta: int, opciones: list[str]) -> tuple[str, str] | None:
    """(respuesta, origen) de la primera respuesta válida a esa pregunta."""
    ruta = Path(carpeta) / "respuestas.jsonl"
    if not ruta.exists():
        return None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(linea)
        except ValueError:
            continue
        if r.get("pregunta") == pregunta and r.get("respuesta") in opciones:
            return r["respuesta"], str(r.get("origen") or "archivo")
    return None


# --- desde dónde se hizo cada cosa -----------------------------------------------------------------------
def anotar_decision(carpeta: Path, accion: str, origen: str) -> None:
    """Lo que la persona decidió sobre un lote, para mostrarlo en el configurador. Archivo aparte: lo escriben varios."""
    linea = {"hora": _ahora(), "accion": accion, "origen": origen}
    with suppress(OSError), open(Path(carpeta) / "decisiones.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(linea, ensure_ascii=False) + "\n")


def ultima_decision(carpeta: Path) -> dict | None:
    try:
        lineas = (Path(carpeta) / "decisiones.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for linea in reversed(lineas):
        with suppress(ValueError):
            d = json.loads(linea)
            if isinstance(d, dict) and d.get("accion"):
                return d
    return None


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hora_corta(hora: object) -> str:
    """HH:MM en la hora de la máquina, o «» si no hay dato."""
    try:
        return datetime.fromisoformat(str(hora)).astimezone().strftime("%H:%M")
    except ValueError:
        return ""


def nombre_origen(origen: object) -> str:
    return ORIGENES.get(str(origen), str(origen))


def explicar_cierre(q: dict | None) -> str:
    """Lo que se le dice a quien responde una pregunta que ya no espera respuesta."""
    if not q or not q.get("respuesta"):
        return "Esta pregunta ya se cerró. No se hizo nada."
    hora = hora_corta(q.get("hora"))
    return (f"Ya se respondió desde {nombre_origen(q.get('fuente'))}{f' a las {hora}' if hora else ''}: "
            f"{_nombre_respuesta(q, q['respuesta'])}")


def _nombre_respuesta(q: dict, respuesta: str) -> str:
    return (q.get("etiquetas") or {}).get(respuesta) or ETIQUETAS.get(respuesta, respuesta)


# --- la pregunta -----------------------------------------------------------------------------------------
def decidir(p, canal, tarea: str, quien: str, texto: str, opciones: list[str], *args, **opcionales) -> tuple[str, str]:
    """`_preguntar`, y al cerrarse la pregunta (también si vence o se detiene el lote) la cierra en Telegram."""
    try:
        respuesta, fuente = _preguntar(p, canal, tarea, quien, texto, opciones, *args, **opcionales)
    except Detenido:
        _cerrar(p, canal, tarea, quien, "Lote detenido desde el configurador.")
        raise
    if fuente != "sin_canal":
        _cerrar(p, canal, tarea, quien, "Se cerró sin respuesta.")
    return respuesta, fuente


def _cerrar(p, canal, tarea: str, quien: str, sin_respuesta: str) -> None:
    q = next((x for x in reversed(p.estado.get("preguntas", [])) if x["tarea"] == tarea and x["quien"] == quien), None)
    if q is None:
        return
    if q["respuesta"] is None:
        q["cerrada"] = True
        p.guardar()
        final = sin_respuesta
    else:
        final = f"✔ {_nombre_respuesta(q, q['respuesta'])} · desde {nombre_origen(q['fuente'])} · {hora_corta(q['hora'])}"
    if canal is not None and q["mensaje"] is not None:
        canal.cerrar_mensaje(q["mensaje"], f"Pregunta {q['n']}: {q['texto']}\n\n{final}")


def _preguntar(p, canal, tarea: str, quien: str, texto: str, opciones: list[str], espera_max_s: float = ESPERA_MAX_S,
            sondeo_s: float = 20.0, reloj=time.monotonic, dormir=time.sleep, turnos=None,
            etiquetas: dict | None = None) -> tuple[str, str]:
    """Pregunta qué hacer y espera la respuesta. Devuelve (respuesta, fuente).

    fuente: telegram | configurador | terminal | archivo (sin origen anotado) | sin_respuesta (pasó la espera máxima) | sin_canal. Sin respuesta la decisión es «esperar».
    `p` es la pizarra (estado, guardar, anotar, carpeta).
    """
    nombres = {**ETIQUETAS, **(etiquetas or {})}
    preguntas = p.estado.setdefault("preguntas", [])
    q = next((x for x in preguntas if x["respuesta"] is None and x["tarea"] == tarea and x["quien"] == quien), None)
    reenviada = q is not None
    if q is None:
        q = {"n": len(preguntas) + 1, "tarea": tarea, "quien": quien, "opciones": list(opciones),
             "mensaje": None, "respuesta": None, "fuente": None}
        preguntas.append(q)
    anterior = q["mensaje"]  # el de antes de un corte: se le quitan los botones al repetir la pregunta
    q.update(opciones=list(opciones), etiquetas={o: nombres[o] for o in opciones}, texto=texto, mensaje=None)
    q.pop("cerrada", None)
    p.guardar()  # numerada y anotada ANTES de enviarla
    if canal is None:
        p.anotar("pregunta_sin_canal", pregunta=q["n"])
        return "esperar", "sin_canal"
    mia = turnos.registrar(p.carpeta) if turnos else ""  # con varios lotes, el toque dice de cuál es
    if not reenviada:
        with _turno(turnos):
            _vaciar(p, canal, turnos, mia)  # un toque viejo (de otro lote) no debe contestar una pregunta nueva

    avisado = False
    try:
        botones = [(f"{q['n']}:{o}" + (f":{mia}" if mia else ""), nombres[o]) for o in opciones]
        q["mensaje"] = canal.enviar(f"Pregunta {q['n']}: {texto}", botones)
        p.guardar()
        p.anotar("pregunta_enviada", pregunta=q["n"], reenviada=reenviada)
        if anterior is not None:
            canal.cerrar_mensaje(anterior, f"Pregunta {q['n']}: repetida más abajo.")
    except (ErrorAvisos, OSError) as e:
        p.anotar("aviso_fallido", pregunta=q["n"], motivo=str(e)[:200])
        avisado = True

    limite = reloj() + espera_max_s
    offset = p.estado.get("telegram_offset", 0)
    while True:
        r = leer_respuesta_archivo(p.carpeta, q["n"], q["opciones"])
        if r:
            return _aceptar(p, q, *r), r[1]
        restante = limite - reloj()
        if restante <= 0:
            p.anotar("pregunta_sin_respuesta", pregunta=q["n"])
            return "esperar", "sin_respuesta"
        if q["mensaje"] is None:  # Telegram no disponible: solo queda el plan B (capataz responder)
            dormir(min(sondeo_s, restante))
            continue
        with _turno(turnos):  # getUpdates de a un lote: dos a la vez se pisan
            r = leer_respuesta_archivo(p.carpeta, q["n"], q["opciones"])  # pudo llegar mientras esperaba el turno
            if r:
                return _aceptar(p, q, *r), r[1]
            try:
                novedades = canal.actualizaciones(offset, min(sondeo_s, restante))
            except (ErrorAvisos, OSError) as e:
                if not avisado:
                    p.anotar("aviso_fallido", pregunta=q["n"], motivo=str(e)[:200])
                    avisado = True
                novedades = None
            for u in novedades or []:
                offset = u["update_id"] + 1
                if _repartir(canal, u, turnos, mia):
                    continue
                toque = u.get("callback_query")
                if toque and canal.es_mi_chat(u) and not es_pedido(u):
                    n, clave, etiqueta = _partes(toque)
                    if n == str(q["n"]) and clave in q["opciones"] and etiqueta == mia:
                        _aceptar(p, q, clave, "telegram")  # 1) guardar la respuesta
                        p.estado["telegram_offset"] = offset  # 2) avanzar el offset
                        p.guardar()
                        _olvidar(canal, offset)  # que Telegram también deje de reenviar lo ya atendido
                        canal.confirmar_toque(str(toque.get("id", "")), f"Recibido: {nombres[clave]}")
                        return clave, "telegram"  # 3) actuar
                    if n != str(q["n"]):
                        _toque_tardio(p, canal, toque, mia)
            if novedades:
                p.estado["telegram_offset"] = offset
                p.guardar()
        if novedades is None:
            dormir(min(sondeo_s, restante))


def _turno(turnos):
    return turnos.cerrojo("telegram") if turnos else nullcontext()


def _partes(toque: dict) -> tuple[str, str, str]:
    """(número de pregunta, opción, etiqueta de la pizarra o «»)."""
    n, _, resto = str(toque.get("data", "")).partition(":")
    clave, _, etiqueta = resto.partition(":")
    return n, clave, etiqueta


def _repartir(canal, update: dict, turnos, mia: str) -> bool:
    """Lo que no es para este lote no se pierde. True si era de otro.

    Un toque para otro lote se deja en sus respuestas.jsonl, donde él lo lee; un pedido de /reanudar (mensaje o botón),
    en la cola que atiende `escucha`.
    """
    if turnos and canal.es_mi_chat(update) and es_pedido(update):
        turnos.anotar_pedido(update)
        return True
    toque = update.get("callback_query")
    if not (turnos and toque and canal.es_mi_chat(update)):
        return False
    n, clave, etiqueta = _partes(toque)
    if not etiqueta or etiqueta == mia:
        return False
    destino = turnos.pizarra_de(etiqueta)
    if destino and n.isdigit() and (cierre := ya_respondida(destino, int(n))):
        canal.confirmar_toque(str(toque.get("id", "")), cierre)
    elif destino and n.isdigit() and (clave in ETIQUETAS or re.fullmatch(r"agente\d+", clave)):
        guardar_respuesta_archivo(destino, int(n), clave, _ahora(), "telegram")
        canal.confirmar_toque(str(toque.get("id", "")), f"Recibido: {ETIQUETAS.get(clave, 'agente elegido')}")
    return True


def ya_respondida(carpeta: Path, pregunta: int) -> str:
    """Por qué esa pregunta de esa pizarra ya no admite respuesta, o «» si la admite (o no se sabe)."""
    try:
        estado = json.loads((Path(carpeta) / "estado.json").read_text(encoding="utf-8"))
        q = next((x for x in estado.get("preguntas", []) if x["n"] == pregunta), None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""
    if q is None or q.get("respuesta") or q.get("cerrada"):
        return explicar_cierre(q)
    previa = leer_respuesta_archivo(carpeta, pregunta, q.get("opciones") or [])  # el lote aún no la leyó
    return explicar_cierre({**q, "respuesta": previa[0], "fuente": previa[1]}) if previa else ""


def _toque_tardio(p, canal, toque: dict, mia: str) -> None:
    """Un toque en una pregunta cerrada de este lote. Sin etiqueta no se sabe de qué lote era."""
    n, _, etiqueta = _partes(toque)
    q = next((x for x in p.estado.get("preguntas", []) if str(x["n"]) == n), None) if mia and etiqueta == mia else None
    canal.confirmar_toque(str(toque.get("id", "")), explicar_cierre(q))


def es_pedido(update: dict) -> bool:
    """¿Es /reanudar o uno de sus botones?"""
    toque = update.get("callback_query")
    if toque:
        return str(toque.get("data", "")).startswith("r:")
    texto = str((update.get("message") or {}).get("text", "")).strip()
    return bool(re.fullmatch(r"/reanudar(@\w+)?", texto, re.IGNORECASE))


def _olvidar(canal, offset: int) -> None:
    """getUpdates con un offset mayor le dice a Telegram que lo anterior ya se atendió. Si falla no importa."""
    try:
        canal.actualizaciones(offset, 0)
    except (ErrorAvisos, OSError):
        pass


def _vaciar(p, canal, turnos=None, mia: str = "") -> None:
    """Antes de una pregunta nueva: descarta lo que Telegram guardara de antes (hasta 24 h) y lo da por atendido."""
    try:
        viejas = canal.actualizaciones(p.estado.get("telegram_offset", 0), 0)
        for u in viejas:
            if not _repartir(canal, u, turnos, mia) and u.get("callback_query") and canal.es_mi_chat(u):
                _toque_tardio(p, canal, u["callback_query"], mia)  # lo de otro lote no se pierde
        if viejas:
            p.estado["telegram_offset"] = max(u["update_id"] for u in viejas) + 1
            p.guardar()
            p.anotar("novedades_viejas_descartadas", cantidad=len(viejas))
            _olvidar(canal, p.estado["telegram_offset"])
    except (ErrorAvisos, OSError):
        pass


def _aceptar(p, q: dict, respuesta: str, fuente: str) -> str:
    q["respuesta"], q["fuente"], q["hora"] = respuesta, fuente, _ahora()
    p.guardar()
    nombre = _nombre_respuesta(q, respuesta)
    anotar_decision(p.carpeta, f"Agente elegido: {nombre}" if respuesta.startswith("agente") else nombre, fuente)
    p.anotar("respuesta_recibida", pregunta=q["n"], respuesta=respuesta, fuente=fuente)
    return respuesta
