#!/usr/bin/env python3
"""
DAZ Premium Fit — Fichas preparadas para las plataformas de venta (punto 32).

Cada día lee data/products.json y, con SOLO las piezas que están a la venta en dazpremiumfit.com,
rehace en feeds/plataformas/ los archivos de carga de:
    amazon.csv · walmart.csv · target.csv · ebay.csv · tiktok_shop.csv
Google Shopping, Pinterest y Meta Shops (Commerce Manager) no necesitan archivo propio: leen el
catálogo que ya existe (https://dazpremiumfit.com/feeds/catalogo-en.xml).

Reglas (las mismas que el kit noche/kits/dpf-grandes-tiendas de YARVIS):
  - solo piezas visibles y a la venta (misma lista que el catálogo de Google/Pinterest/Meta);
  - al menos 3 fotos;
  - beneficio > 0 con la comisión más alta de ESA plataforma (por eso cada archivo puede tener
    piezas distintas);
  - nada de nombres con marcas de otras empresas;
  - línea manda en el género: Immortal Warrior = hombre y Tough Bitch = mujer;
  - los suplementos van aparte (piden certificados del fabricante): no entran en ningún archivo.

El repositorio es PÚBLICO: los archivos de feeds/plataformas/ NO llevan costes, beneficios ni
proveedores. Esas columnas internas solo salen con --privado RUTA (archivo fuera del repo) y el
resumen data/fichas_plataformas.json tampoco lleva ninguna cifra de coste.

Uso:  python scripts/fichas_plataformas.py [--privado /ruta/fuera/del/repo/privado.csv]
Solo biblioteca estándar. Nunca toca precios, cuentas ni Stripe.
"""

import csv
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import NOW, ROOT, load_json  # noqa: E402

BRAND, MAKER, SITE = "DAZ Premium Fit", "Community16 LLC", "https://dazpremiumfit.com"
OUT_DIR = os.path.join(ROOT, "feeds", "plataformas")
PLATAFORMAS = ("amazon", "walmart", "target", "ebay", "tiktok_shop")

# Marcas de otras empresas (y nombres de talleres) que no pueden salir en nuestros títulos.
OTRAS_MARCAS = re.compile(
    r"\b(nike|adidas|gymshark|under armour|puma|reebok|lululemon|champion|gildan|bella|canvas|comfort colors|"
    r"next level|hanes|aop|printful|printify|interestprint)\b", re.I)
SUPLEMENTOS = re.compile(r"creatine|whey|protein|electrolyte|pre-?workout|bcaa|collagen|gummies|capsule", re.I)

FEATS = ["Made to order for you: produced after purchase in 2-7 business days, then shipped",
         "Free shipping on dazpremiumfit.com; check the size chart before ordering",
         "Original DAZ Premium Fit design (Immortal Warrior men's line / Tough Bitch women's line)"]

# Comisiones publicadas (ver feeds/plataformas/LEEME.md y noche/kits/dpf-grandes-tiendas/LEEME.md).
EBAY_PCT, EBAY_PCT_BOLSOS = 0.136, 0.15      # eBay ropa 13,6 %; bolsos 15 %; + 0,30 $ (pedido ≤ 10 $) o 0,40 $
TIKTOK_PCT = 0.08                            # tabla oficial dice 6 %; se usa 8 % por prudencia (comisión más alta citada)


# ----------------------------------------------------------------------------- utilidades
def lista(v):
    if isinstance(v, list):
        return v
    try:
        return json.loads(v.replace("'", '"'))
    except Exception:
        return []


def num(v):
    try:
        return float(v)
    except Exception:
        return 0.0


def comision(precio, tienda, p=None):
    """Comisión en dólares con la tarifa MÁS ALTA que se aplica a esa plataforma y a ese precio."""
    if tienda == "amazon":      # ropa: 5 % hasta 15 $, 10 % de 15 a 20 $, 17 % por encima (mínimo 0,30 $)
        pct = 0.05 if precio <= 15 else 0.10 if precio <= 20 else 0.17
        return max(round(precio * pct, 2), 0.30)
    if tienda in ("walmart", "target"):   # Walmart ropa 15 %; Target Plus (referencia del sector) 15 %
        return max(round(precio * 0.15, 2), 0.30)
    if tienda == "ebay":        # porcentaje + cuota por pedido
        bolso = bool(p and re.search(r"bag|sack|backpack", p.get("name_en") or "", re.I))
        return round(precio * (EBAY_PCT_BOLSOS if bolso else EBAY_PCT) + (0.30 if precio <= 10 else 0.40), 2)
    if tienda == "tiktok_shop":
        return round(precio * TIKTOK_PCT, 2)
    raise ValueError(tienda)


def genero(p):
    """La línea manda: Immortal Warrior = hombre, Tough Bitch = mujer; después los datos de la ficha."""
    n = (p.get("name_en") or "").lower()
    if "immortal warrior" in n:
        return "Men"
    if "tough bitch" in n:
        return "Women"
    if p.get("gender") == "men":
        return "Men"
    if p.get("gender") == "women":
        return "Women"
    cats = lista(p.get("categories"))
    if any(c.startswith(("hombre", "calzado-hombre")) for c in cats):
        return "Men"
    if any(c.startswith(("mujer", "calzado-mujer")) for c in cats):
        return "Women"
    return "Unisex"


def visibles(products):
    """Mismas piezas que el catálogo de Google/Pinterest/Meta (scripts/feeds_and_pages.py)."""
    from feeds_and_pages import visible
    excl = set((load_json("auditoria.json", {}) or {}).get("excluir", []))
    return [p for p in visible(products) if p["id"] not in excl]


def fotos(p):
    vistas = []
    for u in (lista(p.get("display_images")) or lista(p.get("images_original"))):
        if isinstance(u, str) and u.startswith("http") and u not in vistas:
            vistas.append(u)
    return vistas


def tallas(p):
    return [s for s in dict.fromkeys(lista(p.get("sizes"))) if s] or ["One Size"]


SKU_MAX = 40  # Amazon admite 40 caracteres; eBay, Walmart y TikTok 50: con 40 vale para todas


def sku(p, talla=""):
    """Código de la pieza (o de su talla) de 40 caracteres como máximo, estable de un día para otro."""
    suf = ("-" + re.sub(r"[^A-Za-z0-9]+", "", talla)) if talla else ""
    base = p["id"]
    if len(base) + len(suf) > SKU_MAX:
        base = base[:SKU_MAX - len(suf) - 7] + "-" + hashlib.sha1(p["id"].encode()).hexdigest()[:6]
    return base + suf


def titulo(p, talla=None, tope=None):
    t = f"{BRAND} {(p.get('name_en') or '').replace(' · ', ', ')}"
    if talla and talla != "One Size":
        t += f", {talla}"
    return t[:tope].rstrip(", ") if tope else t


def descripcion(p):
    return (p.get("desc_en") or p.get("name_en") or "").replace("\n", " ").strip()


def descripcion_larga(p):
    """Para TikTok Shop (pide al menos 30 palabras) y eBay: descripción + datos reales de la tienda."""
    return f"{descripcion(p)} " + ". ".join(FEATS) + ". Sold by Community16 LLC, makers of DAZ Premium Fit."


def color(p):
    from feeds_and_pages import feed_color  # misma regla que el catálogo de Google/Pinterest/Meta
    return feed_color(p)


def url_pieza(p):
    return f"{SITE}/p/{p['id']}/"


# ------------------------------------------------------------------ categorías por plataforma
def ebay_categoria(p):
    """(ID de categoría de eBay, nombre). IDs de la lista oficial de eBay (Category Changes, ropa);
    donde no hay un ID confirmado se deja vacío y el nombre indica dónde buscarlo → «comprobar»."""
    g, cat, n = genero(p), (lista(p.get("categories")) or [""])[0], (p.get("name_en") or "").lower()
    sub = cat.split("/")[-1]
    if cat.startswith("calzado"):
        return ("15709", "Men's Athletic Shoes") if g == "Men" else ("95672", "Women's Athletic Shoes")
    if cat == "decor":
        if "sock" in n:
            return "11511", "Men's Socks" if g == "Men" else "Socks"
        if "gym sack" in n or "bag" in n:
            return "163537", "Unisex Bags & Backpacks"
        return "", "Sporting Goods > Fitness, Running & Yoga (comprobar categoría)"
    if g == "Men":
        if "camiseta" in sub:
            return "15687", "Men's T-Shirts"
        if "chandal" in sub or "sudadera" in sub:
            return "155183", "Men's Hoodies & Sweatshirts"
        if "cortos" in sub:
            return "15689", "Men's Shorts"
        if "abrigo" in sub or "chaqueta" in sub:
            return "57988", "Men's Coats & Jackets"
        return "185075", "Men's Activewear Bottoms"
    if "sports bra" in n or "bra" in n.split():
        return "185083", "Women's Sports Bras"
    if "leggings" in sub or "legging" in n or "tights" in n:
        return "169001", "Women's Leggings"
    if "falda" in sub or "skirt" in n or "skort" in n:
        return "63864", "Women's Skirts"
    if "vestidos" in sub:
        return "3009", "Women's Jumpsuits & Rompers"
    if "chaqueta" in sub or "sudadera" in sub or "hoodie" in n:
        return "155226", "Women's Hoodies & Sweatshirts"
    if "cortos" in sub:
        return "11555", "Women's Shorts"
    if "pantalones" in sub:
        return "63863", "Women's Pants"
    if "conjuntos" in sub:
        return "185084", "Women's Tracksuits & Sets"
    if "deportivas" in sub:
        return "185082", "Women's Activewear Tops"
    return "53159", "Women's Tops"


def tiktok_categoria(p):
    """Nivel superior de TikTok Shop (nombres de su tabla oficial de comisiones). La hoja exacta se
    elige al bajar la plantilla en Seller Center (cada plantilla es de UNA sola categoría)."""
    g, cat, n = genero(p), (lista(p.get("categories")) or [""])[0], (p.get("name_en") or "").lower()
    if cat.startswith("calzado"):
        return "Shoes > Men's Shoes" if g == "Men" else "Shoes > Women's Shoes"
    if cat == "decor":
        if "sock" in n:
            return "Menswear & Underwear > Men's Underwear & Socks" if g == "Men" else "Womenswear & Underwear"
        if "bag" in n or "sack" in n:
            return "Luggage & Bags"
        return "Sports & Outdoor"
    return "Menswear & Underwear" if g == "Men" else "Womenswear & Underwear" if g == "Women" else "Womenswear & Underwear"


# ----------------------------------------------------------------------------- selección
def seleccionar(products):
    """Devuelve (aptas, suplementos, fuera). `aptas` = piezas que pasan las reglas generales;
    el beneficio se decide después, plataforma a plataforma."""
    aptas, sups, fuera = [], [], []
    for p in visibles(products):
        nombre = p.get("name_en") or ""
        if SUPLEMENTOS.search(nombre) or p.get("supplier") == "Productifi":
            sups.append(p)
            continue
        if len(fotos(p)) < 3:
            fuera.append((p["id"], "menos de 3 fotos"))
        elif OTRAS_MARCAS.search(nombre):
            fuera.append((p["id"], "nombre con marca de otra empresa"))
        else:
            aptas.append(p)
    return aptas, sups, fuera


def beneficio(p, plataforma):
    """Beneficio por venta con la comisión más alta de la plataforma. SOLO uso interno."""
    precio = num(p.get("price_usd"))
    envio = num(p.get("shipping_worst_usd") or p.get("shipping_usd"))
    return round(precio - comision(precio, plataforma, p) - num(p.get("cost_usd")) - envio, 2)


# ----------------------------------------------------------------------------- una función por plataforma
def filas_amazon(piezas):
    cab = ["item_sku", "parent_sku", "parent_child", "variation_theme", "item_name", "brand_name", "manufacturer",
           "product_description", "bullet_point1", "bullet_point2", "bullet_point3", "color_name", "size_name",
           "target_gender", "standard_price", "currency", "quantity", "fulfillment_latency", "condition_type",
           "external_product_id_type", "external_product_id", "main_image_url",
           *[f"other_image_url{i}" for i in range(1, 6)]]
    filas = []
    for p in piezas:
        im = fotos(p)[:6]
        im += [""] * (6 - len(im))
        base = [BRAND, MAKER, descripcion(p), *FEATS, color(p)]
        filas.append([sku(p), "", "parent", "Size", titulo(p), *base, "", genero(p), "", "", "", "", "", "", "", *im])
        for t in tallas(p):
            filas.append([sku(p, t), sku(p), "child", "Size", titulo(p, t), *base, t, genero(p),
                          f"{num(p.get('price_usd')):.2f}", "USD", 10, 7, "New", "GTIN exempt", "", *im])
    return cab, filas


def filas_walmart(piezas):
    cab = ["SKU", "Product Name", "Brand Name", "Product ID Type", "Product ID", "Selling Price", "Currency",
           "Site Description", "Key Features 1", "Key Features 2", "Key Features 3", "Main Image URL",
           *[f"Additional Image URL {i}" for i in range(1, 6)], "Color", "Clothing Size", "Gender", "Age Group",
           "Variant Group ID", "Variant Attribute Names", "Manufacturer", "Fulfillment Lag Time"]
    filas = []
    for p in piezas:
        im = fotos(p)[:6]
        im += [""] * (6 - len(im))
        for t in tallas(p):
            filas.append([sku(p, t), titulo(p, t), BRAND, "GTIN", "", f"{num(p.get('price_usd')):.2f}", "USD",
                          descripcion(p), *FEATS, *im, color(p), t, genero(p), "Adult", sku(p), "clothingSize",
                          MAKER, 5])
    return cab, filas


def filas_target(piezas):
    cab = ["Partner SKU", "Variation Group", "Title", "Brand", "Description", "Highlight 1", "Highlight 2",
           "Highlight 3", "Color", "Size", "Gender", "Age Group", "Price (USD)", "Primary Image URL",
           *[f"Alternate Image URL {i}" for i in range(1, 6)], "Barcode (GTIN/UPC)"]
    filas = []
    for p in piezas:
        im = fotos(p)[:6]
        im += [""] * (6 - len(im))
        for t in tallas(p):
            filas.append([sku(p, t), sku(p), titulo(p, t), BRAND, descripcion(p), *FEATS, color(p), t, genero(p),
                          "Adult", f"{num(p.get('price_usd')):.2f}", *im, ""])
    return cab, filas


EBAY_ACTION = "*Action(SiteID=US|Country=US|Currency=USD|Version=1193|CC=UTF-8)"


def filas_ebay(piezas):
    """Formato Seller Hub Reports (antes File Exchange): una fila padre y una fila por talla (Relationship=Variation).
    Plazo de manipulación 10 días y devolución como en la web (sin devoluciones por cambio de opinión;
    pieza dañada o equivocada: 30 días, reposición o reembolso gratis, a través de la garantía de eBay)."""
    cab = [EBAY_ACTION, "Custom label (SKU)", "Category ID", "Category Name", "Title", "Relationship",
           "Relationship details", "P:UPC", "Start price", "Quantity", "Item photo URL", "Condition ID",
           "Description", "Format", "Duration", "Max dispatch time", "Returns accepted option",
           "Shipping service 1 cost", "C:Brand", "C:Color", "C:Department", "C:Size", "C:Type"]
    filas = []
    for p in piezas:
        cid, cname = ebay_categoria(p)
        fotos_eb = "|".join(u.replace(" ", "%20") for u in fotos(p)[:12])
        precio = f"{num(p.get('price_usd')):.2f}"
        dep = {"Men": "Men", "Women": "Women"}.get(genero(p), "Unisex Adults")
        desc = descripcion_larga(p)
        ts = tallas(p)
        comun = [cid, cname, titulo(p, tope=80)]
        if len(ts) == 1:  # una sola talla: anuncio normal, sin variaciones
            filas.append(["Add", sku(p, ts[0]), *comun, "", "", "Does not apply", precio, 10, fotos_eb, 1000, desc,
                          "FixedPrice", "GTC", 10, "ReturnsNotAccepted", "0.00", BRAND, color(p), dep, ts[0], ""])
            continue
        filas.append(["Add", sku(p), *comun, "", f"Size={';'.join(ts)}", "", "", "", fotos_eb, 1000, desc,
                      "FixedPrice", "GTC", 10, "ReturnsNotAccepted", "0.00", BRAND, color(p), dep, "", ""])
        for t in ts:
            filas.append(["", sku(p, t), "", "", "", "Variation", f"Size={t}", "Does not apply", precio, 10, "", "",
                          "", "", "", "", "", "", "", "", "", "", ""])
    return cab, filas


def filas_tiktok(piezas):
    """Plantilla de carga masiva de TikTok Shop EE. UU. (una fila por variante). TikTok genera la plantilla
    oficial por categoría final en Seller Center: este archivo trae las mismas columnas de datos para
    copiarlas a esa plantilla. Peso y medidas del paquete: TikTok los exige y no están en la ficha → «comprobar»."""
    cab = ["Category (sugerida; la hoja exacta se elige al bajar la plantilla)", "Brand", "Product Name",
           "Product Description", "Seller SKU", "Variation 1 (Color)", "Variation 2 (Size)", "Retail Price (USD)",
           "Quantity", "Main Product Image", *[f"Product Image {i}" for i in range(2, 10)],
           "Package Weight (g)", "Package Length (cm)", "Package Width (cm)", "Package Height (cm)", "Gender"]
    filas = []
    for p in piezas:
        im = fotos(p)[:9]
        im += [""] * (9 - len(im))
        for t in tallas(p):
            filas.append([tiktok_categoria(p), BRAND, titulo(p, tope=80), descripcion_larga(p), sku(p, t), color(p), t,
                          f"{num(p.get('price_usd')):.2f}", 10, *im, "", "", "", "", genero(p)])
    return cab, filas


GENERADORES = {"amazon": filas_amazon, "walmart": filas_walmart, "target": filas_target,
               "ebay": filas_ebay, "tiktok_shop": filas_tiktok}


# ----------------------------------------------------------------------------- escritura
def escribir_csv(ruta, cab, filas, prefijo=None):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        if prefijo:
            f.write(prefijo + "\n")
        w = csv.writer(f)
        w.writerow(cab)
        w.writerows(filas)


def generar(products, out_dir=OUT_DIR, privado=None, resumen_path=None):
    """Rehace todos los archivos. Devuelve el resumen (sin costes)."""
    aptas, sups, fuera = seleccionar(products)
    resumen = {"fecha": NOW.strftime("%Y-%m-%d"), "a_la_venta": len(visibles(products)),
               "suplementos_aparte": len(sups), "fuera_reglas_generales": {}, "plataformas": {}}
    for _id, motivo in fuera:
        resumen["fuera_reglas_generales"][motivo] = resumen["fuera_reglas_generales"].get(motivo, 0) + 1
    interno = []
    for pl in PLATAFORMAS:
        piezas, sin_beneficio = [], []
        for p in aptas:
            (piezas if beneficio(p, pl) > 0 else sin_beneficio).append(p)
            interno.append([pl, p["id"], p.get("supplier"), p.get("cost_usd"), p.get("shipping_worst_usd"),
                            comision(num(p.get("price_usd")), pl, p), beneficio(p, pl)])
        cab, filas = GENERADORES[pl](piezas)
        ext = "csv"
        prefijo = "#INFO Version=1.0.0 Template=fx_category_template_EBAY_US" if pl == "ebay" else None
        escribir_csv(os.path.join(out_dir, f"{pl}.{ext}"), cab, filas, prefijo)
        resumen["plataformas"][pl] = {
            "piezas": len(piezas),
            "filas": len(filas),
            "fuera": {"menos de 3 fotos": sum(1 for _, m in fuera if m == "menos de 3 fotos"),
                      "nombre con marca de otra empresa": sum(1 for _, m in fuera if m.startswith("nombre")),
                      "beneficio <= 0 con la comisión más alta": len(sin_beneficio)},
            "ids_fuera_por_beneficio": sorted(p["id"] for p in sin_beneficio),
        }
    if privado:  # SOLO fuera del repositorio público
        escribir_csv(privado, ["plataforma", "id", "proveedor", "coste_usd", "envio_peor_usd", "comision_usd",
                               "beneficio_usd"], interno)
    ruta = resumen_path or os.path.join(ROOT, "data", "fichas_plataformas.json")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    return resumen


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    privado = argv[argv.index("--privado") + 1] if "--privado" in argv else None
    if privado and os.path.abspath(privado).startswith(os.path.abspath(ROOT) + os.sep):
        print("[fichas] --privado debe apuntar FUERA del repositorio (es público): se ignora")
        privado = None
    products = load_json("products.json", {"products": []}).get("products", [])
    r = generar(products, privado=privado)
    print(f"[fichas] a la venta {r['a_la_venta']} · suplementos aparte {r['suplementos_aparte']} · " +
          " · ".join(f"{k} {v['piezas']} piezas ({v['filas']} filas)" for k, v in r["plataformas"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
