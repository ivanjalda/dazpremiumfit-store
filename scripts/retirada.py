#!/usr/bin/env python3
"""
DAZ Premium Fit — RETIRADA de productos que no venden (una vez al día, solo Python estándar).

Cómo funciona (mismo patrón que «🚫 No publicar»):
  1. Busca productos que llevan mucho tiempo sin venderse y PROPONE retirarlos (como mucho 5 al día).
  2. Cada propuesta te llega a Telegram con foto y un botón «🚫 No retirar».
  3. Si en 48 horas no lo pulsas, el producto se OCULTA (hidden=True, available=False, hidden_reason
     «retirada: sin ventas en N días»). NUNCA se borra: se puede volver a mostrar cuando quieras.
  4. Si lo pulsas, no se retira y no se vuelve a proponer en 90 días.
El estado vive en data/retirada.json. El bot (bot_loop.py) guarda tu pulsación llamando a decide().

QUÉ DATOS USA (solo lo que existe de verdad):
  - data/store_analytics.json  → sales_30d (ventas leídas de Stripe), views y clicks (Firebase), revenue_30d
  - data/products.json         → created (fecha de alta), owner_lock, hidden, available, archived, id, nombre
  - data/pedidos_procesados.json → solo para saber si la tienda ya ha recibido algún pedido (son huellas)
  - data/retirada.json         → libro propio: «ultima_venta» por producto y «desde» (cuándo empezó a observar)
    porque Stripe solo da 30 días de ventas: así se sabe de verdad cuánto tiempo lleva un producto sin venderse.

REGLAS (nunca se salta ninguna):
  - Datos fiables o no se retira nada: analítica de menos de 3 días, ventas leídas de Stripe (campo revenue_30d)
    y al menos una venta real registrada en la tienda. Sin eso: cero propuestas.
  - Regla A: más de 45 días a la venta, sin ventas en ese tiempo (observado de verdad) y con pocas visitas/clics
    (hace falta que las visitas se estén midiendo: si Firebase no mide, esta regla no se aplica).
  - Regla B: más de 120 días a la venta y ventas muy bajas (como mucho 1 venta en todo el tiempo observado y
    ninguna en 120 días).
  - Nunca: suplementos, productos con suscripción, owner_lock, productos ya ocultos, archivados o borradores.
  - Máximo 5 propuestas al día. Sin Telegram no se propone nada (no se oculta nada sin avisarte).
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, env, load_json, notify, save_json, telegram, tg_ready  # noqa: E402

FILE = "retirada.json"
DIAS_A = 45             # regla A: días a la venta sin ventas
DIAS_B = 120            # regla B: días a la venta con ventas muy bajas
VISITAS_POCAS = 15      # «pocas visitas» (últimos 30 días)
CLICS_POCOS = 1         # «pocos clics» (últimos 30 días)
MIN_VISITAS_TIENDA = 50  # si en toda la tienda hay menos visitas, las visitas NO se están midiendo bien
MAX_DIA = 5             # propuestas al día
ESPERA_H = 48           # horas para pulsar «🚫 No retirar»
GRACIA_S = 300          # 5 minutos más para que el bot guarde tu botón antes de ocultar
NO_REPETIR_DIAS = 90    # tras tu «No retirar», no se vuelve a proponer en este tiempo
ANALITICA_MAX_DIAS = 3  # la analítica debe tener menos de 3 días

# suplementos y productos con suscripción: nunca se retiran
SUPLEMENTOS = re.compile(r"whey|protein|prote[ií]na|creatin|creatina|pre[ -]?workout|pre[ -]?entreno|\bbcaa|amino|glutamin|"
                         r"omega|vitamin|multivit|collagen|col[aá]geno|electrolyte|electrolito|supplement|suplemento|"
                         r"capsul|c[aá]psula|gummies|gominola|magnesium|magnesio|ashwagandha", re.I)


def log(m):
    print(f"[retirada] {m}", flush=True)


def hoy_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def clave(pid):
    """Clave corta para el botón (Telegram admite 64 caracteres y los id de producto son largos)."""
    return "r" + hashlib.sha1(str(pid).encode("utf-8")).hexdigest()[:12]


def dias_entre(a, b):
    try:
        return (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days
    except (TypeError, ValueError):
        return None


def cargar():
    st = load_json(FILE, {})
    st.setdefault("version", 1)
    for k in ("ultima_venta", "propuestas"):
        st.setdefault(k, {})
    return st


# ------------------------------------------------------------------ libro de ventas (observación propia)
def anotar_ventas(st, analitica, hoy):
    """Apunta qué productos han vendido (Stripe da 30 días: así se acumula la historia). Devuelve el libro."""
    if not st.get("desde"):
        st["desde"] = hoy
    for pid, s in (analitica.get("products") or {}).items():
        if (s.get("sales_30d") or 0) > 0 or (s.get("sales_today") or 0) > 0:
            e = st["ultima_venta"].get(pid)
            if not e:
                st["ultima_venta"][pid] = {"ultima": hoy, "dias_con_venta": 1}
            else:
                if e.get("ultima") != hoy:
                    e["dias_con_venta"] = e.get("dias_con_venta", 0) + 1
                e["ultima"] = hoy
    return st


def datos_fiables(analitica, st, hoy, pedidos):
    """(True, '') o (False, motivo). Sin datos fiables de ventas no se retira nada."""
    upd = str(analitica.get("updated") or "")[:10]
    d = dias_entre(upd, hoy)
    if d is None or d > ANALITICA_MAX_DIAS or d < 0:
        return False, "la analítica de ventas no está al día"
    prods = analitica.get("products") or {}
    if not any("revenue_30d" in s for s in prods.values()):
        return False, "las ventas no se están leyendo de Stripe"
    hubo_ventas = bool(st.get("ultima_venta")) or bool((pedidos or {}).get("pedidos")) \
        or any((s.get("sales_30d") or 0) > 0 for s in prods.values())
    if not hubo_ventas:
        return False, "la tienda aún no tiene ninguna venta registrada (no se puede distinguir «no vende» de «no se mide»)"
    return True, ""


def visitas_medidas(analitica):
    return sum((s.get("views") or 0) for s in (analitica.get("products") or {}).values()) >= MIN_VISITAS_TIENDA


# ------------------------------------------------------------------ qué productos se pueden proponer
def protegido(p):
    """Productos que NUNCA se retiran."""
    if p.get("owner_lock"):
        return "owner_lock"
    pid = str(p.get("id", ""))
    nombre = f"{p.get('name_es', '')} {p.get('name_en', '')} {p.get('source_title', '')}"
    if (p.get("stripe_sub_link") or p.get("stripe_sub_link_id") or p.get("sub_price_usd")
            or pid.startswith("productifi") or p.get("subscription") or SUPLEMENTOS.search(nombre)):
        return "suplemento o suscripción"
    if str(p.get("supplier_id", "")).upper().startswith("DEMO-"):
        return "demo"
    return ""


def evaluar(p, analitica, st, hoy, visitas_ok):
    """Devuelve (regla, dias, motivo) si hay que proponer retirarlo, o None."""
    if protegido(p) or p.get("hidden") or p.get("available") is False or p.get("archived") or p.get("draft"):
        return None
    edad = dias_entre(str(p.get("created") or ""), hoy)
    obs = dias_entre(st.get("desde"), hoy)
    if edad is None or obs is None:
        return None
    s = (analitica.get("products") or {}).get(p["id"])
    if s is None:  # sin ficha de analítica: no hay datos de este producto
        return None
    if (s.get("sales_30d") or 0) > 0 or (s.get("sales_today") or 0) > 0:
        return None
    v = st["ultima_venta"].get(p["id"])
    desde_venta = dias_entre(v["ultima"], hoy) if v else None
    # Regla B: más de 120 días y ventas muy bajas (como mucho 1 venta observada y ninguna en 120 días)
    if edad > DIAS_B and obs >= DIAS_B and (desde_venta is None or desde_venta >= DIAS_B) \
            and (v or {}).get("dias_con_venta", 0) <= 1:
        return ("B", edad, f"lleva {edad} días a la venta y casi no se vende")
    # Regla A: más de 45 días sin ventas y con pocas visitas/clics (las visitas deben estar midiéndose)
    if edad > DIAS_A and obs >= DIAS_A and (desde_venta is None or desde_venta >= DIAS_A) and visitas_ok \
            and (s.get("views") or 0) <= VISITAS_POCAS and (s.get("clicks") or 0) <= CLICS_POCOS:
        return ("A", edad, f"lleva {edad} días a la venta, ninguna venta y casi nadie lo mira "
                           f"({s.get('views') or 0} visitas y {s.get('clicks') or 0} clics en 30 días)")
    return None


# ------------------------------------------------------------------ Telegram
def _foto(p, site="https://dazpremiumfit.com"):
    try:
        from aprobacion import photo_of
        return photo_of(p, site)
    except Exception:
        img = (p.get("display_images") or [p.get("img") or ""])[0] or ""
        return img if str(img).startswith("http") else f"{site}/{str(img).lstrip('/')}"


def enviar_propuesta(k, p, motivo):
    cap = (f"🗑️ Propongo retirar este producto de la tienda\n\n{p.get('name_es') or p.get('name_en') or p.get('id')}\n"
           f"{motivo}.\n\n"
           f"Si no pulsas nada, en {ESPERA_H} horas lo oculto (no se borra: se puede volver a mostrar).\n"
           "Si prefieres que se quede, pulsa «🚫 No retirar».")
    kb = json.dumps({"inline_keyboard": [[{"text": "🚫 No retirar", "callback_data": f"veto:ret:{k}"}]]})
    try:
        r = telegram("sendPhoto", {"chat_id": env("TELEGRAM_CHAT_ID"), "photo": _foto(p), "caption": cap[:1000],
                                   "reply_markup": kb})
        return ((r or {}).get("result") or {}).get("message_id") or True
    except Exception as e:  # noqa: BLE001
        log(f"no pude enviar la propuesta: {str(e)[:120]}")
        return None


# ------------------------------------------------------------------ el botón (lo llama bot_loop.py)
def decide(data):
    """«veto:ret:CLAVE» → no se retira. Devuelve el texto de respuesta para Telegram."""
    k = data.split(":", 2)[2] if data.count(":") >= 2 else ""
    st = cargar()
    pr = st["propuestas"].get(k)
    if not pr:
        return "Esa propuesta ya no está en la lista."
    if pr.get("estado") == "retirada":
        return "Ese producto ya estaba oculto. Si quieres volver a mostrarlo, díselo al asistente."
    pr["estado"] = "vetada"
    pr["vetada_ts"] = time.time()
    save_json(FILE, st)
    return "🚫 Listo: este producto NO se retira."


def estado_de(k):
    return (cargar()["propuestas"].get(k) or {}).get("estado")


def vetada_en_github(k):
    """Justo antes de ocultar mira la última copia guardada en GitHub por si pulsaste «No retirar» hace un momento."""
    try:
        subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, capture_output=True, timeout=60)
        r = subprocess.run(["git", "show", f"origin/main:data/{FILE}"], cwd=ROOT, capture_output=True, text=True, timeout=30)
        if r.returncode:
            return False
        return ((json.loads(r.stdout or "{}").get("propuestas") or {}).get(k) or {}).get("estado") == "vetada"
    except Exception:
        return False


# ------------------------------------------------------------------ ocultar lo que no se pulsó
def aplicar_vencidas(st, products, analitica, ahora=None):
    """Oculta (sin borrar) las propuestas con 48 h cumplidas y sin «No retirar». Devuelve los nombres ocultados."""
    ahora = ahora or time.time()
    por_id = {p["id"]: p for p in products}
    hechas = []
    for k, pr in st["propuestas"].items():
        if pr.get("estado") != "pendiente" or not pr.get("ts"):
            continue
        if ahora < pr["ts"] + ESPERA_H * 3600 + GRACIA_S:
            continue
        if vetada_en_github(k):
            pr["estado"] = "vetada"
            pr["vetada_ts"] = ahora
            continue
        p = por_id.get(pr.get("id"))
        s = (analitica.get("products") or {}).get(pr.get("id"), {})
        if not p or protegido(p) or p.get("hidden") or p.get("owner_lock") or (s.get("sales_30d") or 0) > 0:
            pr["estado"] = "cancelada"  # cambió algo (vendió, lo ocultó otro motor, lo bloqueaste): no se toca
            continue
        p["hidden"], p["available"] = True, False
        p["hidden_reason"] = f"retirada: sin ventas en {pr.get('dias', '?')} días"
        p["archived"] = "retirada"  # así el motor de la tienda no lo vuelve a mostrar cada hora (no se borra)
        p["retirada_fecha"] = hoy_utc()
        pr["estado"], pr["retirada_ts"] = "retirada", ahora
        hechas.append(p.get("name_es") or p.get("name_en") or p["id"])
    return hechas


def proponer(st, products, analitica, hoy, ahora=None):
    """Elige y envía hasta MAX_DIA propuestas nuevas hoy. Devuelve cuántas se enviaron."""
    ahora = ahora or time.time()
    if not tg_ready():
        log("Sin Telegram: no se propone nada (no se oculta nada sin avisarte).")
        return 0
    ok, why = datos_fiables(analitica, st, hoy, load_json("pedidos_procesados.json", {}))
    if not ok:
        log(f"No se propone nada: {why}.")
        return 0
    ya_hoy = sum(1 for pr in st["propuestas"].values() if pr.get("fecha") == hoy)
    cupo = MAX_DIA - ya_hoy
    if cupo <= 0:
        return 0
    visitas_ok = visitas_medidas(analitica)
    vistos = {pr.get("id") for pr in st["propuestas"].values()
              if pr.get("estado") in ("pendiente", "retirada")
              or (pr.get("estado") == "vetada" and (dias_entre(pr.get("fecha"), hoy) or 0) < NO_REPETIR_DIAS)}
    cand = []
    for p in products:
        if p.get("id") in vistos:
            continue
        r = evaluar(p, analitica, st, hoy, visitas_ok)
        if r:
            cand.append((p, r))
    cand.sort(key=lambda x: (-x[1][1], p_score(x[0])))  # primero los más antiguos y de menor puntuación
    enviadas = 0
    for p, (regla, dias, motivo) in cand[:cupo]:
        k = clave(p["id"])
        mid = enviar_propuesta(k, p, motivo)
        if not mid:
            continue
        st["propuestas"][k] = {"id": p["id"], "fecha": hoy, "ts": ahora, "estado": "pendiente", "regla": regla,
                               "dias": dias, "motivo": motivo, "msg_id": None if mid is True else mid}
        enviadas += 1
        time.sleep(1.1)
    if len(st["propuestas"]) > 400:  # el archivo no crece sin fin
        st["propuestas"] = dict(list(st["propuestas"].items())[-300:])
    return enviadas


def p_score(p):
    try:
        return float(p.get("score") or 0)
    except (TypeError, ValueError):
        return 0.0


def main(hoy=None):
    hoy = hoy or hoy_utc()
    cfg = load_json("config.json", {})
    if cfg.get("retirada", {}).get("enabled", True) is False:
        log("Desactivada en config.json")
        return 0
    data = load_json("products.json", {"products": []})
    products = data.get("products", [])
    analitica = load_json("store_analytics.json", {})
    st = cargar()
    anotar_ventas(st, analitica, hoy)
    ocultas = aplicar_vencidas(st, products, analitica)
    if ocultas:
        save_json("products.json", data)
        notify(f"🗑️ He ocultado {len(ocultas)} producto(s) sin ventas (no se borran, se pueden volver a mostrar):\n"
               + "\n".join("· " + n[:60] for n in ocultas[:10]))
    nuevas = proponer(st, products, analitica, hoy)
    save_json(FILE, st)
    log(f"propuestas nuevas: {nuevas} · ocultadas: {len(ocultas)} · observando desde {st.get('desde')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
