#!/usr/bin/env python3
"""Pruebas sin red ni claves de la analítica propia (punto 26):
  - Apagada = no se toca nada y no se pide nada.
  - Embudo, más vistos, abandonos y previsión con datos simulados.
  - No se guardan datos personales (el resumen solo son contadores).
  - Navegador (app.js): con "activo": false no se envía nada; con true solo tras arrancar (consentimiento);
    el aviso de cookies tiene «Aceptar» y «Rechazar» con el mismo peso.

Uso:  python -m pytest -q tests/test_analitica.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import dz_common  # noqa: E402
import analitica  # noqa: E402

HOY = date(2026, 12, 8)


def dia(n, base=HOY):
    return (base - timedelta(days=n)).isoformat()


def resumen_simulado(base=HOY):
    """5 semanas de datos: la pieza A sube, la B es constante; nada personal."""
    dias = {}
    for n in range(0, 35):
        sem = n // 7  # 0 = semana en curso/reciente
        dias[dia(n, base)] = {
            "ev": {"view": {"home": 5, "cat": {"mujer": 4}, "p": {"A": 10 - sem, "B": 4}},
                   "buy": {"A": 2}, "cart": {"A": 2, "B": 1}, "pay": {"A": 1}, "nosize": {"A": 1}, "chat": 1},
            "ses": {"visita": 12, "ficha": 8, "cart": 3, "pay": 1}}
    return dias


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = dz_common.DATA
        dz_common.DATA = self.tmp
        self.avisos = []
        self.old_notify, analitica.notify = analitica.notify, lambda t: self.avisos.append(t)
        self.old_req = analitica.request
        self.llamadas = []
        os.environ.pop("ANALITICA_TOKEN", None)
        self.env_tg = {k: os.environ.pop(k, None) for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")}

    def tearDown(self):
        for k, v in self.env_tg.items():
            if v is not None:
                os.environ[k] = v
        dz_common.DATA = self.old
        analitica.notify = self.old_notify
        analitica.request = self.old_req
        shutil.rmtree(self.tmp, ignore_errors=True)

    def w(self, name, obj):
        with open(os.path.join(self.tmp, name), "w", encoding="utf-8") as f:
            json.dump(obj, f)

    def r(self, name):
        with open(os.path.join(self.tmp, name), encoding="utf-8") as f:
            return json.load(f)

    def prepara(self, activo=True):
        self.w("config.json", {"analitica": {"activo": activo, "url": "https://recolector.example.workers.dev"}})
        self.w("products.json", {"products": [
            {"id": "A", "name_es": "Camiseta A", "categories": ["mujer/camisetas"]},
            {"id": "B", "name_es": "Leggings B", "categories": ["mujer/leggings"]},
            {"id": "C", "name_es": "Sin visitas C", "categories": ["hombre/shorts"]}]})
        self.w("store_analytics.json", {"products": {k: {"views": 0, "clicks": 0, "views_today": 0, "sales_30d": 0}
                                                    for k in "ABC"}})

        def falso(url, *a, **k):
            self.llamadas.append((url, k.get("headers")))
            return {"version": 1, "dias": resumen_simulado()}
        analitica.request = falso


class TestApagada(Base):
    def test_apagado_no_hace_nada(self):
        self.prepara(activo=False)
        os.environ["ANALITICA_TOKEN"] = "x"
        antes = self.r("store_analytics.json")
        self.assertEqual(analitica.main(HOY), 0)
        self.assertEqual(self.llamadas, [])  # ni siquiera pide datos
        self.assertEqual(self.r("store_analytics.json"), antes)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "analitica.json")))
        self.assertEqual(self.avisos, [])

    def test_sin_config_o_sin_token_sale_sin_error(self):
        self.assertEqual(analitica.main(HOY), 0)  # sin config.json
        self.prepara(activo=True)  # activo pero sin token
        self.assertEqual(analitica.main(HOY), 0)
        self.assertEqual(self.llamadas, [])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "analitica.json")))

    def test_recolector_caido_conserva_lo_anterior(self):
        self.prepara()
        os.environ["ANALITICA_TOKEN"] = "x"

        def roto(*a, **k):
            raise RuntimeError("HTTP 500")
        analitica.request = roto
        antes = self.r("store_analytics.json")
        self.assertEqual(analitica.main(HOY), 0)
        self.assertEqual(self.r("store_analytics.json"), antes)


class TestEncendida(Base):
    def correr(self):
        self.prepara()
        os.environ["ANALITICA_TOKEN"] = "secreto"
        self.assertEqual(analitica.main(HOY), 0)

    def test_rellena_views_y_clicks(self):
        self.correr()
        sa = self.r("store_analytics.json")["products"]
        self.assertEqual(self.llamadas[0][1]["Authorization"], "Bearer secreto")
        # 30 días: A = 10+9+8+7 por semana (7 días c/u) y el resto de la semana 5; clicks = buy + cart = 4 al día
        self.assertGreater(sa["A"]["views"], sa["B"]["views"])
        self.assertEqual(sa["B"]["views"], 4 * 30)
        self.assertEqual(sa["A"]["clicks"], 4 * 30)
        self.assertEqual(sa["B"]["clicks"], 1 * 30)
        self.assertEqual(sa["C"]["views"], 0)
        self.assertEqual(sa["A"]["views_today"], 10)
        self.assertEqual(sa["A"]["sales_30d"], 0)  # lo de Stripe no se toca

    def test_embudo_y_abandonos(self):
        self.correr()
        a = self.r("analitica.json")
        e = a["embudo_7_dias"]
        self.assertEqual((e["visitas"], e["ficha"], e["anadir"], e["pagar"]), (84, 56, 21, 7))
        self.assertEqual(e["pct_ficha"], 66.7)
        self.assertEqual(e["abandonos_carrito"], 14)
        self.assertEqual(e["intentos_sin_talla"], 7)  # pulsó comprar sin talla: 1 por día x 7 días
        self.assertEqual(a["mas_vistos_30_dias"][0]["sin_talla"], 30)
        self.assertEqual(a["mas_vistos_30_dias"][0]["id"], "A")
        self.assertEqual(a["mas_vistos_30_dias"][0]["nombre"], "Camiseta A")
        self.assertEqual({x["id"] for x in a["abandonos_por_producto"]}, {"A", "B"})  # carrito sin pagar: 30 cada uno

    def test_prevision_media_movil(self):
        self.correr()
        p = self.r("analitica.json")["prevision_semanal"]
        self.assertTrue(p["suficiente"])
        self.assertIn("MEDIA", p["explicacion"])
        a = next(x for x in p["productos"] if x["id"] == "A")
        self.assertEqual(len(a["semanas"]), 4)
        self.assertAlmostEqual(a["prevision_semana"], sum(a["semanas"]) / 4, places=1)
        self.assertIn(a["tendencia"], ("sube", "baja", "estable"))
        self.assertEqual({c["categoria"] for c in p["categorias"]}, {"mujer"})

    def test_pocos_datos_no_pronostica(self):
        dias = {dia(1): resumen_simulado()[dia(1)]}
        p = analitica.prevision(dias, HOY, [])
        self.assertFalse(p["suficiente"])
        self.assertEqual(p["productos"], [])

    def test_informe_semanal_una_vez_por_semana(self):
        os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"] = "1:x", "9"
        try:
            self.correr()
            self.assertEqual(len(self.avisos), 1)
            self.assertIn("Visitas", self.avisos[0])
            self.assertIn("Las 3 más vistas", self.avisos[0])
            self.assertLess(self.avisos[0].index("Camiseta A"), self.avisos[0].index("Leggings B"))  # el más visto primero
            self.assertLessEqual(self.avisos[0].count("vistas)"), 3)
            analitica.main(HOY + timedelta(days=2))  # dos días después: no repite
            self.assertEqual(len(self.avisos), 1)
            semana_despues = HOY + timedelta(days=7)
            analitica.request = lambda *a, **k: {"dias": resumen_simulado(semana_despues)}  # hay visitas esa semana
            analitica.main(semana_despues)
            self.assertEqual(len(self.avisos), 2)
        finally:
            pass

    def test_mercado_solo_si_hay_fuente_publica(self):
        self.correr()
        self.assertNotIn("mercado", self.r("analitica.json"))
        self.w("tendencias.json", {"fecha": "2026-12-07", "tendencias": {"colores": [{"nombre": "negro"}], "prendas": [{"nombre": "leggings"}]}})
        analitica.main(HOY)
        self.assertEqual(self.r("analitica.json")["mercado"]["colores"], ["negro"])

    def test_no_se_guardan_datos_personales(self):
        self.correr()
        for nombre in ("analitica.json", "store_analytics.json"):
            texto = open(os.path.join(self.tmp, nombre), encoding="utf-8").read()
            self.assertNotRegex(texto, r"@[\w-]+\.\w+")  # ni correos
            self.assertNotRegex(texto, r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")  # ni IP
            for clave in ("ip", "email", "sid", "session", "user_agent", "nombre_cliente"):
                self.assertNotIn(f'"{clave}"', texto)


class TestNavegador(unittest.TestCase):
    """Ejecuta el bloque de analítica de assets/app.js en node con un navegador simulado."""

    @classmethod
    def setUpClass(cls):
        cls.src = open(os.path.join(ROOT, "assets", "app.js"), encoding="utf-8").read()
        cls.node = shutil.which("node")

    def ejecutar(self, cfg, aceptar):
        ini = self.src.index("/* ---------- Analítica propia")
        fin = self.src.index("  init();\n})();")
        bloque = self.src[ini:fin]
        js = """
const envios = [];
const S = { cfg: %s };
const window = { DZ_PRODUCT: undefined };
const location = { hash: '#/p/ABC' };
const sessionStorage = { _d: {}, getItem(k) { return this._d[k] || null; }, setItem(k, v) { this._d[k] = v; } };
const navigator = { sendBeacon: (u, b) => { envios.push(u); return true; } };
const document = { addEventListener() {} };
const fetch = (u) => { envios.push(u); return Promise.resolve(); };
class Blob { constructor(p) { this.p = p; } }
%s
anVista(['p', 'ABC']); anEvento('buy', 'p', 'ABC'); anEvento('cart', 'p', 'ABC'); anEvento('pay', 'p', 'ABC'); anEvento('chat', 'x', '');
const antes = envios.length;
if (%s) anArrancar();
console.log(JSON.stringify({ antes, despues: envios.length, activa: anActiva() }));
""" % (json.dumps(cfg), bloque, "true" if aceptar else "false")
        out = subprocess.run([self.node, "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout.strip().splitlines()[-1])

    def setUp(self):
        if not self.node:
            self.skipTest("node no está instalado")

    def test_apagado_no_envia_nada_ni_aceptando(self):
        for cfg in ({"analitica": {"activo": False, "url": "https://x.workers.dev"}}, {}, {"analitica": {"activo": True, "url": ""}},
                    {"analitica": {"activo": True, "url": "http://inseguro"}}):
            r = self.ejecutar(cfg, aceptar=True)
            self.assertFalse(r["activa"])
            self.assertEqual(r["despues"], 0)

    def test_encendido_sin_aceptar_no_envia(self):
        r = self.ejecutar({"analitica": {"activo": True, "url": "https://x.workers.dev"}}, aceptar=False)
        self.assertTrue(r["activa"])
        self.assertEqual((r["antes"], r["despues"]), (0, 0))

    def test_encendido_y_aceptado_envia(self):
        r = self.ejecutar({"analitica": {"activo": True, "url": "https://x.workers.dev"}}, aceptar=True)
        self.assertEqual(r["antes"], 0)
        self.assertGreater(r["despues"], 0)

    def test_aviso_de_cookies_mismo_peso(self):
        m = re.search(r"d\.innerHTML = `<p>\$\{t\('cookie_t'\)\}</p><div>(.*?)</div>`", self.src)
        self.assertIsNotNone(m)
        botones = re.findall(r'<button class="([^"]*)" data-c="(\w+)">\$\{t\(\'(\w+)\'\)\}', m.group(1))
        self.assertEqual({b[1] for b in botones}, {"yes", "no"})
        self.assertEqual(len({b[0] for b in botones}), 1)  # misma clase = mismo peso visual
        self.assertEqual({b[2] for b in botones}, {"accept", "reject"})
        for lang_txt in ("accept: 'Aceptar', reject: 'Rechazar'", "accept: 'Accept', reject: 'Decline'"):
            self.assertIn(lang_txt, self.src)

    def test_config_viene_apagada(self):
        cfg = json.load(open(os.path.join(ROOT, "data", "config.json"), encoding="utf-8"))
        self.assertEqual(cfg["analitica"], {"activo": False, "url": ""})

    def test_politica_de_privacidad_menciona_la_analitica(self):
        t = open(os.path.join(ROOT, "policies", "privacy", "index.html"), encoding="utf-8").read()
        self.assertIn("Anonymous analytics", t)
        self.assertIn("Analítica anónima", t)
        g = open(os.path.join(ROOT, "scripts", "feeds_and_pages.py"), encoding="utf-8").read()
        self.assertIn("Anonymous analytics", g)


if __name__ == "__main__":
    unittest.main()
