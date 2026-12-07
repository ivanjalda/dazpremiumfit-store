#!/usr/bin/env python3
"""Pruebas sin red ni claves (red, IA y Telegram simulados) de:
  - tendencias.py: filtro de marcas, respaldo sin IA, histórico.
  - design_factory.py / design_studio.py: sin archivo de tendencias todo queda igual; con él se orienta.
  - retirada.py: límites (5 al día, protegidos, datos fiables), veto «No retirar» y las 48 horas.

Uso:  python -m pytest -q tests
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ["TELEGRAM_BOT_TOKEN"] = "123:prueba"
os.environ["TELEGRAM_CHAT_ID"] = "999"
os.environ.pop("GEMINI_API_KEY", None)

import dz_common  # noqa: E402
import tendencias  # noqa: E402
import retirada  # noqa: E402
import bot_loop  # noqa: E402
import design_factory  # noqa: E402
import design_studio  # noqa: E402

HOY = "2026-12-07"

HTML_HOMBRE = """<html><head><title>New Arrivals Men</title>
<meta property="og:title" content="Nike Dri-FIT Oversized Hoodie in Sage Green"></head><body>
<h2>Oversized ribbed hoodie in olive green</h2><h3>Cargo joggers, relaxed fit, washed black</h3>
<h3>Gymshark Vital Seamless tank - retro stripes</h3><img alt="Acid wash tee, boxy fit, charcoal">
<script>{"name":"Adidas Three Stripes Track Jacket","color":"Burgundy","productType":"Jacket"}</script>
<h3>Oversized hoodie, heavyweight fleece</h3><h3>Utility shorts for training, olive</h3></body></html>"""
HTML_MUJER = """<html><head><title>New Arrivals Women</title></head><body>
<h2>Lululemon Align high-rise leggings in black</h2><h3>Seamless sports bra, minimal essentials</h3>
<h3>Cropped hoodie, oversized, soft pink</h3><h3>Wide-leg joggers in sage green</h3>
<h3>Ribbed bodysuit, black, yoga studio</h3><h3>Alo Yoga satin skirt</h3></body></html>"""


class BaseDatos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = dz_common.DATA
        dz_common.DATA = self.tmp
        self.tg = []

        def fake_tg(method, fields=None, files=None):
            self.tg.append((method, dict(fields or {})))
            return {"ok": True, "result": {"message_id": 5}}
        self.saved = []
        for mod, name, fn in [(retirada, "telegram", fake_tg), (bot_loop, "telegram", fake_tg),
                              (retirada, "notify", lambda t: self.tg.append(("notify", {"text": t}))),
                              (retirada, "vetada_en_github", lambda k: False),
                              (bot_loop, "git_save", lambda m: None),
                              (retirada.time, "sleep", lambda s: None)]:
            self.saved.append((mod, name, getattr(mod, name)))
            setattr(mod, name, fn)

    def tearDown(self):
        for mod, name, fn in self.saved:
            setattr(mod, name, fn)
        dz_common.DATA = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)


# ====================================================================== TENDENCIAS
class TestTendencias(BaseDatos):
    def fake_fetch(self, url, timeout=8):
        if "women" in url or "womens" in url:
            return HTML_MUJER
        if url.startswith("https://news.google"):
            return "<rss><item><title>Sage green and oversized hoodies lead the activewear trend</title></item></rss>"
        if "adidas" in url:
            return None  # una fuente que no responde: no debe romper nada
        return HTML_HOMBRE

    def run_main(self, hoy=HOY):
        old = tendencias.fetch
        tendencias.fetch = self.fake_fetch
        try:
            return tendencias.main(hoy)
        finally:
            tendencias.fetch = old

    def test_filtro_de_marcas(self):
        for malo in ["Nike", "adidas originals", "dri-fit", "Alo Yoga", "under armour", "three stripes", "lululemon",
                     "flex", "just do it", "gymshark vital"]:
            self.assertIsNone(tendencias.limpiar_termino(malo), malo)
        self.assertEqual(tendencias.limpiar_termino("Acid Wash"), "acid wash")
        self.assertEqual(tendencias.limpiar_termino("sage green"), "sage green")
        self.assertIsNone(tendencias.limpiar_termino("modelo 2024"))  # con números
        self.assertIsNone(tendencias.limpiar_termino("una frase demasiado larga para ser una tendencia"))
        self.assertNotIn("nike", tendencias.quitar_marcas("Nike Dri-FIT Tee in Sage Green").lower())
        self.assertNotIn("dri", tendencias.quitar_marcas("Nike Dri-FIT Tee").lower())

    def test_respaldo_sin_ia_y_sin_marcas_en_la_salida(self):
        self.assertEqual(self.run_main(), 0)
        d = dz_common.load_json("tendencias.json", {})
        self.assertEqual(d["fecha"], HOY)
        self.assertEqual(d["metodo"], "palabras")  # sin GEMINI_API_KEY
        self.assertGreater(d["fuentes"]["respondieron"], 5)
        self.assertLess(d["fuentes"]["respondieron"], d["fuentes"]["consultadas"])  # alguna no respondió
        cols = [x["nombre"] for x in d["tendencias"]["colores"]]
        prendas = [x["nombre"] for x in d["tendencias"]["prendas"]]
        self.assertIn("green", cols)
        self.assertIn("black", cols)
        self.assertIn("hoodie", prendas)
        self.assertIn("oversized", [x["nombre"] for x in d["tendencias"]["siluetas"]])
        # nada de marcas ni de nombres de producto en TODO el archivo (ni en las fuentes)
        blob = json.dumps(d, ensure_ascii=False).lower()
        for marca in ["nike", "adidas", "gymshark", "lululemon", "alo yoga", "under armour", "puma", "vuori",
                      "dri-fit", "three stripes", "align", "vital"]:
            self.assertNotIn(marca, blob, marca)
        self.assertEqual(d["tendencias"]["colores"][0]["puntos"], 100)

    def test_ia_simulada_se_filtra(self):
        import ai_vision
        old_ready, old_gen = ai_vision.ready, ai_vision.generate_json
        ai_vision.ready = lambda: True
        ai_vision.generate_json = lambda body, timeout=150: {
            "colors": [{"name": "Sage Green", "score": 90}, {"name": "Nike Volt", "score": 80}],
            "garments": [{"name": "hoodie", "score": 70}, {"name": "Dri-FIT tee", "score": 60}],
            "prints_finishes": [{"name": "acid wash", "score": 50}], "silhouettes": [{"name": "boxy", "score": 40}],
            "themes": [{"name": "just do it", "score": 99}, {"name": "retro", "score": 30}]}
        try:
            self.run_main()
        finally:
            ai_vision.ready, ai_vision.generate_json = old_ready, old_gen
        d = dz_common.load_json("tendencias.json", {})
        self.assertEqual(d["metodo"], "ia")
        self.assertEqual([x["nombre"] for x in d["tendencias"]["colores"]], ["sage green"])
        self.assertEqual([x["nombre"] for x in d["tendencias"]["prendas"]], ["hoodie"])
        self.assertEqual([x["nombre"] for x in d["tendencias"]["temas"]], ["retro"])

    def test_historico_14_dias_y_sube(self):
        base = time.mktime(time.strptime("2026-11-20", "%Y-%m-%d"))
        for i in range(20):
            dia = time.strftime("%Y-%m-%d", time.localtime(base + i * 86400))
            self.run_main(dia)
        d = dz_common.load_json("tendencias.json", {})
        self.assertLessEqual(len(d["historico"]), tendencias.HIST_DAYS)
        self.assertEqual(d["historico"][-1]["fecha"], d["fecha"])
        # mismo día dos veces: no se duplica
        self.run_main(d["fecha"])
        self.assertEqual(len(dz_common.load_json("tendencias.json", {})["historico"]), len(d["historico"]))
        # algo que de pronto sube
        d = dz_common.load_json("tendencias.json", {})
        for h in d["historico"][:-1]:
            h["tendencias"]["colores"].pop("burgundy", None)
        sube = tendencias.calcular_sube({"colores": [{"nombre": "burgundy", "puntos": 80}]}, d["historico"][:-1] + [
            {"fecha": "2099-01-01", "tendencias": {}}], "2099-01-01")
        self.assertEqual(sube["colores"], ["burgundy"])

    def test_si_nada_responde_se_conserva_el_archivo(self):
        dz_common.save_json("tendencias.json", {"fecha": HOY, "tendencias": {"colores": [{"nombre": "red", "puntos": 100}]}})
        old = tendencias.fetch
        tendencias.fetch = lambda url, timeout=8: None
        try:
            self.assertEqual(tendencias.main(HOY), 0)
        finally:
            tendencias.fetch = old
        self.assertEqual(dz_common.load_json("tendencias.json", {})["tendencias"]["colores"][0]["nombre"], "red")

    def test_vigentes_solo_3_dias(self):
        dz_common.save_json("tendencias.json", {"fecha": "2026-12-04", "tendencias": {"colores": [{"nombre": "red", "puntos": 90}]}})
        self.assertIsNotNone(tendencias.vigentes("2026-12-07"))
        self.assertIsNone(tendencias.vigentes("2026-12-08"))   # 4 días: ya no vale
        self.assertIsNone(tendencias.vigentes("2026-12-01"))   # fecha futura/rara


# ====================================================================== FÁBRICA / ESTUDIO
class TestFabrica(BaseDatos):
    TPL = {"color": "Black", "colores": ["Black", "Navy", "Military Green", "Maroon"]}

    def test_fabrica_sin_archivo_es_igual_que_antes(self):
        antes = []
        for key in ("a", "b", "c"):
            reg = {}
            antes.append(design_factory.pick_color(key, dict(self.TPL), reg))
        # orden de siempre: el color de la plantilla primero (todos con 0 usos)
        self.assertEqual(antes, ["Black", "Black", "Black"])
        reg = {"color_count": {"k": {"Black": 2}}}
        self.assertEqual(design_factory.pick_color("k", dict(self.TPL), reg), "Navy")
        reg = {"color_count": {"k": {c: 2 for c in self.TPL["colores"]}}}
        self.assertEqual(design_factory.pick_color("k", dict(self.TPL), reg), "LLENO")

    def test_fabrica_con_tendencias_prefiere_color_en_alza_sin_pasar_limites(self):
        dz_common.save_json("tendencias.json", {"fecha": time.strftime("%Y-%m-%d", time.gmtime()),
                                                "tendencias": {"colores": [{"nombre": "green", "puntos": 100}]}})
        self.assertEqual(design_factory.pick_color("k", dict(self.TPL), {}), "Military Green")
        # el límite de 2 por color se respeta
        reg = {"color_count": {"k": {"Military Green": 2}}}
        self.assertNotEqual(design_factory.pick_color("k", dict(self.TPL), reg), "Military Green")
        # la prenda sin color (estampado entero) sigue sin color
        self.assertIsNone(design_factory.pick_color("k", {"color": ""}, {}))

    def test_estudio_sin_tendencias_no_cambia_nada(self):
        import random
        design_studio.TREND = None
        a = design_studio.make(random.Random("x"), 4, set(), "men")[:3]
        b = design_studio.make(random.Random("x"), 4, set(), "men")[:3]
        self.assertEqual(a, b)
        self.assertIn(a[0], design_studio.MEN)

    def test_estudio_con_tendencias_solo_usa_frases_dpf(self):
        import random
        v = {"colores": [{"nombre": "red", "puntos": 90}], "temas": [{"nombre": "performance", "puntos": 80}],
             "prendas": [{"nombre": "leggings", "puntos": 90}, {"nombre": "hoodie", "puntos": 80}]}
        design_studio.TREND = v
        try:
            for n in range(6):
                s, _, g, art = design_studio.make(random.Random(f"t{n}"), n, set(), "women" if n % 2 else "men")
                self.assertIn(s, design_studio.WOMEN if g == "women" else design_studio.MEN)  # solo frases de la marca
        finally:
            design_studio.TREND = None
        self.assertEqual(set(tendencias.secciones_en_alza(v, [x[0] for x in design_studio.PLAN])),
                         {"hombre-mallas", "mujer-leggings"})


# ====================================================================== RETIRADA
def prod(i, created="2026-09-01", **kw):
    p = {"id": f"printify-{i}", "name_es": f"Camiseta {i}", "name_en": f"Tee {i}", "price_usd": 29.99,
         "created": created, "hidden": False, "available": True, "score": float(i),
         "display_images": [f"https://img.example/{i}.jpg"]}
    p.update(kw)
    return p


def analitica(ids, updated="2026-12-07T05:00:00Z", views=0, clicks=0, ventas=None, base_views=100):
    ventas = ventas or {}
    prods = {i: {"views": views, "clicks": clicks, "views_today": 0, "sales_30d": ventas.get(i, 0), "sales_today": 0,
                 "revenue_30d": 0.0} for i in ids}
    if base_views:
        prods.setdefault("__vendedor", {"views": base_views, "clicks": 9, "sales_30d": 3, "sales_today": 0, "revenue_30d": 50.0})
    return {"updated": updated, "products": prods}


class TestRetirada(BaseDatos):
    def montar(self, prods, an, desde="2026-09-01"):
        dz_common.save_json("products.json", {"products": prods})
        dz_common.save_json("store_analytics.json", an)
        dz_common.save_json("retirada.json", {"version": 1, "desde": desde, "ultima_venta": {"__vendedor": {"ultima": "2026-12-01", "dias_con_venta": 3}},
                                              "propuestas": {}})

    def estado(self):
        return dz_common.load_json("retirada.json", {})

    def test_propone_con_foto_y_boton_y_no_oculta_aun(self):
        ps = [prod(1)]
        self.montar(ps, analitica(["printify-1"]))
        retirada.main(HOY)
        fotos = [c for c in self.tg if c[0] == "sendPhoto"]
        self.assertEqual(len(fotos), 1)
        kb = json.loads(fotos[0][1]["reply_markup"])["inline_keyboard"]
        self.assertEqual(kb[0][0]["text"], "🚫 No retirar")
        self.assertLessEqual(len(kb[0][0]["callback_data"].encode()), 64)
        self.assertTrue(fotos[0][1]["photo"].startswith("http"))
        p = dz_common.load_json("products.json", {})["products"][0]
        self.assertFalse(p["hidden"])
        pr = list(self.estado()["propuestas"].values())[0]
        self.assertEqual((pr["estado"], pr["regla"]), ("pendiente", "A"))

    def test_maximo_5_al_dia_y_no_repite_en_otra_vuelta(self):
        ps = [prod(i) for i in range(1, 12)]
        self.montar(ps, analitica([p["id"] for p in ps]))
        retirada.main(HOY)
        self.assertEqual(len([c for c in self.tg if c[0] == "sendPhoto"]), 5)
        retirada.main(HOY)   # otra vuelta el mismo día: sigue habiendo solo 5
        self.assertEqual(len([c for c in self.tg if c[0] == "sendPhoto"]), 5)

    def test_protegidos_y_excluidos(self):
        ids = []
        ps = [prod(1, owner_lock="2026-12-01"),
              prod(2, name_es="Proteína Whey chocolate"),
              prod(3, id="productifi-wish4-2562"),
              prod(4, stripe_sub_link="https://buy.stripe.com/x"),
              prod(5, hidden=True), prod(6, available=False), prod(7, archived="sin ventas"),
              prod(8, created="2026-11-20"),  # menos de 45 días
              prod(9), prod(10)]
        ids = [p["id"] for p in ps]
        an = analitica(ids, ventas={"printify-10": 2})  # el 10 vendió
        self.montar(ps, an)
        retirada.main(HOY)
        propuestos = [v["id"] for v in self.estado()["propuestas"].values()]
        self.assertEqual(propuestos, ["printify-9"])

    def test_sin_datos_fiables_no_se_retira_nada(self):
        ps = [prod(1)]
        # 1) analítica vieja
        self.montar(ps, analitica(["printify-1"], updated="2026-12-01T05:00:00Z"))
        retirada.main(HOY)
        # 2) ventas sin leer de Stripe (sin campo revenue_30d)
        an = analitica(["printify-1"])
        for s in an["products"].values():
            s.pop("revenue_30d")
        self.montar(ps, an)
        retirada.main(HOY)
        # 3) la tienda nunca ha vendido nada
        an = analitica(["printify-1"], base_views=0)
        self.montar(ps, an)
        dz_common.save_json("retirada.json", {"version": 1, "desde": "2026-09-01", "ultima_venta": {}, "propuestas": {}})
        retirada.main(HOY)
        self.assertEqual([c for c in self.tg if c[0] == "sendPhoto"], [])
        self.assertEqual(self.estado()["propuestas"], {})

    def test_visitas_sin_medir_solo_aplica_regla_b(self):
        viejo = prod(1, created="2026-06-01")   # más de 120 días
        medio = prod(2)                          # 45-120 días
        an = analitica(["printify-1", "printify-2"], base_views=0)   # nadie mide visitas
        an["products"]["__vendedor"] = {"views": 0, "clicks": 0, "sales_30d": 3, "sales_today": 0, "revenue_30d": 50.0}
        self.montar([viejo, medio], an, desde="2026-06-01")
        retirada.main(HOY)
        pr = {v["id"]: v["regla"] for v in self.estado()["propuestas"].values()}
        self.assertEqual(pr, {"printify-1": "B"})

    def test_observacion_corta_no_basta(self):
        # la tienda lleva solo 20 días observando: no se sabe si el producto vendió antes
        self.montar([prod(1)], analitica(["printify-1"]), desde="2026-11-17")
        retirada.main(HOY)
        self.assertEqual(self.estado()["propuestas"], {})

    def test_a_las_48h_sin_boton_se_oculta_sin_borrar(self):
        self.montar([prod(1)], analitica(["printify-1"]))
        retirada.main(HOY)
        st = self.estado()
        k, pr = next(iter(st["propuestas"].items()))
        # a las 47 horas todavía no
        pr["ts"] = time.time() - 47 * 3600
        dz_common.save_json("retirada.json", st)
        retirada.main(HOY)
        self.assertFalse(dz_common.load_json("products.json", {})["products"][0]["hidden"])
        # a las 49 horas (pasada la gracia) sí
        st = self.estado()
        st["propuestas"][k]["ts"] = time.time() - (48 * 3600 + retirada.GRACIA_S + 60)
        dz_common.save_json("retirada.json", st)
        retirada.main(HOY)
        prods = dz_common.load_json("products.json", {})["products"]
        self.assertEqual(len(prods), 1)  # no se borra
        p = prods[0]
        self.assertTrue(p["hidden"])
        self.assertFalse(p["available"])
        self.assertTrue(p["hidden_reason"].startswith("retirada: sin ventas en "))
        self.assertTrue(p["hidden_reason"].endswith(" días"))
        self.assertEqual(self.estado()["propuestas"][k]["estado"], "retirada")
        self.assertTrue(any(c[0] == "notify" for c in self.tg))

    def test_boton_no_retirar_lo_salva_y_no_se_repite(self):
        self.montar([prod(1)], analitica(["printify-1"]))
        retirada.main(HOY)
        k = next(iter(self.estado()["propuestas"]))
        # el dueño pulsa el botón a través del bot
        q = {"id": "cb1", "data": f"veto:ret:{k}", "from": {"id": 999},
             "message": {"message_id": 5, "caption": "propuesta"}}
        bot_loop.on_button(q, "999")
        self.assertEqual(self.estado()["propuestas"][k]["estado"], "vetada")
        self.assertTrue(any(c[0] == "editMessageCaption" and "No se retira" in c[1]["caption"] for c in self.tg))
        # pasan 3 días: no se oculta
        st = self.estado()
        st["propuestas"][k]["ts"] = time.time() - 72 * 3600
        dz_common.save_json("retirada.json", st)
        retirada.main(HOY)
        self.assertFalse(dz_common.load_json("products.json", {})["products"][0]["hidden"])
        # y no se vuelve a proponer (90 días)
        n = len([c for c in self.tg if c[0] == "sendPhoto"])
        retirada.main(HOY)
        self.assertEqual(len([c for c in self.tg if c[0] == "sendPhoto"]), n)

    def test_veto_guardado_solo_en_github_tambien_vale(self):
        self.montar([prod(1)], analitica(["printify-1"]))
        retirada.main(HOY)
        st = self.estado()
        k = next(iter(st["propuestas"]))
        st["propuestas"][k]["ts"] = time.time() - 50 * 3600
        dz_common.save_json("retirada.json", st)
        retirada.vetada_en_github = lambda kk: kk == k
        retirada.main(HOY)
        self.assertFalse(dz_common.load_json("products.json", {})["products"][0]["hidden"])
        self.assertEqual(self.estado()["propuestas"][k]["estado"], "vetada")

    def test_si_vendio_mientras_tanto_no_se_oculta(self):
        self.montar([prod(1)], analitica(["printify-1"]))
        retirada.main(HOY)
        st = self.estado()
        k = next(iter(st["propuestas"]))
        st["propuestas"][k]["ts"] = time.time() - 50 * 3600
        dz_common.save_json("retirada.json", st)
        dz_common.save_json("store_analytics.json", analitica(["printify-1"], ventas={"printify-1": 1}))
        retirada.main(HOY)
        self.assertFalse(dz_common.load_json("products.json", {})["products"][0]["hidden"])

    def test_sin_telegram_no_propone(self):
        self.montar([prod(1)], analitica(["printify-1"]))
        old = retirada.tg_ready
        retirada.tg_ready = lambda: False
        try:
            retirada.main(HOY)
        finally:
            retirada.tg_ready = old
        self.assertEqual(self.estado()["propuestas"], {})

    def test_no_toca_precios_ni_stripe(self):
        self.montar([prod(1, stripe_payment_link="https://buy.stripe.com/a", stripe_price_cents=2999)],
                    analitica(["printify-1"]))
        retirada.main(HOY)
        st = self.estado()
        k = next(iter(st["propuestas"]))
        st["propuestas"][k]["ts"] = time.time() - 50 * 3600
        dz_common.save_json("retirada.json", st)
        retirada.main(HOY)
        p = dz_common.load_json("products.json", {})["products"][0]
        self.assertEqual((p["price_usd"], p["stripe_price_cents"], p["stripe_payment_link"]),
                         (29.99, 2999, "https://buy.stripe.com/a"))


if __name__ == "__main__":
    unittest.main()
