"""Pie de la tienda en español (/es/): la columna de categorías lleva a páginas en español que existen."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import portada_es  # noqa: E402


def _columna():
    html = portada_es.pie_es(portada_es.construir(open(os.path.join(ROOT, "index.html"), encoding="utf-8").read(), portada_es.diccionario_es()))
    m = re.search(r"<h4>Comprar por categoría</h4>(.*?)</div>", html, re.S)
    assert m, "falta la columna «Comprar por categoría» en /es/"
    return re.findall(r'<a href="([^"]+)">([^<]*)</a>', m.group(1))


def test_sin_paginas_en_ingles_salvo_el_cambio_de_idioma():
    for href, _ in _columna():
        assert not href.startswith("../shop/"), href


def test_todos_los_enlaces_existen():
    for href, _ in _columna():
        ruta = href.split("?")[0].replace("../", "", 1)
        f = os.path.join(ROOT, ruta, "index.html") if ruta else os.path.join(ROOT, "index.html")
        assert os.path.isfile(f), href


def test_busquedas_en_espanol_enlazadas():
    vivas = [d for d in os.listdir(os.path.join(ROOT, "find")) if os.path.isfile(os.path.join(ROOT, "find", d, "es", "index.html"))]
    hrefs = [h for h, _ in _columna()]
    for d in vivas:
        assert f"../find/{d}/es/" in hrefs
    assert len(hrefs) == len(set(hrefs))
