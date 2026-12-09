#!/usr/bin/env python3
"""
DAZ Premium Fit — MOTOR 42: ALERTAS DEL PROVEEDOR (una vez al día, solo Python estándar).

Guarda cada día en data/proveedores_historial.json el coste y el envío de cada pieza a la venta (últimos 60 días)
y compara con el último día guardado para detectar:
  - subidas de coste o de envío del proveedor,
  - piezas que el proveedor dejó de dar (missing_days / archived «proveedor» / available false de origen, si existe ese dato),
  - piezas que con el coste nuevo quedan POR DEBAJO DEL SUELO de precio (el mismo que usa el motor autónomo: lowest_price).
Resultado en data/alertas_proveedor.json. Telegram solo si hay algo NUEVO (no se repite lo ya avisado).

SOLO MIDE Y AVISA: no cambia precios, ni Stripe, ni cupones, ni oculta nada.
"""

import math
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dz_common  # noqa: E402
from dz_common import load_json, save_json  # noqa: E402
from equilibrio_catalogo import a_la_venta  # noqa: E402

HIST = "proveedores_historial.json"
FILE = "alertas_proveedor.json"
DIAS = 60
EPS = 0.005


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def suelo(cost, ship_main, ship_worst, cfg):
    """El precio más bajo permitido (el mismo cálculo que lowest_price del motor autónomo)."""
    try:
        from autonomous_store_engine import lowest_price
        return lowest_price(cost, ship_main, ship_worst, cfg)[0]
    except Exception:
        pr = cfg.get("pricing", {})
        f, fixed = pr.get("stripe_fee_pct", 4.5) / 100, pr.get("stripe_fee_fixed", 0.30)
        t, m = pr.get("target_margin_pct", 20) / 100, pr.get("min_margin_worst_pct", 5) / 100
        raw = max((cost + ship_main + fixed) / (1 - t - f), (cost + ship_worst + fixed) / (1 - m - f))
        return round(math.ceil(raw + 0.01) - 0.01 if pr.get("ending_99", True) else math.ceil(raw), 2)


def proveedor_la_dejo(p):
    """El proveedor ya no la da: el motor autónomo la vio desaparecer, o el dato de origen dice que no está."""
    if p.get("archived") == "proveedor" or (p.get("missing_days") or 0) >= 1:
        return True
    for k in ("available_origen", "origen_available", "supplier_available"):
        if k in p and p[k] is False:
            return True
    return False


def foto_de_hoy(products):
    """{id: {c, e, w}} de lo que está a la venta con coste conocido."""
    out = {}
    for p in products:
        if not a_la_venta(p):
            continue
        c = _num(p.get("cost_usd"))
        if not c:
            continue
        out[p["id"]] = {"c": round(c, 2), "e": _num(p.get("shipping_usd")), "w": _num(p.get("shipping_worst_usd"))}
    return out


def detectar(products, hist, cfg, hoy):
    """Compara hoy con el último día guardado ANTES de hoy. Devuelve la lista de alertas."""
    dias = hist.get("dias", {})
    previos = sorted(d for d in dias if d < hoy)
    ayer = dias[previos[-1]] if previos else {}
    hoy_f = foto_de_hoy(products)
    alertas = []
    por_id = {p["id"]: p for p in products}
    for pid, h in hoy_f.items():
        p, a = por_id[pid], ayer.get(pid)
        nombre = p.get("name_es") or p.get("name_en") or pid
        if a:
            if h["c"] > a["c"] + EPS:
                alertas.append({"tipo": "sube_coste", "id": pid, "nombre": nombre, "antes": a["c"], "ahora": h["c"],
                                "clave": f"sube_coste:{pid}:{h['c']}"})
            for campo, et in (("e", "envio"), ("w", "envio_peor")):
                if h[campo] is not None and a.get(campo) is not None and h[campo] > a[campo] + EPS:
                    alertas.append({"tipo": "sube_envio", "id": pid, "nombre": nombre, "campo": et, "antes": a[campo],
                                    "ahora": h[campo], "clave": f"sube_envio:{pid}:{et}:{h[campo]}"})
        # por debajo del suelo con el coste y envío de hoy
        if h["e"] is not None and h["w"] is not None and (p.get("price_usd") or 0) > 0:
            s = suelo(h["c"], h["e"], h["w"], cfg)
            if p["price_usd"] < s - 0.01:
                alertas.append({"tipo": "bajo_suelo", "id": pid, "nombre": nombre, "precio": p["price_usd"], "suelo": s,
                                "clave": f"bajo_suelo:{pid}:{s}"})
    # piezas que el proveedor dejó de dar: a la venta hoy o que estaban a la venta el último día guardado
    for pid, p in por_id.items():
        if proveedor_la_dejo(p) and (a_la_venta(p) or pid in ayer):
            alertas.append({"tipo": "proveedor_la_dejo", "id": pid, "nombre": p.get("name_es") or p.get("name_en") or pid,
                            "clave": f"proveedor_la_dejo:{pid}"})
    return alertas, hoy_f


def mensaje(nuevas):
    if not nuevas:
        return None
    et = {"sube_coste": "Subió el coste", "sube_envio": "Subió el envío", "bajo_suelo": "Precio por debajo del suelo",
          "proveedor_la_dejo": "El proveedor ya no la da"}
    t = [f"📦 Proveedores: {len(nuevas)} novedades (solo aviso, no he cambiado nada)."]
    for a in nuevas[:10]:
        if a["tipo"] in ("sube_coste", "sube_envio"):
            d = f": de {a['antes']:.2f} $ a {a['ahora']:.2f} $"
        elif a["tipo"] == "bajo_suelo":
            d = f": vendes a {a['precio']:.2f} $ y el mínimo sano es {a['suelo']:.2f} $"
        else:
            d = ""
        t.append(f"• {et[a['tipo']]} · {a['nombre'][:45]}{d}")
    if len(nuevas) > 10:
        t.append(f"… y {len(nuevas) - 10} más (están en data/alertas_proveedor.json).")
    t.append("Cambiar precios o quitar piezas necesita tu sí.")
    return "\n".join(t)


def hoy_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def run(hoy=None, force=False):
    hoy = hoy or hoy_utc()
    previo = load_json(FILE, {}) or {}
    if previo.get("fecha") == hoy and not force:
        print("[proveedores] Hoy ya está revisado.")
        return previo
    cfg = load_json("config.json", {})
    products = load_json("products.json", {"products": []}).get("products", [])
    hist = load_json(HIST, {"dias": {}}) or {"dias": {}}
    alertas, hoy_f = detectar(products, hist, cfg, hoy)
    ya = set(previo.get("avisadas", []))
    nuevas = [a for a in alertas if a["clave"] not in ya]
    hist.setdefault("dias", {})[hoy] = hoy_f
    for d in sorted(hist["dias"])[:-DIAS]:   # solo los últimos 60 días
        del hist["dias"][d]
    save_json(HIST, hist)
    msg = mensaje(nuevas)
    res = {"fecha": hoy, "alertas": alertas, "nuevas": len(nuevas), "dias_en_historial": len(hist["dias"]),
           "avisadas": sorted(ya | {a["clave"] for a in alertas})[-2000:], "avisado": bool(msg)}
    save_json(FILE, res)
    por_tipo = {}
    for a in alertas:
        por_tipo[a["tipo"]] = por_tipo.get(a["tipo"], 0) + 1
    print(f"[proveedores] {len(hoy_f)} piezas guardadas; alertas {por_tipo or 'ninguna'}; nuevas {len(nuevas)}.")
    if msg:
        dz_common.notify(msg)
    return res


if __name__ == "__main__":
    try:
        run()
    except Exception as e:  # nunca rompe la vuelta diaria
        print(f"[proveedores] pendiente: {str(e)[:160]}")
    sys.exit(0)
