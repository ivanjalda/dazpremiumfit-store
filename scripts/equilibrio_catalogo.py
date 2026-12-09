#!/usr/bin/env python3
"""
DAZ Premium Fit — MOTOR 43: EQUILIBRIO DEL CATÁLOGO (una vez al día, solo Python estándar).

Cuenta lo que hay A LA VISTA (available y no hidden) por línea (hombre = Immortal Warrior,
mujer = Tough Bitch) × tipo de prenda, mira qué tallas cubre cada grupo y lo compara con un objetivo
razonable: al menos 4 piezas por tipo principal en cada línea.
Escribe data/prioridades_diseno.json con los huecos ordenados (los más vacíos primero).

Solo MIDE: no crea, no oculta, no cambia precios. El estudio de diseño (design_studio.py) lee el archivo
—si tiene menos de 3 días— y hace un diseño más en las secciones con hueco y las pone las primeras.
Sin archivo (o caducado) todo funciona exactamente igual que antes.
"""

import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, save_json  # noqa: E402

FILE = "prioridades_diseno.json"
MIN_POR_TIPO = 4          # objetivo: al menos 4 piezas por tipo principal en cada línea
VIGENTE_DIAS = 3          # el estudio solo hace caso al archivo si tiene menos de 3 días
TALLAS = ["S", "M", "L", "XL", "2XL"]   # tallas que se espera cubrir en ropa

# tipos principales que se esperan en cada línea
TIPOS_LINEA = {
    "hombre": ["camisetas", "sudaderas", "mallas", "shorts", "accesorios"],
    "mujer": ["camisetas", "sudaderas", "mallas", "shorts", "tops", "accesorios"],
}
ROPA = {"camisetas", "sudaderas", "mallas", "shorts", "tops", "pantalones", "otros"}

SUPLEMENTOS = re.compile(r"whey|protein|prote[ií]na|creatin|pre[ -]?workout|pre[ -]?entreno|\bbcaa|amino|glutamin|omega|"
                         r"vitamin|multivit|collagen|col[aá]geno|electrolyte|electrolito|supplement|suplemento|"
                         r"capsul|gummies|magnesium|magnesio|ashwagandha", re.I)
SUJETADOR = re.compile(r"sports? bra|sujetador|bralette|yoga top|crop top", re.I)

# categoría (parte tras «hombre/» o «mujer/») → tipo
TIPO_CATEGORIA = [
    (r"camiseta|polos|blusas-tops", "camisetas"),
    (r"sudadera|abrigo|chaqueta|sueter", "sudaderas"),
    (r"mallas|leggings", "mallas"),
    (r"pantalones-cortos", "shorts"),
    (r"bolsos|gorro|gorra|bufanda", "accesorios"),
    (r"pantalones", "pantalones"),
]


def linea(p):
    """La línea manda igual que en el resto del código: Immortal Warrior = hombre, Tough Bitch = mujer;
    después gender y por último las categorías (hombre/, mujer/). Si nada lo dice: unisex."""
    n = (p.get("name_en") or "").lower()
    if "immortal warrior" in n:
        return "hombre"
    if "tough bitch" in n:
        return "mujer"
    if p.get("gender") == "men":
        return "hombre"
    if p.get("gender") == "women":
        return "mujer"
    cats = p.get("categories") or []
    if any(str(c).startswith(("hombre", "calzado-hombre")) for c in cats):
        return "hombre"
    if any(str(c).startswith(("mujer", "calzado-mujer")) for c in cats):
        return "mujer"
    return "unisex"


def tipo(p):
    """Tipo de prenda: camisetas, sudaderas, mallas, shorts, tops, pantalones, accesorios, calzado,
    suplementos (no cuentan) u otros."""
    cats = [str(c) for c in (p.get("categories") or [])]
    texto = " ".join(str(p.get(k) or "") for k in ("name_en", "ai_type", "shop_category"))
    if any(c == "decor" for c in cats) or not cats:
        return "suplementos" if SUPLEMENTOS.search(texto) or p.get("sub_price_usd") else "accesorios"
    c0 = cats[0]
    if c0.startswith("calzado"):
        return "calzado"
    if c0.startswith("mujer") and SUJETADOR.search(texto):
        return "tops"
    sub = c0.split("/", 1)[-1]
    for pat, t in TIPO_CATEGORIA:
        if re.search(pat, sub):
            return t
    return "otros"


def a_la_venta(p):
    return bool(p.get("available")) and not p.get("hidden") and (p.get("price_usd") or 0) > 0


def analizar(products):
    """Cuenta piezas y tallas por línea × tipo. Las piezas unisex cuentan en las dos líneas."""
    grupos = {}
    for p in products:
        if not a_la_venta(p):
            continue
        t = tipo(p)
        if t == "suplementos":
            continue
        lin = linea(p)
        for l in (["hombre", "mujer"] if lin == "unisex" else [lin]):
            g = grupos.setdefault((l, t), {"piezas": 0, "tallas": set()})
            g["piezas"] += 1
            g["tallas"].update(str(s).upper() for s in (p.get("sizes") or []))
    return grupos


def calcular(products, hoy):
    grupos = analizar(products)
    resumen = {}
    huecos = []
    for (l, t), g in sorted(grupos.items()):
        resumen.setdefault(l, {})[t] = {"piezas": g["piezas"], "tallas": sorted(g["tallas"])}
    for l, tipos in TIPOS_LINEA.items():
        for t in tipos:
            g = grupos.get((l, t), {"piezas": 0, "tallas": set()})
            faltan = max(0, MIN_POR_TIPO - g["piezas"])
            sin_tallas = [s for s in TALLAS if s not in g["tallas"]] if t in ROPA and g["piezas"] else []
            resumen.setdefault(l, {}).setdefault(t, {"piezas": g["piezas"], "tallas": sorted(g["tallas"])})
            if faltan:
                huecos.append({"linea": l, "tipo": t, "tengo": g["piezas"], "faltan": faltan, "objetivo": MIN_POR_TIPO,
                               "tallas_sin_cubrir": sin_tallas})
    huecos.sort(key=lambda h: (-h["faltan"], h["linea"], h["tipo"]))
    for i, h in enumerate(huecos, 1):
        h["prioridad"] = i
    return {"fecha": hoy, "objetivo_min_por_tipo": MIN_POR_TIPO, "a_la_venta": sum(1 for p in products if a_la_venta(p)),
            "resumen": resumen, "huecos": huecos}


def hoy_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def run(hoy=None, force=False):
    """Una vez al día: si ya se calculó hoy, no repite."""
    hoy = hoy or hoy_utc()
    previo = load_json(FILE, {}) or {}
    if previo.get("fecha") == hoy and not force:
        print("[equilibrio] Hoy ya está calculado.")
        return previo
    data = load_json("products.json", {"products": []})
    res = calcular(data.get("products", []), hoy)
    save_json(FILE, res)
    print(f"[equilibrio] {res['a_la_venta']} piezas a la vista; {len(res['huecos'])} huecos.")
    for h in res["huecos"][:8]:
        print(f"[equilibrio]   {h['linea']}/{h['tipo']}: {h['tengo']} de {h['objetivo']}")
    return res


# ------------------------------------------------------------------ lectura para el estudio de diseño
def vigentes(hoy=None, dias=VIGENTE_DIAS):
    """Los huecos de data/prioridades_diseno.json si son de los últimos `dias` días; si no, None. Nunca da error."""
    try:
        d = load_json(FILE, None)
        if not d or not d.get("huecos"):
            return None
        hoy_d = datetime.strptime(hoy or hoy_utc(), "%Y-%m-%d")
        f = datetime.strptime(str(d.get("fecha")), "%Y-%m-%d")
        if not (0 <= (hoy_d - f).days <= dias):
            return None
        return d["huecos"]
    except Exception:
        return None


def tipo_de_seccion(sec):
    """Tipo de prenda de una sección del plan del estudio («hombre-camisetas» → camisetas)."""
    s = sec.lower()
    for pat, t in (("camisetas", "camisetas"), ("tops", "tops"), ("sudaderas", "sudaderas"), ("chaquetas", "sudaderas"),
                   ("mallas", "mallas"), ("leggings", "mallas"), ("shorts", "shorts"), ("bolsas", "accesorios"),
                   ("gorras", "accesorios"), ("botellas", "accesorios"), ("entreno", "accesorios")):
        if pat in s:
            return t
    return None


def ordenar_plan(plan, hoy=None, max_extra=3):
    """Devuelve (plan, extra): el mismo plan con las secciones con hueco primero (cada una dentro de SU línea)
    y el conjunto de secciones que hoy hacen un diseño más. Sin archivo vigente: (plan, set()) = todo como siempre."""
    huecos = vigentes(hoy)
    if not huecos:
        return plan, set()
    orden = {}
    for h in huecos:
        orden.setdefault((h["linea"], h["tipo"]), h["prioridad"])
    prio = {}
    for item in plan:
        sec, gender = item[0], item[1]
        k = ("hombre" if gender == "men" else "mujer", tipo_de_seccion(sec))
        if k in orden:
            prio[sec] = orden[k]
    primeras = sorted(prio, key=lambda s: prio[s])
    extra = set(primeras[:max_extra])
    nuevo = sorted(plan, key=lambda it: prio.get(it[0], 10 ** 6))  # estable: el resto conserva su orden
    return nuevo, extra


if __name__ == "__main__":
    try:
        run()
    except Exception as e:  # nunca rompe la vuelta diaria
        print(f"[equilibrio] pendiente: {str(e)[:160]}")
    sys.exit(0)
