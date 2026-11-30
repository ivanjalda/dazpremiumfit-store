#!/usr/bin/env python3
"""
APROBACIÓN DEL DUEÑO POR TELEGRAM (productos nuevos y publicaciones en redes).

- Cada producto nuevo que pasa el motor de calidad te llega a Telegram con su foto y dos botones: ✅ Sí / ❌ No.
  Hasta tu «sí» no sale en la tienda. Si en 24 h no contestas, sale solo (la tienda nunca se para).
- Cada publicación de redes te llega antes con la foto y el texto: ✅ Publicar / ❌ Otra.
  Si en 4 h no contestas, se publica sola.
Las decisiones se guardan en data/aprobaciones.json (el bot de Telegram las escribe al pulsar un botón).
"""

import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import env, load_json, save_json, telegram, tg_ready  # noqa: E402

TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
FILE = "aprobaciones.json"
AUTO_PRODUCT_H = 24
AUTO_POST_H = 4
SEND_PER_RUN = 30


def load():
    ap = load_json(FILE, {})
    for k in ("productos", "enviados", "posts"):
        ap.setdefault(k, {})
    return ap


def save(ap):
    save_json(FILE, ap)


def buttons(rows):
    return json.dumps({"inline_keyboard": rows})


def photo_of(p, site="https://dazpremiumfit.com"):
    img = (p.get("display_images") or [p.get("img") or ""])[0] or ""
    return img if img.startswith("http") else f"{site}/{img.lstrip('/')}"


def send_product(p):
    secs = ", ".join(p.get("categories") or [])
    cap = (f"🆕 Producto nuevo para la tienda\n\n{p.get('name_es', '')}\n{secs}\n"
           f"Precio: {p.get('price_usd', 0):.2f} $\n\n¿Lo ponemos a la venta?")
    try:
        telegram("sendPhoto", {"chat_id": env("TELEGRAM_CHAT_ID"), "photo": photo_of(p), "caption": cap[:1000],
                               "reply_markup": buttons([[{"text": "✅ Sí", "callback_data": f"si:{p['id']}"[:64]},
                                                         {"text": "❌ No", "callback_data": f"no:{p['id']}"[:64]}]])})
        return True
    except Exception as e:
        print(f"[aprobación] no pude enviar {p.get('id')}: {str(e)[:120]}")
        return False


def apply_products(products, tag_hidden):
    """Lo llama el motor de calidad al final. tag_hidden(p, motivo) oculta un producto (se revisa cada hora).
    Devuelve cuántos esperan tu «sí»."""
    ap = load()
    dec = ap["productos"]
    if not ap.get("inicio"):  # lo que ya estaba en la tienda antes de este sistema cuenta como aprobado
        for p in products:
            if str(p.get("created") or "") < TODAY:
                dec.setdefault(p["id"], "si")
        ap["inicio"] = TODAY
    now = time.time()
    waiting, to_send = 0, []
    for p in products:
        d = dec.get(p["id"])
        if d == "no":
            p["hidden"], p["available"], p["hidden_reason"] = True, False, "rechazado por el dueño"
            p["owner_lock"] = p.get("owner_lock") or TODAY
            continue
        if d == "si" or p.get("hidden") or str(p.get("id", "")).startswith("productifi"):
            continue
        sent = ap["enviados"].get(p["id"])
        if sent and now - sent > AUTO_PRODUCT_H * 3600:
            dec[p["id"]] = "si"  # sin respuesta en 24 h: sale solo
            continue
        tag_hidden(p, "esperando tu sí en Telegram")
        waiting += 1
        if not sent:
            to_send.append(p)
    if tg_ready() and to_send:
        n = 0
        for p in to_send[:SEND_PER_RUN]:
            if send_product(p):
                ap["enviados"][p["id"]] = now
                n += 1
            time.sleep(1.1)
        if n:
            try:
                telegram("sendMessage", {"chat_id": env("TELEGRAM_CHAT_ID"),
                                         "text": f"Tienes {waiting} producto(s) nuevos esperando tu respuesta. "
                                                 f"Si no contestas, salen solos en 24 horas.",
                                         "reply_markup": buttons([[{"text": "✅ Sí a todos", "callback_data": "si:todos"}]])})
            except Exception:
                pass
    save(ap)
    return waiting


def post_gate(slot, items, preview_jpg=None, caption_text=""):
    """Antes de publicar en redes. Devuelve la lista de ids a publicar, o None si hay que esperar tu respuesta."""
    ap = load()
    post = ap["posts"].get(slot)
    now = time.time()
    if post and post.get("estado") == "si":
        return post["ids"]
    if post and post.get("estado") == "pendiente":
        if now - post.get("ts", now) > AUTO_POST_H * 3600:
            print("[aprobación] sin respuesta en 4 h: se publica sola")
            return post["ids"]
        return None
    # propuesta nueva (o la anterior fue rechazada: se proponen otros productos)
    ap["posts"][slot] = {"ids": [p["id"] for p in items], "estado": "pendiente", "ts": now,
                         "rechazadas": (post or {}).get("rechazadas", 0) + (1 if post else 0)}
    ap["posts"] = dict(list(ap["posts"].items())[-60:])
    save(ap)
    if not tg_ready():
        return [p["id"] for p in items]
    names = "\n".join("• " + p.get("name_es", "") for p in items)
    cap = (f"📣 Publicación lista para Facebook, Instagram y Threads\n\n{names}\n\n{caption_text[:500]}\n\n"
           "¿La publico? (si no contestas en 4 horas, sale sola)")
    kb = buttons([[{"text": "✅ Publicar", "callback_data": f"si:post:{slot}"},
                   {"text": "❌ Otra", "callback_data": f"no:post:{slot}"}]])
    try:
        if preview_jpg:
            telegram("sendPhoto", {"chat_id": env("TELEGRAM_CHAT_ID"), "caption": cap[:1000], "reply_markup": kb},
                     files={"photo": preview_jpg})
        else:
            telegram("sendPhoto", {"chat_id": env("TELEGRAM_CHAT_ID"), "photo": photo_of(items[0]),
                                   "caption": cap[:1000], "reply_markup": kb})
    except Exception as e:
        print(f"[aprobación] no pude enviar la propuesta: {str(e)[:150]}")
        return [p["id"] for p in items]  # si Telegram falla, la publicación no se pierde
    return None


def decide(data):
    """El bot de Telegram llama aquí al pulsar un botón. Devuelve el texto de respuesta."""
    ap = load()
    parts = data.split(":", 2)
    verdict = parts[0]
    if len(parts) == 3 and parts[1] == "post":
        slot = parts[2]
        post = ap["posts"].get(slot)
        if not post:
            return "Esa publicación ya no está pendiente."
        post["estado"] = "si" if verdict == "si" else "no"
        save(ap)
        return "✅ Publicando ahora." if verdict == "si" else "👍 Preparo otra propuesta con otros productos."
    pid = parts[1] if len(parts) > 1 else ""
    if pid == "todos":
        n = 0
        for k in list(ap["enviados"]):
            if k not in ap["productos"]:
                ap["productos"][k] = "si"
                n += 1
        save(ap)
        return f"✅ {n} producto(s) aprobados. Salen en la tienda en la próxima vuelta (máx. 1 hora)."
    ap["productos"][pid] = "si" if verdict == "si" else "no"
    save(ap)
    return ("✅ Aprobado. Sale en la tienda en la próxima vuelta (máx. 1 hora)." if verdict == "si"
            else "❌ Descartado. No saldrá en la tienda.")
