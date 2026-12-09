"""
DAZ Premium Fit — Motor 44: revisión SEO de todas las fichas y páginas de búsqueda (una vez al día).

Revisa p/*/index.html, shop/*/ y es/*/:
  título (30-65 caracteres), descripción (70-160), un solo h1, texto alternativo en las fotos,
  canonical y hreflang, JSON-LD Product válido (name, image, offers.price, priceCurrency USD,
  availability, brand DAZ Premium Fit, url) y que el precio del JSON-LD coincida con data/products.json.

Solo LEE las páginas: no toca precios ni Stripe. Si un fallo viene de la plantilla (afecta a casi todas las
páginas del mismo tipo) lo deja marcado como «sistemático» para corregir feeds_and_pages.py / landing_pages.py;
si es de un producto, solo lo apunta. Guarda data/seo_fichas.json y avisa por Telegram solo si hay
fallos nuevos (como mucho una vez al día).
"""
import html
import json
import os
import re
import sys
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, TODAY, load_json, save_json, notify  # noqa: E402

TITULO = (30, 65)
DESCRIPCION = (70, 160)
MARCA = "DAZ Premium Fit"
# un fallo es «sistemático» (de plantilla) si afecta a esta parte de las páginas de su tipo (y a un mínimo)
UMBRAL_SISTEMATICO = 0.5
MINIMO_SISTEMATICO = 5


class _Lector(HTMLParser):
    """Saca de una página lo que importa para el SEO (solo biblioteca estándar)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._en_title = False
        self.metas = {}
        self.links = []          # (rel, hreflang, href)
        self.h1 = 0
        self.imgs = []           # alt de cada <img> (None si falta)
        self.jsonld = []
        self._en_ld = False
        self._buf = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._en_title = True
        elif tag == "meta":
            k = a.get("name") or a.get("property")
            if k:
                self.metas[k] = a.get("content") or ""
        elif tag == "link":
            self.links.append((a.get("rel") or "", a.get("hreflang") or "", a.get("href") or ""))
        elif tag == "h1":
            self.h1 += 1
        elif tag == "img":
            # el visor ampliado (lightbox) lo rellena el programa y es decorativo
            if a.get("id") != "lbImg":
                self.imgs.append(a.get("alt"))
        elif tag == "script" and (a.get("type") or "") == "application/ld+json":
            self._en_ld, self._buf = True, ""

    def handle_endtag(self, tag):
        if tag == "title":
            self._en_title = False
        elif tag == "script" and self._en_ld:
            self._en_ld = False
            self.jsonld.append(self._buf)

    def handle_data(self, data):
        if self._en_title:
            self.title += data
        if self._en_ld:
            self._buf += data


def _precio_esperado(p):
    try:
        return float((p.get("offer") or {}).get("price_usd", p.get("price_usd", 0)) or 0)
    except (TypeError, ValueError):
        return 0.0


def revisar_pagina(texto, tipo, esperado=None):
    """Devuelve la lista de códigos de fallo de una página. tipo: 'ficha' o 'busqueda'.
    esperado: precio de products.json (solo fichas)."""
    r = _Lector()
    r.feed(texto)
    fallos = []
    t = r.title.strip()
    if not TITULO[0] <= len(t) <= TITULO[1]:
        fallos.append("titulo_longitud")
    d = (r.metas.get("description") or "").strip()
    if not DESCRIPCION[0] <= len(d) <= DESCRIPCION[1]:
        fallos.append("descripcion_longitud")
    if r.h1 != 1:
        fallos.append("h1_no_unico")
    if any(not (a or "").strip() for a in r.imgs):
        fallos.append("foto_sin_alt")
    canon = [h for rel, _l, h in r.links if rel == "canonical"]
    if len(canon) != 1 or not canon[0].startswith("https://"):
        fallos.append("canonical")
    langs = {l for rel, l, _h in r.links if rel == "alternate" and l}
    if not {"en", "es", "x-default"} <= langs if tipo == "ficha" else not ({"en", "es"} <= langs and "x-default" in langs):
        fallos.append("hreflang")
    if tipo == "ficha":
        prod = None
        for bloque in r.jsonld:
            try:
                j = json.loads(bloque)
            except ValueError:
                continue
            for x in (j if isinstance(j, list) else [j]):
                if isinstance(x, dict) and x.get("@type") == "Product":
                    prod = x
        if prod is None:
            fallos.append("jsonld_sin_product")
        else:
            of = prod.get("offers") if isinstance(prod.get("offers"), dict) else {}
            marca = prod.get("brand") if isinstance(prod.get("brand"), dict) else {}
            if not str(prod.get("name") or "").strip():
                fallos.append("jsonld_name")
            if not prod.get("image"):
                fallos.append("jsonld_image")
            if of.get("priceCurrency") != "USD":
                fallos.append("jsonld_moneda")
            if not str(of.get("availability") or "").startswith("https://schema.org/"):
                fallos.append("jsonld_availability")
            if marca.get("name") != MARCA:
                fallos.append("jsonld_brand")
            if not (str(prod.get("url") or "").startswith("https://") or str(of.get("url") or "").startswith("https://")):
                fallos.append("jsonld_url")
            try:
                precio = float(of.get("price"))
            except (TypeError, ValueError):
                precio = None
                fallos.append("jsonld_price")
            if precio is not None and esperado is not None and abs(precio - esperado) > 0.005:
                fallos.append("jsonld_precio_distinto")
    return fallos


def _leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def revisar_todo(raiz=ROOT, productos=None):
    """Recorre las páginas y devuelve {pagina: [fallos]} más el tipo de cada una."""
    precios = {p["id"]: _precio_esperado(p) for p in (productos or [])}
    res = {}
    p_dir = os.path.join(raiz, "p")
    if os.path.isdir(p_dir):
        for n in sorted(os.listdir(p_dir)):
            f = os.path.join(p_dir, n, "index.html")
            if os.path.isfile(f):
                res[f"p/{n}"] = ("ficha", revisar_pagina(_leer(f), "ficha", precios.get(n)))
    for sub in ("shop", "es"):
        s_dir = os.path.join(raiz, sub)
        if os.path.isdir(s_dir):
            for n in sorted(os.listdir(s_dir)):
                f = os.path.join(s_dir, n, "index.html")
                if os.path.isfile(f):
                    res[f"{sub}/{n}"] = ("busqueda", revisar_pagina(_leer(f), "busqueda"))
    return res


def resumir(res):
    """Cuántas perfectas, fallos por tipo, sistemáticos y ejemplos."""
    por_fallo, por_tipo_total, ejemplos = {}, {}, {}
    perfectas = 0
    for pag, (tipo, fallos) in res.items():
        por_tipo_total[tipo] = por_tipo_total.get(tipo, 0) + 1
        if not fallos:
            perfectas += 1
        for f in fallos:
            por_fallo.setdefault((tipo, f), []).append(pag)
    fallos_por_tipo = {}
    sistematicos = []
    for (tipo, f), pags in sorted(por_fallo.items()):
        fallos_por_tipo.setdefault(f, {})[tipo] = len(pags)
        ejemplos.setdefault(f, []).extend(pags[:3])
        if len(pags) >= MINIMO_SISTEMATICO and len(pags) / por_tipo_total[tipo] >= UMBRAL_SISTEMATICO:
            sistematicos.append({"fallo": f, "tipo_pagina": tipo, "paginas": len(pags),
                                 "origen": "plantilla feeds_and_pages.py" if tipo == "ficha" else "plantilla landing_pages.py"})
    return {
        "paginas_revisadas": len(res), "perfectas": perfectas,
        "con_fallos": len(res) - perfectas, "paginas_por_tipo": por_tipo_total,
        "fallos_por_tipo": fallos_por_tipo, "sistematicos": sistematicos,
        "ejemplos": {k: v[:3] for k, v in ejemplos.items()},
        "paginas_con_fallo": sorted(p for p, (_t, f) in res.items() if f),
    }


def main(raiz=ROOT, forzar=False):
    previo = load_json("seo_fichas.json", {})
    if previo.get("fecha") == TODAY and not forzar:
        print("[seo_fichas] ya revisado hoy.")
        return previo
    productos = load_json("products.json", {"products": []}).get("products", [])
    res = revisar_todo(raiz, productos)
    out = resumir(res)
    nuevos = sorted(set(out["paginas_con_fallo"]) - set(previo.get("paginas_con_fallo", [])))
    out.update({"fecha": TODAY, "fallos_nuevos": len(nuevos)})
    print(f"[seo_fichas] {out['paginas_revisadas']} páginas · perfectas {out['perfectas']} · con fallos {out['con_fallos']}")
    if nuevos and previo.get("aviso") != TODAY:
        sis = ", ".join(f"{s['fallo']} ({s['paginas']})" for s in out["sistematicos"]) or "ninguno"
        notify(f"🔎 Revisión SEO: {len(nuevos)} páginas con fallos nuevos. Perfectas: {out['perfectas']} de "
               f"{out['paginas_revisadas']}. Fallos de plantilla: {sis}.")
        out["aviso"] = TODAY
    else:
        out["aviso"] = previo.get("aviso", "")
    save_json("seo_fichas.json", out)
    return out


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # nunca rompe la vuelta diaria
        print(f"[seo_fichas] aviso: {str(e)[:200]}")
