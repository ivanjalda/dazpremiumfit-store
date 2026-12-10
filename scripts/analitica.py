#!/usr/bin/env python3
"""
DAZ Premium Fit — ANALÍTICA PROPIA (una vez al día, solo Python estándar). APAGADA hasta el sí del dueño.

Qué hace, solo si data/config.json → "analitica": {"activo": true, "url": "https://…"}:
  1. Lee el resumen del recolector propio (Cloudflare Worker de docs/analitica-worker.js) con el token de
     lectura (secreto ANALITICA_TOKEN). El recolector solo recibe eventos anónimos de quien pulsó «Aceptar».
  2. Rellena data/store_analytics.json → views, clicks y views_today por producto (los que usan
     retirada.py y el motor de la tienda). clicks = «comprar» + «añadir al carrito».
  3. Escribe data/analitica.json: embudo (visitas → ficha → añadir → pagar), productos más vistos,
     abandonos y una PREVISIÓN SEMANAL sencilla (media móvil de 4 semanas por producto y categoría).
     Si ya existe data/tendencias.json (fuentes públicas) lo cita como contexto de mercado; si no, nada.
  4. Una vez a la semana manda un informe corto a Telegram (embudo y 3 productos más vistos).

Apagada (o sin url / sin token / sin respuesta): sale sin error y NO toca ningún archivo.
Nunca guarda datos personales: el recolector solo entrega contadores.
"""

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dz_common  # noqa: E402
from dz_common import env, load_json, notify, request, save_json  # noqa: E402

FILE = "analitica.json"
DIAS_LECTURA = 35  # 5 semanas: 4 para la media móvil + la semana en curso
MIN_SEMANAS_PREVISION = 2  # con menos semanas con datos no se pronostica nada


def log(msg):
    print(f"[analitica] {msg}")


def hoy_utc():
    return datetime.now(timezone.utc).date()


def activa(cfg):
    a = (cfg or {}).get("analitica") or {}
    return a.get("activo") is True and str(a.get("url") or "").startswith("https://")


# ------------------------------------------------------------------ lectura
def leer_resumen(url, token):
    """Pide el resumen al recolector. Devuelve {fecha: registro} o None si no hay respuesta válida."""
    try:
        r = request(url.rstrip("/") + f"/resumen?dias={DIAS_LECTURA}", headers={"Authorization": f"Bearer {token}"},
                    timeout=30, retries=1)
    except Exception as e:
        log(f"el recolector no responde ({str(e)[:100]}): se conserva lo anterior")
        return None
    dias = (r or {}).get("dias")
    return dias if isinstance(dias, dict) else None


def _n(x):
    try:
        return max(0, int(x))
    except (TypeError, ValueError):
        return 0


def _suma_dic(dst, src):
    for k, v in (src or {}).items():
        dst[k] = dst.get(k, 0) + _n(v)


def agregar(dias, desde, hasta):
    """Suma los registros diarios entre dos fechas (incluidas, 'YYYY-MM-DD')."""
    t = {"home": 0, "cat": {}, "p": {}, "buy": {}, "cart": {}, "pay": {}, "nosize": {}, "chat": 0,
         "ses": {"visita": 0, "ficha": 0, "cart": 0, "pay": 0}, "dias_con_datos": 0}
    for d, reg in (dias or {}).items():
        if not (desde <= d <= hasta) or not isinstance(reg, dict):
            continue
        ev = reg.get("ev") or {}
        view = ev.get("view") or {}
        t["home"] += _n(view.get("home"))
        _suma_dic(t["cat"], view.get("cat"))
        _suma_dic(t["p"], view.get("p"))
        for k in ("buy", "cart", "pay", "nosize"):
            _suma_dic(t[k], ev.get(k))
        t["chat"] += _n(ev.get("chat"))
        for k in t["ses"]:
            t["ses"][k] += _n((reg.get("ses") or {}).get(k))
        t["dias_con_datos"] += 1
    return t


# ------------------------------------------------------------------ cálculos
def pct(a, b):
    return round(100.0 * a / b, 1) if b else 0.0


def embudo(t):
    s = t["ses"]
    abandonos = max(0, s["cart"] - s["pay"])
    return {
        "visitas": s["visita"], "ficha": s["ficha"], "anadir": s["cart"], "pagar": s["pay"],
        "pct_ficha": pct(s["ficha"], s["visita"]), "pct_anadir": pct(s["cart"], s["ficha"]),
        "pct_pagar": pct(s["pay"], s["cart"]), "abandonos_carrito": abandonos,
        "pct_abandono": pct(abandonos, s["cart"]), "abrio_asistente": t["chat"],
        # pulsó «Comprar»/«Añadir» sin elegir talla: sin esto, un 0 no distingue «nadie quiere» de «nadie consigue»
        "intentos_sin_talla": sum(t["nosize"].values()),
    }


def mas_vistos(t, nombres, n=10):
    filas = sorted(t["p"].items(), key=lambda kv: (-kv[1], kv[0]))[:n]
    return [{"id": pid, "nombre": nombres.get(pid, pid), "vistas": v, "comprar": t["buy"].get(pid, 0),
             "carrito": t["cart"].get(pid, 0), "sin_talla": t["nosize"].get(pid, 0)} for pid, v in filas]


def abandonos_por_producto(t, nombres, n=5):
    filas = [(pid, c - t["pay"].get(pid, 0)) for pid, c in t["cart"].items()]
    filas = sorted([f for f in filas if f[1] > 0], key=lambda f: (-f[1], f[0]))[:n]
    return [{"id": pid, "nombre": nombres.get(pid, pid), "en_carrito_sin_pagar": v} for pid, v in filas]


def categoria_de(p):
    c = p.get("categories") or p.get("fixed_cats") or []
    if isinstance(c, str):
        c = [c]
    return str(c[0]).split("/")[0] if c else "sin-categoria"


def semanas(dias, hoy, n=4):
    """Devuelve n totales semanales (de la más antigua a la más reciente) de las ÚLTIMAS n semanas completas
    de 7 días que terminan ayer (hoy no cuenta: el día está a medias)."""
    fin = hoy - timedelta(days=1)
    out = []
    for i in range(n - 1, -1, -1):
        a = fin - timedelta(days=7 * i + 6)
        b = fin - timedelta(days=7 * i)
        out.append(agregar(dias, a.isoformat(), b.isoformat()))
    return out


def media_movil(valores):
    con = [v for v in valores]
    return round(sum(con) / len(con), 1) if con else 0.0


def prevision(dias, hoy, productos):
    """Previsión de la próxima semana: media de las últimas 4 semanas (media móvil) de «interés»
    = vistas + 3·«comprar» + 3·«carrito» por producto, y de vistas por categoría.
    Con pocas semanas con datos no se pronostica."""
    sem = semanas(dias, hoy, 4)
    con_datos = [s for s in sem if s["dias_con_datos"] > 0]
    expl = ("Previsión simple y explicada: para la próxima semana se espera la MEDIA de las últimas 4 semanas "
            "completas (media móvil). Una pieza «sube» si su última semana supera esa media en más de un 25 %, "
            "«baja» si queda por debajo en más de un 25 %, y «estable» si no. No es una promesa: con pocas visitas "
            "los números se mueven mucho.")
    if len(con_datos) < MIN_SEMANAS_PREVISION:
        return {"explicacion": expl, "suficiente": False,
                "motivo": f"Aún hay {len(con_datos)} semana(s) con datos; hacen falta {MIN_SEMANAS_PREVISION} para pronosticar.",
                "productos": [], "categorias": []}
    cat_de = {p["id"]: categoria_de(p) for p in productos if p.get("id")}
    ids = set()
    for s in sem:
        ids.update(s["p"], s["buy"], s["cart"])

    def interes(s, pid):
        return s["p"].get(pid, 0) + 3 * s["buy"].get(pid, 0) + 3 * s["cart"].get(pid, 0)

    def tendencia(serie):
        media, ultima = media_movil(serie), serie[-1]
        if media == 0:
            return "estable"
        return "sube" if ultima > media * 1.25 else "baja" if ultima < media * 0.75 else "estable"

    prods = []
    cats = {}
    for pid in sorted(ids):
        serie = [interes(s, pid) for s in sem]
        prods.append({"id": pid, "categoria": cat_de.get(pid, "sin-categoria"), "semanas": serie,
                      "prevision_semana": media_movil(serie), "tendencia": tendencia(serie)})
    for c in set(list(cat_de.values())):
        serie = [sum(s["p"].get(pid, 0) for pid, cc in cat_de.items() if cc == c) for s in sem]
        if sum(serie):
            cats[c] = {"categoria": c, "semanas": serie, "prevision_semana": media_movil(serie), "tendencia": tendencia(serie)}
    prods.sort(key=lambda x: (-x["prevision_semana"], x["id"]))
    return {"explicacion": expl, "suficiente": True, "productos": prods[:50],
            "categorias": sorted(cats.values(), key=lambda x: (-x["prevision_semana"], x["categoria"]))}


def mercado():
    """Contexto de mercado SOLO de fuentes públicas ya leídas por tendencias.py. Si no hay, nada."""
    t = load_json("tendencias.json", {})
    tt = t.get("tendencias") if isinstance(t, dict) else None
    if not tt:
        return None
    return {"fuente": "data/tendencias.json (páginas y noticias públicas)", "actualizado": t.get("fecha") or t.get("updated"),
            "colores": [x.get("nombre") for x in (tt.get("colores") or [])[:5]],
            "prendas": [x.get("nombre") for x in (tt.get("prendas") or [])[:5]]}


# ------------------------------------------------------------------ escritura
def rellenar_store_analytics(sa, dias, hoy, ahora_iso):
    """views/clicks de los últimos 30 días y vistas de hoy, solo en productos que ya existen."""
    desde = (hoy - timedelta(days=29)).isoformat()
    t30 = agregar(dias, desde, hoy.isoformat())
    t_hoy = agregar(dias, hoy.isoformat(), hoy.isoformat())
    prods = sa.setdefault("products", {})
    n = 0
    for pid, s in prods.items():
        s["views"] = t30["p"].get(pid, 0)
        s["clicks"] = t30["buy"].get(pid, 0) + t30["cart"].get(pid, 0)
        s["views_today"] = t_hoy["p"].get(pid, 0)
        n += 1
    sa["analitica_propia"] = {"actualizado": ahora_iso, "fuente": "recolector propio (solo con permiso)"}
    return n


def informe_texto(emb, top):
    lineas = ["📊 Resumen semanal de la tienda (visitantes que aceptaron las cookies):",
              f"· Visitas: {emb['visitas']}",
              f"· Vieron una prenda: {emb['ficha']} ({emb['pct_ficha']} %)",
              f"· La añadieron al carrito: {emb['anadir']} ({emb['pct_anadir']} %)",
              f"· Fueron a pagar: {emb['pagar']} ({emb['pct_pagar']} %)"]
    if emb["abandonos_carrito"]:
        lineas.append(f"· Dejaron el carrito sin pagar: {emb['abandonos_carrito']}")
    if emb.get("intentos_sin_talla"):
        lineas.append(f"· Pulsaron comprar sin elegir talla: {emb['intentos_sin_talla']}")
    if top:
        lineas.append("Las 3 más vistas:")
        lineas += [f"{i}. {x['nombre'][:55]} ({x['vistas']} vistas)" for i, x in enumerate(top[:3], 1)]
    return "\n".join(lineas)


def main(hoy=None):
    hoy = hoy or hoy_utc()
    cfg = load_json("config.json", {})
    if not activa(cfg):
        log("apagada en config.json (analitica.activo = false): no se hace nada")
        return 0
    token = env("ANALITICA_TOKEN")
    if not token:
        log("falta el secreto ANALITICA_TOKEN: no se hace nada")
        return 0
    dias = leer_resumen(cfg["analitica"]["url"], token)
    if not dias:
        log("sin datos del recolector (todavía nadie ha aceptado, o no responde): no se toca nada")
        return 0

    productos = (load_json("products.json", {"products": []}) or {}).get("products", [])
    nombres = {p.get("id"): (p.get("name_es") or p.get("name_en") or p.get("id")) for p in productos}
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    sa = load_json("store_analytics.json", {"products": {}})
    n = rellenar_store_analytics(sa, dias, hoy, ahora)
    save_json("store_analytics.json", sa)

    t30 = agregar(dias, (hoy - timedelta(days=29)).isoformat(), hoy.isoformat())
    t7 = agregar(dias, (hoy - timedelta(days=6)).isoformat(), hoy.isoformat())
    previo = load_json(FILE, {})
    res = {
        "actualizado": ahora,
        "nota": "Solo cuenta a quien aceptó el aviso de cookies; sin datos personales. Es una muestra, no el total de visitas.",
        "embudo_30_dias": embudo(t30), "embudo_7_dias": embudo(t7),
        "mas_vistos_30_dias": mas_vistos(t30, nombres),
        "abandonos_por_producto": abandonos_por_producto(t30, nombres),
        "prevision_semanal": prevision(dias, hoy, productos),
        "ultimo_informe": previo.get("ultimo_informe", ""),
    }
    m = mercado()
    if m:
        res["mercado"] = m

    # Informe semanal por Telegram: una vez cada 7 días, y solo si hubo visitas
    ult = res["ultimo_informe"]
    toca = (not ult) or (hoy - datetime.strptime(ult, "%Y-%m-%d").date()).days >= 7
    if toca and res["embudo_7_dias"]["visitas"] > 0:
        notify(informe_texto(res["embudo_7_dias"], mas_vistos(t7, nombres, 3)))
        res["ultimo_informe"] = hoy.isoformat()
    save_json(FILE, res)
    log(f"productos actualizados: {n} · visitas 30 días: {res['embudo_30_dias']['visitas']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # la analítica nunca rompe la vuelta diaria
        log(f"error controlado: {str(e)[:150]}")
        sys.exit(0)
