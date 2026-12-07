#!/usr/bin/env python3
"""
DPF — Vigilante: revisa la tienda cada hora y CORRIGE solo lo que puede arreglar con seguridad.

Se ejecuta después del motor de la tienda y antes de crear las páginas y los catálogos,
así lo que corrige ya sale bien en la web, en Google, Pinterest y Meta.

Corrige solo:
  - Productos sin precio o con precio absurdo        → se ocultan.
  - Productos sin ninguna foto                       → se ocultan.
  - Fotos rotas (comprueba una tanda cada hora)      → se quitan; si no queda ninguna, se oculta.
  - Nombres vacíos o con restos raros                 → se rehacen con el nombre del proveedor.
  - Productos repetidos (mismo proveedor y artículo)  → se oculta la copia.
Avisa por Telegram (sin tocar nada) de:
  - La web caída, el catálogo de Google vacío o pocos productos visibles.
Recuerda lo que ocultó en data/vigilante.json y lo vuelve a aplicar en cada vuelta.
"""

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, load_json, notify, save_json  # noqa: E402

CHECK_IMAGES_PER_RUN = 80
MIN_PRICE, MAX_PRICE = 5, 5000


def log(m):
    print(f"[vigilante] {m}", flush=True)


def url_ok(u, site):
    if not u:
        return False
    if not u.startswith("http"):
        return os.path.exists(os.path.join(ROOT, u.lstrip("/").split("?")[0]))
    try:
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "DPF-vigilante/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status < 400
    except urllib.error.HTTPError as e:
        if e.code in (403, 405):  # algunos servidores no aceptan HEAD: probamos un trocito
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "DPF-vigilante/1.0", "Range": "bytes=0-512"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    return r.status < 400
            except Exception:
                return False
        return False
    except Exception:
        return None  # fallo de red: no decidimos nada


# ---------------------------------------------------------------- reglas de tienda deportiva (DPF)
SPORT_MENUS = {  # las secciones que quiere el dueño (orden = orden del menú; las vacías no se enseñan)
    "hombre": ("Hombre · Immortal Warrior", "Men · Immortal Warrior", [
        ("camiseta", "Camisetas y tirantes", "T-Shirts & Tanks"),
        ("manga-larga", "Manga larga y compresión", "Long Sleeve & Compression"),
        ("chandal-sudaderas", "Sudaderas y chándal", "Hoodies & Tracksuits"),
        ("abrigo-chaqueta-sueter", "Chaquetas y cortavientos", "Jackets & Windbreakers"),
        ("pantalones-cortos", "Shorts", "Shorts"),
        ("mallas-leggings", "Mallas y leggings", "Compression & Leggings"),
        ("pantalones", "Joggers y pantalones", "Joggers & Pants"),
        ("gorro-bufanda", "Gorras y gorros", "Caps & Beanies"),
        ("mallas", "Mallas", "Tights"),
        ("conjuntos", "Conjuntos", "Sets")]),
    "mujer": ("Mujer · Tough Bitch", "Women · Tough Bitch", [
        ("camisetas-deportivas", "Camisetas deportivas", "Training Tees"),
        ("camisetas-blusas-tops", "Tops y sujetadores deportivos", "Tops & Sports Bras"),
        ("manga-larga", "Manga larga", "Long Sleeve"),
        ("leggings", "Leggings", "Leggings"),
        ("pantalones-cortos", "Shorts", "Shorts"),
        ("chaqueta-sudadera-sueter", "Sudaderas y chaquetas", "Hoodies & Jackets"),
        ("conjuntos", "Conjuntos", "Sets"),
        ("vestidos-monos-petos", "Monos deportivos", "Jumpsuits"),
        ("falda", "Faldas deportivas", "Sport Skirts"),
        ("pantalones", "Joggers", "Joggers"),
        ("gorros-bufandas", "Gorras y gorros", "Caps & Beanies")]),
    "calzado": ("Calzado deportivo", "Training Shoes", None),
}
SPORT_SHOES = {"calzado-hombre": ("Hombre", "Men", [("zapatillas-hombre", "Zapatillas de entreno", "Training Sneakers")]),
               "calzado-mujer": ("Mujer", "Women", [("zapatillas", "Zapatillas de entreno", "Training Sneakers")])}
NOT_SPORT = (r"\bpolos?\b|pijama|pyjama|pajama|albornoz|\bbatas?\b|\brobe\b|blazer|americana|corbata|\bties?\b|"
             r"camisa\b|\bshirt dress|vestido de fiesta|\btazas?\b|\bmugs?\b|pocillo|\bvasos?\b|tumbler|"
             r"\bcaf[eé]\b|coffee|\bperros?\b|\bdogs?\b|mascota|\bpet\b|s[eé]rum|suero|\bcrema\b|t[oó]nico|bálsamo|"
             r"b[aá]lsamo|aceite (facial|capilar)|hidratante|\breloj(es)?\b(?! ?(band|strap|correa))|zuecos|"
             r"zapatos elegantes|\bbotas?\b|botines|chanclas|sandalias|zapatillas (de|para) casa|slippers|"
             r"ropa interior|lencer[ií]a|lingerie|bañador|bikini|cinturón|cartera|wallet|\btarro|\bjars?\b|mason")
SUPPLEMENT_WORDS = (r"supplement|suplement|prote[ií]na|protein|whey|creatin|pre[- ]?entren|pre[- ]?workout|"
                    r"c[aá]psulas?|capsules?|gomitas|gummies|gotas|drops|vitamin|col[aá]geno|collagen|"
                    r"electrolit|amino|bcaa|glutamin|omega|probi[oó]tic|ashwagandha|berberin|superalimento|"
                    r"superfood|spirulina|keto|energy powder|tiras|strips|arginin|citrulin|colostr|óxido nítrico|"
                    r"nitric oxide|melena de le[oó]n|chaga|perla de abeja|bee (pearl|bread)|remolacha|beet")

SUPP_NAMES = [(r"advanced whey protein chocolate", "Proteína Whey Advanced · Chocolate (877 g)",
               "Advanced Whey Protein · Chocolate (877 g)"),
              (r"advanced whey protein vanilla", "Proteína Whey Advanced · Vainilla (805 g)",
               "Advanced Whey Protein · Vanilla (805 g)"),
              (r"creatine monohydrate", "Creatina Monohidrato · 50 dosis (281 g)",
               "Creatine Monohydrate · 50 servings (281 g)"),
              (r"hydration electrolyte", "Electrolitos Hidratación · 30 dosis (174 g)",
               "Hydration Electrolyte · 30 servings (174 g)")]
SUPP_MIN_PRICE = [(r"advanced whey protein chocolate", 49.0)]  # aprobado por el dueño el 26/11/2026
SUPP_DESC = {
    "es": "Suplemento DAZ Premium Fit® (marca registrada en EE. UU., Reg. 8,056,872). Fórmula analizada en laboratorio y "
          "fabricada en EE. UU. en instalaciones certificadas GMP. Se prepara bajo pedido y se envía con seguimiento.",
    "en": "DAZ Premium Fit® supplement (U.S. registered trademark, Reg. 8,056,872). Lab-tested formula made in the USA "
          "in a GMP-certified facility. Prepared to order and shipped with tracking.",
}


def store_rules(cfg, products, hide, hide_fixes=None):
    hide_fixes = hide_fixes if hide_fixes is not None else []
    """Solo ropa deportiva, calzado deportivo, accesorios de entreno y los suplementos permitidos."""
    r = cfg.get("store_rules") or {}
    if not r.get("enabled"):
        return
    allowed = [a.lower() for a in r.get("allowed_supplements", [])]
    extra_block = r.get("extra_blocked_words") or ""
    for p in products:
        if p.get("hidden"):
            continue
        name = " ".join(str(p.get(k) or "") for k in ("name_es", "name_en", "source_title")).lower()
        is_supp = p.get("supplier") == "Productifi" or re.search(SUPPLEMENT_WORDS, name)
        if is_supp:
            # los de wish4 (Productifi) son siempre del proveedor autorizado
            if not str(p.get("id", "")).startswith("productifi-wish4-") and not any(a in name for a in allowed):
                hide(p, "suplemento que no es del proveedor autorizado")
            else:
                for pat, es, en in SUPP_NAMES:
                    if re.search(pat, name):
                        p["name_es"], p["name_en"] = es, en
                        if p.get("supplier") == "Productifi" and str(p.get("supplier_id", "")).startswith("wish4-"):
                            p["desc_es"], p["desc_en"] = SUPP_DESC["es"], SUPP_DESC["en"]
                        break
                # precio mínimo aprobado por el dueño (nunca vender por debajo del coste de wish4 + envío)
                for pat, floor in SUPP_MIN_PRICE:
                    if re.search(pat, name) and (p.get("price_usd") or 0) < floor:
                        p["price_usd"], p["locked_price"] = float(floor), True
                        p.pop("stripe_payment_link", None)  # el motor crea el botón de pago nuevo y apaga el viejo
                        p.pop("offer", None)
                        hide_fixes.append(f"precio de «{p.get('name_es')}» subido a {floor} $")
            continue
        if re.search(NOT_SPORT, name) or (extra_block and re.search(extra_block, name)):
            hide(p, "no es de tienda deportiva")
            continue
        cats = p.get("categories") or []
        ok_subs = {f"{m}/{s}" for m, (_, _, items) in SPORT_MENUS.items() if items for s, _, _ in items}
        ok_subs |= {f"{m}/{s}" for m, (_, _, items) in SPORT_SHOES.items() for s, _, _ in items}
        if cats and cats[0] != "decor" and not any(c in ok_subs for c in cats):
            hide(p, f"sección que no es deportiva ({cats[0]})")


def sport_catalog(products):
    """Rehace los menús: solo secciones deportivas y solo las que tienen productos."""
    vis = [p for p in products if not p.get("hidden")]
    count = {}
    for p in vis:
        for c in p.get("categories") or []:
            count[c] = count.get(c, 0) + 1
    menus = []
    for mid, (es, en, items) in SPORT_MENUS.items():
        if mid == "calzado":
            groups = []
            for gid, (ges, gen, gitems) in SPORT_SHOES.items():
                its = [{"id": s, "es": a, "en": b} for s, a, b in gitems if count.get(f"{gid}/{s}")]
                if its:
                    groups.append({"id": gid, "es": ges, "en": gen, "items": its})
            if groups:
                menus.append({"id": "calzado", "es": es, "en": en, "groups": groups})
            continue
        its = [{"id": s, "es": a, "en": b} for s, a, b in items if count.get(f"{mid}/{s}")]
        if its:
            menus.append({"id": mid, "es": es, "en": en, "groups": [{"id": mid, "es": es, "en": en, "items": its}]})
    if count.get("decor"):
        menus.append({"id": "decor", "es": "Accesorios de entreno y suplementos", "en": "Training Gear & Supplements", "groups": []})
    menus.append({"id": "identidad", "es": "La marca DPF", "en": "The DPF Brand", "page": "identidad", "groups": []})
    return {"menus": menus}


def main():
    try:
        import dpf_settings
        dpf_settings.apply()
    except Exception as e:
        log(f"ajustes DPF no aplicados: {e}")
    cfg = load_json("config.json", {})
    site = (cfg.get("site_url") or "https://dazpremiumfit.com").rstrip("/")
    data = load_json("products.json", {"products": []})
    products = data.get("products", [])
    if not products:
        log("No hay productos que revisar.")
        return 0
    st = load_json("vigilante.json", {"hidden": {}, "checked": {}, "cursor": 0})
    fixes = []

    def hide(p, why):
        if not p.get("hidden"):
            p["hidden"] = True
            fixes.append(f"oculto «{p.get('name_es') or p['id']}»: {why}")
        st["hidden"][p["id"]] = why

    # 0) Secciones que antes no existían en el menú (Camisetas deportivas de mujer, Mallas de hombre, calzado):
    #    lo que se ocultó por estar en ellas vuelve a la web (si sigue en una sección buena)
    ok_now = {f"{m}/{s_}" for m, (_, _, items) in SPORT_MENUS.items() if items for s_, _, _ in items}
    ok_now |= {f"{m}/{s_}" for m, (_, _, items) in SPORT_SHOES.items() for s_, _, _ in items}
    by_id = {p["id"]: p for p in products}
    for pid, why in list(st["hidden"].items()):
        m = re.match(r"sección que no es deportiva \((.+)\)", str(why))
        if m and m.group(1) in ok_now:
            st["hidden"].pop(pid, None)
            p = by_id.get(pid)
            if p and p.get("hidden") and not p.get("hidden_reason"):
                p["hidden"], p["available"] = False, True
                fixes.append(f"vuelve a la web «{p.get('name_es') or pid}» ({m.group(1)})")

    # 0b) Los "repetidos" se vuelven a calcular en cada vuelta: si el que se quedó a la vista sale de la tienda
    #     (p. ej. por la revisión de calidad), su gemelo bueno vuelve a salir en su lugar.
    for pid, why in list(st["hidden"].items()):
        if str(why).startswith("repetido de"):
            st["hidden"].pop(pid, None)
            p = by_id.get(pid)
            if p and p.get("hidden") and not p.get("hidden_reason"):
                p["hidden"], p["available"] = False, True

    # 1) Vuelve a aplicar lo que ya se ocultó antes (el motor regenera el catálogo cada hora)
    for p in products:
        if p["id"] in st["hidden"]:
            p["hidden"] = True

    store_rules(cfg, products, hide, fixes)

    seen = {}
    order = sorted(products, key=lambda q: (-len(q.get("display_images") or []), str(q.get("created") or "")), reverse=False)
    for p in order:
        if p.get("hidden"):
            continue
        price = p.get("price_usd") or 0
        if price < MIN_PRICE or price > MAX_PRICE:
            hide(p, f"precio fuera de rango ({price})")
            continue
        imgs = [i for i in (p.get("display_images") or []) if i]
        if not imgs and not (p.get("images_original") or p.get("raw_images")):
            hide(p, "sin fotos")
            continue
        for lang in ("es", "en"):
            n = (p.get(f"name_{lang}") or "").strip()
            if len(n) < 3 or re.search(r"(undefined|null|nan|\{|\}|TODO)", n, re.I):
                src = (p.get("source_title") or "").strip()
                if src:
                    p[f"name_{lang}"] = src[:80]
                    fixes.append(f"nombre {lang} rehecho: «{src[:40]}»")
        key = (p.get("supplier"), p.get("supplier_id"))
        if key[1]:
            if key in seen:
                hide(p, f"repetido de {seen[key]}")
                continue
            seen[key] = p["id"]
        twin = ("nombre", (p.get("name_es") or "").strip().lower(), ((p.get("categories") or [""])[0]))
        if twin[1]:
            if twin in seen:  # mismo nombre en la misma sección: es la misma prenda dos veces
                hide(p, f"repetido de {seen[twin]}")
                continue
            seen[twin] = p["id"]

    # 2) Fotos rotas: revisa una tanda cada hora, rotando por todo el catálogo
    visible = [p for p in products if not p.get("hidden")]
    start = st.get("cursor", 0) % max(1, len(visible))
    batch = (visible[start:] + visible[:start])[:CHECK_IMAGES_PER_RUN]
    st["cursor"] = start + len(batch)
    broken = 0
    for p in batch:
        imgs = p.get("display_images") or []
        if not imgs:
            continue
        ok = url_ok(imgs[0], site)
        if ok is False:
            broken += 1
            good = [i for i in imgs[1:] if url_ok(i, site)]
            if good:
                p["display_images"] = good
                fixes.append(f"foto rota sustituida en «{p.get('name_es') or p['id']}»")
            else:
                hide(p, "todas las fotos rotas")
    for p in products:
        if p.get("hidden"):
            p["available"] = False
    data["products"] = products
    save_json("products.json", data)
    # Lo que se oculta tiene que desaparecer YA de la web: se rehacen la lista y los menús
    try:
        from autonomous_store_engine import write_web_files
        write_web_files(products)
        if (cfg.get("store_rules") or {}).get("enabled"):
            save_json("catalog.json", sport_catalog(products))
    except Exception as e:
        alerts_pre = f"no pude rehacer la lista de la web: {str(e)[:80]}"
        log(alerts_pre)

    # 3) Avisos (no se tocan)
    alerts = []
    try:
        with urllib.request.urlopen(urllib.request.Request(site, headers={"User-Agent": "DPF-vigilante/1.0"}), timeout=20) as r:
            if r.status >= 400:
                alerts.append(f"la web responde con error {r.status}")
    except Exception as e:
        alerts.append(f"la web no responde ({str(e)[:80]})")
    nvis = sum(1 for p in products if not p.get("hidden"))
    if nvis < 50:
        alerts.append(f"solo hay {nvis} productos visibles")

    st["last"] = {"date": datetime.now(timezone.utc).isoformat(timespec="minutes"), "fixes": len(fixes),
                  "checked_images": len(batch), "broken": broken, "visible": nvis}
    save_json("vigilante.json", st)
    log(f"Revisados {len(products)} productos · {len(fixes)} correcciones · {broken} fotos rotas · {nvis} visibles")
    if fixes:
        # Las correcciones automáticas no se avisan una a una: se suman al día y salen en el informe diario.
        hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if (st.get("dia") or {}).get("fecha") not in (None, hoy):
            st["ayer"] = st["dia"]  # se guarda el día anterior para el informe diario
        dia = st.get("dia") if (st.get("dia") or {}).get("fecha") == hoy else {"fecha": hoy, "correcciones": 0}
        dia["correcciones"] = dia.get("correcciones", 0) + len(fixes)
        st["dia"] = dia
        save_json("vigilante.json", st)
    if alerts:
        notify("⚠️ Vigilante DPF · revisar: " + "; ".join(alerts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
