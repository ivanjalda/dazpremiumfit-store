"""Los nombres en inglés (tienda de EE. UU.) no deben llevar palabras en español del título del proveedor."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import autonomous_store_engine as eng  # noqa: E402


def test_linea_del_diseno_en_ingles():
    assert eng.line_en("Conjunto Yoga Acanalado") == "Ribbed Yoga"
    assert eng.line_en("Manga Larga Immortal") == "Long-Sleeve Immortal"
    assert eng.line_en("Conjunto Baloncesto Immortal") == "Basketball Immortal"
    assert eng.line_en("Conjunto Tough Bitch") == "Tough Bitch"
    # los nombres propios de la marca no cambian
    assert eng.line_en("Immortal Warrior") == "Immortal Warrior"
    assert eng.line_en("Beast Mode") == "Beast Mode"


def test_nombre_completo_desde_titulo_en_espanol():
    es, en, _, _ = eng.luxury_copy("x", "Conjunto", "Set", {"title": "Conjunto Yoga Acanalado Tough Bitch Rosa"})
    assert en == "Ribbed Yoga Set", en


def test_color_en_espanol_sale_en_ingles():
    assert eng._color_label({"color": "Blanco"}, "en") == "White"
    assert eng._color_label({"color": "Negra"}, "en") == "Black"
    assert eng._color_label({"color": "Blanco"}, "es") == "Blanco"
    assert eng._color_label({"color": "black"}, "es") == "Negro"


def test_unificar_nombres_por_color():
    a = {"id": "a", "cg": "g", "color": "Negro", "ai_done": True, "name_es": "Camiseta Immortal · Negro",
         "name_en": "Immortal Warrior Tank Top · Negro"}
    b = {"id": "b", "cg": "g", "color": "Blanco", "name_es": "x", "name_en": "y"}
    eng.unify_names([a, b])
    assert a["name_en"] == "Immortal Warrior Tank Top · Black"
    assert b["name_en"] == "Immortal Warrior Tank Top · White"
    assert b["name_es"] == "Camiseta Immortal · Blanco"
