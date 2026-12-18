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


def test_version_es_con_hreflang_y_sin_traduccion_inventada():
    """Turno 17/12 19:13: cada búsqueda con nombre en KW_ES tiene /find/<slug>/es/ enlazada en los dos sentidos."""
    for slug, e in (m_x2.leer("equipo/memoria/landings_publicadas.json", {}) or {}).items():
        es = os.path.join(ROOT, "find", slug, "es", "index.html")
        if e["kw"].lower() not in m_x2.KW_ES:
            assert not os.path.isfile(es)
            continue
        if not os.path.isfile(os.path.join(ROOT, "find", slug, "index.html")):
            continue
        h_es, h_en = open(es, encoding="utf-8").read(), open(os.path.join(ROOT, "find", slug, "index.html"), encoding="utf-8").read()
        assert '<html lang="es">' in h_es and f'hreflang="en" href="https://dazpremiumfit.com/find/{slug}/"' in h_es
        assert f'hreflang="es" href="https://dazpremiumfit.com/find/{slug}/es/"' in h_en
        assert "?lang=es" in h_es and "Preguntas frecuentes" in h_es


def test_faq_es_coincide_con_la_politica():
    assert "no se aceptan devoluciones por cambio de opinión o de talla" in m_x2.FAQ_ES["Can I return it?"][1]


def test_regalos_solo_genero_y_precio_tope(monkeypatch):
    monkeypatch.setattr(m_x2, "genero", lambda c: c)
    byid = {"a": {"id": "a", "cat": "women", "price": 49.99, "art": 0, "rank": 1, "created": "2026-01-01"},
            "b": {"id": "b", "cat": "women", "price": 50.01, "art": 0, "rank": 1, "created": "2026-01-01"},
            "c": {"id": "c", "cat": "men", "price": 20.0, "art": 0, "rank": 1, "created": "2026-01-01"},
            "d": {"id": "d", "cat": "women", "price": 30.0, "art": 5, "rank": 1, "created": "2026-01-01"}}
    ids = [p["id"] for p in m_x2._rellenar("gifts for her under $50", ["b", "a"], byid)]
    assert ids == ["a", "d"]


def test_regalos_tienen_nombre_en_espanol_y_aviso_de_plazo():
    for kw in m_x2.REGALOS:
        assert kw in m_x2.KW_ES
    assert "Christmas" not in m_x2.AVISO_REGALO["en"] and "Navidad" not in m_x2.AVISO_REGALO["es"]


def test_san_valentin_aviso_honesto_y_temporada():
    import importlib, sys, os
    from datetime import date
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "equipo"))
    m = importlib.import_module("m_x2")
    assert "January 12" in m._aviso_valentin("en", date(2026, 12, 18))
    assert "12 de enero" in m._aviso_valentin("es", date(2026, 12, 18))
    assert "after February 14" in m._aviso_valentin("en", date(2027, 1, 30))
    assert m._valentin_activo(date(2026, 12, 18)) and not m._valentin_activo(date(2027, 2, 20))
