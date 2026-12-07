"""Pruebas del motor de calidad con NOTA DE ATRACTIVO. La IA (Gemini) y la descarga de fotos se sustituyen por imitaciones."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import ai_vision  # noqa: E402
import aprobacion  # noqa: E402
import calidad  # noqa: E402
import curador  # noqa: E402
import dz_common  # noqa: E402

CRIT = ("composicion", "nitidez", "sin_distorsion", "encuadre", "armonia_color", "modelo", "llamativo")


def respuesta(nota, **cambios):
    """Respuesta de la IA con todos los criterios a la misma nota (y las banderas en orden)."""
    r = {"centrado": True, "dentro": True, "cubierta": True, "logo_grande": True, "foto_real": True,
         "nota": 8, "hay_modelo": True, "motivo": "ok"}
    r.update({k: nota for k in CRIT})
    r.update(cambios)
    return r


class Mundo:
    """Prepara una carpeta de datos, una IA simulada que puntúa cada foto por su dirección y apaga lo demás."""

    def __init__(self, tmp, monkeypatch, productos, notas, minimo=None, presupuesto=500, sin_ia=False):
        self.llamadas = []
        dz_common.DATA = str(tmp)
        cfg = {"calidad": {"nota_minima_atractivo": minimo}} if minimo is not None else {}
        dz_common.save_json("config.json", cfg)
        dz_common.save_json("products.json", {"products": productos})
        foto = tmp / "foto.jpg"
        foto.write_bytes(b"\xff\xd8fake")
        monkeypatch.setattr(ai_vision, "_shrink", lambda f: f)
        monkeypatch.setattr(ai_vision, "ready", lambda: True)

        def falsa_ia(body, timeout=150):
            if sin_ia:
                return None
            # la IA no recibe la dirección: la sabemos porque ai_review pidió esa foto a _local justo antes
            url = self.actual
            self.llamadas.append(url)
            return notas[url](url) if callable(notas[url]) else notas[url]

        monkeypatch.setattr(ai_vision, "generate_json", falsa_ia)
        # ai_review pide la foto con _local(url): ahí guardamos cuál se está mirando
        monkeypatch.setattr(curador, "_local", lambda url: (setattr(self, "actual", url), str(foto))[1])
        monkeypatch.setattr(calidad, "AI_BUDGET", presupuesto)
        monkeypatch.setattr(aprobacion, "apply_products", lambda *a, **k: 0)
        monkeypatch.setattr(calidad, "notify", lambda *a, **k: None)
        import autonomous_store_engine
        monkeypatch.setattr(autonomous_store_engine, "write_web_files", lambda *a, **k: None)

    def correr(self):
        assert calidad.main() == 0
        return {p["id"]: p for p in dz_common.load_json("products.json", {})["products"]}


def prod(i, fotos, **extra):
    p = {"id": f"p{i}", "name_es": f"Producto {i}", "name_en": f"Product {i}", "source_title": f"Diseno{i} Tee",
         "supplier": "Printify", "available": True, "hidden": False, "created": "2026-12-01",
         "display_images": list(fotos), "blueprint_id": 1000 + i, "color": f"c{i}"}
    p.update(extra)
    return p


def test_aprueba_y_guarda_nota(tmp_path, monkeypatch):
    # nota 9 en todo: se queda a la vista con la nota y el desglose guardados
    w = Mundo(tmp_path, monkeypatch, [prod(1, ["http://x/a1"])], {"http://x/a1": respuesta(9)})
    p = w.correr()["p1"]
    assert not p["hidden"] and p["available"]
    assert p["atractivo"]["nota"] == 9.0 and p["atractivo"]["v"] == calidad.CHECK_V
    assert set(p["atractivo"]["criterios"]) == set(CRIT)
    cache = dz_common.load_json("calidad_cache.json", {})
    assert any(v.get("nota") == 9.0 for v in cache["revision"].values())
    prog = dz_common.load_json("calidad.json", {})["atractivo"]
    assert prog["revisados"] == 1 and prog["de"] == 1 and prog["nota_media"] == 9.0


def test_reordena_si_otra_foto_llega(tmp_path, monkeypatch):
    # la principal saca 5, la tercera 9: se pone la tercera primera y no se oculta
    notas = {"http://x/a": respuesta(5), "http://x/b": respuesta(6), "http://x/c": respuesta(9)}
    w = Mundo(tmp_path, monkeypatch, [prod(1, ["http://x/a", "http://x/b", "http://x/c"])], notas)
    p = w.correr()["p1"]
    assert not p["hidden"]
    assert p["display_images"][0] == "http://x/c" and sorted(p["display_images"]) == sorted(notas)
    assert p["atractivo"]["nota"] == 9.0


def test_oculta_sin_borrar_si_ninguna_llega(tmp_path, monkeypatch):
    ps = [prod(i, [f"http://x/{i}a", f"http://x/{i}b"]) for i in range(1, 5)]
    notas = {}
    for i in range(1, 5):  # el 1 es malo, los otros 3 buenos (1 de 4 = 25 %: cabe en el freno)
        n = 4 if i == 1 else 9
        notas[f"http://x/{i}a"] = respuesta(n, motivo="foto borrosa")
        notas[f"http://x/{i}b"] = respuesta(n)
    w = Mundo(tmp_path, monkeypatch, ps, notas)
    r = w.correr()
    assert r["p1"]["hidden"] and r["p1"]["available"] is False
    assert r["p1"]["hidden_reason"].startswith("calidad: foto por debajo del nivel premium (nota 4.0/10: foto borrosa)")
    assert "id" in r["p1"] and r["p1"]["display_images"]          # no se borra nada
    assert all(not r[k]["hidden"] for k in ("p2", "p3", "p4"))
    assert dz_common.load_json("calidad.json", {})["atractivo"]["ocultos_por_atractivo"] == 1


def test_freno_del_25_por_ciento(tmp_path, monkeypatch):
    # 8 productos, todos malos: solo se ocultan 2 (25 %), los PEORES; el resto se queda y se avisa
    ps = [prod(i, [f"http://x/{i}"]) for i in range(1, 9)]
    notas = {f"http://x/{i}": respuesta(float(i) * 0.5 + 1) for i in range(1, 9)}   # 1.5 … 5.0
    w = Mundo(tmp_path, monkeypatch, ps, notas)
    r = w.correr()
    ocultos = sorted(k for k, p in r.items() if p["hidden"])
    assert ocultos == ["p1", "p2"]
    prog = dz_common.load_json("calidad.json", {})["atractivo"]
    assert prog["ocultos_por_atractivo"] == 2 and prog["frenados"] == 6
    dia = dz_common.load_json("calidad.json", {})["days"][dz_common.TODAY]["apartados"]
    assert dia["frenados por el límite del 25 %"] == 6


def test_sin_ia_no_oculta_nada(tmp_path, monkeypatch):
    ps = [prod(i, [f"http://x/{i}a", f"http://x/{i}b"]) for i in range(1, 4)]
    w = Mundo(tmp_path, monkeypatch, ps, {}, sin_ia=True)
    r = w.correr()
    assert all(not p["hidden"] and p["available"] for p in r.values())
    assert dz_common.load_json("calidad.json", {})["atractivo"]["sin_poder_mirar"] == 3


def test_sin_presupuesto_no_oculta(tmp_path, monkeypatch):
    # la principal es mala pero no queda presupuesto para mirar las otras: no se decide, no se oculta
    notas = {"http://x/a": respuesta(3), "http://x/b": respuesta(9)}
    w = Mundo(tmp_path, monkeypatch, [prod(1, ["http://x/a", "http://x/b"])], notas, presupuesto=1)
    assert not w.correr()["p1"]["hidden"]


def test_remuestra_lo_que_ya_llega(tmp_path, monkeypatch):
    # estaba oculto por calidad pero ahora su foto llega (nota 9): vuelve. Lo del dueño (owner_lock) no se toca.
    viejo = prod(1, ["http://x/a"], hidden=True, available=False,
                 hidden_reason="calidad: foto por debajo del nivel premium (nota 4.0/10: x)")
    bloqueado = prod(2, ["http://x/b"], hidden=True, available=False, owner_lock="2026-12-01",
                     hidden_reason="calidad: foto por debajo del nivel premium (nota 4.0/10: x)")
    w = Mundo(tmp_path, monkeypatch, [viejo, bloqueado], {"http://x/a": respuesta(9), "http://x/b": respuesta(9)})
    r = w.correr()
    assert not r["p1"]["hidden"] and r["p1"]["available"] and "hidden_reason" not in r["p1"]
    assert r["p2"]["hidden"]


def test_minimo_configurable(tmp_path, monkeypatch):
    # con nota 6 y mínimo 5.5 (config) se queda; sin config el mínimo es 7
    w = Mundo(tmp_path, monkeypatch, [prod(1, ["http://x/a"]) , prod(2, ["http://x/b"]), prod(3, ["http://x/c"]),
                                      prod(4, ["http://x/d"])],
              {k: respuesta(6) for k in ("http://x/a", "http://x/b", "http://x/c", "http://x/d")}, minimo=5.5)
    assert all(not p["hidden"] for p in w.correr().values())
    assert calidad.nota_minima() == 5.5
    dz_common.save_json("config.json", {})
    assert calidad.nota_minima() == 7.0
    dz_common.save_json("config.json", {"calidad": {"nota_minima_atractivo": "basura"}})
    assert calidad.nota_minima() == 7.0


def test_respuestas_raras_y_suplementos():
    # faltan campos y hay basura: valores seguros; no se inventa nada
    assert calidad.interpretar({}) is None and calidad.interpretar(None) is None
    assert calidad.interpretar({"composicion": 8, "nitidez": "N/A"}) is None          # muy pocos criterios
    r = calidad.interpretar({"composicion": "8", "nitidez": 99, "encuadre": -3, "llamativo": True, "sin_distorsion": 6})  # 99 → 10, -3 y True → no valen
    assert r["ok"] and r["criterios"] == {"composicion": 8.0, "nitidez": 10.0, "sin_distorsion": 6.0}
    assert r["nota"] == round((0.15 * 8 + 0.15 * 10 + 0.20 * 6) / 0.50, 1)      # negativo y booleano no cuentan
    # un bote: aunque la IA dé nota de modelo, no cuenta
    bote = calidad.interpretar(respuesta(8, modelo=1), is_supp=True)
    assert "modelo" not in bote["criterios"] and bote["nota"] == 8.0
    # bandera «false» como texto = false; una bandera que falta no castiga
    assert calidad.interpretar(respuesta(8, centrado="false"))["ok"] is False
    assert calidad.interpretar(respuesta(8, centrado=None))["ok"] is True
    assert abs(sum(calidad.PESOS.values()) - 1.0) < 1e-9


def test_score_prefiere_el_mas_atractivo():
    a = {"id": "a", "atractivo": {"nota": 9.0, "v": calidad.CHECK_V}, "art_score": 5}
    b = {"id": "b", "atractivo": {"nota": 7.0, "v": calidad.CHECK_V}, "art_score": 9}
    viejo = {"id": "c", "atractivo": {"nota": 10, "v": 1}}
    assert calidad.score(a) > calidad.score(b) > calidad.score(viejo)
