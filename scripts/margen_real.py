#!/usr/bin/env python3
"""
DAZ Premium Fit — MOTOR 41: MARGEN REAL (una vez al día, solo Python estándar).

Calcula el beneficio REAL de cada pieza a la venta (available y no hidden):
    beneficio = precio − coste − envío en el peor caso − comisión de Stripe (precio × % + fijo)
y lo mismo para cada suscripción (sub_price_usd) y, si hay datos, para cada pedido de pedidos_procesados.json.
Guarda data/margenes.json: resumen, piezas con pérdida, piezas con menos de 2 $ de beneficio y la media por línea y tipo.

SOLO MIDE Y AVISA: no cambia precios, ni Stripe, ni cupones, ni oculta nada. Cambiar un precio necesita tu sí.
Telegram solo si alguna pieza o suscripción a la venta PIERDE dinero (o un pedido real con pérdida); una vez al día.
"""

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dz_common  # noqa: E402
from dz_common import load_json, save_json  # noqa: E402
from equilibrio_catalogo import a_la_venta, linea, tipo  # noqa: E402

FILE = "margenes.json"
POCO_USD = 2.0   # «poco beneficio»: menos de 2 $ por pieza


def comision(precio, cfg):
    pr = (cfg or {}).get("pricing", {})
    return precio * pr.get("stripe_fee_pct", 4.5) / 100 + pr.get("stripe_fee_fixed", 0.30)


def beneficio(precio, coste, envio, cfg):
    """Beneficio en $ y en % del precio."""
    b = precio - coste - envio - comision(precio, cfg)
    return round(b, 2), (round(b / precio * 100, 1) if precio else 0.0)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def analizar_piezas(products, cfg):
    """Devuelve (filas, sin_datos). Cada fila: una pieza o una suscripción a la venta con coste y envío conocidos."""
    filas, sin_datos = [], []
    for p in products:
        if not a_la_venta(p):
            continue
        coste, envio = _num(p.get("cost_usd")), _num(p.get("shipping_worst_usd"))
        if not coste or envio is None:   # sin coste o sin envío no se puede medir: se anota, no se inventa
            sin_datos.append(p["id"])
            continue
        base = {"id": p["id"], "nombre": p.get("name_es") or p.get("name_en") or p["id"], "linea": linea(p),
                "tipo": tipo(p), "coste": coste, "envio_peor": envio}
        for clase, campo in (("pieza", "price_usd"), ("suscripcion", "sub_price_usd")):
            precio = _num(p.get(campo))
            if not precio:
                continue
            b, pct = beneficio(precio, coste, envio, cfg)
            filas.append(dict(base, clase=clase, precio=precio, beneficio=b, pct=pct))
    return filas, sin_datos


def analizar_pedidos(reg, products, cfg):
    """Pedidos con importe conocido. El registro solo guarda huellas; si algún pedido trae importe_usd y
    (coste_usd o un producto conocido), se mide su beneficio real. Sin esos datos no se inventa nada."""
    por_id = {p["id"]: p for p in products}
    out = []
    for h, e in ((reg or {}).get("pedidos") or {}).items():
        if not isinstance(e, dict):
            continue
        importe = _num(e.get("importe_usd") or e.get("importe") or e.get("amount"))
        p = por_id.get(e.get("producto") or e.get("product_id") or "")
        coste = _num(e.get("coste_usd")) if e.get("coste_usd") is not None else (_num(p.get("cost_usd")) if p else None)
        envio = _num(e.get("envio_usd")) if e.get("envio_usd") is not None else (_num(p.get("shipping_usd")) if p else None)
        if not importe or coste is None or envio is None:
            continue
        b, pct = beneficio(importe, coste, envio, cfg)
        out.append({"pedido": h[:8], "importe": importe, "beneficio": b, "pct": pct})
    return out


def medias(filas):
    """Media de beneficio ($ y %) por línea y tipo (solo piezas; las suscripciones van aparte)."""
    acc = {}
    for f in filas:
        if f["clase"] != "pieza":
            continue
        a = acc.setdefault(f"{f['linea']}/{f['tipo']}", [0, 0.0, 0.0])
        a[0] += 1
        a[1] += f["beneficio"]
        a[2] += f["pct"]
    return {k: {"piezas": n, "beneficio_medio": round(b / n, 2), "pct_medio": round(p / n, 1)}
            for k, (n, b, p) in sorted(acc.items())}


def calcular(products, pedidos_reg, cfg, hoy):
    filas, sin_datos = analizar_piezas(products, cfg)
    pedidos = analizar_pedidos(pedidos_reg, products, cfg)
    piezas = [f for f in filas if f["clase"] == "pieza"]
    subs = [f for f in filas if f["clase"] == "suscripcion"]
    perdida = [f for f in filas if f["beneficio"] < 0]
    poco = [f for f in filas if 0 <= f["beneficio"] < POCO_USD]
    return {
        "fecha": hoy,
        "resumen": {
            "piezas_medidas": len(piezas), "suscripciones_medidas": len(subs), "sin_datos": len(sin_datos),
            "pedidos_medidos": len(pedidos),
            "con_perdida": len(perdida), "con_menos_de_2usd": len(poco),
            "beneficio_medio_pieza": round(sum(f["beneficio"] for f in piezas) / len(piezas), 2) if piezas else 0,
            "pct_medio_pieza": round(sum(f["pct"] for f in piezas) / len(piezas), 1) if piezas else 0,
            "pedidos_con_perdida": sum(1 for o in pedidos if o["beneficio"] < 0),
            "beneficio_total_pedidos": round(sum(o["beneficio"] for o in pedidos), 2),
        },
        "piezas_con_perdida": sorted(perdida, key=lambda f: f["beneficio"]),
        "piezas_con_poco_beneficio": sorted(poco, key=lambda f: f["beneficio"]),
        "media_por_linea_tipo": medias(filas),
        "sin_datos_ids": sin_datos,
        "pedidos": pedidos,
    }


def mensaje(res):
    """Aviso en español sencillo, o None si no hay pérdidas."""
    perdida = res["piezas_con_perdida"]
    pedidos_mal = [o for o in res["pedidos"] if o["beneficio"] < 0]
    if not perdida and not pedidos_mal:
        return None
    t = ["⚠️ Margen real: hay ventas que hoy pierden dinero (con el envío más caro y la comisión de Stripe)."]
    for f in perdida[:8]:
        et = "suscripción" if f["clase"] == "suscripcion" else "pieza"
        t.append(f"• {f['nombre'][:50]} ({et}): precio {f['precio']:.2f} $, pierde {abs(f['beneficio']):.2f} $")
    if len(perdida) > 8:
        t.append(f"… y {len(perdida) - 8} más (están en data/margenes.json).")
    if pedidos_mal:
        t.append(f"• Pedidos reales con pérdida: {len(pedidos_mal)}.")
    t.append("Esto es solo aviso; cambiar el precio necesita tu sí. No he tocado nada.")
    return "\n".join(t)


def hoy_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def run(hoy=None, force=False):
    hoy = hoy or hoy_utc()
    previo = load_json(FILE, {}) or {}
    if previo.get("fecha") == hoy and not force:
        print("[margen] Hoy ya está calculado.")
        return previo
    cfg = load_json("config.json", {})
    products = load_json("products.json", {"products": []}).get("products", [])
    res = calcular(products, load_json("pedidos_procesados.json", {}), cfg, hoy)
    msg = mensaje(res)
    res["avisado"] = bool(msg)
    save_json(FILE, res)   # se guarda antes de avisar: si Telegram falla, no se repite el cálculo
    r = res["resumen"]
    print(f"[margen] {r['piezas_medidas']} piezas y {r['suscripciones_medidas']} suscripciones medidas; "
          f"{r['con_perdida']} con pérdida; {r['con_menos_de_2usd']} con menos de 2 $; media {r['beneficio_medio_pieza']} $.")
    if msg:
        dz_common.notify(msg)
    return res


if __name__ == "__main__":
    try:
        run()
    except Exception as e:  # nunca rompe la vuelta diaria
        print(f"[margen] pendiente: {str(e)[:160]}")
    sys.exit(0)
