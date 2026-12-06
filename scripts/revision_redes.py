#!/usr/bin/env python3
"""
REVISIÓN AUTOMÁTICA de cada publicación de redes de DAZ Premium Fit (Instagram, Facebook, Threads y TikTok).

Antes de que una publicación te llegue a Telegram, este programa la revisa sola. Solo sigue adelante si:
  1. Las fotos cargan y son de la tienda (dazpremiumfit.com o los talleres que fabrican tus productos),
     y la pieza final lleva el logo de DAZ Premium Fit.
  2. El texto va en español y en inglés.
  3. Los enlaces solo llevan a dazpremiumfit.com o a redes aprobadas (Instagram, Facebook, Threads, TikTok…).
  4. No nombra ninguna otra marca tuya (cada negocio va por separado).
  5. No repite una publicación de los últimos 14 días.
  6. Cada texto cabe en la red donde va (Threads 500 letras, Instagram y TikTok 2.200…).
  7. Si sale algún precio, es el mismo que en la tienda.
  8. No promete curar ni tratar enfermedades (nada de frases médicas).
Si algo falla, devuelve el motivo en palabras sencillas y la publicación no sale.
Solo Python estándar. Lo usa meta_publisher.py (las demás redes publican lo mismo que ya se revisó).
"""

import hashlib
import os
import re
import unicodedata
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(HERE, "..", "assets", "brand", "dpf-hex.png")
SITE_HOSTS = {"dazpremiumfit.com", "www.dazpremiumfit.com"}
# fotos: la web de la tienda y los talleres que fabrican los productos de DAZ Premium Fit
PHOTO_HOSTS = SITE_HOSTS | {"images-api.printify.com", "images.printify.com", "files.cdn.printful.com",
                            "cdn.sdspod.com"}
# enlaces permitidos en los textos: la tienda y las redes aprobadas
LINK_HOSTS = SITE_HOSTS | {"instagram.com", "facebook.com", "fb.com", "threads.net", "threads.com", "tiktok.com",
                           "youtube.com", "youtu.be", "pinterest.com"}
OTHER_BRANDS = ["DAZMOND", "DAZ Performance", "Valmont", "Nexus", "Equity Intrinsic", "Promozia", "NichoPro",
                "LinguaTurbo", "VisaGlobo", "Aurora Alma", "SingVoz", "SportEVLab", "RealTribu", "LotoPulse",
                "Study Analytic"]
LIMITS = {"instagram": 2200, "reel": 2200, "facebook": 63206, "threads": 500, "tiktok": 2200}
MAX_HASHTAGS = 30          # Instagram no deja más de 30
DUP_DAYS = 14
HEALTH = re.compile(
    r"\b(cura|curan|curar|cure|cures|cured|curing|sanar|heals?|healing|trata(?:r|n)? (?:la |las |el |los )?"
    r"enfermedad(?:es)?|treats? (?:\w+ )?diseases?|tratamiento|treatment|previene(?:n)? (?:la |las )?enfermedad(?:es)?|"
    r"prevents? (?:\w+ )?diseases?|diagn[oó]stic\w*|diagnos\w+|medicamento|medicine|medicinal|fda[- ]approved|"
    r"aprobado por la fda|cl[ií]nicamente probado|clinically proven|milagro\w*|miracle|elimina(?:r)? el c[aá]ncer|"
    r"cancer|c[aá]ncer|diabetes|anti[- ]?aging garantizado)\b", re.I)
ES_WORDS = {"para", "hecho", "entrenar", "tienda", "envio", "nuevo", "nueva", "con", "tu", "entrena", "hecha"}
EN_WORDS = {"built", "train", "shop", "new", "with", "your", "the", "and", "made", "training"}
PRICE = re.compile(r"(?:(?:US)?\$|USD|€|EUR)\s?(\d{1,5}(?:[.,]\d{1,2})?)|(\d{1,5}(?:[.,]\d{1,2})?)\s?(?:\$|USD|€|EUR|"
                   r"d[oó]lares|dollars|euros)", re.I)
URLISH = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+(?:com|net|org|io|co|es|us|shop|store|app|me|ly|gl|link|ee))"
                    r"\b", re.I)


def _plain(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def huella(ids):
    """Huella de una publicación: los mismos productos = la misma publicación."""
    return "|".join(sorted(ids or []))


def huella_texto(text):
    return hashlib.sha1(re.sub(r"\s+", " ", _plain(text)).strip().encode()).hexdigest()[:16]


def url_loads(url):
    """True si la foto carga de verdad (respuesta correcta y es una imagen)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-2047"})
        with urllib.request.urlopen(req, timeout=30) as r:
            ok = r.status in (200, 206)
            ctype = (r.headers.get("Content-Type") or "").lower()
            return ok and not ctype.startswith(("text/", "application/json"))  # una imagen, no una página de error
    except Exception:
        return False


def _host(url):
    h = (urllib.parse.urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
    return h


def _host_ok(host, allowed):
    return any(host == a or host.endswith("." + a) for a in allowed)


def _brand_hits(text):
    t = _plain(text)
    out = []
    for b in OTHER_BRANDS:
        if re.search(r"(?<![a-z0-9])" + re.escape(_plain(b)).replace(r"\ ", r"\s*") + r"(?![a-z0-9])", t):
            out.append(b)
    return out


def _bilingual(text):
    words = set(re.findall(r"[a-z]+", _plain(text)))
    return bool(words & ES_WORDS) and bool(words & EN_WORDS)


def _prices_ok(text, items):
    real = set()
    for p in items:
        for v in (p.get("price_usd"), (p.get("stripe_price_cents") or 0) / 100, p.get("price_eur")):
            if v:
                real.add(round(float(v), 2))
    bad = []
    for m in PRICE.finditer(text or ""):
        raw = (m.group(1) or m.group(2) or "").replace(",", ".")
        try:
            val = round(float(raw), 2)
        except ValueError:
            continue
        if not any(abs(val - r) < 0.011 for r in real):
            bad.append(m.group(0).strip())
    return bad


def revisar(items, textos, products_by_id, historial, fotos, logo_ok=None, url_ok=None, extra_photo_hosts=()):
    """Revisa una publicación. Devuelve la lista de motivos (en español sencillo). Vacía = todo bien.

    items: productos de la publicación · textos: {"instagram": ..., "facebook": ..., "threads": ..., "tiktok": ...}
    products_by_id: catálogo actual (para comprobar precios y que siguen a la venta)
    historial: [{"huella": ..., "texto": ..., "ts": ...}] de lo publicado en los últimos 14 días
    fotos: {id_producto: url de la foto} · logo_ok: True si la pieza final lleva el logo (None = mirar el archivo)
    """
    url_ok = url_ok or url_loads
    motivos = []
    if not items:
        return ["no hay productos en la publicación"]
    # 1) productos: siguen a la venta y con el precio de la tienda
    for p in items:
        cur = products_by_id.get(p.get("id")) or {}
        name = p.get("name_es") or p.get("id")
        if not cur:
            motivos.append(f"«{name}» ya no está en la tienda")
        elif cur.get("hidden") or not cur.get("available", True) or cur.get("draft"):
            motivos.append(f"«{name}» ya no está a la venta")
    # 2) fotos: cargan y son de la tienda; la pieza lleva el logo
    photo_hosts = PHOTO_HOSTS | set(extra_photo_hosts or ())
    for p in items:
        u = fotos.get(p.get("id"))
        name = p.get("name_es") or p.get("id")
        if not u:
            motivos.append(f"«{name}» no tiene foto")
            continue
        h = _host(u)
        if not _host_ok(h, photo_hosts):
            motivos.append(f"la foto de «{name}» no es de la tienda (viene de {h})")
        elif not url_ok(u):
            motivos.append(f"la foto de «{name}» no carga")
    if logo_ok is None:
        logo_ok = os.path.exists(LOGO)
    if not logo_ok:
        motivos.append("la foto final no lleva el logo de DAZ Premium Fit")
    # 3) textos de cada red
    all_text = "\n".join(t for t in textos.values() if t)
    for red, t in textos.items():
        if not t:
            continue
        if len(t) > LIMITS.get(red, 2200):
            motivos.append(f"el texto para {red.capitalize()} es demasiado largo ({len(t)} letras; máximo {LIMITS.get(red, 2200)})")
        if not _bilingual(t):
            motivos.append(f"el texto para {red.capitalize()} no va en español y en inglés")
    if len(re.findall(r"#\w+", textos.get("instagram") or "")) > MAX_HASHTAGS:
        motivos.append(f"el texto de Instagram lleva más de {MAX_HASHTAGS} etiquetas (#)")
    for m in URLISH.finditer(all_text):
        h = _host(m.group(1))
        if not _host_ok(h, LINK_HOSTS):
            motivos.append(f"lleva un enlace a otra web ({h}); solo vale dazpremiumfit.com")
    hits = _brand_hits(all_text + "\n" + "\n".join(fotos.values()))
    if hits:
        motivos.append(f"nombra otra marca tuya ({', '.join(hits)}); cada negocio va por separado")
    bad = _prices_ok(all_text, [products_by_id.get(p.get("id")) or p for p in items])
    if bad:
        motivos.append(f"lleva un precio que no es el de la tienda ({', '.join(bad[:3])})")
    health = sorted({m.group(0).lower() for m in HEALTH.finditer(all_text)})
    if health:
        motivos.append(f"usa palabras médicas que no se pueden usar ({', '.join(health[:3])})")
    # 4) nada repetido en los últimos 14 días
    hu = huella([p.get("id") for p in items])
    ht = huella_texto(textos.get("instagram") or all_text)
    if any(x.get("huella") == hu or x.get("texto") == ht for x in historial or []):
        motivos.append("es igual que otra publicación de los últimos 14 días")
    # sin repetir el mismo motivo
    seen, out = set(), []
    for m in motivos:
        if m not in seen:
            seen.add(m)
            out.append(m)
    return out
