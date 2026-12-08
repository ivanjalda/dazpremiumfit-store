import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import enlaces_rotos as er
import velocidad_web as vw


def _site(tmp_path):
    (tmp_path / "p" / "a").mkdir(parents=True)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("x" * 2048)
    (tmp_path / "p" / "a" / "index.html").write_text('<a href="/p/a/">ok</a><a href="/p/b/">roto</a><script src="/assets/app.js"></script>')
    (tmp_path / "index.html").write_text('<a href="https://dazpremiumfit.com/p/a/">ok</a><a href="https://otra.com/x">fuera</a><img src="assets/no.jpg">')
    (tmp_path / "sitemap.xml").write_text("<loc>https://dazpremiumfit.com/p/a/</loc><loc>https://dazpremiumfit.com/p/zz/</loc>")
    return tmp_path


def test_encuentra_solo_los_rotos(tmp_path):
    root = _site(tmp_path)
    total, rotos = er.check(str(root))
    enl = sorted(b["enlace"] for b in rotos)
    assert enl == ["/p/b/", "assets/no.jpg", "https://dazpremiumfit.com/p/zz/"]
    assert total >= 6


def test_mide_el_codigo_que_carga(tmp_path):
    root = _site(tmp_path)
    c, fotos = vw.medir(str(root / "p" / "a" / "index.html"), str(root))
    assert c >= 2.0 and fotos == 0
