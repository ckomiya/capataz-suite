"""Pruebas de la lista y el detalle de lotes."""
import json
import os
import shutil
from datetime import timedelta
from pathlib import Path

from monitor.lotes import detalle_lote, listar_lotes, resolver_carpeta
from monitor.pizarra import leer_hora, leer_pizarra

DATOS = Path(__file__).parent / "datos"
EJEMPLOS = ["en-vivo-revisor", "formato-viejo", "pausado-por-cupo", "terminado-con-escalada"]


def copiar_ejemplos(destino):
    for nombre in EJEMPLOS:
        shutil.copytree(DATOS / nombre, destino / nombre)


def ahora_tras(eventos, minutos=41):
    """Hora fija: la última señal del registro más los minutos pedidos."""
    ultima = next(e["hora"] for e in reversed(eventos) if e.get("hora"))
    return leer_hora(ultima) + timedelta(minutes=minutos)


def ahora_de(nombre):
    return ahora_tras(leer_pizarra(DATOS / nombre)["eventos"])


def ahora_fija():
    return leer_hora("2026-01-15T15:45:00+00:00")


def test_los_cuatro_ejemplos_salen_por_nombre(tmp_path):
    copiar_ejemplos(tmp_path)
    lotes = listar_lotes(tmp_path, ahora_fija())
    assert [entrada["carpeta"] for entrada in lotes] == EJEMPLOS
    assert [entrada["resultado"] for entrada in lotes] == [
        "en_curso",
        "aprobado",
        "pausado",
        "con_pendientes",
    ]
    assert all(entrada["ilegible"] is False for entrada in lotes)
    assert all(entrada["inicio"] == "2026-01-15T15:00:00+00:00" for entrada in lotes)


def test_listar_trae_proyecto_lote_y_fin(tmp_path):
    copiar_ejemplos(tmp_path)
    lotes = {entrada["carpeta"]: entrada for entrada in listar_lotes(tmp_path, ahora_fija())}
    assert lotes["en-vivo-revisor"]["proyecto"] == "tienda-demo"
    assert lotes["en-vivo-revisor"]["lote"] == "L-001"
    assert lotes["en-vivo-revisor"]["fin"] is None
    assert lotes["formato-viejo"]["proyecto"] is None
    assert lotes["formato-viejo"]["lote"] == "L-000"
    assert lotes["formato-viejo"]["fin"] == "2026-01-15T15:02:32+00:00"
    assert lotes["terminado-con-escalada"]["fin"] == "2026-01-15T15:07:34+00:00"


def test_el_quinto_lote_mas_nuevo_sale_primero(tmp_path):
    copiar_ejemplos(tmp_path)
    quinto = tmp_path / "quinto"
    quinto.mkdir()
    (quinto / "estado.json").write_text('{"lote": "L-009"}', encoding="utf-8")
    (quinto / "registro.jsonl").write_text(
        '{"hora": "2026-01-15T16:00:00+00:00", "evento": "lote_iniciado"}\n',
        encoding="utf-8",
    )
    lotes = listar_lotes(tmp_path, leer_hora("2026-01-15T16:41:00+00:00"))
    assert len(lotes) == 5
    assert lotes[0]["carpeta"] == "quinto"


def test_carpeta_danada_sale_ilegible_y_las_otras_siguen(tmp_path):
    copiar_ejemplos(tmp_path)
    rota = tmp_path / "rota"
    rota.mkdir()
    (rota / "estado.json").write_text("{ no es json", encoding="utf-8")
    (tmp_path / "sin-estado").mkdir()
    lotes = listar_lotes(tmp_path, ahora_fija())
    nombres = [entrada["carpeta"] for entrada in lotes]
    assert len(lotes) == 5
    assert "sin-estado" not in nombres
    assert set(EJEMPLOS) <= set(nombres)
    entrada = next(entrada for entrada in lotes if entrada["carpeta"] == "rota")
    assert entrada == {
        "carpeta": "rota",
        "proyecto": None,
        "lote": None,
        "inicio": None,
        "fin": None,
        "resultado": "ilegible",
        "ilegible": True,
    }


def test_raiz_inexistente_da_lista_vacia(tmp_path):
    assert listar_lotes(tmp_path / "no-existe", ahora_fija()) == []


def test_raiz_que_es_archivo_da_lista_vacia(tmp_path):
    archivo = tmp_path / "archivo"
    archivo.write_text("x", encoding="utf-8")
    assert listar_lotes(archivo, ahora_fija()) == []


def test_sin_eventos_va_al_final(tmp_path):
    con = tmp_path / "a-con"
    con.mkdir()
    (con / "estado.json").write_text("{}", encoding="utf-8")
    (con / "registro.jsonl").write_text(
        '{"hora": "2026-01-15T15:00:00+00:00", "evento": "lote_iniciado"}\n',
        encoding="utf-8",
    )
    sin = tmp_path / "z-sin"
    sin.mkdir()
    (sin / "estado.json").write_text("{}", encoding="utf-8")
    lotes = listar_lotes(tmp_path, ahora_fija())
    assert [entrada["carpeta"] for entrada in lotes] == ["a-con", "z-sin"]
    assert lotes[1]["inicio"] is None


def test_lote_parado(tmp_path):
    carpeta = tmp_path / "parado"
    carpeta.mkdir()
    (carpeta / "estado.json").write_text('{"parado": true}', encoding="utf-8")
    (carpeta / "registro.jsonl").write_text(
        '{"hora": "2026-01-15T15:00:00+00:00", "evento": "lote_iniciado"}\n'
        '{"hora": "2026-01-15T15:05:00+00:00", "evento": "lote_parado"}\n',
        encoding="utf-8",
    )
    [entrada] = listar_lotes(tmp_path, leer_hora("2026-01-15T15:06:00+00:00"))
    assert entrada["resultado"] == "parado"


def test_resolver_nombre_valido(tmp_path):
    (tmp_path / "lote-uno").mkdir()
    assert resolver_carpeta(tmp_path, "lote-uno") == tmp_path / "lote-uno"


def test_resolver_rechaza_nombres_invalidos(tmp_path):
    (tmp_path / "bien").mkdir()
    (tmp_path / "archivo.txt").write_text("x", encoding="utf-8")
    invalidos = [
        "",
        ".",
        "..",
        "../x",
        "a/b",
        "a\\b",
        "a\0b",
        str(tmp_path / "bien"),
        "no-existe",
        "archivo.txt",
    ]
    for nombre in invalidos:
        assert resolver_carpeta(tmp_path, nombre) is None, nombre


def test_resolver_rechaza_unidad_de_windows(tmp_path):
    nombre = "C:lote"
    try:
        (tmp_path / nombre).mkdir()
    except OSError:
        pass
    assert resolver_carpeta(tmp_path, nombre) is None


def test_resolver_rechaza_enlace_que_apunta_afuera(tmp_path, monkeypatch):
    raiz = tmp_path / "raiz"
    raiz.mkdir()
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    enlace = raiz / "enlace"
    try:
        os.symlink(afuera, enlace, target_is_directory=True)
    except OSError:
        original = Path.resolve

        def falso(self, *args, **kwargs):
            if self == enlace:
                return original(afuera, *args, **kwargs)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", falso)
    assert resolver_carpeta(raiz, "enlace") is None


def test_detalle_en_vivo(tmp_path):
    copiar_ejemplos(tmp_path)
    ahora = ahora_de("en-vivo-revisor")
    detalle = detalle_lote(tmp_path, "en-vivo-revisor", ahora)
    assert detalle["carpeta"] == "en-vivo-revisor"
    assert detalle["ilegible"] is False
    assert detalle["proyecto"] == "tienda-demo"
    assert detalle["lote"] == "L-001"
    assert detalle["ahora"] == ahora.isoformat()
    assert detalle["posta"]["de"] == "revisor"
    assert len(detalle["tareas"]) == 3
    assert detalle["resultado"] == "en_curso"
    assert detalle["agentes"][0]["rol"] == "lider"
    assert detalle["historia"] and all(fila["frase"] for fila in detalle["historia"])
    assert detalle["consumo"]["tareas"]["T1"]["worker"]["entrada"] == 5000
    t2 = next(tarea for tarea in detalle["tareas"] if tarea["id"] == "T2")
    assert t2["titulo"] == "Buscar <b>productos</b> & precios"
    assert t2["consumo"] == detalle["consumo"]["tareas"]["T2"]


def test_detalle_nombre_invalido_o_sin_estado(tmp_path):
    (tmp_path / "sin-estado").mkdir()
    assert detalle_lote(tmp_path, "..", ahora_fija()) is None
    assert detalle_lote(tmp_path, "sin-estado", ahora_fija()) is None
    assert detalle_lote(tmp_path, "no-existe", ahora_fija()) is None


def test_detalle_carpeta_danada(tmp_path):
    rota = tmp_path / "rota"
    rota.mkdir()
    (rota / "estado.json").write_text("[1, 2]", encoding="utf-8")
    assert detalle_lote(tmp_path, "rota", ahora_fija()) == {"carpeta": "rota", "ilegible": True}


def test_detalle_formato_viejo_sin_campos_nuevos(tmp_path):
    copiar_ejemplos(tmp_path)
    detalle = detalle_lote(tmp_path, "formato-viejo", ahora_de("formato-viejo"))
    assert detalle["agentes"] is None
    (tarea,) = detalle["tareas"]
    assert tarea["id"] == "T1"
    assert tarea["titulo"] is None
    assert tarea["depende_de"] is None
    assert tarea["motivos"] == []
    assert tarea["consumo"] == {"worker": None, "revisor": None}


def test_detalle_tarea_sin_titulo_ni_dependencias_ni_fallos(tmp_path):
    carpeta = tmp_path / "lote"
    carpeta.mkdir()
    (carpeta / "estado.json").write_text(
        '{"lote": "L-100", "tareas": [{"id": "T1", "estado": "pendiente"}]}',
        encoding="utf-8",
    )
    detalle = detalle_lote(tmp_path, "lote", ahora_fija())
    (tarea,) = detalle["tareas"]
    assert tarea["titulo"] is None
    assert tarea["depende_de"] is None
    assert tarea["motivos"] is None


def test_lista_y_detalle_se_pueden_pasar_a_json(tmp_path):
    copiar_ejemplos(tmp_path)
    ahora = ahora_de("en-vivo-revisor")
    lista = listar_lotes(tmp_path, ahora)
    detalle = detalle_lote(tmp_path, "en-vivo-revisor", ahora)
    assert json.loads(json.dumps(lista)) == lista
    assert json.loads(json.dumps(detalle)) == detalle


def test_no_cambia_los_archivos(tmp_path):
    copiar_ejemplos(tmp_path)
    antes = {ruta: ruta.read_bytes() for ruta in tmp_path.rglob("*") if ruta.is_file()}
    ahora = ahora_de("en-vivo-revisor")
    listar_lotes(tmp_path, ahora)
    detalle_lote(tmp_path, "en-vivo-revisor", ahora)
    despues = {ruta: ruta.read_bytes() for ruta in tmp_path.rglob("*") if ruta.is_file()}
    assert despues == antes
