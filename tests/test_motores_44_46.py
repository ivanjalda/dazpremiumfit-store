"""Pruebas sin red de los motores 44 (SEO de fichas), 45 (calendario de campañas) y 46 (variedad en redes)."""
import json
import os
import random
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ.pop("TELEGRAM_BOT_TOKEN", None)

import dz_common  # noqa: E402
import seo_fichas as seo  # noqa: E402
import calendario_campanas as cal  # noqa: E402
import redes_variedad as rv  # noqa: E402
import meta_publisher  # noqa: E402

FICHA_OK = """<html><head><title>Immortal Warrior Compression Top — DAZ Premium Fit</title>
<meta name="description" content="Compression top for training with the Immortal Warrior identity. Made to order, free shipping to the USA, secure checkout.">
<link rel="canonical" href="https://dazpremiumfit.com/p/x/">
<link rel="alternate" hreflang="en" href="https://dazpremiumfit.com/p/x/?lang=en">
<link rel="alternate" hreflang="es" href="https://dazpremiumfit.com/p/x/?lang=es">
<link rel="alternate" hreflang="x-default" href="https://dazpremiumfit.com/p/x/">
<script type="application/ld+json">{"@type":"Product","name":"Top","image":["https://a/b.jpg"],"brand":{"@type":"Brand","name":"DAZ Premium Fit"},
"offers":{"@type":"Offer","url":"https://dazpremiumfit.com/p/x/","priceCurrency":"USD","price":"29.99","availability":"https://schema.org/InStock"}}</script>
</head><body><h1>Top</h1><img src="a.jpg" alt="Top"><div class="lightbox"><img id="lbImg" alt=""></div></body></html>"""


class SeoTests(unittest.TestCase):
    def test_ficha_perfecta(self):
        self.assertEqual(seo.revisar_pagina(FICHA_OK, "ficha", 29.99), [])

    def test_precio_distinto_y_alt_y_h1(self):
        malo = FICHA_OK.replace('alt="Top"', '').replace("<h1>Top</h1>", "<h1>A</h1><h1>B</h1>")
        f = seo.revisar_pagina(malo, "ficha", 31.0)
        for esperado in ("jsonld_precio_distinto", "foto_sin_alt", "h1_no_unico"):
            self.assertIn(esperado, f)

    def test_titulo_y_descripcion_y_json(self):
        malo = FICHA_OK.replace("Immortal Warrior Compression Top — DAZ Premium Fit", "Corto").replace(
            'priceCurrency":"USD"', 'priceCurrency":"EUR"')
        f = seo.revisar_pagina(malo, "ficha", 29.99)
        self.assertIn("titulo_longitud", f)
        self.assertIn("jsonld_moneda", f)

    def test_sin_hreflang_ni_canonical(self):
        malo = "\n".join(l for l in FICHA_OK.splitlines() if "hreflang" not in l and "canonical" not in l)
        f = seo.revisar_pagina(malo, "ficha", 29.99)
        self.assertIn("hreflang", f)
        self.assertIn("canonical", f)

    def test_sistematico_y_resumen(self):
        res = {f"p/{i}": ("ficha", ["foto_sin_alt"]) for i in range(8)}
        res["p/ok"] = ("ficha", [])
        out = seo.resumir(res)
        self.assertEqual(out["perfectas"], 1)
        self.assertEqual(out["sistematicos"][0]["fallo"], "foto_sin_alt")
        # un fallo suelto de un producto NO es sistemático
        res2 = {f"p/{i}": ("ficha", []) for i in range(20)}
        res2["p/0"] = ("ficha", ["titulo_longitud"])
        self.assertEqual(seo.resumir(res2)["sistematicos"], [])

    def test_recorre_carpeta_y_guarda(self):
        with tempfile.TemporaryDirectory() as raiz:
            os.makedirs(os.path.join(raiz, "p", "x"))
            with open(os.path.join(raiz, "p", "x", "index.html"), "w", encoding="utf-8") as f:
                f.write(FICHA_OK)
            res = seo.revisar_todo(raiz, [{"id": "x", "price_usd": 29.99}])
            self.assertEqual(res["p/x"], ("ficha", []))
            res = seo.revisar_todo(raiz, [{"id": "x", "price_usd": 10}])
            self.assertEqual(res["p/x"][1], ["jsonld_precio_distinto"])

    def test_paginas_reales_no_tienen_fallos_de_plantilla(self):
        res = seo.revisar_todo(seo.ROOT, [])  # sin precios: solo estructura
        self.assertEqual(seo.resumir(res)["sistematicos"], [])


class CalendarioTests(unittest.TestCase):
    def test_laborables_y_festivos(self):
        # Acción de Gracias 2026 = 26 nov; Navidad 2026 cae en viernes
        self.assertIn(date(2026, 11, 26), cal.festivos(2026))
        self.assertIn(date(2026, 12, 25), cal.festivos(2026))
        self.assertFalse(cal.es_laborable(date(2026, 12, 12)))  # sábado
        # 1 laborable desde un viernes = el lunes
        self.assertEqual(cal.sumar_laborables(date(2026, 12, 11), 1), date(2026, 12, 14))
        # el 25 no cuenta
        self.assertEqual(cal.sumar_laborables(date(2026, 12, 24), 1), date(2026, 12, 28))

    def test_corte_de_navidad_2026(self):
        ultimo = cal.ultimo_dia_para_pedir(date(2026, 12, 24))
        self.assertTrue(cal.llega_a_tiempo(ultimo, date(2026, 12, 24)))
        self.assertFalse(cal.llega_a_tiempo(ultimo + timedelta(days=1), date(2026, 12, 24)))
        self.assertEqual(cal.campana_activa(ultimo)["id"], "navidad")
        # un día después del corte ya no se promete Navidad
        self.assertNotEqual((cal.campana_activa(ultimo + timedelta(days=1)) or {}).get("id"), "navidad")

    def test_despues_del_corte_es_ano_nuevo(self):
        c = cal.campana_activa(date(2026, 12, 9))
        self.assertEqual(c["id"], "ano_nuevo")
        self.assertIn("Año nuevo, entreno nuevo", c["text_es"])
        self.assertIn("Navidad no se promete", cal.razon(date(2026, 12, 9), c))

    def test_san_valentin_y_dia_madre(self):
        self.assertEqual(cal.campana_activa(date(2027, 1, 4))["id"], "san_valentin")
        self.assertEqual(cal.campana_activa(date(2027, 1, 20))["id"], "ano_nuevo")   # ya no llega
        self.assertEqual(cal.campana_activa(date(2027, 4, 1))["id"], "dia_madre")
        self.assertEqual(cal.campana_activa(date(2027, 4, 25))["id"], "summer_body")  # ya no llega
        self.assertEqual(cal.campana_activa(date(2027, 5, 12))["id"], "dia_padre")

    def test_black_friday_y_hueco(self):
        self.assertEqual(cal.campana_activa(date(2026, 11, 27))["id"], "black_friday")
        self.assertEqual(cal.campana_activa(date(2026, 11, 30))["id"], "black_friday")  # Cyber Monday
        self.assertIsNone(cal.campana_activa(date(2026, 10, 10)))

    def test_nunca_promete_descuentos(self):
        for y in (2026, 2027, 2028):
            for c in cal.campanas_del_anio(y):
                for t in (c["text_en"], c["text_es"]):
                    low = t.lower()
                    for prohibida in ("% ", "off", "descuento", "discount", "sale", "rebaja", "cupón", "coupon", "code", "código"):
                        self.assertNotIn(prohibida, low, (c["id"], t))

    def test_escribe_campana_sin_pisar_topbar(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, dz_common.DATA = dz_common.DATA, tmp
            try:
                cal.save_json = dz_common.save_json
                dz_common.save_json("web_tuning.json", {"topbar": {"text_en": "A", "text_es": "B"}, "hero": {"x": 1}})
                r = cal.main(hoy=date(2026, 12, 9))
                t = json.load(open(os.path.join(tmp, "web_tuning.json"), encoding="utf-8"))
                self.assertEqual(t["topbar"], {"text_en": "A", "text_es": "B"})
                self.assertEqual(t["hero"], {"x": 1})
                self.assertEqual(t["campana"]["id"], "ano_nuevo")
                self.assertTrue(t["campana"]["text_en"] and t["campana"]["text_es"])
                self.assertTrue(os.path.exists(os.path.join(tmp, "calendario.json")))
                # al día siguiente guarda «antes» para poder revertir
                cal.main(hoy=date(2026, 12, 10))
                t = json.load(open(os.path.join(tmp, "web_tuning.json"), encoding="utf-8"))
                self.assertEqual(t["campana"]["antes"]["fecha"], "2026-12-09")
            finally:
                dz_common.DATA = old

    def test_calendario_fijo_coincide_con_el_archivo(self):
        ruta = os.path.join(HERE, "..", "data", "calendario.json")
        if os.path.exists(ruta):
            anios = sorted({e["anio"] for e in json.load(open(ruta, encoding="utf-8"))["eventos"]})
            self.assertEqual(json.load(open(ruta, encoding="utf-8")), cal.construir_calendario(anios))


def prod(i, cat, **kw):
    p = {"id": i, "categories": [cat], "price_usd": 20, "available": True, "hidden": False, "fam": f"f-{i}",
         "display_images": ["https://images-api.printify.com/mockup/1/front.jpg"]}
    p.update(kw)
    return p


class VariedadTests(unittest.TestCase):
    HOY = date(2026, 12, 9)

    def productos(self):
        return ([prod(f"h{i}", "hombre/camiseta") for i in range(6)] + [prod(f"m{i}", "mujer/leggings") for i in range(6)]
                + [prod(f"productifi-wish4-{i}", "suplementos/x") for i in range(3)])

    def test_linea_y_tipo(self):
        self.assertEqual(rv.linea_de(prod("a", "hombre/camiseta")), "immortal_warrior")
        self.assertEqual(rv.linea_de(prod("a", "calzado-mujer/zapatillas")), "tough_bitch")
        self.assertEqual(rv.linea_de(prod("productifi-wish4-1", "decor")), "suplementos")
        self.assertEqual(rv.tipo_de(prod("a", "mujer/leggings")), "leggings")

    def test_repetidas_evitar_y_preferir(self):
        estado = {"log": [
            {"slot": "2026-12-01-1", "ids": ["h0", "h1"]},
            {"slot": "2026-12-05-17", "ids": ["h0", "m0"]},      # h0 repetida en 4 días
            {"slot": "2026-11-20-1", "ids": ["h2"]},             # fuera de 14 días (evitar), dentro de 30
            {"slot": "2026-09-01-1", "ids": ["h3"]},             # fuera de la ventana
        ]}
        r = rv.calcular(estado, self.productos(), self.HOY)
        self.assertEqual([x["id"] for x in r["repetidas_menos_14_dias"]], ["h0"])
        self.assertEqual(r["evitar"], ["h0", "h1", "m0"])
        self.assertEqual(r["reparto_linea"]["immortal_warrior"], 4)
        self.assertEqual(r["reparto_linea"]["suplementos"], 0)
        self.assertEqual(r["preferir"]["linea"], "suplementos")
        self.assertNotIn("camiseta", r["preferir"]["tipos"][:1])

    def test_sin_log_no_rompe(self):
        r = rv.calcular({}, self.productos(), self.HOY)
        self.assertEqual(r["evitar"], [])
        self.assertEqual(r["publicaciones"], 0)


class PickTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old, dz_common.DATA = dz_common.DATA, self.tmp
        self.old_juez, meta_publisher.juez_foto = meta_publisher.juez_foto, (lambda u: True)  # sin Gemini en pruebas
        self.productos = [prod(f"h{i}", "hombre/camiseta", fam=f"fh{i}") for i in range(8)] + \
                         [prod(f"m{i}", "mujer/leggings", fam=f"fm{i}") for i in range(8)]

    def tearDown(self):
        dz_common.DATA = self.old
        meta_publisher.juez_foto = self.old_juez

    def test_filtro_calidad_descarta_fotos_malas(self):
        meta_publisher.juez_foto = lambda u: u.endswith("m.jpg")  # solo aprueba las de mujer
        for p in self.productos:
            p["display_images"] = [f"https://images-api.printify.com/mockup/{p['id']}/{'m' if p['id'][0] == 'm' else 'h'}.jpg"]
        out = self.ids()
        self.assertEqual(len(out), 4)
        self.assertTrue(all(i.startswith("m") for i in out))

    def test_sin_juez_no_sale_nada(self):
        meta_publisher.juez_foto = lambda u: None  # no se pudo comprobar: no se publica
        self.assertEqual(self.ids(), [])

    def ids(self, n=4, seed="a"):
        return [p["id"] for p in meta_publisher.pick(self.productos, {"used": [], "log": []}, n, random.Random(seed))]

    def escribir(self, fecha, evitar, linea="tough_bitch"):
        dz_common.save_json("redes_variedad.json", {"fecha": fecha, "evitar": evitar, "preferir": {"linea": linea}})

    def test_sin_archivo_igual_que_hoy(self):
        base = self.ids()
        self.assertEqual(len(base), 4)
        self.assertEqual(base, self.ids())  # determinista con la misma semilla

    def test_con_archivo_evita_y_prefiere(self):
        hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.escribir(hoy, ["m0", "m1"])
        for seed in "abcdef":
            elegidos = self.ids(4, seed)
            self.assertFalse({"m0", "m1"} & set(elegidos))
            self.assertTrue(all(i.startswith("m") for i in elegidos[:2]))  # prefiere Tough Bitch (la mitad de la tanda)
            self.assertEqual(len(elegidos), 4)

    def test_si_no_quedan_otros_usa_los_evitados(self):
        hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.escribir(hoy, [p["id"] for p in self.productos])
        self.assertEqual(len(self.ids(4)), 4)

    def test_archivo_viejo_se_ignora(self):
        viejo = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d")
        sin = self.ids()
        self.escribir(viejo, ["m0", "m1", "m2"])
        self.assertEqual(self.ids(), sin)


if __name__ == "__main__":
    unittest.main()
