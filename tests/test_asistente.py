#!/usr/bin/env python3
"""Pruebas sin conexión del asistente «Coach DPF» (assets/chat.js): datos y coherencia con las políticas reales.

Uso:  python -m pytest -q tests/test_asistente.py
"""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
os.environ["TELEGRAM_BOT_TOKEN"] = "123:prueba"
os.environ["TELEGRAM_CHAT_ID"] = "999"
import atencion_cliente as ac  # noqa: E402


def leer(*p):
    return open(os.path.join(RAIZ, *p), encoding="utf-8").read()


class TestAsistente(unittest.TestCase):
    def test_config_tiene_asistente_sin_ia(self):
        cfg = json.loads(leer("data", "config.json"))
        self.assertIn("asistente", cfg)
        self.assertEqual(cfg["asistente"].get("ia_url", None), "")

    def test_plazos_y_contacto_iguales_que_el_bot_y_las_politicas(self):
        js = leer("assets", "chat.js")
        for dato in ("2–7", "5–15", "30 days", "30 días", "info@dazpremiumfit.com", "t.me/DAZPremiumFitBot?start=ayuda"):
            self.assertIn(dato, js)
        self.assertIn("2–7", ac.FAQ["envio"]["en"])
        self.assertIn("5 a 15", ac.FAQ["envio"]["es"])
        pol = leer("policies", "shipping", "index.html") + leer("policies", "returns", "index.html")
        for dato in ("2 to 7", "5 to 15", "30 days"):
            self.assertIn(dato, pol)

    def test_sin_importes_ni_descuentos_inventados(self):
        js = leer("assets", "chat.js")
        # el único porcentaje que puede mostrar sale de config.json (cupón creado), nunca escrito a mano
        self.assertFalse(re.search(r"\d+ ?% (off|de descuento)", js))
        self.assertNotIn("CIRCULO10", js)

    def test_cupon_del_club_solo_si_esta_creado(self):
        js = leer("assets", "chat.js")
        self.assertIn("x.for === 'subscribers' && x.created", js)

    def test_no_hay_dos_burbujas_y_las_plantillas_cargan_chat_js_una_vez(self):
        for f in ("feeds_and_pages.py", "landing_pages.py"):
            self.assertEqual(leer("scripts", f).count("assets/chat.js"), leer("scripts", f).count("chat.js\" defer"))
        for d in ("index.html", os.path.join("policies", "shipping", "index.html"), os.path.join("contact", "index.html")):
            self.assertEqual(leer(d).count("chat.js"), 1, d)
        self.assertIn("window.__dpfChat", leer("assets", "chat.js"))

    def test_claves_en_inglés_y_español_completas(self):
        js = leer("assets", "chat.js")
        en = js[js.index("en: {\n      title"):js.index("es: {\n      title")]
        es = js[js.index("es: {\n      title"):]
        claves = lambda b: set(re.findall(r"^      (\w+):", b, re.M))
        self.assertEqual(claves(en), claves(es))


if __name__ == "__main__":
    unittest.main()
