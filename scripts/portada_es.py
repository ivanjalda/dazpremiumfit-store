#!/usr/bin/env python3
"""
MOTOR 47 · PORTADA EN ESPAÑOL REAL (/es/).

La web es bilingüe, pero el español solo se activaba con JavaScript (?lang=es): Google y el HTML del servidor
veían el texto en inglés. Este motor crea es/index.html a partir de index.html con el idioma declarado
(lang="es"), título, descripción y textos fijos en español, rutas que funcionan desde /es/ y las etiquetas
hreflang que unen las dos portadas. Se rehace en cada vuelta de la tienda, así que cualquier cambio de la
portada en inglés pasa solo a la española. app.js abre /es/ en español.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT  # noqa: E402

SITE = "https://dazpremiumfit.com"
TITULO = "DAZ Premium Fit — Ropa de gimnasio y suplementos"
DESC = ("DAZ Premium Fit — marca americana de ropa deportiva para culturismo, fitness y CrossFit, y suplementos "
        "esenciales. Hecho bajo pedido, envío gratis a EE. UU. y pago seguro con Stripe.")


def diccionario_es():
    """Textos en español del diccionario de app.js (la primera aparición de cada clave es la española)."""
    js = open(os.path.join(ROOT, "assets", "app.js"), encoding="utf-8").read()
    out = {}
    for k, v in re.findall(r"\b([a-z][a-z_0-9]*)\s*:\s*'((?:[^'\\]|\\.)*)'", js):
        out.setdefault(k, v.replace("\\'", "'"))
    return out


def construir(html, es):
    h = html.replace('<html lang="en">', '<html lang="es">', 1)
    # rutas relativas → desde /es/ (las absolutas «/…» y las externas no cambian)
    h = re.sub(r'(\b(?:href|src)=")(?!https?:|/|#|mailto:|tel:|data:|\.\./)([^"]+)"', r'\1../\2"', h)
    h = re.sub(r"<title>[^<]*</title>", f"<title>{TITULO}</title>", h, count=1)
    h = re.sub(r'(<meta name="description" content=")[^"]*"', rf'\g<1>{DESC}"', h, count=1)
    h = re.sub(r'(<meta property="og:title" content=")[^"]*"', rf'\g<1>{TITULO}"', h, count=1)
    h = re.sub(r'(<meta property="og:description" content=")[^"]*"', rf'\g<1>{DESC}"', h, count=1)
    h = h.replace('<meta property="og:locale" content="en_US">', '<meta property="og:locale" content="es_ES">', 1)
    h = h.replace('<meta property="og:locale:alternate" content="es_ES">', '<meta property="og:locale:alternate" content="en_US">', 1)
    h = h.replace(f'<meta property="og:url" content="{SITE}/">', f'<meta property="og:url" content="{SITE}/es/">', 1)
    h = h.replace(f'<link rel="canonical" href="{SITE}/">', f'<link rel="canonical" href="{SITE}/es/">', 1)
    # textos fijos: lo que app.js traduce también llega ya en español en el HTML
    def tr(m):
        v = es.get(m.group(3))
        return f'<{m.group(1)}{m.group(2)}data-i18n="{m.group(3)}">{v}</{m.group(1)}>' if v else m.group(0)
    h = re.sub(r'<(a|button|span|p|h[1-6]|label|small|strong|b)(\b[^>]*?)data-i18n="([a-z_0-9]+)">[^<]*</\1>', tr, h)
    # app.js y chat.js cargan sus datos desde la raíz
    h = h.replace('<script src="../assets/app.js" defer></script>',
                  '<script>window.DZ_BASE = "../"; window.DZ_LANG = "es";</script>\n<script src="../assets/app.js" defer></script>', 1)
    return h


# Nombres cortos para el pie (el título completo de cada página es demasiado largo para una columna).
CORTO_ES = {
    "leggings-gym-mujer": "Leggings de gym mujer",
    "camisetas-gym-hombre": "Camisetas de gym hombre",
    "sudaderas-y-chaquetas-gym": "Sudaderas de gym",
    "proteina-y-creatina": "Creatina y proteína whey",
    "regalos-gym-menos-50": "Regalos de gym por menos de 50 $",
}


def _h1(ruta_html):
    try:
        m = re.search(r"<h1[^>]*>([^<]+)", open(ruta_html, encoding="utf-8").read())
        return m.group(1).strip() if m else ""
    except OSError:
        return ""


def pie_es(h):
    """La columna «Shop by search · Buscar» del pie de /es/ llevaba al cliente español a páginas en inglés.
    Ahora: cada categoría /shop/… se cambia por su versión /es/… (la que la declara con hreflang), se añaden las
    búsquedas en español /find/…/es/ que existan de verdad y el último enlace lleva a la tienda en inglés.
    Solo enlaza a páginas que existen en el disco, así nunca deja enlaces rotos."""
    m = re.search(r'(<div>\s*<h4>)Shop by search · Buscar(</h4>)(.*?)(\s*</div>)', h, re.S)
    if not m:
        return h
    en_a_es = {}
    base_es = os.path.join(ROOT, "es")
    for slug in sorted(os.listdir(base_es)) if os.path.isdir(base_es) else []:
        f = os.path.join(base_es, slug, "index.html")
        if not os.path.isfile(f):
            continue
        alt = re.search(r'hreflang="en" href="https://dazpremiumfit\.com(/shop/[^"]+/)"', open(f, encoding="utf-8").read())
        if alt:
            en_a_es[alt.group(1)] = slug
    enlaces, vistos = [], set()

    def poner(href, texto):
        if href not in vistos:
            vistos.add(href)
            enlaces.append(f'<a href="{href}">{texto}</a>')

    for href, texto in re.findall(r'<a href="([^"]+)">([^<]*)</a>', m.group(3)):
        dest = href[2:] if href.startswith("..") else href  # «../shop/x/» → «/shop/x/»
        if dest in en_a_es:
            slug = en_a_es[dest]
            poner(f"../es/{slug}/", CORTO_ES.get(slug) or re.split(r"[:—]", _h1(os.path.join(base_es, slug, "index.html")))[0].strip() or texto)
        elif dest.startswith("/es/") and dest != "/es/":
            poner(href, texto)
    base_find = os.path.join(ROOT, "find")
    for slug in sorted(os.listdir(base_find)) if os.path.isdir(base_find) else []:
        f = os.path.join(base_find, slug, "es", "index.html")
        t = _h1(f) if os.path.isfile(f) else ""
        if t:
            poner(f"../find/{slug}/es/", t)
    if os.path.isfile(os.path.join(base_find, "index.html")):
        poner("../find/", "Todas las búsquedas")
    poner("../?lang=en", "Shop in English")
    col = m.group(1) + "Comprar por categoría" + m.group(2) + "\n      " + "\n      ".join(enlaces) + m.group(4)
    return h[:m.start()] + col + h[m.end():]


def main():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(ROOT, "es"), exist_ok=True)
    out = pie_es(construir(src, diccionario_es()))
    open(os.path.join(ROOT, "es", "index.html"), "w", encoding="utf-8").write(out)
    print(f"[portada-es] es/index.html ({len(out) // 1024} KB) rehecha desde la portada en inglés")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # nunca para la vuelta de la tienda
        print(f"[portada-es] fallo: {e}")
