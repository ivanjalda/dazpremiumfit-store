#!/usr/bin/env python3
"""Pruebas (sin red ni claves) de scripts/fichas_plataformas.py:
  - los archivos públicos de feeds/plataformas NO llevan columnas de coste, beneficio ni proveedor;
  - reglas de exclusión: menos de 3 fotos, beneficio <= 0 (por plataforma), marcas ajenas, suplementos, ocultas;
  - género por línea: Immortal Warrior = hombre y Tough Bitch = mujer, aunque la categoría diga otra cosa;
  - sin marcas ajenas en ningún título;
  - formato de eBay (Action, Condition ID 1000, plazo 10 días, devolución) y límites de código (SKU).

Uso:  python -m pytest -q tests/test_fichas_plataformas.py
"""
import csv
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import fichas_plataformas as fp  # noqa: E402

FOTOS = [f"https://cdn.example.com/img{i}.jpg" for i in range(1, 7)]
PROHIBIDAS = re.compile(r"cost|coste|benefic|profit|margin|margen|provee|supplier|proveedor|comision|commission",
                        re.I)


def pieza(pid, nombre, precio=40.0, coste=10.0, envio=5.0, cats=("mujer/leggings",), fotos=6, **extra):
    p = {"id": pid, "name_en": nombre, "desc_en": "Built to train hard.", "price_usd": precio,
         "cost_usd": coste, "shipping_worst_usd": envio, "categories": list(cats), "sizes": ["S", "M", "L"],
         "available": True, "hidden": False, "display_images": FOTOS[:fotos], "supplier": "Printify",
         "color": "Black"}
    p.update(extra)
    return p


def generar(products):
    d = tempfile.mkdtemp()
    r = fp.generar(products, out_dir=os.path.join(d, "plataformas"),
                   resumen_path=os.path.join(d, "resumen.json"))
    return d, r


def leer(d, nombre):
    with open(os.path.join(d, "plataformas", nombre), encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


class SinCostes(unittest.TestCase):
    def test_cabeceras_publicas_sin_costes(self):
        d, _ = generar([pieza("a1", "Tough Bitch Leggings")])
        for pl in fp.PLATAFORMAS:
            cab = leer(d, f"{pl}.csv")
            cab = cab[1] if pl == "ebay" else cab[0]
            for c in cab:
                if c == "Shipping service 1 cost":  # coste de envío que paga el cliente (0,00): campo de eBay
                    continue
                self.assertIsNone(PROHIBIDAS.search(c), f"{pl}: columna {c!r}")

    def test_valores_sin_costes_ni_proveedor(self):
        d, _ = generar([pieza("a1", "Tough Bitch Leggings", coste=17.77, envio=9.13)])
        for pl in fp.PLATAFORMAS:
            texto = open(os.path.join(d, "plataformas", f"{pl}.csv"), encoding="utf-8").read()
            self.assertNotIn("17.77", texto)
            self.assertNotIn("9.13", texto)
            self.assertNotIn("Printify", texto)

    def test_resumen_sin_costes(self):
        d, r = generar([pieza("a1", "Tough Bitch Leggings", coste=17.77, envio=9.13)])
        texto = json.dumps(r) + open(os.path.join(d, "resumen.json")).read()
        self.assertNotIn("17.77", texto)
        self.assertNotIn("Printify", texto)
        self.assertIsNone(re.search(r"cost|coste|supplier|proveedor|\"beneficio\"", texto, re.I))

    def test_privado_si_lleva_costes_y_el_publico_no(self):
        prods = [pieza("a1", "Tough Bitch Leggings", coste=17.77)]
        d = tempfile.mkdtemp()
        priv = os.path.join(d, "privado.csv")
        fp.generar(prods, out_dir=os.path.join(d, "pl"), resumen_path=os.path.join(d, "r.json"), privado=priv)
        self.assertIn("17.77", open(priv).read())
        self.assertNotIn("17.77", open(os.path.join(d, "pl", "amazon.csv")).read())


class Reglas(unittest.TestCase):
    def ids(self, r, pl="amazon"):
        return r["plataformas"][pl]

    def test_menos_de_3_fotos_fuera(self):
        d, r = generar([pieza("ok", "Tough Bitch Leggings"), pieza("poca", "Tough Bitch Tee", fotos=2)])
        col = {row[0] for row in leer(d, "amazon.csv")[1:] if row[2] == "parent"}
        self.assertIn("ok", col)
        self.assertNotIn("poca", col)
        self.assertEqual(r["fuera_reglas_generales"], {"menos de 3 fotos": 1})

    def test_beneficio_cero_o_negativo_fuera_por_plataforma(self):
        malo = pieza("malo", "Tough Bitch Cap", precio=20.0, coste=15.0, envio=5.0)
        d, r = generar([pieza("ok", "Tough Bitch Leggings"), malo])
        for pl in fp.PLATAFORMAS:
            self.assertEqual(r["plataformas"][pl]["piezas"], 1, pl)
            self.assertIn("malo", r["plataformas"][pl]["ids_fuera_por_beneficio"])

    def test_comision_mas_alta_de_cada_plataforma(self):
        p = pieza("x", "Tough Bitch Leggings", precio=50.0)
        self.assertEqual(fp.comision(50.0, "amazon"), 8.5)       # 17 %
        self.assertEqual(fp.comision(50.0, "walmart"), 7.5)      # 15 %
        self.assertEqual(fp.comision(50.0, "ebay", p), 7.2)      # 13,6 % + 0,40 $
        self.assertEqual(fp.comision(50.0, "tiktok_shop"), 4.0)  # 8 % (más alta citada)
        self.assertEqual(fp.comision(8.0, "ebay", p), 1.39)      # pedido de 10 $ o menos: 0,30 $

    def test_marca_ajena_fuera(self):
        d, r = generar([pieza("ok", "Tough Bitch Leggings"), pieza("n", "Nike Style Tee"),
                        pieza("g", "Gildan Heavy Tee")])
        self.assertEqual(r["fuera_reglas_generales"], {"nombre con marca de otra empresa": 2})
        for pl in fp.PLATAFORMAS:
            self.assertEqual(r["plataformas"][pl]["piezas"], 1)

    def test_sin_marcas_ajenas_en_ningun_titulo(self):
        d, _ = generar([pieza("ok", "Tough Bitch Leggings"), pieza("n", "Adidas Tee")])
        for pl in fp.PLATAFORMAS:
            texto = open(os.path.join(d, "plataformas", f"{pl}.csv"), encoding="utf-8").read()
            self.assertIsNone(fp.OTRAS_MARCAS.search(texto.replace("printify", "")), pl)

    def test_suplementos_aparte_y_ocultas_fuera(self):
        sup = pieza("s", "Advanced Whey Protein · Vanilla", supplier="Productifi")
        oculta = pieza("h", "Tough Bitch Tee", hidden=True)
        nodisp = pieza("n", "Tough Bitch Top", available=False)
        d, r = generar([pieza("ok", "Tough Bitch Leggings"), sup, oculta, nodisp])
        self.assertEqual(r["suplementos_aparte"], 1)
        self.assertEqual(r["a_la_venta"], 2)  # la oculta y la no disponible ni cuentan
        for pl in fp.PLATAFORMAS:
            self.assertEqual(r["plataformas"][pl]["piezas"], 1)
            self.assertNotIn("Whey", open(os.path.join(d, "plataformas", f"{pl}.csv")).read())

    def test_codigos_de_40_caracteres_y_sin_repetir(self):
        largo = "printify-" + "a1b2c3d4e5" * 4
        p1, p2 = pieza(largo + "x", "Tough Bitch Leggings"), pieza(largo + "y", "Tough Bitch Tee")
        d, _ = generar([p1, p2])
        for pl, col in (("amazon", 0), ("walmart", 0), ("target", 0), ("tiktok_shop", 4)):
            v = [r[col] for r in leer(d, f"{pl}.csv")[1:]]
            self.assertLessEqual(max(map(len, v)), 40, pl)
            self.assertEqual(len(v), len(set(v)), pl)


class Genero(unittest.TestCase):
    def test_linea_manda_sobre_la_categoria(self):
        self.assertEqual(fp.genero(pieza("a", "Immortal Warrior Leggings", cats=("mujer/leggings",))), "Men")
        self.assertEqual(fp.genero(pieza("b", "Tough Bitch Hoodie", cats=("hombre/chandal-sudaderas",))), "Women")
        self.assertEqual(fp.genero(pieza("c", "Tough Bitch Tee", gender="men")), "Women")

    def test_sin_linea_usa_datos_de_la_ficha(self):
        self.assertEqual(fp.genero(pieza("d", "Strong Jogger Pants", gender="men")), "Men")
        self.assertEqual(fp.genero(pieza("e", "Strong Jogger Pants", cats=("mujer/pantalones",))), "Women")
        self.assertEqual(fp.genero(pieza("f", "Gym Sack", cats=("decor",))), "Unisex")

    def test_genero_en_los_archivos(self):
        d, _ = generar([pieza("iw", "Immortal Warrior Tee", cats=("mujer/camisetas-blusas-tops",)),
                        pieza("tb", "Tough Bitch Tee", cats=("hombre/camiseta",))])
        am = leer(d, "amazon.csv")
        cab = am[0]
        gcol = cab.index("target_gender")
        por_sku = {r[0]: r[gcol] for r in am[1:]}
        self.assertEqual(por_sku["iw"], "Men")
        self.assertEqual(por_sku["tb"], "Women")
        ti = leer(d, "tiktok_shop.csv")
        g = ti[0].index("Gender")
        self.assertEqual({r[g] for r in ti[1:] if "Immortal" in r[2]}, {"Men"})
        self.assertEqual({r[g] for r in ti[1:] if "Tough Bitch" in r[2]}, {"Women"})


class Formatos(unittest.TestCase):
    def test_ebay(self):
        d, _ = generar([pieza("v", "Tough Bitch Leggings"),
                        pieza("u", "Tough Bitch Gym Sack", cats=("decor",), sizes=["One size"])])
        filas = leer(d, "ebay.csv")
        self.assertTrue(filas[0][0].startswith("#INFO"))
        cab = filas[1]
        self.assertEqual(cab[0], "*Action(SiteID=US|Country=US|Currency=USD|Version=1193|CC=UTF-8)")
        ix = {c: i for i, c in enumerate(cab)}
        padre = filas[2]
        self.assertEqual(padre[ix["Condition ID"]], "1000")
        self.assertEqual(padre[ix["Max dispatch time"]], "10")
        self.assertEqual(padre[ix["Returns accepted option"]], "ReturnsNotAccepted")
        self.assertEqual(padre[ix["Format"]], "FixedPrice")
        self.assertEqual(padre[ix["Duration"]], "GTC")
        self.assertLessEqual(len(padre[ix["Title"]]), 80)
        self.assertEqual(padre[ix["Relationship details"]], "Size=S;M;L")
        hijos = [r for r in filas[3:6]]
        self.assertTrue(all(h[ix["Relationship"]] == "Variation" for h in hijos))
        self.assertEqual([h[ix["Relationship details"]] for h in hijos], ["Size=S", "Size=M", "Size=L"])
        simple = [r for r in filas[2:] if r[0] == "Add"][-1]
        self.assertEqual(simple[ix["Relationship"]], "")  # una sola talla: anuncio sin variaciones
        self.assertEqual(simple[ix["Quantity"]], "10")

    def test_tiktok_descripcion_de_30_palabras_y_titulo_80(self):
        d, _ = generar([pieza("v", "Tough Bitch Leggings")])
        filas = leer(d, "tiktok_shop.csv")
        cab = filas[0]
        for r in filas[1:]:
            self.assertGreaterEqual(len(r[cab.index("Product Description")].split()), 30)
            self.assertLessEqual(len(r[cab.index("Product Name")]), 80)
            self.assertTrue(r[cab.index("Main Product Image")].startswith("http"))

    def test_filas_por_talla(self):
        d, r = generar([pieza("v", "Tough Bitch Leggings")])
        self.assertEqual(r["plataformas"]["walmart"]["filas"], 3)
        self.assertEqual(r["plataformas"]["amazon"]["filas"], 4)  # padre + 3 tallas
        self.assertEqual(r["plataformas"]["ebay"]["filas"], 4)

    def test_precio_no_se_modifica(self):
        d, _ = generar([pieza("v", "Tough Bitch Leggings", precio=47.99)])
        self.assertEqual({r[leer(d, "target.csv")[0].index("Price (USD)")] for r in leer(d, "target.csv")[1:]},
                         {"47.99"})


class CatalogoMetaPinterestGoogle(unittest.TestCase):
    """El catálogo que leen Google, Pinterest y Meta lleva todo lo obligatorio (scripts/feeds_and_pages.py)."""

    def test_color_sale_de_la_ficha_o_del_nombre_sin_inventar(self):
        import feeds_and_pages as f
        self.assertEqual(f.feed_color({"color": "Navy"}), "Navy")
        self.assertEqual(f.feed_color({"name_en": "Manga Larga Immortal Tee · Gold"}), "Gold")
        self.assertEqual(f.feed_color({"name_en": "Tough Bitch Elegance Leggings"}), "")

    def test_catalogo_con_campos_obligatorios(self):
        import feeds_and_pages as f
        p = pieza("c1", "Tough Bitch Leggings · Violet")
        xml = f.feed("en", [p], "https://dazpremiumfit.com", {"mujer/leggings": ("", "Women > Leggings")}, 0.92)
        for tag in ("g:id", "title", "description", "g:availability", "g:condition", "g:price", "link",
                    "g:image_link", "g:brand", "g:item_group_id", "g:gender", "g:age_group", "g:color", "g:size"):
            self.assertRegex(xml, rf"<{tag}>[^<]+</{tag}>", tag)
        self.assertIn("<g:price>40.00 USD</g:price>", xml)


class ArchivosGenerados(unittest.TestCase):
    """Comprueba los archivos reales dejados en feeds/plataformas (se rehacen cada día)."""

    def test_archivos_y_resumen_existen_y_no_llevan_costes(self):
        base = os.path.join(fp.ROOT, "feeds", "plataformas")
        for pl in fp.PLATAFORMAS:
            ruta = os.path.join(base, f"{pl}.csv")
            self.assertTrue(os.path.exists(ruta), ruta)
            cab = leer(os.path.join(fp.ROOT, "feeds"), f"{pl}.csv")
            cab = cab[1] if pl == "ebay" else cab[0]
            for c in cab:
                if c != "Shipping service 1 cost":
                    self.assertIsNone(PROHIBIDAS.search(c), f"{pl}: {c}")
        resumen = open(os.path.join(fp.ROOT, "data", "fichas_plataformas.json"), encoding="utf-8").read()
        self.assertIsNone(re.search(r"cost|coste|supplier|proveedor", resumen, re.I))


if __name__ == "__main__":
    unittest.main()
