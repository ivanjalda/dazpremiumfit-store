"""Páginas de búsqueda (captación en EE. UU.) en inglés y español.

Cada página responde a una búsqueda real de clientes de EE. UU. (p. ej. «women's gym leggings»,
«creatine monohydrate», «leggings de gym mujer») y enseña SOLO productos reales de DAZ Premium Fit
que están a la venta hoy, con su precio exacto y enlace a su ficha. Se rehacen cada vez que corre
feeds_and_pages.py, así nunca muestran piezas retiradas.

  /shop/<tema>/  → inglés (mercado principal: EE. UU.)
  /es/<tema>/    → español (clientes hispanos de EE. UU.)

Los textos salen de las políticas reales de la tienda (envío gratis, confección 2–7 días,
entrega 5–15 días, reposición o reembolso si llega defectuosa). Nada inventado.
"""
import json
import os
import shutil
from html import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
            "octubre", "noviembre", "diciembre"]


def linea_entrega(lang, slug_en, hoy=None):
    """«Pide hoy y te llega antes del …» con el plazo real en el peor caso (22 días laborables,
    calendario_campanas.py, el mismo que usa la portada). En la página de regalos, si la Navidad
    ya no llega a tiempo, lo dice claro para que nadie compre un regalo que no llegará."""
    try:
        from datetime import date
        from calendario_campanas import llega_a_tiempo, sumar_laborables, DIAS_PEOR_CASO
        hoy = hoy or date.today()
        llega = sumar_laborables(hoy, DIAS_PEOR_CASO)
        navidad = date(hoy.year, 12, 24)
        tarde = slug_en == "gym-gifts-under-50" and hoy.month == 12 and hoy <= navidad and not llega_a_tiempo(hoy, navidad)
        if lang == "en":
            t = f"Order today and get it by {llega.strftime('%B')} {llega.day} · free shipping"
            return ("Christmas delivery is no longer possible. " + t + " — perfect for New Year's goals.") if tarde else t + "."
        t = f"Pide hoy y te llega antes del {llega.day} de {MESES_ES[llega.month - 1]} · envío gratis"
        return ("Ya no llega para Navidad. " + t + ": perfecto para los propósitos de Año Nuevo.") if tarde else t + "."
    except Exception as e:  # si falla, la página sale como antes
        print(f"aviso línea de entrega: {e}")
        return ""


def _has(p, *words):
    n = (p.get("name_en", "") + " " + p.get("name_es", "")).lower()
    return any(w.lower() in n for w in words)


def _cat(p, *prefixes):
    return any(c.startswith(prefixes) for c in p.get("categories", []))


# slug_en, slug_es, filtro, textos EN, textos ES
TOPICS = [
    ("womens-gym-leggings", "leggings-gym-mujer",
     lambda p: _cat(p, "mujer/leggings", "mujer/vestidos-monos-petos") and not _has(p, "immortal warrior", "emblem days", "emblem lift compression"),
     ("Women's Gym Leggings", "High-waist gym leggings with original DPF prints — Tough Bitch line",
      "Built for heavy leg days, yoga and everyday training. Every pair is made to order for you, with original DAZ Premium Fit designs you will not find in big-box stores."),
     ("Leggings de gym para mujer", "Leggings de cintura alta con diseños propios DPF — línea Tough Bitch",
      "Para días de pierna, yoga y entreno diario. Cada par se confecciona bajo pedido, con diseños originales de DAZ Premium Fit que no encontrarás en las grandes tiendas.")),
    ("womens-workout-tops-sports-bras", "tops-y-sujetadores-deportivos-mujer",
     lambda p: _cat(p, "mujer/camisetas-blusas-tops", "mujer/camisetas-deportivas", "mujer/falda"),
     ("Women's Workout Tops, Tanks & Sports Bras", "Gym tees, racerback tanks and sports bras for women who lift",
      "Racerback tanks, training tees, sports bras and skirts from the Tough Bitch line: bold statements for the gym, cut for movement."),
     ("Camisetas, tops y sujetadores deportivos de mujer", "Camisetas de gym, tirantes y sujetadores para mujeres que entrenan fuerte",
      "Camisetas de tirantes, camisetas de entreno, sujetadores deportivos y faldas de la línea Tough Bitch: mensajes con actitud, pensados para moverte.")),
    ("mens-bodybuilding-gym-shirts", "camisetas-gym-hombre",
     lambda p: _cat(p, "hombre/camiseta") and not _has(p, "tough bitch", "bunny"),
     ("Men's Bodybuilding Gym Shirts & Tank Tops", "Immortal Warrior gym tees, long sleeves and stringer-style tanks",
      "Gym shirts with the Immortal Warrior tiger and discipline mottos — built for lifters, bodybuilders and CrossFit athletes. Made to order, shipped free to the USA."),
     ("Camisetas de gym y tirantes para hombre", "Camisetas Immortal Warrior para culturismo, fitness y CrossFit",
      "Camisetas con el tigre Immortal Warrior y frases de disciplina, para culturistas, fitness y CrossFit. Hechas bajo pedido y con envío gratis a EE. UU.")),
    ("gym-hoodies-and-jackets", "sudaderas-y-chaquetas-gym",
     lambda p: _cat(p, "hombre/chandal-sudaderas", "hombre/abrigo-chaqueta-sueter", "mujer/chaqueta-sudadera-sueter"),
     ("Gym Hoodies, Crewnecks & Zip Jackets", "Warm-up layers for men and women with original DPF designs",
      "Hoodies, crewnecks and zip jackets for early sessions and cold walks to the gym — Immortal Warrior for him, Tough Bitch for her."),
     ("Sudaderas y chaquetas de gym", "Prendas para calentar, de hombre y mujer, con diseños DPF",
      "Sudaderas con y sin capucha y chaquetas con cremallera para los entrenos de madrugada — Immortal Warrior para él y Tough Bitch para ella.")),
    ("mens-compression-tights", "mallas-compresion-hombre",
     lambda p: _cat(p, "hombre/mallas-leggings") and not _has(p, "tough bitch", "bunny"),
     ("Men's Compression Tights & Gym Leggings", "Immortal Warrior compression tights for training and running",
      "Full-length compression tights for leg day, running and CrossFit, with the Immortal Warrior identity."),
     ("Mallas de compresión para hombre", "Mallas Immortal Warrior para entrenar y correr",
      "Mallas largas de compresión para día de pierna, running y CrossFit, con la identidad Immortal Warrior.")),
    ("training-sneakers", "zapatillas-de-entrenamiento",
     lambda p: _cat(p, "calzado-"),
     ("Training Sneakers for Men & Women", "Gym sneakers with original DPF designs, made to order",
      "Lightweight training sneakers for the gym and the street, printed with the Immortal Warrior tiger or the Tough Bitch bunny."),
     ("Zapatillas de entrenamiento de hombre y mujer", "Zapatillas de gym con diseño DPF, hechas bajo pedido",
      "Zapatillas ligeras para el gym y la calle, con el tigre Immortal Warrior o el conejo Tough Bitch.")),
    ("creatine-whey-protein", "proteina-y-creatina",
     lambda p: _has(p, "creatine", "whey", "electrolyte"),
     ("Creatine Monohydrate, Whey Protein & Electrolytes", "The essential supplements, simple and shipped free in the USA",
      "The basics that actually work: whey protein, creatine monohydrate and electrolytes for hydration. No proprietary blends, just the essentials."),
     ("Proteína whey, creatina y electrolitos", "Los suplementos esenciales, sin complicaciones y con envío gratis en EE. UU.",
      "Lo básico que funciona: proteína whey, creatina monohidrato y electrolitos para hidratarte. Sin mezclas raras, solo lo esencial.")),
    ("gym-accessories", "accesorios-gym",
     lambda p: _has(p, "socks", "bottle", "sack"),
     ("Gym Accessories: Socks, Bottles & Gym Bags", "Finish the look with DPF training accessories",
      "Training socks, steel water bottles and drawstring gym sacks with DPF designs — small things that make the gym bag yours."),
     ("Accesorios de gym: calcetines, botellas y mochilas", "Completa tu equipo con los accesorios DPF",
      "Calcetines de entreno, botellas de acero y mochilas de cuerdas con diseño DPF: los detalles que hacen tuya la bolsa del gym.")),
    ("gym-gifts-under-50", "regalos-gym-menos-50",
     lambda p: p.get("_price", 0) <= 50 and not _has(p, "creatine", "whey", "electrolyte"),
     ("Gym Gifts Under $50 for Him & Her", "Holiday gift ideas for the gym lover in your life",
      "Gift ideas under $50 for lifters, runners and CrossFit fans: tees, tanks, leggings, socks and more. Free shipping to the USA — order early, every piece is made to order (2–7 business days) plus 5–15 business days of delivery."),
     ("Regalos de gym por menos de 50 $", "Ideas de regalo para quien no se salta un entreno",
      "Ideas de regalo por menos de 50 $ para quien levanta, corre o hace CrossFit: camisetas, tirantes, leggings, calcetines y más. Envío gratis a EE. UU. — pide con tiempo: cada pieza se hace bajo pedido (2–7 días laborables) más 5–15 días laborables de entrega.")),
    ("tiger-gym-apparel", "ropa-gym-tigre",
     lambda p: _has(p, "tiger", "immortal warrior"),
     ("Tiger Gym Apparel — Immortal Warrior", "The DPF men's line: the tiger that never skips a day",
      "Immortal Warrior is the DAZ Premium Fit men's line, marked by the tiger: discipline over motivation. Tees, tanks, hoodies, tights, socks and sneakers."),
     ("Ropa de gym con tigre — Immortal Warrior", "La línea de hombre DPF: el tigre que no se salta un día",
      "Immortal Warrior es la línea de hombre de DAZ Premium Fit, con el tigre como emblema: disciplina por encima de la motivación. Camisetas, tirantes, sudaderas, mallas, calcetines y zapatillas.")),
]

FAQ = {
    "en": [
        ("How much is shipping to the USA?", "Shipping is free on every order. The price you see is the final price."),
        ("How long does delivery take?", "Each piece is made to order in 2–7 business days, then shipped with tracking. Delivery usually takes 5–15 business days."),
        ("What if my item arrives damaged or wrong?", "Email info@dazpremiumfit.com within 30 days of delivery with your order number and a photo. We send a free replacement or a full refund — you do not need to send it back."),
        ("How do I pay?", "Secure checkout by Stripe with card, Apple Pay or Google Pay."),
    ],
    "es": [
        ("¿Cuánto cuesta el envío a EE. UU.?", "El envío es gratis en todos los pedidos. El precio que ves es el precio final."),
        ("¿Cuánto tarda en llegar?", "Cada pieza se hace bajo pedido en 2–7 días laborables y se envía con seguimiento. La entrega suele tardar 5–15 días laborables."),
        ("¿Y si llega dañada o equivocada?", "Escribe a info@dazpremiumfit.com en los 30 días siguientes a la entrega con tu número de pedido y una foto. Te enviamos otra gratis o te devolvemos el dinero, sin tener que devolverla."),
        ("¿Cómo pago?", "Pago seguro con Stripe: tarjeta, Apple Pay o Google Pay."),
    ],
}

UI = {
    "en": {"home": "Shop all", "related": "Popular searches", "faq": "Questions", "free": "Free shipping to the USA",
           "made": "Made to order", "secure": "Secure checkout by Stripe", "other": "En español", "view": "View",
           "legal": "Shipping · Returns · Privacy · Terms · Contact"},
    "es": {"home": "Ver toda la tienda", "related": "Búsquedas populares", "faq": "Preguntas", "free": "Envío gratis a EE. UU.",
           "made": "Hecho bajo pedido", "secure": "Pago seguro con Stripe", "other": "In English", "view": "Ver",
           "legal": "Envíos · Devoluciones · Privacidad · Términos · Contacto"},
}


def usd(v):
    return f"${v:,.0f}" if abs(v - round(v)) < 0.005 else f"${v:,.2f}"


def _price(p):
    return float((p.get("offer") or {}).get("price_usd", p.get("price_usd", 0)) or 0)


def _img(site, p):
    u = (p.get("display_images") or p.get("images") or [""])[0]
    return u if u.startswith("http") else f"{site}/{u.lstrip('/')}" if u else ""


def page(site, lang, i, items, all_topics):
    slug_en, slug_es, _f, en, es = TOPICS[i]
    h1, sub, intro = en if lang == "en" else es
    path = f"shop/{slug_en}/" if lang == "en" else f"es/{slug_es}/"
    alt_path = f"es/{slug_es}/" if lang == "en" else f"shop/{slug_en}/"
    url, alt = f"{site}/{path}", f"{site}/{alt_path}"
    u = UI[lang]
    nm = "name_en" if lang == "en" else "name_es"
    cards = "".join(
        f'<a class="card" href="../../p/{escape(p["id"])}/?lang={lang}&amp;cur=USD"><div class="img">'
        f'<img src="{escape(_img(site, p))}" alt="{escape(p.get(nm) or p.get("name_en", ""))}" loading="lazy" decoding="async"></div>'
        f'<div class="info"><div class="name">{escape(p.get(nm) or p.get("name_en", ""))}</div>'
        f'<div class="price">{usd(_price(p))}</div></div></a>' for p in items)
    faqs = FAQ[lang]
    faq_html = "".join(f"<details><summary>{escape(q)}</summary><div class=\"body\">{escape(a)}</div></details>" for q, a in faqs)
    entrega = linea_entrega(lang, slug_en)
    entrega_html = f'<p style="text-align:center;margin:12px auto 0;font-weight:600">📦 {escape(entrega)}</p>' if entrega else ""
    links = " · ".join(
        f'<a href="../../{"shop/" + t[0] if lang == "en" else "es/" + t[1]}/">{escape((t[3] if lang == "en" else t[4])[0])}</a>'
        for j, t in enumerate(all_topics) if j != i)
    ld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": h1, "description": sub, "url": url,
         "inLanguage": lang, "isPartOf": {"@type": "WebSite", "name": "DAZ Premium Fit", "url": site + "/"},
         "mainEntity": {"@type": "ItemList", "itemListElement": [
             {"@type": "ListItem", "position": k + 1, "item": {
                 "@type": "Product", "name": p.get(nm) or p.get("name_en", ""), "url": f"{site}/p/{p['id']}/",
                 "image": _img(site, p), "brand": {"@type": "Brand", "name": "DAZ Premium Fit"},
                 "offers": {"@type": "Offer", "price": f"{_price(p):.2f}", "priceCurrency": "USD",
                            "availability": "https://schema.org/InStock", "url": f"{site}/p/{p['id']}/"}}}
             for k, p in enumerate(items)]}},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
    ]
    desc = (sub + ". " + intro)[:158]
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{escape(h1 + ' | DAZ Premium Fit' if len(h1) + 18 <= 65 else h1[:65].rstrip())}</title>
<meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="{lang}" href="{url}">
<link rel="alternate" hreflang="{'es' if lang == 'en' else 'en'}" href="{alt}">
<link rel="alternate" hreflang="x-default" href="{site}/shop/{slug_en}/">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(h1)} | DAZ Premium Fit">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:image" content="{escape(_img(site, items[0]) if items else site + '/assets/brand/icon-512.png')}">
<meta property="og:url" content="{url}">
<meta name="theme-color" content="#000000">
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;400;500&family=Inter:wght@300;400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../assets/style.css">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/assets/brand/apple-touch-icon.png">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<div class="topbar"><div class="topbar-msg">{u['free']} · {u['made']} · {u['secure']}</div><div class="topbar-switches"><a class="switch" href="../../{alt_path}" hreflang="{'es' if lang == 'en' else 'en'}">{u['other']}</a></div></div>
<header class="header"><div class="header-left"></div><a href="../../?lang={lang}&amp;cur=USD" class="logo">DAZ <span>Premium</span> Fit</a><div class="header-right"></div></header>
<main>
<section class="section"><div class="section-head"><p class="eyebrow">DAZ Premium Fit®</p><h1>{escape(h1)}</h1><div class="rule"></div>
<p class="muted" style="max-width:760px;margin:14px auto 0;text-align:center">{escape(sub)}. {escape(intro)}</p>{entrega_html}</div>
<div class="grid">{cards}</div>
<p style="text-align:center;margin-top:34px"><a class="btn btn-solid" href="../../?lang={lang}&amp;cur=USD">{u['home']}</a></p></section>
<section class="section" style="padding-top:0"><div class="section-head"><h2>{u['faq']}</h2><div class="rule"></div></div>
<div class="acc" style="max-width:760px;margin:0 auto">{faq_html}</div></section>
<section class="section" style="padding-top:0"><div class="section-head"><p class="eyebrow">{u['related']}</p></div>
<p class="muted" style="text-align:center;line-height:2">{links}</p></section>
</main>
<footer class="footer"><div class="footer-logo">DAZ <span>Premium</span> Fit</div>
<p class="secure"><a href="../../policies/shipping/">{u['legal'].split(' · ')[0]}</a> · <a href="../../policies/returns/">{u['legal'].split(' · ')[1]}</a> · <a href="../../policies/privacy/">{u['legal'].split(' · ')[2]}</a> · <a href="../../policies/terms/">{u['legal'].split(' · ')[3]}</a> · <a href="../../contact/">{u['legal'].split(' · ')[4]}</a></p>
<p class="copyright">© DAZ Premium Fit® · Community16 LLC · 500 4th St NW, Suite 102 #1327, Albuquerque, NM 87102, USA · info@dazpremiumfit.com</p></footer>
<script src="../../assets/chat.js" defer></script>
</body>
</html>
"""


def build(products, site):
    """Escribe /shop/… y /es/…; devuelve las URL para el mapa del sitio."""
    for p in products:
        p["_price"] = _price(p)
    for d in ("shop", "es"):
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
    urls = []
    for i, t in enumerate(TOPICS):
        items = sorted([p for p in products if t[2](p)], key=lambda p: (p.get("rank") or 999, p["_price"]))[:24]
        if not items:
            continue
        for lang, folder, slug in (("en", "shop", t[0]), ("es", "es", t[1])):
            d = os.path.join(ROOT, folder, slug)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
                f.write(page(site, lang, i, items, TOPICS))
            urls.append(f"{site}/{folder}/{slug}/")
    for p in products:
        p.pop("_price", None)
    return urls
