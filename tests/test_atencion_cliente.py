#!/usr/bin/env python3
"""Pruebas sin conexión (Telegram simulado) del chat de atención al cliente.

Uso:  python -m pytest -q tests/test_atencion_cliente.py
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ["TELEGRAM_BOT_TOKEN"] = "123:prueba"
os.environ["TELEGRAM_CHAT_ID"] = "999"

import atencion_cliente as ac  # noqa: E402
import bot_loop  # noqa: E402


class Fake:
    def __init__(self):
        self.calls = []

    def __call__(self, method, fields=None, files=None):
        self.calls.append((method, dict(fields or {})))
        return {"ok": True, "result": []}

    def to(self, chat):
        return [f for m, f in self.calls if m == "sendMessage" and str(f.get("chat_id")) == str(chat)]


def msg(text, chat=555, lang="en", reply=None):
    m = {"message_id": 1, "chat": {"id": chat, "type": "private"},
         "from": {"id": chat, "first_name": "Ana", "language_code": lang}, "text": text}
    if reply:
        m["reply_to_message"] = {"text": reply}
    return m


class Test(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        self.old = bot_loop.telegram
        bot_loop.telegram = self.fake

    def tearDown(self):
        bot_loop.telegram = self.old

    def test_respuestas_reales_en_dos_idiomas(self):
        en, _ = ac.responder("How long does shipping take?")
        es, _ = ac.responder("¿Cuánto tarda el envío?")
        self.assertIn("2–7 business days", en)
        self.assertIn("de 2 a 7 días", es)
        self.assertIn("FREE", en)

    def test_cliente_recibe_respuesta_y_dueno_no_si_es_faq(self):
        bot_loop.on_message(msg("what size should I pick?"), "999")
        self.assertEqual(len(self.fake.to(555)), 1)
        self.assertEqual(self.fake.to(999), [])

    def test_devolucion_se_avisa_al_dueno_y_no_se_ejecuta(self):
        bot_loop.on_message(msg("Quiero un reembolso, llegó roto", lang="es"), "999")
        self.assertIn("30 días", self.fake.to(555)[0]["text"])
        aviso = self.fake.to(999)[0]["text"]
        self.assertTrue(aviso.startswith("💬 Cliente (ID 555)"))
        self.assertNotIn("refund", [m for m, _ in self.fake.calls])

    def test_desconocido_pasa_al_dueno(self):
        bot_loop.on_message(msg("do you sponsor athletes?"), "999")
        self.assertEqual(len(self.fake.to(999)), 1)

    def test_respuesta_del_dueno_llega_al_cliente(self):
        aviso = ac.aviso_dueno(555, "Ana", "hola", "x")
        bot_loop.on_message(msg("Te lo cambiamos gratis", chat=999, reply=aviso), "999")
        self.assertEqual(self.fake.to(555)[0]["text"], "Te lo cambiamos gratis")

    def test_grupos_se_ignoran(self):
        m = msg("hola")
        m["chat"]["type"] = "group"
        bot_loop.on_message(m, "999")
        self.assertEqual(self.fake.calls, [])


if __name__ == "__main__":
    unittest.main()


def test_club_da_codigo_real_y_no_molesta_al_dueno():
    r, al = ac.responder("/start club", "en")
    assert "DPF Club" in r and "CIRCULO10" in r and al is False
    r, al = ac.responder("/start club", "es")
    assert "Club DPF" in r and "CIRCULO10" in r and al is False
