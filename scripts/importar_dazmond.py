#!/usr/bin/env python3
"""DAZ Premium Fit: recoge la ropa deportiva que el curador de DAZMOND saca de dazmond.com
(leggings, mallas, baloncesto, calcetines…) y la pone a la venta aquí, en su sección deportiva.
Los pedidos de estas prendas llegan por Telegram con todos los datos del proveedor."""
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, notify, save_json  # noqa: E402

SRC = "https://dazmond.com/data/para_dpf.json"


def section(p):
    t = f"{p.get('ai_type') or ''} {p.get('name_es') or ''}".lower()
    women = str(p.get("ai_gender") or "").startswith(("wom", "fem")) or re.search(r"mujer|women|capri|bra\b|sujetador", t)
    if re.search(r"sock|calcet", t):
        return "decor"
    if re.search(r"legging|mallas|capri|compres", t):
        return "mujer/leggings" if women else "hombre/pantalones"
    if re.search(r"short", t):
        return "mujer/pantalones-cortos" if women else "hombre/pantalones-cortos"
    if re.search(r"bra\b|sujetador", t):
        return "mujer/camisetas-blusas-tops"
    return "mujer/camisetas-blusas-tops" if women else "hombre/camiseta"


def main():
    try:
        with urllib.request.urlopen(urllib.request.Request(SRC, headers={"User-Agent": "dpf"}), timeout=30) as r:
            src = json.loads(r.read()).get("products", [])
    except Exception as e:
        print(f"[importar] aún no hay prendas deportivas de DAZMOND ({e})")
        return 0
    data = load_json("products.json", {"products": []})
    have = {p["id"] for p in data["products"]}
    added = []
    for p in src:
        pid = "dz-" + p["id"]
        if pid in have:
            continue
        q = dict(p)
        q["id"], q["origen"], q["categories"] = pid, "dazmond", [section(p)]
        q["manual_order"] = True  # el pedido llega por Telegram con los datos del proveedor de DAZMOND
        q["imported"] = __import__("datetime").date.today().isoformat()
        imgs = [i if str(i).startswith("http") else "https://dazmond.com/" + str(i).lstrip("/") for i in (p.get("display_images") or [])]
        q["display_images"] = q["images"] = imgs
        data["products"].append(q)
        added.append(q["name_es"])
    if added:
        save_json("products.json", data)
        try:
            from autonomous_store_engine import write_web_files
            write_web_files(data["products"])
        except Exception as e:
            print(f"[importar] web: {e}")
        notify(f"🏃 {len(added)} prendas deportivas pasadas de DAZMOND a DAZ Premium Fit:\n" + "\n".join("• " + n for n in added[:15]))
    print(f"[importar] {len(added)} prendas nuevas desde DAZMOND")
    return 0


if __name__ == "__main__":
    sys.exit(main())
