#!/usr/bin/env python3
"""Pruebas sin conexión del motor de viralidad (métricas simuladas): puntuación, mínimo de 10 publicaciones,
apagado = igual que hoy, y reglas aplicadas cuando está encendido.

Uso:  python tests/test_viralidad.py   (o pytest)
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ["TELEGRAM_BOT_TOKEN"] = "123:prueba"
os.environ["TELEGRAM_CHAT_ID"] = "999"

import dz_common  # noqa: E402
import meta_publisher  # noqa: E402
import viralidad  # noqa: E402

AHORA = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
HOY = "2026-12-20"


def prod(i, name="Test Tee", mujer=False):
    return {"id": f"p{i}", "name_en": f"{name} {i}", "name_es": f"Camiseta {i}", "price_usd": 29.99,
            "categories": ["mujer"] if mujer else ["hombre"]}


def met(red, alcance, guard=0, comp=0, com=0, gus=0, clics=None):
    return {"red": red, "id": "x", "alcance": alcance, "impresiones": alcance, "guardados": guard,
            "compartidos": comp, "comentarios": com, "me_gusta": gus, "clics": clics}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = dz_common.DATA
        dz_common.DATA = self.tmp
        self.avisos = []
        self._notify = dz_common.notify
        dz_common.notify = lambda t: self.avisos.append(t)

    def tearDown(self):
        dz_common.notify = self._notify
        dz_common.DATA = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cfg(self, activo, **extra):
        c = {"site_url": "https://dazpremiumfit.com", "viralidad": {"activo": activo, **extra}}
        dz_common.save_json("config.json", c)
        return c

    def posts(self, n, hora_buena=17, pregunta_buena=True):
        """n publicaciones medidas: las de la hora buena y con pregunta guardan mucho más."""
        est = {"medido_el": HOY, "posts": {}}
        for i in range(n):
            buena = i % 2 == 0
            dia = (AHORA - timedelta(days=2 + i // 2)).strftime("%Y-%m-%d")
            slot = f"{dia}-{hora_buena if buena else 1}"
            est["posts"][slot] = {
                "ids": [f"p{i}"], "reel": False, "medido_el": HOY,
                "viral": {"gancho": "pregunta" if buena else "nombre", "pregunta": buena, "formato": "foto",
                          "linea": "IMMORTAL WARRIOR" if buena else "TOUGH BITCH", "prenda": "camiseta"},
                "redes": {"instagram": met("instagram", 1000, guard=40 if buena else 5, comp=20 if buena else 2,
                                           gus=50)}}
        return est


class TestPuntuacion(Base):
    def test_guardados_y_compartidos_pesan_mas_que_me_gusta(self):
        self.assertGreater(viralidad.puntos(met("instagram", 100, guard=1)), viralidad.puntos(met("instagram", 100, gus=1)))
        self.assertGreater(viralidad.puntos(met("instagram", 100, comp=1)), viralidad.puntos(met("instagram", 100, gus=4)))
        self.assertEqual(viralidad.puntos(met("instagram", 100, guard=2, comp=1, com=1, gus=3, clics=2)),
                         2 * 5 + 5 + 3 + 3 + 2 * 3)

    def test_puntuar_por_cada_100_personas_y_sin_alcance_no_cuenta(self):
        s = viralidad.puntuar({"redes": {"instagram": met("instagram", 200, guard=4)}})
        self.assertEqual(s["score"], 10.0)   # 20 puntos entre 200 personas × 100
        self.assertIsNone(viralidad.puntuar({"redes": {"instagram": met("instagram", 0, guard=4)}}))
        self.assertIsNone(viralidad.puntuar({"redes": {}}))


class TestAprender(Base):
    def test_menos_de_10_publicaciones_no_saca_conclusiones(self):
        r = viralidad.aprender(self.posts(9), {}, self.cfg(True), HOY)
        self.assertFalse(r["suficiente"])
        self.assertEqual(r["reglas"], {})
        self.assertEqual(r["publicaciones_medidas"], 9)

    def test_con_10_saca_reglas_ganadoras(self):
        r = viralidad.aprender(self.posts(10), {}, self.cfg(True), HOY)
        self.assertTrue(r["suficiente"])
        g = r["reglas"]
        self.assertEqual(g["hora_ganadora"], 17)
        self.assertEqual(g["gancho_ganador"], "pregunta")
        self.assertGreaterEqual(g["pregunta_mejora_pct"], 15)
        self.assertEqual(g["linea_que_mas_guarda"], "IMMORTAL WARRIOR")

    def test_sin_diferencia_clara_no_hay_regla(self):
        est = self.posts(10)
        for v in est["posts"].values():
            v["redes"] = {"instagram": met("instagram", 1000, guard=10, comp=5, gus=50)}
        r = viralidad.aprender(est, {}, self.cfg(True), HOY)
        self.assertEqual(r["reglas"], {})

    def test_publicaciones_antiguas_sin_rasgos_se_deducen(self):
        est = {"posts": {"2026-12-01-17": {"ids": ["p1", "p2"], "reel": False,
                                           "redes": {"instagram": met("instagram", 100, guard=1)}}}}
        r = viralidad.rasgos_de("2026-12-01-17", est["posts"]["2026-12-01-17"], {"p1": prod(1, "Gym Hoodie", True)})
        self.assertEqual((r["formato"], r["linea"], r["prenda"], r["hora"]), ("carrusel", "TOUGH BITCH", "sudadera", 17))


class TestMedir(Base):
    def test_mide_con_respuestas_simuladas_y_no_repite_el_mismo_dia(self):
        slot = (AHORA - timedelta(days=3)).strftime("%Y-%m-%d") + "-17"
        reciente = AHORA.strftime("%Y-%m-%d") + "-1"
        dz_common.save_json("meta_publisher.json", {"log": [
            {"slot": slot, "ids": ["p1"], "instagram": "IG1", "facebook": "PAGE_FB1"},
            {"slot": reciente, "ids": ["p2"], "instagram": "IG2"}]})
        dz_common.save_json("threads.json", {"log": [{"slot": slot, "id": "TH1"}]})
        llamadas = []

        def falso(url, params):
            llamadas.append(url)
            if url.endswith("/IG1/insights"):
                if "," in params["metric"] and "views" in params["metric"]:
                    raise RuntimeError("400 una métrica no vale")   # se piden una a una
                m = params["metric"]
                return {"data": [{"name": m, "values": [{"value": {"reach": 900, "saved": 30, "shares": 12}.get(m, 0)}]}]}
            if url.endswith("/IG1"):
                return {"like_count": 80, "comments_count": 5}
            if url.endswith("/PAGE_FB1"):
                return {"shares": {"count": 3}, "comments": {"summary": {"total_count": 2}},
                        "reactions": {"summary": {"total_count": 40}}}
            if url.endswith("/PAGE_FB1/insights"):
                raise RuntimeError("métrica retirada")
            if url.endswith("/TH1/insights"):
                return {"data": [{"name": params["metric"], "values": [{"value": 7}]}]}
            raise RuntimeError("no existe")
        viralidad._get, viejo = falso, viralidad._get
        try:
            est, hubo = viralidad.medir(HOY, AHORA, ("tokmeta", "tokpagina", "tokthreads"))
            self.assertTrue(hubo)
            ig = est["posts"][slot]["redes"]["instagram"]
            self.assertEqual((ig["alcance"], ig["guardados"], ig["compartidos"], ig["me_gusta"]), (900, 30, 12, 80))
            self.assertEqual(est["posts"][slot]["redes"]["facebook"]["compartidos"], 3)
            self.assertIn("threads", est["posts"][slot]["redes"])
            self.assertNotIn("instagram", est["posts"][reciente].get("redes", {}))  # menos de 24 h: aún no
            n = len(llamadas)
            viralidad.medir(HOY, AHORA, ("tokmeta", "tokpagina", "tokthreads"))
            self.assertEqual(len(llamadas), n)   # mismo día: ninguna petición nueva
        finally:
            viralidad._get = viejo

    def test_fallos_de_red_no_rompen(self):
        dz_common.save_json("meta_publisher.json", {"log": [
            {"slot": (AHORA - timedelta(days=3)).strftime("%Y-%m-%d") + "-17", "ids": ["p1"], "instagram": "IG1"}]})

        def roto(url, params):
            raise RuntimeError("sin red")
        viejo, viralidad._get = viralidad._get, roto
        try:
            est, hubo = viralidad.medir(HOY, AHORA, ("tok", "tok", ""))
            self.assertFalse(hubo)
        finally:
            viralidad._get = viejo


class TestApagadoIgualQueHoy(Base):
    ITEMS = [prod(1), prod(2), prod(3)]

    def test_apagado_no_cambia_nada(self):
        self.cfg(False)
        dz_common.save_json("viralidad.json", {"suficiente": True, "reglas": {
            "hora_ganadora": 20, "gancho_ganador": "pregunta", "formato_ganador": "foto"}})
        self.assertEqual(viralidad.reglas(), {})
        self.assertEqual(viralidad.gancho_texto(self.ITEMS), "")
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([17, 1], 1))
        self.assertEqual(viralidad.formato_publicacion(3, 1, 1, True), (3, True))
        self.assertEqual(viralidad.formato_publicacion(3, 17, 1, True), (3, False))
        cap = meta_publisher.caption(self.ITEMS, "https://dazpremiumfit.com")
        self.assertTrue(cap.startswith("Test Tee 1 · Test Tee 2 · Test Tee 3\n\n"))
        self.assertNotIn("?", cap)

    def test_sin_archivo_y_sin_clave_igual_que_hoy(self):
        dz_common.save_json("config.json", {"site_url": "https://dazpremiumfit.com"})
        self.assertEqual(viralidad.reglas(), {})
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([17, 1], 1))
        self.assertTrue(meta_publisher.caption(self.ITEMS, "https://dazpremiumfit.com").startswith("Test Tee 1"))

    def test_encendido_sin_archivo_tampoco_cambia_horas_ni_formato(self):
        self.cfg(True, explorar=False)
        self.assertEqual(viralidad.reglas(), {})
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([17, 1], 1))
        self.assertEqual(viralidad.formato_publicacion(3, 1, 1, True), (3, True))
        self.assertEqual(viralidad.gancho_texto(self.ITEMS), "")

    def test_main_apagado_no_escribe_nada(self):
        self.cfg(False)
        self.assertEqual(viralidad.main(), 0)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "viralidad.json")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "viralidad_metricas.json")))
        self.assertEqual(self.avisos, [])


class TestEncendido(Base):
    ITEMS = [prod(1), prod(2), prod(3)]

    def reglas(self, **r):
        self.cfg(True, explorar=False)
        dz_common.save_json("viralidad.json", {"suficiente": True, "reglas": r})

    def test_hora_ganadora_dentro_del_horario_permitido(self):
        self.reglas(hora_ganadora=20)
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([20, 1], 1))
        self.assertEqual(meta_publisher.horarios({"slots_utc": [17, 1], "reel_slot_utc": 1}), ([20, 1], 1))

    def test_hora_fuera_del_horario_se_ignora_y_respeta_la_separacion(self):
        self.reglas(hora_ganadora=6)   # de madrugada en Nueva York: no permitida
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([17, 1], 1))
        self.reglas(hora_ganadora=21)  # sustituiría al de la 1 y quedaría a 4 h del de las 17: demasiado cerca
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([17, 1], 1))

    def test_la_hora_del_video_acompana_al_turno_cambiado(self):
        self.reglas(hora_ganadora=23)
        self.assertEqual(viralidad.ajustar_slots([17, 1], 1), ([17, 23], 23))   # la hora del vídeo se mueve con su turno
        self.reglas(hora_ganadora=15)
        self.assertEqual(viralidad.ajustar_slots([17, 1], 17), ([15, 1], 15))

    def test_gancho_con_pregunta_y_pasa_por_el_texto(self):
        self.reglas(gancho_ganador="pregunta")
        cap = meta_publisher.caption(self.ITEMS, "https://dazpremiumfit.com")
        primera = cap.split("\n")[0]
        self.assertIn("?", primera)
        self.assertIn("Test Tee 1 · Test Tee 2", cap)          # el texto de siempre sigue detrás
        self.assertIn("dazpremiumfit.com", cap)
        self.assertEqual(cap, meta_publisher.caption(self.ITEMS, "https://dazpremiumfit.com"))  # estable
        self.assertEqual(meta_publisher.textos(self.ITEMS, "https://dazpremiumfit.com")["instagram"], cap)

    def test_el_texto_con_gancho_pasa_la_revision(self):
        import revision_redes
        self.reglas(gancho_ganador="pregunta")
        t = meta_publisher.textos(self.ITEMS, "https://dazpremiumfit.com")
        self.assertTrue(revision_redes._bilingual(t["instagram"]))
        self.assertLessEqual(len(t["instagram"]), 2200)

    def test_formato_ganador(self):
        self.reglas(formato_ganador="foto")
        self.assertEqual(viralidad.formato_publicacion(3, 1, 1, True), (1, False))
        self.reglas(formato_ganador="reel")
        self.assertEqual(viralidad.formato_publicacion(3, 17, 1, True), (3, True))
        self.assertEqual(viralidad.formato_publicacion(3, 17, 1, False), (3, False))
        self.reglas(formato_ganador="carrusel")
        self.assertEqual(viralidad.formato_publicacion(3, 1, 1, True), (3, False))

    def test_explorar_reparte_ganchos_cuando_no_hay_ganador(self):
        self.cfg(True, explorar=True)
        tipos = {viralidad.tipo_gancho([prod(i)]) for i in range(60)}
        self.assertEqual(tipos, set(viralidad.TIPOS_GANCHO))

    def test_rasgos_guardados_solo_si_esta_encendido(self):
        res = {}
        self.cfg(False)
        meta_publisher.anotar_viral(res, self.ITEMS, "2026-12-20-17", "https://x", "foto")
        self.assertEqual(res, {})
        self.reglas(gancho_ganador="pregunta")
        meta_publisher.anotar_viral(res, self.ITEMS, "2026-12-20-17", "https://x", "carrusel")
        self.assertEqual((res["viral"]["gancho"], res["viral"]["pregunta"], res["viral"]["hora"],
                          res["viral"]["linea"]), ("pregunta", True, 17, "IMMORTAL WARRIOR"))

    def test_main_encendido_sin_red_escribe_reglas_y_avisa_una_vez(self):
        self.cfg(True)
        dz_common.save_json("viralidad_metricas.json", {**self.posts(12), "medido_el": "2026-12-19"})
        dz_common.save_json("products.json", {"products": []})
        dz_common.TODAY, viejo = HOY, dz_common.TODAY
        try:
            self.assertEqual(viralidad.main(), 0)
            v = dz_common.load_json("viralidad.json", {})
            self.assertTrue(v["suficiente"])
            self.assertEqual(v["reglas"]["hora_ganadora"], 17)
            self.assertEqual(len(self.avisos), 1)
            self.assertIn("Mejor hora", self.avisos[0])
            self.assertEqual(viralidad.main(), 0)       # mismo día: nada nuevo
            self.assertEqual(len(self.avisos), 1)
        finally:
            dz_common.TODAY = viejo


if __name__ == "__main__":
    unittest.main(verbosity=2)
