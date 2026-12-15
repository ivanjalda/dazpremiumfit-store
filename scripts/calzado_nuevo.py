#!/usr/bin/env python3
"""
CALZADO DPF: descubre en Printify los modelos de zapatilla (hombre / mujer) y prepara los diseños con el logo
de cada línea. SOLO DPF (nada de otras marcas):
  - Hombre  → logo del TIGRE (línea Immortal Warrior).
  - Mujer   → logo del CONEJO (línea Tough Bitch).

Uso:
  python scripts/calzado_nuevo.py --descubrir   -> data/calzado_catalogo.json (modelos de calzado, tallas, zonas)
  python scripts/calzado_nuevo.py --disenos     -> crea en disenos/ los PNG transparentes (logo solo, sin caja)
Los productos se crean luego con design_factory.py y entran por el filtro (gate_producto.py) y la aprobación.
No manda nada a Telegram.
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, TODAY, env, load_json, printify, save_json  # noqa: E402

BRAND = os.path.join(ROOT, "assets", "brand")
DESIGNS = os.path.join(ROOT, "disenos")
SRC = {
    "tigre": ("disenos/dpf-tiger-gold__gorra-gorra-trucker-gorro-zapatillas-hombre-zapatillas-mujer.png", "logo-tigre.png"),
    "conejo": ("disenos/bunny-violet-gear__toalla-gimnasio-bolsa-gimnasio.png", "logo-conejo.png"),
}


def log(m):
    print(f"[calzado] {m}", flush=True)


def descubrir():
    if not env("PRINTIFY_TOKEN"):
        log("Sin PRINTIFY_TOKEN.")
        return 1
    cat = printify("/catalog/blueprints.json")
    rx = re.compile(r"sneaker|shoe|trainer|boot|slip|runner", re.I)
    out = []
    for bp in cat:
        if not rx.search(bp.get("title", "")):
            continue
        item = {"id": bp["id"], "title": bp["title"], "brand": bp.get("brand"), "model": bp.get("model"), "providers": []}
        try:
            provs = printify(f"/catalog/blueprints/{bp['id']}/print_providers.json") or []
        except Exception as e:
            item["error"] = str(e)[:120]
            out.append(item)
            continue
        for pv in provs[:4]:
            try:
                vs = printify(f"/catalog/blueprints/{bp['id']}/print_providers/{pv['id']}/variants.json").get("variants", [])
            except Exception as e:
                item["providers"].append({"id": pv["id"], "title": pv.get("title"), "error": str(e)[:100]})
                continue
            sizes = sorted({v.get("options", {}).get("size", "") for v in vs})
            colors = sorted({v.get("options", {}).get("color", "") for v in vs})
            areas = {}
            for v in vs:
                for ph in v.get("placeholders", []):
                    if ph.get("position") and ph.get("width"):
                        areas.setdefault(ph["position"], [ph["width"], ph["height"]])
            item["providers"].append({"id": pv["id"], "title": pv.get("title"), "variants": len(vs), "sizes": sizes,
                                      "colors": colors[:12], "areas": areas})
        out.append(item)
        log(f"{bp['id']} · {bp['title']} · {[(p.get('title'), p.get('variants')) for p in item['providers']]}")
    save_json("calzado_catalogo.json", {"fecha": TODAY, "modelos": out})
    log(f"{len(out)} modelos de calzado guardados en data/calzado_catalogo.json")
    return 0


def solo_logo(path):
    """Recorta SOLO el logo (sin el texto de debajo): el primer hueco transparente largo separa logo y texto."""
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    w, h = a.size
    bb = a.getbbox()
    rows = [a.crop((0, y, w, y + 1)).getbbox() is not None for y in range(h)]
    y0, hueco, y1 = bb[1], 0, bb[3]
    for y in range(bb[1], bb[3]):
        if rows[y]:
            hueco = 0
        else:
            hueco += 1
            if hueco > h * 0.03 and y > bb[1] + (bb[3] - bb[1]) * 0.30:
                y1 = y - hueco
                break
    logo = im.crop((bb[0], y0, bb[2], y1 + 1))
    return logo


def disenos():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import diseno_reglas as dr
    from PIL import Image
    os.makedirs(BRAND, exist_ok=True)
    for k, (src, dst) in SRC.items():
        lg = solo_logo(os.path.join(ROOT, src))
        lg, _ = dr.limpiar_png(lg)
        ok, m = dr.validar_png(lg)
        log(f"logo {k}: {lg.size} · {'OK' if ok else m}")
        lg.save(os.path.join(BRAND, dst), optimize=True)
    return 0


if __name__ == "__main__":
    if "--descubrir" in sys.argv:
        sys.exit(descubrir())
    if "--disenos" in sys.argv:
        sys.exit(disenos())
    print(__doc__)
