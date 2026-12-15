#!/usr/bin/env python3
"""
CALZADO DPF: descubre en Printify los modelos de zapatilla (hombre / mujer) y prepara los diseños con el logo
de cada línea. SOLO DPF (nada de otras marcas):
  - Hombre  → logo del TIGRE (línea Immortal Warrior).
  - Mujer   → logo del CONEJO (línea Tough Bitch).

Uso:
  python scripts/calzado_nuevo.py --descubrir   -> data/calzado_catalogo.json (modelos de calzado, tallas, zonas)
  python scripts/calzado_nuevo.py --disenos     -> crea en disenos/ los PNG transparentes (logo solo, sin caja):
        3 zapatillas de HOMBRE con el tigre (oro, rojo, blanco) y 3 de MUJER con el conejo (violeta, rosa, oro)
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


# colores de marca permitidos (rojo DPF, oro, blanco, violeta y rosa de la línea de mujer)
COLORES = {
    "tigre": {"gold": None, "red": (228, 0, 43), "white": (245, 245, 245)},     # None = color original del logo
    "conejo": {"violet": None, "pink": (240, 110, 170), "gold": (212, 175, 55)},
}
# (logo, color, archivo de destino): hombre = tigre en zapatilla de hombre; mujer = conejo en zapatilla de mujer
NUEVOS = [
    ("tigre", "gold", "immortal-warrior-tiger-gold__zapatillas-hombre-malla"),
    ("tigre", "red", "immortal-warrior-tiger-red__zapatillas-hombre-malla"),
    ("tigre", "white", "immortal-warrior-tiger-white__zapatillas-hombre-malla"),
    ("conejo", "violet", "tough-bitch-bunny-violet__zapatillas-mujer"),
    ("conejo", "pink", "tough-bitch-bunny-pink__zapatillas-mujer"),
    ("conejo", "gold", "tough-bitch-bunny-gold__zapatillas-mujer"),
]


def recolor(im, rgb):
    """Mismo logo, otro color de marca (solo cambia el relleno; la forma y la transparencia son las del original)."""
    from PIL import Image
    out = Image.new("RGBA", im.size, tuple(rgb) + (0,))
    out.putalpha(im.getchannel("A"))
    return out


def disenos():
    import diseno_reglas as dr
    from PIL import Image
    os.makedirs(BRAND, exist_ok=True)
    logos = {}
    for k, (src, dst) in SRC.items():
        dst_path = os.path.join(BRAND, dst)
        if os.path.exists(dst_path):
            logos[k] = Image.open(dst_path).convert("RGBA")
            continue
        lg, _ = dr.limpiar_png(solo_logo(os.path.join(ROOT, src)))
        lg.save(dst_path, optimize=True)
        logos[k] = lg
        log(f"logo {k} guardado en assets/brand/{dst}")
    os.makedirs(DESIGNS, exist_ok=True)
    hechos = 0
    for k, color, nombre in NUEVOS:
        fn = f"{TODAY}_{nombre}.png"
        existe = [f for f in os.listdir(DESIGNS) if f.endswith(f"_{nombre}.png")]
        if existe:
            continue
        lg = logos[k]
        rgb = COLORES[k][color]
        art = lg if rgb is None else recolor(lg, rgb)
        art, _ = dr.limpiar_png(art)
        ok, mot = dr.validar_png(art)
        if not ok or not dr.sin_marcas_ajenas(fn):
            log(f"{fn} NO pasa las reglas de diseño: {mot}")
            continue
        art.save(os.path.join(DESIGNS, fn), optimize=True)
        hechos += 1
        log(f"diseño nuevo: disenos/{fn}  ({art.size[0]}x{art.size[1]}, transparente)")
    log(f"{hechos} diseños de calzado creados")
    return 0


if __name__ == "__main__":
    if "--descubrir" in sys.argv:
        sys.exit(descubrir())
    if "--disenos" in sys.argv:
        sys.exit(disenos())
    print(__doc__)
