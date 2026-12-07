import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import auditoria_externa as au


def _it(**k):
    base = {"id": "x-M", "pid": "x", "title": "Immortal Warrior Compression Tights", "desc": "Built to train.",
            "price": "29.99 USD", "sale": "", "brand": "DAZ Premium Fit", "gender": "male",
            "img": "https://dazpremiumfit.com/a.jpg", "link": "https://dazpremiumfit.com/p/x/"}
    base.update(k); return base


P = {"id": "x", "name_en": "Immortal Warrior Compression Tights", "price_usd": 29.99, "available": True}


def test_articulo_correcto_sin_fallos(monkeypatch):
    monkeypatch.setattr(au.os.path, "exists", lambda p: True)
    assert au.revisar_articulo(_it(), "en", P) == []


def test_detecta_marca_precio_linea_y_oculto(monkeypatch):
    monkeypatch.setattr(au.os.path, "exists", lambda p: True)
    f = au.revisar_articulo(_it(title="Nike style Immortal Warrior Tights", price="25.00 USD", gender="female"),
                            "en", dict(P, hidden=True))
    texto = " ".join(f)
    assert "otra marca" in texto and "precio" in texto and "marcado como mujer" in texto and "oculta" in texto


def test_leggings_en_espanol_no_es_fallo(monkeypatch):
    monkeypatch.setattr(au.os.path, "exists", lambda p: True)
    p = dict(P, name_en="Star Leggings")
    assert au.revisar_articulo(_it(title="Leggings Monocromáticos Star", gender="female"), "es", p) == []
