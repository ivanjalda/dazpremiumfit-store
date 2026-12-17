"""Páginas /find/: se completan con piezas reales en vez de desaparecer y el índice nunca enlaza a páginas que no existen."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "equipo"))
import m_x2  # noqa: E402


def _p(i, cat, art=0, rank=1):
    return {"id": i, "cat": cat, "art": art, "rank": rank}


def test_rellenar_completa_con_la_misma_busqueda(monkeypatch):
    monkeypatch.setattr(m_x2, "categoria_en", lambda c: ("women's", c))
    byid = {f"t{k}": _p(f"t{k}", "tops and blouses") for k in range(5)}
    byid["x"] = _p("x", "leggings")
    ps = m_x2._rellenar("women's tops and blouses", ["t0", "retirada1", "retirada2"], byid)
    ids = [p["id"] for p in ps]
    assert ids[0] == "t0" and len(ids) == 5 and "x" not in ids


def test_rellenar_no_toca_si_ya_hay_4():
    byid = {f"t{k}": _p(f"t{k}", "c") for k in range(4)}
    assert [p["id"] for p in m_x2._rellenar("kw", list(byid), byid)] == list(byid)


def test_home_decor_no_se_publica():
    assert "home decor" in m_x2.KW_NO_FIND


def test_indice_find_sin_enlaces_rotos():
    f = os.path.join(ROOT, "find", "index.html")
    if not os.path.isfile(f):
        return
    for u in set(re.findall(r'href="(/[^"?#]*)', open(f, encoding="utf-8").read())):
        destino = os.path.join(ROOT, u.strip("/"))
        assert u == "/" or os.path.isfile(destino) or os.path.isfile(os.path.join(destino, "index.html")), u


def test_fotos_con_ruta_absoluta(monkeypatch):
    monkeypatch.setattr(m_x2, "sitio", lambda: "https://dazpremiumfit.com", raising=False)
    h = m_x2._tarjetas([{"id": "a", "img": "assets/products/shop/x.jpg", "name_en": "A", "price": 1.0}])
    assert 'src="https://dazpremiumfit.com/assets/products/shop/x.jpg"' in h
