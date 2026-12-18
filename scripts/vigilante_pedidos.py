#!/usr/bin/env python3
"""
DAZ Premium Fit — Vigilante de pedidos y proveedores (solo Python estándar). Corre cada hora,
justo después de order_router.py.

Avisa por Telegram SOLO si algo impide servir pedidos de forma automática (un único mensaje agrupado):
  1. Faltan llaves de proveedores (solo las de proveedores con productos a la venta) o la de Stripe.
  2. La tienda de Printify/Printful no está bien: no existe, está desconectada, hay varias "daz" sin fijar, etc.
  3. Hay compras pagadas hace más de ~2 h sin enviar al taller (sin marca dpf_enviado ni apunte en
     data/pedidos_procesados.json).
  4. El motor horario no corre: se mira (a) la última ejecución buena del flujo en GitHub, si hay GH_TOKEN,
     y (b) el hueco desde la última vez que corrió este mismo vigilante (data/vigilante_pedidos.json).

Si todo está bien, no manda nada. Solo LEE de Stripe/Printify/Printful: no cambia precios, no escribe en Stripe.
PRIVACIDAD: repositorio público. Nunca se escribe ni se envía nombre, correo ni dirección de clientes
(solo los últimos 8 caracteres de la referencia de Stripe).
"""

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import NOW, env, load_json, notify, printful, printify, printify_shop_id, request, save_json, stripe  # noqa: E402

FLAG = "dpf_enviado"
ESTADO = "vigilante_pedidos.json"   # solo la hora de la última ejecución
HORAS_ATASCO = 2                    # una compra pagada sin procesar más de esto = aviso
HORAS_MOTOR = 6                     # el motor horario lleva más de esto sin correr = aviso
WORKFLOW = "tienda-cada-hora.yml"


def log(msg):
    print(f"[vigilante-pedidos] {msg}", flush=True)


def proveedores_activos():
    """Proveedores que tienen productos a la venta (ni ocultos ni no disponibles)."""
    try:
        prods = load_json("products.json", {"products": []}).get("products", [])
    except Exception:
        return {"printify", "printful", "interestprint"}
    vivos = {(p.get("supplier") or "").lower() for p in prods
             if not p.get("hidden") and p.get("available") is not False and not p.get("draft")}
    return vivos or {"printify", "printful", "interestprint"}


# ---------------------------------------------------------------- 1. llaves
def revisar_llaves(prov):
    out = []
    if not env("STRIPE_SECRET_KEY"):
        out.append("⚠️ Falta la llave STRIPE_SECRET_KEY: no puedo ver las compras y los pedidos no saldrán solos.")
    if "printify" in prov and not env("PRINTIFY_TOKEN"):
        out.append("⚠️ Falta la llave PRINTIFY_TOKEN: los pedidos de Printify no saldrán solos.")
    if "printful" in prov and not env("PRINTFUL_TOKEN"):
        out.append("⚠️ Falta la llave PRINTFUL_TOKEN: los pedidos de Printful no saldrán solos.")
    if "interestprint" in prov:
        faltan = [n for n in ("INTERESTPRINT_APPKEY", "INTERESTPRINT_APPSECRET", "INTERESTPRINT_STOREID") if not env(n)]
        if faltan:
            out.append("⚠️ Faltan llaves de InterestPrint (" + ", ".join(faltan) +
                       "): los pedidos de InterestPrint no saldrán solos.")
    return out


# ------------------------------------------------------- 2. tiendas de taller
def revisar_printify(prov):
    out = []
    if "printify" not in prov or not env("PRINTIFY_TOKEN"):
        return out
    try:
        shops = printify("/shops.json") or []
    except Exception as e:  # noqa: BLE001
        return [f"⚠️ No puedo hablar con Printify ({str(e)[:100]}): los pedidos de Printify podrían no salir."]
    if not shops:
        return ["⚠️ Tu cuenta de Printify no tiene ninguna tienda: los pedidos de Printify no saldrán solos."]
    fijada = env("PRINTIFY_SHOP_ID")
    pref = (load_json("config.json", {}).get("printify_shop_name") or "daz").lower()
    migrada = load_json("printify_migration.json", {}).get("active_shop")
    if not (fijada or migrada):
        daz = [s for s in shops if pref in str(s.get("title", "")).lower()]
        if len(daz) > 1:
            out.append(f"⚠️ Printify tiene {len(daz)} tiendas con «{pref}» y no hay PRINTIFY_SHOP_ID fijado: "
                       "podría usar la equivocada. Fija el número de la buena en los secretos.")
        elif not daz and len(shops) > 1:
            out.append("⚠️ Printify tiene varias tiendas y ninguna se llama «DAZ»: fija PRINTIFY_SHOP_ID en los secretos.")
    shop = printify_shop_id()
    if not shop:
        out.append("⚠️ No encuentro la tienda de DPF en Printify: los pedidos de Printify no saldrán solos.")
        return out
    mia = next((s for s in shops if str(s.get("id")) == str(shop)), None)
    if not mia:
        out.append(f"⚠️ La tienda de Printify n.º {shop} ya no existe en la cuenta: los pedidos de Printify no saldrán solos.")
        return out
    canal = str(mia.get("sales_channel") or "").lower()
    if canal in ("disconnected", "inactive", "deleted", "closed") or mia.get("is_disconnected") or mia.get("disconnected"):
        out.append(f"⚠️ La tienda «{mia.get('title')}» de Printify está desconectada/inactiva ({canal or 'sin canal'}): "
                   "los pedidos de Printify no saldrán solos.")
    elif canal == "shopify":
        out.append(f"⚠️ La tienda «{mia.get('title')}» de Printify sigue unida a Shopify (resto de la mudanza): "
                   "revisa que acepte pedidos por la API.")
    return out


def revisar_printful(prov):
    out = []
    if "printful" not in prov or not env("PRINTFUL_TOKEN"):
        return out
    if load_json("config.json", {}).get("orders", {}).get("printful_manual"):
        out.append("⚠️ Los pedidos de Printful están en modo manual (la tienda de Printful no deja pedir por la API, "
                   "probablemente unida a Shopify): cada pedido te llega por Telegram para hacerlo a mano.")
    try:
        stores = (printful("/stores") or {}).get("result") or []
    except Exception as e:  # noqa: BLE001
        return out + [f"⚠️ No puedo hablar con Printful ({str(e)[:100]}): los pedidos de Printful podrían no salir."]
    if not stores:
        out.append("⚠️ Tu cuenta de Printful no tiene ninguna tienda: los pedidos de Printful no saldrán solos.")
        return out
    sid = env("PRINTFUL_STORE_ID")
    if sid:
        mia = next((s for s in stores if str(s.get("id")) == sid), None)
        if not mia:
            out.append(f"⚠️ La tienda de Printful n.º {sid} no existe en la cuenta: los pedidos de Printful no saldrán solos.")
        else:
            typ = str(mia.get("type") or "").lower()
            if typ == "shopify":
                out.append("⚠️ La tienda de Printful sigue unida a Shopify: Printful no deja pedir por la API.")
    elif len(stores) > 1:
        out.append("⚠️ Printful tiene varias tiendas y no hay PRINTFUL_STORE_ID fijado: podría usar la equivocada.")
    return out


# ---------------------------------------------------- 3. pedidos atascados
def revisar_atascados():
    if not env("STRIPE_SECRET_KEY"):
        return []
    import hashlib
    reg = (load_json("pedidos_procesados.json", {}) or {}).get("pedidos", {})
    desde = int((NOW - timedelta(days=3)).timestamp())
    limite = NOW - timedelta(hours=HORAS_ATASCO)
    sesiones, after = [], None
    try:
        for _ in range(10):
            q = f"/checkout/sessions?limit=100&status=complete&created[gte]={desde}"
            d = stripe(q + (f"&starting_after={after}" if after else ""))
            sesiones += d.get("data", [])
            if not d.get("has_more") or not d.get("data"):
                break
            after = d["data"][-1]["id"]
    except Exception as e:  # noqa: BLE001
        return [f"⚠️ No pude revisar las compras en Stripe ({str(e)[:100]}): no sé si hay pedidos atascados."]
    atascados = []
    for s in sesiones:
        if s.get("payment_status") != "paid" or not s.get("payment_intent"):
            continue
        creada = datetime.fromtimestamp(s.get("created", 0), timezone.utc)
        if creada > limite:
            continue
        if hashlib.sha256(str(s["id"]).encode()).hexdigest()[:24] in reg:
            continue
        pi_id = s["payment_intent"] if isinstance(s["payment_intent"], str) else s["payment_intent"]["id"]
        try:
            pi = stripe(f"/payment_intents/{pi_id}")
        except Exception:
            continue
        if (pi.get("metadata") or {}).get(FLAG):
            continue
        atascados.append((s["id"][-8:], int((NOW - creada).total_seconds() // 3600)))
    if not atascados:
        return []
    lista = ", ".join(f"…{r} ({h} h)" for r, h in atascados[:10])
    return [f"🚨 Pedido pagado sin enviar al taller: {len(atascados)} compra(s) con más de {HORAS_ATASCO} h sin procesar. "
            f"Referencias: {lista}. Revísalas en Stripe."]


# ------------------------------------------------ 4. el motor horario corre
def revisar_motor():
    out = []
    # (a) última ejecución buena del flujo en GitHub (solo lectura, si hay token)
    tok, repo = env("GH_TOKEN") or env("GITHUB_TOKEN"), env("GITHUB_REPOSITORY")
    if tok and repo:
        try:
            d = request(f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW}/runs?status=success&per_page=1",
                        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}, timeout=30)
            runs = d.get("workflow_runs") or []
            if runs:
                t = datetime.fromisoformat(runs[0]["updated_at"].replace("Z", "+00:00"))
                h = (NOW - t).total_seconds() / 3600
                if h > HORAS_MOTOR:
                    out.append(f"⚠️ El motor horario de pedidos no termina bien desde hace {int(h)} h: "
                               "los pedidos nuevos podrían no salir. Mira el flujo «Tienda cada hora» en GitHub.")
            else:
                log("Sin ejecuciones buenas visibles del flujo (omito esa comprobación).")
        except Exception as e:  # noqa: BLE001
            log(f"No pude mirar GitHub Actions: {str(e)[:100]}")
    # (b) hueco desde la última vez que corrió este vigilante
    prev = load_json(ESTADO, {}).get("ultima_ejecucion")
    if prev:
        try:
            t = datetime.fromisoformat(prev)
            h = (NOW - t).total_seconds() / 3600
            if h > HORAS_MOTOR:
                out.append(f"⚠️ El motor horario estuvo parado unas {int(h)} h (hasta ahora): "
                           "los pedidos de ese rato se han procesado con retraso.")
        except Exception:
            pass
    try:
        save_json(ESTADO, {"ultima_ejecucion": NOW.isoformat(timespec="seconds")})
    except Exception as e:  # noqa: BLE001
        log(f"No pude guardar la hora de ejecución: {str(e)[:100]}")
    return out


def main():
    prov = proveedores_activos()
    problemas = []
    for nombre, fn in (("llaves", lambda: revisar_llaves(prov)), ("printify", lambda: revisar_printify(prov)),
                       ("printful", lambda: revisar_printful(prov)), ("atascados", revisar_atascados),
                       ("motor", revisar_motor)):
        try:
            problemas += fn()
        except Exception as e:  # noqa: BLE001  (el vigilante nunca debe petar)
            log(f"Comprobación '{nombre}' no se pudo hacer: {str(e)[:120]}")
    if not problemas:
        log("Todo en orden: pedidos y proveedores listos.")
        return 0
    msg = "🛡️ VIGILANTE DE PEDIDOS · DPF\n\n" + "\n\n".join(problemas)
    log(f"{len(problemas)} problema(s):\n{msg}")
    notify(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
