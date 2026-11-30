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

DESIGNS = os.path.join(ROOT, "disenos")
EXTS = (".png", ".jpg", ".jpeg")


def log(msg):
    print(f"[diseños] {msg}", flush=True)


def resolve_template(key, tpl, cache, catalog):
    """Encuentra en el catálogo de Printify el producto base, el taller y las variantes del color."""
    if key in cache and cache[key].get("v") == 2:
        return cache[key]
    matches = []
    # 1.º el nombre exacto, 2.º los nombres alternativos, 3.º todas las palabras del nombre (en cualquier orden)
    for want in [tpl["buscar"]] + list(tpl.get("alternativas") or []):
        want = want.lower()
        matches = [b for b in catalog if want in b.get("title", "").lower()]
        if not matches:
            words = [w for w in want.replace("(", " ").replace(")", " ").split() if len(w) > 2]
            matches = [b for b in catalog if words and all(w in b.get("title", "").lower() for w in words)]
        if matches:
            matches.sort(key=lambda b: (b.get("title", "").lower() != want, len(b.get("title", ""))))
            break
    if not matches:
        raise RuntimeError(f"no encuentro '{tpl['buscar']}' (ni sus alternativas) en el catálogo de Printify")
    bp = matches[0]
    providers = printify(f"/catalog/blueprints/{bp['id']}/print_providers.json")
    if not providers:
        raise RuntimeError(f"'{bp['title']}' no tiene talleres disponibles")
    pref = (tpl.get("taller") or "").lower()
    prov = next((p for p in providers if pref and pref in p.get("title", "").lower()), providers[0])
    vs = printify(f"/catalog/blueprints/{bp['id']}/print_providers/{prov['id']}/variants.json").get("variants", [])
    color = (tpl.get("color") or "").lower()
    chosen = [v for v in vs if not color or (v.get("options", {}).get("color", "").lower() == color)] or vs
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
                  "positions": positions, "areas": areas, "v": 2}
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
        holders.append({"position": front, "images": [dict(id=design_id,
                        **place(design_aspect, areas.get(front), 0.80, 0.74, 0.06))]})
    return [{"variant_ids": variant_ids, "placeholders": holders}]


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
    """Línea DPF Essential: solo el emblema DPF, pequeño y elegante (nunca se sale del área)."""
    areas = r.get("areas") or {}
    positions = r.get("positions") or [r.get("position", "front")]
    pos = "front" if "front" in positions else positions[0]
    k = tone(tpl)
    lg = tpl.get("logo") or {}
    asp = aspect_of(CHEST[k], 1.33)
    top = lg.get("top", 0.10)
    if top == "center":
        pl = place(asp, areas.get(pos), lg.get("w", 0.4), 0.6, 0.0)
        pl["y"] = 0.5
    else:
        pl = place(asp, areas.get(pos), lg.get("w", 0.32), 0.30, float(top))
    return [{"variant_ids": variant_ids, "placeholders": [{"position": pos, "images": [dict(id=chest_image(registry, k), **pl)]}]}]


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
                "print_areas": logo_print_areas(r, t, registry, r["variant_ids"]),
            }
            prod = printify(f"/shops/{shop}/products.json", body)
            basics[key] = {"product_id": prod.get("id"), "date": TODAY, "title": body["title"]}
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
    if not pending and not needs_fix and not basics_todo:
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
    for f in pending:
        if created_total >= limit:
            break
        entry = registry["files"].setdefault(f, {"status": "pendiente", "products": {}})
        title, raw_keys = parse_name(f)
        keys = split_template_keys(raw_keys, known) if raw_keys else tpls.get("por_defecto", [])
        keys = [k for k in keys if k in known]
        try:
            if not entry.get("image_id"):
                with open(os.path.join(DESIGNS, f), "rb") as fh:
                    b64 = base64.b64encode(fh.read()).decode()
                up = printify("/uploads/images.json", {"file_name": f, "contents": b64})
                entry["image_id"] = up["id"]
                log(f"Diseño subido a Printify: {f}")
            for key in keys:
                if key in entry["products"] or created_total >= limit:
                    continue
                t = known[key]
                try:
                    r = resolve_template(key, t, cache, catalog)
                except Exception as te:  # una plantilla que falla no frena las demás
                    entry.setdefault("skipped", {})[key] = str(te)[:150]
                    log(f"Plantilla '{key}' saltada: {str(te)[:150]}")
                    continue
                body = {
                    "title": f"{title} {t.get('nombre_en', key.title())}",
                    "description": f"DAZ Premium Fit — {title}. Made to order.",
                    "tags": ["dpf", t.get("tipo", key), t.get("para", "unisex"), slug(title)],
                    "blueprint_id": r["blueprint_id"],
                    "print_provider_id": r["provider_id"],
                    "variants": [{"id": v, "price": 4999, "is_enabled": True} for v in r["variant_ids"]],
                    "print_areas": brand_print_areas(r, t, entry["image_id"], aspect_of(os.path.join(DESIGNS, f)),
                                                     registry, r["variant_ids"]),
                }
                prod = printify(f"/shops/{shop}/products.json", body)
                entry["products"][key] = prod.get("id")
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
