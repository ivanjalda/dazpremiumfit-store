"""La portada no destaca secciones fuera de temporada en EE. UU. (shorts y faldas en diciembre, abrigos en julio)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import mejora_web as m  # noqa: E402

OK = {"mujer": 30, "hombre": 30, "mujer/pantalones-cortos": 8, "mujer/falda": 4, "hombre/camiseta": 13,
      "mujer/leggings": 5, "hombre/abrigo-chaqueta-sueter": 4, "decor": 13}


def test_diciembre_sin_shorts_ni_faldas():
    f = m.de_temporada(OK, 12)
    assert "mujer/pantalones-cortos" not in f and "mujer/falda" not in f
    assert "hombre/camiseta" in f and "mujer/leggings" in f and "hombre/abrigo-chaqueta-sueter" in f


def test_julio_sin_abrigos():
    f = m.de_temporada(OK, 7)
    assert "hombre/abrigo-chaqueta-sueter" not in f
    assert "mujer/pantalones-cortos" in f and "mujer/falda" in f


def test_si_no_queda_nada_no_vacia_la_portada():
    solo = {"mujer": 8, "mujer/pantalones-cortos": 8}
    assert m.de_temporada(solo, 12) == solo


def test_rotacion_sin_ia_en_diciembre():
    t = m.fallback(m.de_temporada(OK, 12), [])
    cats = [s["cat"] for s in t["spotlight"]]
    assert cats and all(m.en_temporada(c, 12) for c in cats)
