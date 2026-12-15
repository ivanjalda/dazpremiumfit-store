"""Pruebas SIN red ni claves del filtro de producto (gate_producto), la aprobación y las reglas de diseño.
Uso: python -m pytest -q tests/test_gate_producto.py"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import aprobacion  # noqa: E402
import design_factory  # noqa: E402
import diseno_reglas as dr  # noqa: E402
import dz_common  # noqa: E402
import gate_producto as gate  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402


def prod(i, nombre="Camiseta Immortal Warrior Beast", precio=29.99, cats=None, **extra):
    p = {"id": i, "name_es": nombre, "name_en": nombre, "source_title": nombre, "price_usd": precio, "margin_pct": 22,
         "categories": cats or ["hombre/camisetas"], "display_images": [f"https://x/{i}.jpg"], "created": "2026-12-15",
         "blueprint_id": 100}
    p.update(extra)
    return p


def mundo(tmp, monkeypatch, juicio):
    """Datos en carpeta temporal y juez simulado: juicio(url) -> dict del juez o None (nadie contesta)."""
    dz_common.DATA = str(tmp)
    dz_common.save_json("config.json", {})
    gate._PROV_FALLO.clear()
    monkeypatch.setattr(gate, "_foto_b64", lambda url: url)
    monkeypatch.setattr(gate, "_gemini", lambda b64: juicio(b64))
    monkeypatch.setattr(gate, "_openai_vision", lambda *a, **k: None)
    import curador
    monkeypatch.setattr(curador, "_local", lambda u: None)


BUENA = {"realista": True, "plano": False, "caja": False, "logo": "correcto", "marca_ajena": False, "completa": True}


def test_precio_banda_y_margen(tmp_path, monkeypatch):
    mundo(tmp_path, monkeypatch, lambda u: BUENA)
    assert gate.precio_check(prod("a", precio=29.99))[0]
    ok, m = gate.precio_check(prod("b", "Shorts Ciclistas Glutes", 94.99, ["mujer/pantalones-cortos"]))
    assert not ok and "shorts" in m
    assert not gate.precio_check(prod("c", "Termo Immortal Warrior Lift", 50.99, ["decor"]))[0]
    assert not gate.precio_check(prod("d", "Mallas Leggings Tough Bitch", 60.99, ["mujer/leggings"]))[0]
    assert not gate.precio_check(prod("e", "Joggers Immortal Warrior", 56.0, ["hombre/joggers"]))[0]
    assert not gate.precio_check(prod("f", precio=29.99, margin_pct=9))[0]       # margen mínimo de la tienda
    assert gate.precio_check(prod("g", "Zapatillas de entrenamiento Tough Bitch", 75.99, ["calzado-mujer/zapatillas"]))[0]


def test_foto_plana_se_rechaza_y_sin_juez_no_se_propone(tmp_path, monkeypatch):
    plano = dict(BUENA, realista=False, plano=True)
    mundo(tmp_path, monkeypatch, lambda u: plano)
    st = gate.cargar()
    v = gate.veredicto(st, prod("p1"), [], [10])
    assert v["estado"] == "rechazado" and "dibujo" in " ".join(v["motivos"])
    mundo(tmp_path / "otra", monkeypatch, lambda u: None)       # nadie puede mirar la foto
    (tmp_path / "otra").mkdir(exist_ok=True)
    st = gate.cargar()
    v = gate.veredicto(st, prod("p2"), [], [10])
    assert v["estado"] == "sin_verificar" and not gate.aprobado(prod("p2"), st)


def test_caja_logo_y_marca_de_agua(tmp_path, monkeypatch):
    casos = {"caja": dict(BUENA, caja=True), "pequeno": dict(BUENA, logo="pequeno"),
             "enorme": dict(BUENA, logo="enorme"), "marca": dict(BUENA, marca_ajena=True)}
    for k, j in casos.items():
        mundo(tmp_path / k, monkeypatch, lambda u, j=j: j)
        (tmp_path / k).mkdir(exist_ok=True)
        v = gate.veredicto(gate.cargar(), prod("x" + k), [], [10])
        assert v["estado"] == "rechazado", k
    mundo(tmp_path / "ok", monkeypatch, lambda u: BUENA)
    (tmp_path / "ok").mkdir(exist_ok=True)
    assert gate.veredicto(gate.cargar(), prod("okp"), [], [10])["estado"] == "ok"


def test_respuesta_rara_del_juez_es_sin_verificar(tmp_path, monkeypatch):
    mundo(tmp_path, monkeypatch, lambda u: {"realista": "quizá"})
    assert gate.veredicto(gate.cargar(), prod("r"), [], [10])["estado"] == "sin_verificar"


def test_repetidos_edicion_y_color(tmp_path, monkeypatch):
    a = prod("a", "Zapatillas Lift Heavy 2 · Blanco", 49.99, ["calzado-hombre/zapatillas-hombre"], color="White")
    b = prod("b", "Zapatillas Dpf Emblem Lift Heavy 3 · Blanco", 49.99, ["calzado-hombre/zapatillas-hombre"], color="White")
    c = prod("c", "Zapatillas Lift Heavy 2 · Negro", 49.99, ["calzado-hombre/zapatillas-hombre"], color="Black")
    assert not gate.duplicado_check(b, [a])[0]          # solo cambia el número de edición
    assert gate.duplicado_check(c, [a])[0]               # otro color: no es repetido
    d = dict(a, id="d", cg="cg1")
    e = dict(a, id="e", cg="cg1")
    assert gate.duplicado_check(e, [d])[0]               # mismo producto (misma ficha): no es repetido


def test_linea_de_marca_calzado(tmp_path, monkeypatch):
    mundo(tmp_path, monkeypatch, lambda u: BUENA)
    tigre_mujer = prod("t", "Tiger Training Sneakers", 75.99, ["calzado-mujer/zapatillas"], blueprint_id=1219)
    conejo_hombre = prod("c", "Bunny Sneakers", 51.99, ["calzado-hombre/zapatillas-hombre"], blueprint_id=2768)
    ok_mujer = prod("m", "Tough Bitch Sneakers", 75.99, ["calzado-mujer/zapatillas"], blueprint_id=1219)
    ok_hombre = prod("h", "Tiger Gold Training Sneakers", 51.99, ["calzado-hombre/zapatillas-hombre"], blueprint_id=2768)
    emblema_en_mujer_bp = prod("e", "Emblem Lift Heavy Sneakers", 49.99, ["calzado-hombre/zapatillas-hombre"], blueprint_id=2793)
    assert not gate.genero_logo_check(tigre_mujer)[0]
    assert not gate.genero_logo_check(conejo_hombre)[0]
    assert gate.genero_logo_check(ok_mujer)[0] and gate.genero_logo_check(ok_hombre)[0]
    assert not gate.genero_logo_check(emblema_en_mujer_bp)[0]       # modelo de mujer en la sección de hombre


def test_aprobacion_a_las_24h_solo_si_pasa_el_filtro(tmp_path, monkeypatch):
    mundo(tmp_path, monkeypatch, lambda u: dict(BUENA, caja=True) if "mala" in u else BUENA)
    buena, mala = prod("buena", "Sudadera Tough Bitch", 49.99, ["mujer/sudaderas"]), prod("mala", "Sudadera Tough Bitch 2", 49.99, ["mujer/sudaderas"], display_images=["https://x/mala.jpg"])
    sin_foto = prod("sinjuez", "Camiseta Tough Bitch Strong", 29.99, ["mujer/camisetas"])
    caro = prod("caro", "Shorts Ciclistas Queen", 94.99, ["mujer/pantalones-cortos"])
    productos = [buena, mala, caro]
    enviados = {k: time.time() - 30 * 3600 for k in ("buena", "mala", "caro")}      # llevan más de 24 h sin respuesta
    dz_common.save_json("aprobaciones.json", {"productos": {}, "enviados": enviados, "posts": {}, "inicio": "2026-12-01"})
    ocultos = {}
    aprobacion.apply_products(productos, lambda p, w: ocultos.setdefault(p["id"], w), seco=False)
    ap = dz_common.load_json("aprobaciones.json", {})
    assert ap["productos"].get("buena") == "si"                 # pasó todo: sale sola
    assert "mala" not in ap["productos"] and "caja" in ocultos["mala"] + str(gate.cargar()["productos"]["mala"])
    assert "caro" not in ap["productos"] and ocultos["caro"].startswith("gate: ") and "precio" in ocultos["caro"]


def test_modo_seco_no_toca_nada(tmp_path, monkeypatch):
    mundo(tmp_path, monkeypatch, lambda u: BUENA)
    p = prod("s1", "Sudadera Tough Bitch", 49.99, ["mujer/sudaderas"])
    dz_common.save_json("aprobaciones.json", {"productos": {}, "enviados": {}, "posts": {}, "inicio": "2026-12-01"})
    enviados = []
    monkeypatch.setattr(aprobacion, "tg_ready", lambda: True)
    monkeypatch.setattr(aprobacion, "send_product", lambda *a, **k: enviados.append(a) or True)
    aprobacion.apply_products([p], lambda *a: (_ for _ in ()).throw(AssertionError("no debe ocultar")), seco=True)
    assert not enviados and not p.get("hidden")
    assert dz_common.load_json("aprobaciones.json", {})["enviados"] == {}


def test_si_a_todos_solo_aprueba_lo_que_pasa(tmp_path, monkeypatch):
    mundo(tmp_path, monkeypatch, lambda u: BUENA)
    st = gate.cargar()
    st["productos"] = {"ok1": {"v": gate.GATE_V, "estado": "ok"}, "mal": {"v": gate.GATE_V, "estado": "rechazado"}}
    gate.guardar(st)
    dz_common.save_json("aprobaciones.json", {"productos": {}, "enviados": {"ok1": 1, "mal": 1, "nuevo": 1}, "posts": {}})
    aprobacion.decide("si:todos")
    dec = dz_common.load_json("aprobaciones.json", {})["productos"]
    assert dec == {"ok1": "si"}


# ------------------------------------------------------------------ diseño
def test_png_con_caja_se_detecta_y_se_limpia():
    im = Image.new("RGBA", (2000, 2400), (10, 10, 10, 255))
    ImageDraw.Draw(im).rectangle((300, 800, 1700, 1500), fill=(255, 255, 255, 255))
    ok, m = dr.validar_png(im)
    assert not ok and any("caja" in x or "rectángulo" in x for x in m)
    limpio, cambios = dr.limpiar_png(im)
    assert "fondo liso quitado" in cambios and limpio.getpixel((3, 3))[3] == 0
    assert dr.validar_png(Image.new("RGB", (100, 100)))[0] is False


def test_png_transparente_de_texto_vale():
    im = Image.new("RGBA", (2000, 2400), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(6):
        d.rectangle((300, 500 + i * 200, 300 + 300 + 200 * (i % 3), 560 + i * 200), fill=(255, 255, 255, 255))
    assert dr.validar_png(dr.limpiar_png(im)[0])[0]


def test_tamanos_por_tipo():
    assert dr.tipo_de("Women's Mesh Sneakers") == "calzado" and dr.tipo_de("Snapback") == "gorra"
    assert dr.tipo_de("Unisex Heavy Cotton Tee") == "prenda_torso" and dr.tipo_de("Leggings (AOP)") == "pierna"
    assert dr.ajustar(0.95, "gorra") == dr.PRESETS["gorra"]["max"]           # gigante: se recorta al máximo
    assert dr.ajustar(0.05, "gorra") == dr.PRESETS["gorra"]["min"]           # diminuto: sube al mínimo
    assert not dr.sin_marcas_ajenas("2026-12-01_canva-gemini-logo.png") and dr.sin_marcas_ajenas("tiger-logo.png")


def test_plantilla_de_hombre_nunca_toma_modelo_de_mujer():
    cat = [{"id": 1, "title": "Women's Low-Top Leather Sneakers"}, {"id": 3, "title": "Women's Mesh Sneakers"}]
    tpl = {"buscar": "Men's Low-Top Leather Sneakers", "para": "men"}
    assert design_factory.candidates(tpl, cat) == []
    cat.append({"id": 2, "title": "Men's Low-Top Leather Sneakers"})
    assert [b["id"] for b in design_factory.candidates(tpl, cat)] == [2]
    assert [b["id"] for b in design_factory.candidates({"buscar": "Women's Mesh Sneakers", "para": "women"}, cat)] == [3]


def test_estudio_genera_png_transparentes_sin_caja():
    import random
    import design_studio
    for n, estilo in enumerate(("marca", "escudo", "bloque")):
        design_studio.STYLES = [estilo]
        _, _, _, art = design_studio.make(random.Random(n), n * 2, set(), "men")
        art, _ = dr.limpiar_png(art)
        assert art.mode == "RGBA" and dr.validar_png(art)[0]


def test_interruptor_juez(monkeypatch):
    import gate_producto as g
    llamadas = []
    monkeypatch.setattr(g, "_foto_b64", lambda u: llamadas.append(u) or "x")
    monkeypatch.setattr(g, "_gemini", lambda b: None)
    monkeypatch.setattr(g, "_openai_vision", lambda *a, **k: None)
    g._FALLOS_SEGUIDOS[0] = 0
    for i in range(6):
        assert g.juzgar_foto(f"http://x/{i}.jpg", {}, [100]) is None
    assert len(llamadas) == 3
    g._FALLOS_SEGUIDOS[0] = 0
