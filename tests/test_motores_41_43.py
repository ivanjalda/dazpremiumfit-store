#!/usr/bin/env python3
"""Pruebas sin red ni claves (Telegram simulado) de los motores 41-43:
  - margen_real.py: detecta pérdidas, avisa una vez al día y no toca precios.
  - alertas_proveedor.py: subida de coste, envío, pieza que el proveedor dejó y precio bajo el suelo.
  - equilibrio_catalogo.py: huecos por línea × tipo y prioridad en el estudio de diseño (sin archivo = igual).

Uso:  python -m pytest -q tests
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ["TELEGRAM_BOT_TOKEN"] = "123:prueba"
os.environ["TELEGRAM_CHAT_ID"] = "999"

import dz_common  # noqa: E402
import margen_real  # noqa: E402
import alertas_proveedor  # noqa: E402
import equilibrio_catalogo  # noqa: E402
import design_studio  # noqa: E402

CFG = {"pricing": {"target_margin_pct": 20, "min_margin_worst_pct": 5, "stripe_fee_pct": 4.5,
                   "stripe_fee_fixed": 0.30, "ending_99": True}}


def pieza(pid, precio=30.0, coste=8.0, envio=7.0, peor=11.2, cat="hombre/camiseta", **kw):
    p = {"id": pid, "name_es": "Pieza " + pid, "name_en": "Piece " + pid, "categories": [cat], "price_usd": precio,
         "cost_usd": coste, "shipping_usd": envio, "shipping_worst_usd": peor, "available": True, "hidden": False,
         "sizes": ["S", "M", "L", "XL", "2XL"], "gender": "men" if cat.startswith("hombre") else "women"}
    p.update(kw)
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = dz_common.DATA
        dz_common.DATA = self.tmp
        self.avisos = []
        self.saved = []
        for mod in (margen_real, alertas_proveedor):
            self.saved.append((mod.dz_common, "notify", mod.dz_common.notify))
        dz_common.notify = lambda t: self.avisos.append(t)

    def tearDown(self):
        for mod, name, fn in self.saved:
            setattr(mod, name, fn)
        dz_common.DATA = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def guardar(self, productos, cfg=CFG, extra=None):
        dz_common.save_json("products.json", {"products": productos})
        dz_common.save_json("config.json", cfg)
        for k, v in (extra or {}).items():
            dz_common.save_json(k, v)


class TestMargen(Base):
    def test_detecta_perdida_y_avisa_una_vez(self):
        # 12 $ − 8 − 11.2 − (0.54 + 0.30) < 0  → pierde
        malo = pieza("malo", precio=12.0)
        bueno = pieza("bueno", precio=30.0)
        self.guardar([malo, bueno])
        res = margen_real.run("2026-12-09")
        self.assertEqual([f["id"] for f in res["piezas_con_perdida"]], ["malo"])
        self.assertLess(res["piezas_con_perdida"][0]["beneficio"], 0)
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("solo aviso", self.avisos[0])
        self.assertIn("necesita tu sí", self.avisos[0])
        margen_real.run("2026-12-09")  # el mismo día no repite ni avisa
        self.assertEqual(len(self.avisos), 1)

    def test_calculo_exacto_poco_beneficio_y_medias(self):
        # 30 − 8 − 11.2 − (1.35 + 0.30) = 9.15
        b, pct = margen_real.beneficio(30.0, 8.0, 11.2, CFG)
        self.assertEqual(b, 9.15)
        self.assertEqual(pct, 30.5)
        justo = pieza("justo", precio=21.0)  # 21 − 8 − 11.2 − 1.245 = 0.555 → menos de 2 $
        self.guardar([justo, pieza("ok")])
        res = margen_real.run("2026-12-09")
        self.assertEqual([f["id"] for f in res["piezas_con_poco_beneficio"]], ["justo"])
        self.assertEqual(self.avisos, [])  # sin pérdida no hay Telegram
        self.assertIn("hombre/camisetas", res["media_por_linea_tipo"])

    def test_suscripcion_con_perdida_y_pedido_real(self):
        sup = pieza("whey", precio=49.0, coste=27.0, peor=14.4, cat="decor", sub_price_usd=40.0)
        self.guardar([sup], extra={"pedidos_procesados.json": {"pedidos": {
            "abc123456789": {"resultado": "ok", "importe_usd": 10.0, "producto": "whey"},
            "def": {"resultado": "ok"}}}})  # el segundo no trae importe: se ignora
        res = margen_real.run("2026-12-09")
        subs = [f for f in res["piezas_con_perdida"] if f["clase"] == "suscripcion"]
        self.assertEqual(len(subs), 1)  # 40 − 27 − 14.4 − 2.1 < 0
        self.assertEqual(res["resumen"]["pedidos_medidos"], 1)
        self.assertEqual(res["resumen"]["pedidos_con_perdida"], 1)
        self.assertIn("Pedidos reales con pérdida", self.avisos[0])

    def test_no_toca_precios_ni_catalogo(self):
        prods = [pieza("malo", precio=12.0)]
        self.guardar(prods)
        antes = open(os.path.join(self.tmp, "products.json")).read()
        margen_real.run("2026-12-09")
        self.assertEqual(open(os.path.join(self.tmp, "products.json")).read(), antes)

    def test_ocultas_y_sin_coste_no_cuentan(self):
        self.guardar([pieza("oculta", precio=5.0, hidden=True), pieza("sinc", coste=0)])
        res = margen_real.run("2026-12-09")
        self.assertEqual(res["resumen"]["piezas_medidas"], 0)
        self.assertEqual(res["resumen"]["sin_datos"], 1)
        self.assertEqual(self.avisos, [])


class TestProveedor(Base):
    def test_subida_de_coste_y_bajo_suelo(self):
        # ayer: coste 8; hoy 18 con el mismo precio 30 → el suelo sube por encima de 30
        dz_common.save_json("proveedores_historial.json",
                            {"dias": {"2026-12-08": {"a": {"c": 8.0, "e": 7.0, "w": 11.2}}}})
        self.guardar([pieza("a", precio=30.0, coste=18.0)])
        res = alertas_proveedor.run("2026-12-09")
        tipos = {a["tipo"] for a in res["alertas"]}
        self.assertIn("sube_coste", tipos)
        self.assertIn("bajo_suelo", tipos)
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("solo aviso", self.avisos[0])

    def test_subida_de_envio(self):
        dz_common.save_json("proveedores_historial.json",
                            {"dias": {"2026-12-08": {"a": {"c": 8.0, "e": 7.0, "w": 11.2}}}})
        self.guardar([pieza("a", precio=60.0, envio=9.0, peor=14.4)])
        res = alertas_proveedor.run("2026-12-09")
        self.assertEqual({a["tipo"] for a in res["alertas"]}, {"sube_envio"})

    def test_proveedor_la_dejo_y_no_repite_aviso(self):
        self.guardar([pieza("a", missing_days=2), pieza("b")])
        res = alertas_proveedor.run("2026-12-09")
        self.assertEqual([a["id"] for a in res["alertas"] if a["tipo"] == "proveedor_la_dejo"], ["a"])
        self.assertEqual(len(self.avisos), 1)
        alertas_proveedor.run("2026-12-10")  # mismo hallazgo en otro día: ya avisado
        self.assertEqual(len(self.avisos), 1)

    def test_sin_novedades_no_avisa_y_guarda_historial_60_dias(self):
        self.guardar([pieza("a", precio=60.0)])
        for i in range(1, 70):
            dz_common.save_json("proveedores_historial.json",
                                {"dias": {f"2026-10-{i:02d}" if i < 32 else f"2026-11-{i - 31:02d}": {} for i in range(1, 70)}})
        res = alertas_proveedor.run("2026-12-09")
        self.assertEqual(res["alertas"], [])
        self.assertEqual(self.avisos, [])
        hist = dz_common.load_json("proveedores_historial.json", {})
        self.assertLessEqual(len(hist["dias"]), 60)
        self.assertIn("2026-12-09", hist["dias"])

    def test_suelo_igual_que_motor_autonomo(self):
        import autonomous_store_engine as eng
        self.assertEqual(alertas_proveedor.suelo(8.0, 7.0, 11.2, CFG), eng.lowest_price(8.0, 7.0, 11.2, CFG)[0])


class TestEquilibrio(Base):
    def catalogo(self):
        ps = [pieza(f"h{i}", cat="hombre/camiseta") for i in range(5)]
        ps += [pieza(f"s{i}", cat="hombre/chandal-sudaderas") for i in range(2)]
        ps += [pieza(f"m{i}", cat="mujer/leggings") for i in range(4)]
        ps += [pieza("top", cat="mujer/camisetas-deportivas", name_en="Tough Bitch Yoga Top (sports bra)")]
        ps += [pieza("oculta", cat="hombre/camiseta", hidden=True)]
        return ps

    def test_huecos_ordenados_por_linea_y_tipo(self):
        res = equilibrio_catalogo.calcular(self.catalogo(), "2026-12-09")
        h = {(x["linea"], x["tipo"]): x for x in res["huecos"]}
        self.assertNotIn(("hombre", "camisetas"), h)         # 5 ≥ 4
        self.assertEqual(h[("hombre", "sudaderas")]["faltan"], 2)
        self.assertEqual(h[("hombre", "mallas")]["faltan"], 4)
        self.assertNotIn(("mujer", "mallas"), h)             # 4 leggings
        self.assertEqual(h[("mujer", "tops")]["tengo"], 1)    # el top se reconoce como sujetador/top
        self.assertEqual(res["huecos"][0]["faltan"], 4)       # los más vacíos primero
        self.assertEqual([x["prioridad"] for x in res["huecos"]], list(range(1, len(res["huecos"]) + 1)))

    def test_linea_como_el_resto_del_codigo(self):
        self.assertEqual(equilibrio_catalogo.linea({"name_en": "Tough Bitch Tee", "categories": ["hombre/camiseta"]}), "mujer")
        self.assertEqual(equilibrio_catalogo.linea({"name_en": "Immortal Warrior Tee", "gender": "women"}), "hombre")
        self.assertEqual(equilibrio_catalogo.linea({"categories": ["calzado-mujer/zapatillas"]}), "mujer")
        self.assertEqual(equilibrio_catalogo.linea({"categories": ["decor"]}), "unisex")

    def test_run_escribe_archivo_y_no_repite(self):
        self.guardar(self.catalogo())
        equilibrio_catalogo.run("2026-12-09")
        d = dz_common.load_json("prioridades_diseno.json", {})
        self.assertEqual(d["fecha"], "2026-12-09")
        self.assertTrue(d["huecos"])
        dz_common.save_json("prioridades_diseno.json", dict(d, marca="x"))
        equilibrio_catalogo.run("2026-12-09")
        self.assertEqual(dz_common.load_json("prioridades_diseno.json", {}).get("marca"), "x")

    def test_estudio_sin_archivo_es_igual(self):
        plan, extra = equilibrio_catalogo.ordenar_plan(design_studio.PLAN, "2026-12-09")
        self.assertEqual(plan, design_studio.PLAN)
        self.assertEqual(extra, set())

    def test_estudio_con_archivo_prioriza_hueco_en_su_linea(self):
        dz_common.save_json("prioridades_diseno.json", {"fecha": "2026-12-08", "huecos": [
            {"linea": "mujer", "tipo": "tops", "faltan": 4, "prioridad": 1},
            {"linea": "hombre", "tipo": "sudaderas", "faltan": 2, "prioridad": 2}]})
        plan, extra = equilibrio_catalogo.ordenar_plan(design_studio.PLAN, "2026-12-09")
        self.assertEqual(plan[0][0], "mujer-tops")
        self.assertIn(plan[1][0], ("hombre-sudaderas", "hombre-chaquetas"))
        self.assertIn("mujer-tops", extra)
        self.assertNotIn("hombre-tops", extra)
        self.assertEqual(sorted(plan), sorted(design_studio.PLAN))   # mismas secciones, solo reordenadas
        # un hueco de mujer NO mueve secciones de hombre
        dz_common.save_json("prioridades_diseno.json", {"fecha": "2026-12-08", "huecos": [
            {"linea": "mujer", "tipo": "camisetas", "faltan": 3, "prioridad": 1}]})
        plan, extra = equilibrio_catalogo.ordenar_plan(design_studio.PLAN, "2026-12-09")
        self.assertEqual(extra, {"mujer-camisetas"})

    def test_archivo_caducado_se_ignora(self):
        dz_common.save_json("prioridades_diseno.json", {"fecha": "2026-11-01", "huecos": [
            {"linea": "mujer", "tipo": "tops", "faltan": 4, "prioridad": 1}]})
        plan, extra = equilibrio_catalogo.ordenar_plan(design_studio.PLAN, "2026-12-09")
        self.assertEqual((plan, extra), (design_studio.PLAN, set()))


if __name__ == "__main__":
    unittest.main()
