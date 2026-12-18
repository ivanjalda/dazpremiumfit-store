#!/usr/bin/env python3
"""Pruebas sin conexión (Telegram, Meta y la red simulados) de la regla de publicación en redes:
revisión automática → vista previa con «🚫 No publicar» → se publica sola a las 2 horas si no se pulsa.

Uso:  python tests/test_publicacion_redes.py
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
os.environ["META_PAGE_TOKEN"] = "token-de-prueba"

import dz_common  # noqa: E402
import aprobacion  # noqa: E402
import revision_redes  # noqa: E402
import meta_publisher  # noqa: E402
import bot_loop  # noqa: E402


def product(i, **kw):
    p = {"id": f"printify-{i}", "name_es": f"Camiseta Prueba {i}", "name_en": f"Test Tee {i}", "price_usd": 29.99,
         "stripe_price_cents": 2999, "available": True, "hidden": False, "draft": False, "fam": f"fam-{i}",
         "display_images": [f"https://images-api.printify.com/mockup/{i}/front.jpg"]}
    p.update(kw)
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old_data = dz_common.DATA
        dz_common.DATA = self.tmp
        self.calls = []  # todas las llamadas a Telegram
        self.published = []  # todo lo que se intentó publicar en Meta

        def fake_tg(method, fields=None, files=None):
            self.calls.append((method, dict(fields or {}), files))
            return {"ok": True, "result": {"message_id": 77}}
        self.patches = [(aprobacion, "telegram", fake_tg), (bot_loop, "telegram", fake_tg),
                        (dz_common, "telegram", fake_tg),
                        (meta_publisher, "notify", lambda t: self.calls.append(("notify", {"text": t}, None))),
                        (revision_redes, "url_loads", lambda u: True),
                        (revision_redes, "LOGO", os.path.abspath(__file__)),  # cualquier archivo que exista
                        (aprobacion, "vetada_en_github", lambda slot: False),
                        (bot_loop, "git_save", lambda msg: None),
                        # el juez de fotos (Gemini) no está en las pruebas: aprueba todas
                        (meta_publisher, "juez_foto", lambda u: True),
                        (meta_publisher, "campaign_cards", lambda items, site: [(p, b"jpg") for p in items]),
                        (meta_publisher, "discover", lambda conf, tok: {**conf, "ig_user_id": "ig1"}),
                        (meta_publisher, "page_token", lambda page, tok: tok),
                        (meta_publisher, "card_urls", lambda page, pt, cards: ["https://fb.cdn/x.jpg"] * len(cards)),
                        (meta_publisher, "publish_instagram", self.fake_ig),
                        (meta_publisher, "publish_facebook", self.fake_fb),
                        (meta_publisher, "api", lambda path, params, method="POST":
                         {"permalink": f"https://www.instagram.com/p/{path}/"})]
        self.saved = []
        for mod, name, fn in self.patches:
            self.saved.append((mod, name, getattr(mod, name)))
            setattr(mod, name, fn)
        cfg = {"site_url": "https://dazpremiumfit.com",
               "meta_publisher": {"enabled": True, "setup_v": 1, "slots_utc": [0], "reels": False,
                                  "max_per_day": 5, "min_gap_hours": 0}}
        dz_common.save_json("config.json", cfg)

    def tearDown(self):
        for mod, name, fn in self.saved:
            setattr(mod, name, fn)
        dz_common.DATA = self.old_data
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake_ig(self, ig, token, items, site, urls=None):
        self.published.append(("instagram", [p["id"] for p in items]))
        return "IGMEDIA1"

    def fake_fb(self, page, token, p, site, card_jpg=None):
        self.published.append(("facebook", p["id"]))
        return "PAGE_POST1"

    def set_products(self, prods):
        dz_common.save_json("products.json", {"products": prods})

    def slot(self):
        posts = aprobacion.load()["posts"]
        self.assertEqual(len(posts), 1)
        return next(iter(posts))

    def expire(self, slot):
        ap = aprobacion.load()
        ap["posts"][slot]["publicar_en"] = time.time() - aprobacion.VETO_H * 3600 - 600
        aprobacion.save(ap)


class TestFlujo(Base):
    def test_1_pasa_revision_vista_previa_con_un_boton(self):
        self.set_products([product(i) for i in range(1, 5)])
        meta_publisher.main()
        slot = self.slot()
        rec = aprobacion.post(slot)
        self.assertEqual(rec["estado"], "en_espera")
        self.assertAlmostEqual(rec["publicar_en"] - rec["ts"], 2 * 3600, delta=5)
        photos = [c for c in self.calls if c[0] == "sendPhoto"]
        self.assertEqual(len(photos), 1)
        kb = json.loads(photos[0][1]["reply_markup"])["inline_keyboard"]
        self.assertEqual(kb, [[{"text": "🚫 No publicar", "callback_data": f"veto:post:{slot}"}]])
        self.assertIn("Se publica sola", photos[0][1]["caption"])
        self.assertEqual(self.published, [])  # nada publicado todavía
        meta_publisher.main()  # antes de las 2 horas: sigue esperando
        self.assertEqual(self.published, [])
        print(f"\n[1] PASA → vista previa enviada con un solo botón {kb[0][0]['text']!r}; nada publicado aún")

    def test_2_veto_nunca_se_publica(self):
        self.set_products([product(i) for i in range(1, 5)])
        meta_publisher.main()
        slot = self.slot()
        q = {"id": "cb1", "data": f"veto:post:{slot}", "from": {"id": 999},
             "message": {"message_id": 77, "caption": "📣 Publicación revisada…"}}
        bot_loop.on_button(q, "999")
        self.assertEqual(aprobacion.estado_post(slot), "cancelada")
        edits = [c for c in self.calls if c[0] == "editMessageCaption"]
        self.assertTrue(edits and edits[0][1]["caption"].startswith("🚫 Cancelada"))
        self.assertNotIn("reply_markup", edits[0][1])  # el botón desaparece
        self.expire(slot)
        meta_publisher.main()
        meta_publisher.main()
        self.assertEqual(self.published, [])
        self.assertEqual(aprobacion.listos(), [])
        self.assertFalse(aprobacion.puede_publicar(slot))  # Threads y TikTok tampoco
        print(f"\n[2] VETO → mensaje editado a {edits[0][1]['caption'].splitlines()[0]!r}; "
              f"después de las 2 horas: publicado = {self.published}")

    def test_3_sin_veto_y_pasadas_2_horas_se_publica(self):
        self.set_products([product(i) for i in range(1, 5)])
        meta_publisher.main()
        slot = self.slot()
        self.assertEqual(aprobacion.listos(), [])
        self.expire(slot)
        self.assertEqual(aprobacion.listos(), [slot])
        meta_publisher.main()
        self.assertEqual([x[0] for x in self.published], ["instagram", "facebook"])
        self.assertEqual(aprobacion.estado_post(slot), "publicada")
        self.assertTrue(aprobacion.puede_publicar(slot))
        n0 = len(self.calls)
        self.assertEqual(aprobacion.enviar_avisos(), 1)
        msg = self.calls[n0][1]["text"]
        self.assertIn("https://www.instagram.com/p/IGMEDIA1/", msg)
        self.assertIn("https://www.facebook.com/PAGE_POST1", msg)
        meta_publisher.main()  # no se publica dos veces
        self.assertEqual(len(self.published), 2)
        print(f"\n[3] SIN VETO + 2 h → publicado {self.published}\n    aviso: {msg!r}")

    def test_4_falla_revision_no_se_publica_y_motivo(self):
        self.set_products([product(1, name_en="DAZMOND Tee that cures back pain", name_es="Camiseta DAZMOND"),
                           product(2), product(3)])
        meta_publisher.main()
        slot = self.slot()
        rec = aprobacion.post(slot)
        self.assertEqual(rec["estado"], "fallida")
        self.assertFalse([c for c in self.calls if c[0] == "sendPhoto"])  # ni vista previa
        msgs = [c[1]["text"] for c in self.calls if c[0] == "sendMessage"]
        self.assertEqual(len(msgs), 1)
        self.assertIn("Motivo:", msgs[0])
        self.expire(slot)
        meta_publisher.main()
        self.assertEqual(self.published, [])
        print(f"\n[4] FALLA → no publicado; motivos guardados: {rec['motivos']}\n    Telegram: {msgs[0]!r}")


class TestRevision(unittest.TestCase):
    def setUp(self):
        self.items = [product(1), product(2)]
        self.byid = {p["id"]: p for p in self.items}
        self.fotos = {p["id"]: p["display_images"][0] for p in self.items}
        self.txt = meta_publisher.textos(self.items, "https://dazpremiumfit.com")

    def rev(self, txt=None, historial=(), fotos=None, url_ok=lambda u: True, logo_ok=True, byid=None):
        return revision_redes.revisar(self.items, txt or self.txt, byid or self.byid, list(historial),
                                      fotos or self.fotos, logo_ok=logo_ok, url_ok=url_ok)

    def test_textos_reales_pasan(self):
        self.assertEqual(self.rev(), [])

    def test_cada_comprobacion(self):
        def with_ig(extra):
            return {**self.txt, "instagram": self.txt["instagram"] + extra}
        cases = {
            "foto no carga": self.rev(url_ok=lambda u: False),
            "foto de otra web": self.rev(fotos={**self.fotos, "printify-1": "https://dazmond.com/a.jpg"}),
            "sin logo": self.rev(logo_ok=False),
            "solo inglés": self.rev(txt={**self.txt, "threads": "Test Tee 1\nBuilt to train. dazpremiumfit.com"}),
            "enlace externo": self.rev(txt=with_ig(" amazon.com/deal")),
            "otra marca": self.rev(txt=with_ig(" Valmont & Co.")),
            "repetida 14 días": self.rev(historial=[{"huella": revision_redes.huella(["printify-1", "printify-2"])}]),
            "demasiado largo": self.rev(txt={**self.txt, "threads": self.txt["threads"] + "x" * 600}),
            "precio inventado": self.rev(txt=with_ig(" Now $19.99")),
            "frase médica": self.rev(txt=with_ig(" Cura el dolor de espalda")),
            "producto oculto": self.rev(byid={**self.byid, "printify-1": {**self.items[0], "hidden": True}}),
        }
        for name, motivos in cases.items():
            self.assertTrue(motivos, name)
            print(f"    {name:18} → {motivos[0]}")
        self.assertEqual(self.rev(txt=with_ig(" Now $29.99")), [])  # el precio real sí vale


if __name__ == "__main__":
    unittest.main(verbosity=2)
