#!/usr/bin/env python3
"""
DAZ Premium Fit — Fábrica de productos a partir de tus diseños (solo Python estándar).

Tú solo pones el diseño:
  - lo subes a la carpeta disenos/   o
  - lo mandas al bot de Telegram como ARCHIVO con el texto "DISEÑO".

Este script, cada hora:
  1. Busca diseños nuevos en disenos/.
  2. Los sube a Printify.
  3. Crea un producto por cada plantilla (camiseta, sudadera, cojín...) de data/plantillas.json.
  4. Printify genera solo las fotos de muestra. El motor de la tienda importa los productos,
     los clasifica en su sección, les pone precio, texto de lujo y enlace de pago.

Necesita los secretos PRINTIFY_TOKEN y PRINTIFY_SHOP_ID. Sin ellos no hace nada.
"""

import base64
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import NOW, ROOT, TODAY, env, load_json, notify, printify, printify_shop_id, save_json, slug  # noqa: E402
import diseno_reglas as dr  # noqa: E402  (tamaños por tipo de prenda, PNG transparente, sin marcas ajenas)

DESIGNS = os.path.join(ROOT, "disenos")
EXTS = (".png", ".jpg", ".jpeg")


def log(msg):
    print(f"[diseños] {msg}", flush=True)


MAX_PER_MODEL = 3  # nunca más de 3 productos del mismo modelo (aunque cambie el color o el logo)
# calzado de marca (tigre = hombre, conejo = mujer): hasta 6 diseños por modelo (zapatilla robusta de malla / piel)
MAX_BY_BP = {1219: 6, 1072: 6, 2768: 6}


def _tokens(t):
    return re.findall(r"[a-z0-9]+", (t or "").lower())


def _contiene(want, title):
    """«men's low-top…» NO está dentro de «women's low-top…»: se compara por palabras completas y seguidas."""
    w, t = _tokens(want), _tokens(title)
    return bool(w) and any(t[i:i + len(w)] == w for i in range(len(t) - len(w) + 1))


def _genero_ok(para, title):
    """Un modelo de mujer nunca se usa para una plantilla de hombre (ni al revés). «unisex» vale para los dos."""
    t = set(_tokens(title))
    mujer = bool(t & {"women", "womens", "woman", "ladies", "girls", "kids", "youth"})
    hombre = ("men" in t or "mens" in t) and not mujer
    if para == "men":
        return not mujer
    if para == "women":
        return not hombre
    return True


def candidates(tpl, catalog):
    """Todos los modelos de Printify que sirven para esta plantilla, del más exacto al menos.
    Respeta el género de la plantilla (antes «Men's Low-Top…» encontraba el modelo de MUJER por estar dentro del texto)."""
    out = []
    para = (tpl.get("para") or "").lower()
    for want in [tpl["buscar"]] + list(tpl.get("alternativas") or []):
        want = want.lower()
        m = [b for b in catalog if _contiene(want, b.get("title", ""))]
        words = [w for w in want.replace("(", " ").replace(")", " ").split() if len(w) > 2]
        m += [b for b in catalog if words and all(w in _tokens(b.get("title", "")) or w in b.get("title", "").lower()
                                                   for w in words)]
        m = [b for b in m if _genero_ok(para, b.get("title", ""))]
        m.sort(key=lambda b: (b.get("title", "").lower() != want, len(b.get("title", ""))))
        for b in m:
            if b["id"] not in {x["id"] for x in out}:
                out.append(b)
    return out


def resolve_template(key, tpl, cache, catalog, full=None):
    """Encuentra en el catálogo de Printify el producto base, el taller y las variantes del color.
    Si un modelo ya tiene 3 productos, pasa al siguiente modelo parecido (variedad, no repetir)."""
    full = full or set()
    if key in cache and cache[key].get("v") == 3 and cache[key].get("blueprint_id") not in full:
        return cache[key]
    cands = candidates(tpl, catalog)
    if not cands:
        raise RuntimeError(f"no encuentro '{tpl['buscar']}' (ni sus alternativas) en el catálogo de Printify")
    cands = [b for b in cands if b["id"] not in full]
    if not cands:
        raise RuntimeError("MODELOS LLENOS: ya hay 3 productos de cada modelo de esta prenda")
    color = (tpl.get("color") or "").lower()
    chosen, bp, prov = [], None, None
    for bp in cands[:6]:
        providers = printify(f"/catalog/blueprints/{bp['id']}/print_providers.json")
        if not providers:
            continue
        pref = (tpl.get("taller") or "").lower()
        prov = next((p for p in providers if pref and pref in p.get("title", "").lower()), providers[0])
        vs = printify(f"/catalog/blueprints/{bp['id']}/print_providers/{prov['id']}/variants.json").get("variants", [])
        chosen = [v for v in vs if not color or (v.get("options", {}).get("color", "").lower() == color)]
        if chosen:
            break
    if not chosen:
        if color:
            raise RuntimeError(f"'{cands[0]['title']}' no tiene el color {tpl.get('color')}")
        raise RuntimeError(f"'{cands[0]['title']}' no tiene talleres disponibles")
    chosen = chosen[:100]
    positions, areas = [], {}
    for v in chosen:
        for ph in v.get("placeholders", []):
            pos = ph.get("position")
            if pos not in positions:
                positions.append(pos)
            if pos and pos not in areas and ph.get("width") and ph.get("height"):
                areas[pos] = [ph["width"], ph["height"]]
    position = "front" if "front" in positions else (positions[0] if positions else "front")
    cache[key] = {"blueprint_id": bp["id"], "blueprint": bp["title"], "provider_id": prov["id"],
                  "provider": prov.get("title", ""), "variant_ids": [v["id"] for v in chosen], "position": position,
                  "positions": positions, "areas": areas, "v": 3, "para": tpl.get("para", "")}
    log(f"Plantilla '{key}' → {bp['title']} · {prov.get('title', '')} · {len(chosen)} variantes")
    return cache[key]


# ------------------------------------------------ colocación de marca (como Gymshark, Nike, YoungLA…)
# Delante: logo DPF pequeño en el pecho (~9 cm). Detrás: el diseño grande, siempre dentro del área.
CHEST = {"light": os.path.join(ROOT, "assets", "brand", "dpf-chest-light.png"),
         "dark": os.path.join(ROOT, "assets", "brand", "dpf-chest-dark.png")}
LAYOUT_V = 3


def aspect_of(path, default=0.85):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.width / im.height
    except Exception:
        return default


def _aspecto(path):
    try:
        im = diseno_limpio(path)
        return im.width / im.height
    except Exception:
        return aspect_of(path)


def place(aspect, area, max_w, max_h, top, x=0.5):
    """Escala y posición (Printify: scale = ancho del dibujo / ancho del área) sin salirse nunca del área."""
    aw, ah = (area or [4000, 4800])
    w = min(max_w, max_h * aspect * ah / aw)
    h = w * aw / aspect / ah
    return {"x": x, "y": round(top + h / 2, 4), "scale": round(w, 4), "angle": 0}


def tone(tpl):
    return "dark" if (tpl.get("color") or "black").lower() in ("white", "solid white", "natural", "ash") else "light"


def chest_image(registry, kind):
    """Sube una sola vez el logo de pecho a Printify y guarda su número."""
    ids = registry.setdefault("chest", {})
    if not ids.get(kind):
        with open(CHEST[kind], "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode()
        ids[kind] = printify("/uploads/images.json", {"file_name": os.path.basename(CHEST[kind]), "contents": b64})["id"]
        log(f"Logo de pecho subido a Printify ({kind})")
    return ids[kind]


def brand_print_areas(r, tpl, design_id, design_aspect, registry, variant_ids):
    """Delante el logo de pecho; detrás el diseño grande. Sin espalda: el diseño mediano en el pecho."""
    areas = r.get("areas") or {}
    positions = r.get("positions") or [r.get("position", "front")]
    front = "front" if "front" in positions else positions[0]
    holders = []
    if False and "back" in positions:  # v3: diseño GRANDE delante (lo que se ve en la foto)
        k = tone(tpl)
        holders.append({"position": front, "images": [dict(id=chest_image(registry, k),
                        **place(aspect_of(CHEST[k], 1.33), areas.get(front), 0.26, 0.18, 0.06))]})
        holders.append({"position": "back", "images": [dict(id=design_id,
                        **place(design_aspect, areas.get("back"), 0.80, 0.78, 0.07))]})
    else:
        tipo = dr.tipo_de(tpl.get("tipo") or tpl.get("nombre_en") or "")
        w = dr.ajustar(None, tipo)                      # ni diminuto ni gigante: ancho propio de cada prenda
        holders.append({"position": front, "images": [dict(id=design_id,
                        **place(design_aspect, areas.get(front), w, dr.alto_max(tipo), 0.06))]})
    return [{"variant_ids": variant_ids, "placeholders": holders}]


# ------------------------------------------------ estampado ENTERO (leggings, faldas, zapatillas, botellas…)
# El diseño va centrado sobre un fondo de marca que cubre TODA la prenda: nunca zonas en blanco.
BG = {"men": (11, 11, 11), "women": (20, 10, 28), "emblem": (11, 11, 11)}
ACCENT = {"men": (200, 16, 46), "women": (176, 60, 200), "emblem": (212, 175, 55)}


def line_of(fname):
    n = fname.lower()
    return "women" if re.search(r"tough|bitch|girl|queen|bunny|glutes|slay|elegance", n) else \
        "men" if re.search(r"immortal|warrior|beast|tiger|built|discipline|fight|no-excuses|outwork", n) else "emblem"


_DISENOS_LIMPIOS = {}


def diseno_limpio(path):
    """Diseño listo para imprimir: PNG transparente (solo letras / dibujo, SIN caja), recortado y validado.
    Lanza RuntimeError si no se puede dejar bien (entonces ese diseño no se convierte en producto)."""
    from PIL import Image
    if dr and not dr.sin_marcas_ajenas(path):
        raise RuntimeError(f"el nombre del archivo delata una herramienta de IA o un banco de imágenes: {os.path.basename(path)}")
    if path not in _DISENOS_LIMPIOS:
        im, cambios = dr.limpiar_png(Image.open(path))
        ok, motivos = dr.validar_png(im)
        if not ok:
            raise RuntimeError("diseño no válido para imprimir: " + "; ".join(motivos))
        if cambios:
            log(f"Diseño {os.path.basename(path)} limpiado: {', '.join(cambios)}")
        _DISENOS_LIMPIOS[path] = im
    return _DISENOS_LIMPIOS[path]


def full_bleed(design_path, aw, ah, line, with_design, tipo="accesorio"):
    """Imagen del tamaño exacto del área: color de marca LISO (sin rayas: así no se ve un rectángulo ni costuras entre
    zonas) + diseño transparente centrado, con el tamaño propio del tipo de prenda."""
    from PIL import Image
    k = 2400 / max(aw, ah)
    W, H = max(64, int(aw * k)), max(64, int(ah * k))
    bg = Image.new("RGB", (W, H), BG[line])
    if with_design:
        art = diseno_limpio(design_path).convert("RGBA")
        narrow = W / H < 0.55
        pr = dr.PRESETS.get(tipo, dr.PRESETS["accesorio"])
        max_w, max_h = (pr["w"] * W, pr["h"] * H) if narrow else (min(pr["max"], pr["w"] + 0.12) * W, 0.70 * H)
        r = min(max_w / art.width, max_h / art.height)
        art = art.resize((max(1, int(art.width * r)), max(1, int(art.height * r))), Image.LANCZOS)
        cy = int(H * 0.30) if narrow else H // 2      # en piernas: a la altura del muslo
        bg.paste(art, ((W - art.width) // 2, cy - art.height // 2), art)
    return bg


def full_print_areas(r, design_path, registry, variant_ids, fname, tipo=None):
    """Todas las zonas de impresión cubiertas; el diseño en las caras principales, fondo de marca en el resto."""
    import io
    areas = r.get("areas") or {}
    positions = r.get("positions") or list(areas) or ["front"]
    line = line_of(fname)
    tipo = tipo or dr.tipo_de(fname)
    up = registry.setdefault("full_uploads", {})
    holders = []
    for pos in positions:
        aw, ah = areas.get(pos) or [4000, 4800]
        main = not re.search(r"back|sleeve|hood|pocket|waist|strap|tongue|heel|lining|inside|label|side", pos)
        key = f"v3|{fname}|{aw}x{ah}|{int(main)}|{line}|{tipo}"
        if key not in up:
            img = full_bleed(design_path, aw, ah, line, main, tipo)
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=90)
            up[key] = printify("/uploads/images.json", {"file_name": f"full-{len(up)}.jpg",
                                                         "contents": base64.b64encode(buf.getvalue()).decode()})["id"]
        holders.append({"position": pos, "images": [{"id": up[key], "x": 0.5, "y": 0.5, "scale": 1, "angle": 0}]})
    return [{"variant_ids": variant_ids, "placeholders": holders}]


# colores oscuros (los diseños son claros: nunca blanco sobre blanco). Cada prenda y color, como mucho 2 veces.
DARK_COLORS = ["Black", "Navy", "Maroon", "Military Green", "Dark Heather", "Charcoal", "Forest Green",
               "Dark Grey Heather", "Dark Chocolate", "True Royal", "Purple", "Team Purple", "Heather Navy", "Red"]


def pick_color(key, tpl, registry):
    """El color menos usado de esa prenda que aún no tenga 2 diseños."""
    if not tpl.get("color"):
        return None
    used = registry.setdefault("color_count", {}).setdefault(key, {})
    opts = [tpl["color"]] + [c for c in (tpl.get("colores") or DARK_COLORS) if c != tpl["color"]]
    free = [c for c in opts if used.get(c, 0) < 2 and c not in registry.get("color_missing", {}).get(key, [])]
    # Tendencias (data/tendencias.json, solo si tiene menos de 3 días): a igualdad de uso se prefiere el color en alza.
    # Sin archivo, v es None y el orden es EXACTAMENTE el de antes. Los límites (2 por color) no cambian.
    v = _tendencias()
    return sorted(free, key=lambda c: (used.get(c, 0), -_afinidad(c, v)))[0] if free else "LLENO"


def _tendencias():
    """Tendencias vigentes (abstractas, sin marcas ajenas) o None. Nunca da error."""
    try:
        import tendencias
        return tendencias.vigentes()
    except Exception:
        return None


def _afinidad(color, v):
    if not v:
        return 0
    try:
        import tendencias
        return tendencias.afinidad_color(color, v)
    except Exception:
        return 0


def areas_of_product(prod, memo):
    """Posiciones y tamaños de impresión del taller con el que SE CREÓ el producto (no el de la plantilla actual)."""
    key = (prod.get("blueprint_id"), prod.get("print_provider_id"))
    if key not in memo:
        vs = printify(f"/catalog/blueprints/{key[0]}/print_providers/{key[1]}/variants.json").get("variants", [])
        positions, areas = [], {}
        for v in vs:
            for ph in v.get("placeholders", []):
                pos = ph.get("position")
                if pos and pos not in positions:
                    positions.append(pos)
                if pos and pos not in areas and ph.get("width") and ph.get("height"):
                    areas[pos] = [ph["width"], ph["height"]]
        memo[key] = {"positions": positions or ["front"], "areas": areas,
                     "position": "front" if "front" in positions else (positions[0] if positions else "front")}
    return memo[key]


def logo_print_areas(r, tpl, registry, variant_ids):
    """Línea DPF Essential: el emblema DPF grande y bien visible (nunca se sale del área)."""
    areas = r.get("areas") or {}
    positions = r.get("positions") or [r.get("position", "front")]
    pos = "front" if "front" in positions else positions[0]
    k = tone(tpl)
    lg = tpl.get("logo") or {}
    asp = aspect_of(CHEST[k], 1.33)
    top = lg.get("top", 0.10)
    tipo = dr.tipo_de(tpl.get("tipo") or tpl.get("nombre_en") or "")
    # el emblema DPF: visible pero proporcionado (antes se forzaba >= 60 % del ancho: gorras y bolsas salían gigantes)
    w = dr.ajustar(max(lg.get("w", 0.4) * 1.3, dr.PRESETS["pecho"]["min"]), tipo)
    if top == "center":
        pl = place(asp, areas.get(pos), w, dr.alto_max(tipo), 0.0)
        pl["y"] = 0.5
    else:
        pl = place(asp, areas.get(pos), w, dr.alto_max(tipo), float(top))
    return [{"variant_ids": variant_ids, "placeholders": [{"position": pos, "images": [dict(id=chest_image(registry, k), **pl)]}]}]


def emblem_file():
    for f in sorted(os.listdir(DESIGNS)) if os.path.isdir(DESIGNS) else []:
        if f.startswith("dpf-gold-emblem") or f.startswith("dpf-emblem__"):
            return f
    return None


def basic_areas(r, t, registry, variant_ids):
    """Prenda estampada entera (sin color): fondo de marca entero + emblema grande. Si no, logo grande."""
    em = emblem_file()
    if not t.get("color") and em:
        return full_print_areas(r, os.path.join(DESIGNS, em), registry, variant_ids, em,
                                dr.tipo_de(t.get("tipo") or t.get("nombre_en") or ""))
    return logo_print_areas(r, t, registry, variant_ids)


def relayout_v4(registry, known, shop, budget=60):
    """Arregla lo ya creado: prendas estampadas enteras que salieron en blanco y logos pequeños → fondo de
    marca entero y logo grande. Poco a poco (budget por vuelta) para no saturar Printify."""
    done, memo = 0, {}
    jobs = []
    for k, b in (registry.get("basics") or {}).items():
        if b.get("product_id") and b.get("layout") != 4 and k in known:
            jobs.append(("basic", k, b, None))
    for f, e in (registry.get("files") or {}).items():
        for k, pid in (e.get("products") or {}).items():
            if pid and k in known and not known[k].get("color") and k not in (e.get("v4") or []):
                jobs.append(("file", k, e, f))
    for kind, k, holder, f in jobs:
        if done >= budget:
            break
        pid = holder.get("product_id") if kind == "basic" else holder["products"][k]
        try:
            prod = printify(f"/shops/{shop}/products/{pid}.json")
            r = areas_of_product(prod, memo)
            vids = [v["id"] for v in prod.get("variants", [])]
            if kind == "basic":
                pa = basic_areas(r, known[k], registry, vids)
            else:
                pa = full_print_areas(r, os.path.join(DESIGNS, f), registry, vids, f,
                                      dr.tipo_de(known[k].get("tipo") or k))
            printify(f"/shops/{shop}/products/{pid}.json", {"print_areas": pa}, method="PUT")
            if kind == "basic":
                holder["layout"] = 4
            else:
                holder.setdefault("v4", []).append(k)
            done += 1
            time.sleep(1.2)
        except Exception as ex:
            log(f"No pude arreglar {k} ({pid}): {str(ex)[:150]}")
            if kind == "basic":
                holder["layout"] = 4  # no insistir cada hora con uno roto
            else:
                holder.setdefault("v4", []).append(k)
    if done:
        log(f"Arreglados {done} productos: estampado entero sin blanco y logo grande")
    return done


def model_counts(registry, cache):
    """Cuántos productos hay ya de cada modelo de Printify (para no pasar de 3)."""
    mc = registry.get("model_count")
    if mc is None:
        mc = {}
        for e in (registry.get("files") or {}).values():
            for k, pid in (e.get("products") or {}).items():
                if not pid:
                    continue
                c = cache.get(k) or next((v for ck, v in cache.items() if ck.startswith(k + "|")), None)
                if c and c.get("blueprint_id"):
                    mc[str(c["blueprint_id"])] = mc.get(str(c["blueprint_id"]), 0) + 1
        registry["model_count"] = mc
    return mc


def make_basics(registry, tpls, known, cache, catalog, shop, budget):
    """Crea UNA vez cada producto de la línea DPF Essential (joggers, shorts, gorra, bolsa...)."""
    made = 0
    basics = registry.setdefault("basics", {})
    for key in tpls.get("basicos", []):
        if made >= budget or key not in known or basics.get(key, {}).get("product_id"):
            continue
        if basics.get(key, {}).get("error_date") == TODAY:
            continue
        t = known[key]
        try:
            r = resolve_template(key, t, cache, catalog)
            body = {
                "title": f"DPF Essential {t.get('nombre_en', key.title())}",
                "description": "DAZ Premium Fit — DPF Essential. Training gear with the DPF emblem. Made to order.",
                "tags": ["dpf", "dpf essential", t.get("tipo", key), t.get("para", "unisex")],
                "blueprint_id": r["blueprint_id"],
                "print_provider_id": r["provider_id"],
                "variants": [{"id": v, "price": 4999, "is_enabled": True} for v in r["variant_ids"]],
                "print_areas": basic_areas(r, t, registry, r["variant_ids"]),
            }
            prod = printify(f"/shops/{shop}/products.json", body)
            basics[key] = {"product_id": prod.get("id"), "date": TODAY, "title": body["title"], "layout": 4}
            made += 1
            log(f"DPF Essential creado: {body['title']}")
            time.sleep(1.5)
        except Exception as ex:
            basics[key] = {"error": str(ex)[:200], "error_date": TODAY}
            log(f"DPF Essential '{key}' pendiente: {str(ex)[:160]}")
    if made:
        notify(f"✦ Línea DPF Essential: {made} productos nuevos con el emblema DPF "
               f"({', '.join(k for k in basics if basics[k].get('date') == TODAY)}). Salen en la web en la próxima vuelta.")
    return made


def fix_existing(registry, known, cache, catalog, shop):
    """Una sola vez: recoloca los productos ya creados y borra los repetidos (mismo nombre)."""
    done, areas_cache = 0, {}
    for f, e in registry.get("files", {}).items():
        if e.get("layout") == LAYOUT_V or not e.get("image_id"):
            continue
        asp = aspect_of(os.path.join(DESIGNS, f))
        ok = True
        for key, pid in list((e.get("products") or {}).items()):
            if key not in known or not pid:
                continue
            try:
                prod = printify(f"/shops/{shop}/products/{pid}.json")
                r = areas_of_product(prod, areas_cache)
                # Printify exige que la colocación cubra TODAS las variantes del producto (activas o no)
                vids = [v["id"] for v in prod.get("variants", [])]
                printify(f"/shops/{shop}/products/{pid}.json",
                         {"print_areas": brand_print_areas(r, known[key], e["image_id"], asp, registry, vids)}, method="PUT")
                done += 1
                time.sleep(1.2)
            except Exception as ex:
                ok = False
                log(f"No pude recolocar {f} / {key}: {str(ex)[:160]}")
        if ok:
            e["layout"] = LAYOUT_V
    # repetidos: productos DPF de Printify con el mismo nombre que no están en el registro
    if not registry.get("dedupe_done"):
        keep = {pid for e in registry.get("files", {}).values() for pid in (e.get("products") or {}).values()}
        seen, removed, page = {}, 0, 1
        try:
            while True:
                res = printify(f"/shops/{shop}/products.json?limit=50&page={page}")
                for prod in res.get("data", []):
                    if "dpf" not in [t.lower() for t in prod.get("tags", [])]:
                        continue
                    seen.setdefault(prod.get("title", "").strip().lower(), []).append(prod["id"])
                if not res.get("next_page_url") or page >= 40:
                    break
                page += 1
            for title, ids in seen.items():
                if len(ids) < 2:
                    continue
                stay = next((i for i in ids if i in keep), ids[0])
                for i in ids:
                    if i != stay and i not in keep:
                        printify(f"/shops/{shop}/products/{i}.json", method="DELETE")
                        removed += 1
                        log(f"Repetido borrado en Printify: {title}")
                        time.sleep(1)
            registry["dedupe_done"] = TODAY
        except Exception as ex:
            log(f"Limpieza de repetidos pendiente: {str(ex)[:160]}")
        if removed:
            notify(f"🧹 Diseño DPF: borré {removed} productos repetidos en Printify.")
    if done:
        notify(f"✦ Diseño DPF: {done} prendas recolocadas como marca (logo pequeño en el pecho y diseño en la espalda).")


def parse_name(filename):
    stem = os.path.splitext(filename)[0]
    name, _, tpls = stem.partition("__")
    name = re.sub(r"^\d{4}-\d{2}-\d{2}_", "", name)  # la fecha del archivo no va en el nombre del producto
    title = " ".join(w.capitalize() for w in re.split(r"[-_ ]+", name) if w)
    keys = [k for k in re.split(r"[-,]+", tpls) if k] if tpls else []
    return title or "DPF", keys


def split_template_keys(raw, known):
    """'camiseta-sudadera-capucha' → ['camiseta', 'sudadera-capucha'] (elige siempre la plantilla más larga)."""
    parts, out, i = raw, [], 0
    while i < len(parts):
        for j in range(len(parts), i, -1):
            cand = "-".join(parts[i:j])
            if cand in known:
                out.append(cand)
                i = j
                break
        else:
            i += 1
    return out


def main():
    if not env("PRINTIFY_TOKEN") or not printify_shop_id():
        log("Sin PRINTIFY_TOKEN: no se crean productos todavía.")
        return 0
    cfg = load_json("config.json", {})
    if not cfg.get("design_factory", {}).get("enabled", True):
        return 0
    # cada día entran unos 48 productos nuevos (2 por sección): 30 por hora da margen de sobra
    limit = max(int(cfg.get("design_factory", {}).get("max_new_products_per_run", 12) or 12), 30)
    tpls = load_json("plantillas.json", {})
    known = tpls.get("plantillas", {})
    registry = load_json("disenos.json", {"files": {}})
    cache = load_json("plantillas_resueltas.json", {})
    shop = printify_shop_id()
    files = sorted(f for f in os.listdir(DESIGNS) if f.lower().endswith(EXTS)) if os.path.isdir(DESIGNS) else []
    def waiting(f):
        e = registry["files"].get(f, {})
        if e.get("status") == "hecho":
            return False
        return not (e.get("status") == "error" and e.get("date") == TODAY)  # un error se reintenta al día siguiente
    pending = [f for f in files if waiting(f)]
    needs_fix = any(e.get("layout") != LAYOUT_V and e.get("image_id") for e in registry.get("files", {}).values()) \
        or not registry.get("dedupe_done")
    basics_todo = [k for k in tpls.get("basicos", []) if k in known
                   and not registry.get("basics", {}).get(k, {}).get("product_id")
                   and registry.get("basics", {}).get(k, {}).get("error_date") != TODAY]
    relayout_todo = any(b.get("product_id") and b.get("layout") != 4 for b in (registry.get("basics") or {}).values()) \
        or any(pid and k in known and not known[k].get("color") and k not in (e.get("v4") or [])
               for e in registry.get("files", {}).values() for k, pid in (e.get("products") or {}).items())
    if not pending and not needs_fix and not basics_todo and not relayout_todo:
        log("No hay diseños nuevos.")
        return 0
    catalog = printify("/catalog/blueprints.json")
    if needs_fix:
        try:
            fix_existing(registry, known, cache, catalog, shop)
        except Exception as ex:
            log(f"Recolocación pendiente: {str(ex)[:160]}")
        save_json("disenos.json", registry)
        save_json("plantillas_resueltas.json", cache)
    created_total = 0
    if basics_todo:
        created_total += make_basics(registry, tpls, known, cache, catalog, shop, limit)
        save_json("disenos.json", registry)
        save_json("plantillas_resueltas.json", cache)
    try:
        relayout_v4(registry, known, shop)
    except Exception as ex:
        log(f"Arreglo de diseños pendiente: {str(ex)[:160]}")
    save_json("disenos.json", registry)
    mc = model_counts(registry, cache)
    full_models = lambda: {int(b) for b, n in mc.items() if n >= MAX_BY_BP.get(int(b), MAX_PER_MODEL)}
    for f in pending:
        if created_total >= limit:
            break
        entry = registry["files"].setdefault(f, {"status": "pendiente", "products": {}})
        title, raw_keys = parse_name(f)
        keys = split_template_keys(raw_keys, known) if raw_keys else tpls.get("por_defecto", [])
        keys = [k for k in keys if k in known]
        try:
            if not entry.get("image_id"):
                import io
                buf = io.BytesIO()
                diseno_limpio(os.path.join(DESIGNS, f)).save(buf, "PNG", optimize=True)   # transparente y validado
                b64 = base64.b64encode(buf.getvalue()).decode()
                up = printify("/uploads/images.json", {"file_name": f, "contents": b64})
                entry["image_id"] = up["id"]
                log(f"Diseño subido a Printify: {f}")
            for key in keys:
                if key in entry["products"] or created_total >= limit:
                    continue
                t = dict(known[key])
                r = None
                for _ in range(6):  # prueba colores hasta dar con uno que exista y no esté repetido 2 veces
                    color = pick_color(key, t, registry)
                    if color == "LLENO":
                        break
                    if color:
                        t["color"] = color
                    try:
                        r = resolve_template(f"{key}|{color}" if color else key, t, cache, catalog, full_models())
                        break
                    except Exception as te:
                        if "MODELOS LLENOS" in str(te):
                            entry.setdefault("skipped", {})[key] = "ya hay 3 de cada modelo de esta prenda"
                            log(f"'{key}': todos sus modelos tienen ya 3 productos, se salta (variedad)")
                            break
                        if color and "no tiene el color" in str(te):
                            registry.setdefault("color_missing", {}).setdefault(key, []).append(color)
                            continue
                        entry.setdefault("skipped", {})[key] = str(te)[:150]
                        log(f"Plantilla '{key}' saltada: {str(te)[:150]}")
                        break
                if not r:
                    if color == "LLENO":
                        entry.setdefault("skipped", {})[key] = "ya hay 2 de cada color: se usa otra prenda"
                        log(f"'{key}': ya hay 2 diseños en cada color, se salta (calidad)")
                    continue
                full = not known[key].get("color")  # plantilla estampada entera (AOP, calzado, botella…)
                body = {
                    "title": f"{title} {t.get('nombre_en', key.title())}",
                    "description": f"DAZ Premium Fit — {title}. Made to order.",
                    "tags": ["dpf", t.get("tipo", key), t.get("para", "unisex"), slug(title)],
                    "blueprint_id": r["blueprint_id"],
                    "print_provider_id": r["provider_id"],
                    "variants": [{"id": v, "price": 4999, "is_enabled": True} for v in r["variant_ids"]],
                    "print_areas": (full_print_areas(r, os.path.join(DESIGNS, f), registry, r["variant_ids"], f,
                                                     dr.tipo_de(t.get("tipo") or key)) if full else
                                    brand_print_areas(r, t, entry["image_id"], _aspecto(os.path.join(DESIGNS, f)),
                                                      registry, r["variant_ids"])),
                }
                prod = printify(f"/shops/{shop}/products.json", body)
                entry["products"][key] = prod.get("id")
                mc[str(r["blueprint_id"])] = mc.get(str(r["blueprint_id"]), 0) + 1
                if t.get("color"):
                    cc = registry.setdefault("color_count", {}).setdefault(key, {})
                    cc[t["color"]] = cc.get(t["color"], 0) + 1
                entry["layout"] = LAYOUT_V
                created_total += 1
                log(f"Producto creado: {body['title']}")
                time.sleep(1.5)
            missing = [k for k in keys if k not in entry["products"] and k not in entry.get("skipped", {})]
            entry["status"] = "hecho" if not missing else "pendiente"
            entry["date"] = TODAY
            if entry["status"] == "hecho":
                notify(f"✦ Diseño «{title}» convertido en {len(entry['products'])} productos "
                       f"({', '.join(entry['products'])}). Aparecerán en la web en la próxima actualización.")
        except Exception as e:
            entry["status"] = "error"
            entry["date"] = TODAY
            entry["error"] = str(e)[:300]
            log(f"Error con {f}: {str(e)[:200]}")
            notify(f"⚠️ No pude crear los productos del diseño «{title}»: {str(e)[:300]}")
        save_json("disenos.json", registry)
        save_json("plantillas_resueltas.json", cache)
    return 0


if __name__ == "__main__":
    sys.exit(main())
