#!/usr/bin/env python3
"""
APROBACIÓN DEL DUEÑO POR TELEGRAM (productos nuevos) Y PUBLICACIÓN AUTOMÁTICA EN REDES CON «NO PUBLICAR».

- Productos: cada producto nuevo que pasa el motor de calidad te llega a Telegram con su foto y dos botones:
  ✅ Sí / ❌ No. Hasta tu «sí» no sale en la tienda. Si en 24 h no contestas, sale solo, PERO SOLO si pasó el filtro
  de producto (scripts/gate_producto.py: foto real, diseño sin caja, tamaño del logo, precio en banda, no repetido).
- Redes (Instagram, Facebook, Threads y TikTok), regla nueva:
  1. Cada publicación pasa primero una REVISIÓN AUTOMÁTICA (scripts/revision_redes.py).
  2. Si la revisión encuentra algo, NO se publica y te llega un mensaje corto con el motivo.
  3. Si todo está bien, te llega la vista previa con un solo botón: «🚫 No publicar».
     Se publica sola a las 2 horas si no lo pulsas. Si lo pulsas, se cancela para siempre.
  4. Después de publicar te llega un aviso corto con los enlaces (todo junto, máximo 10 mensajes por vuelta).
Las decisiones se guardan en data/aprobaciones.json (el bot de Telegram las escribe al pulsar un botón)
y los avisos de lo publicado esperan en data/avisos_redes.json.

Uso:  python aprobacion.py --avisos   -> te manda juntos los avisos de lo publicado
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
SEND_PER_RUN = 30
VETO_H = 2            # horas que tienes para pulsar «🚫 No publicar»
GRACE_S = 300         # 5 minutos más para que el bot guarde tu botón antes de publicar
HISTORY_DAYS = 14     # no se repite nada publicado en estos días
AVISOS_FILE = "avisos_redes.json"
AVISOS_MAX = 10       # máximo de mensajes de «publicado» por vuelta
POST_ESTADOS = ("en_espera", "publicada", "cancelada", "fallida")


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


def send_product(p, v=None):
    secs = ", ".join(p.get("categories") or [])
    chk = "\n✔ Foto real · diseño sin caja · logo bien dimensionado · precio en banda · no repetido" if v else ""
    cap = (f"🆕 Producto nuevo para la tienda\n\n{p.get('name_es', '')}\n{secs}\n"
           f"Precio: {p.get('price_usd', 0):.2f} ${chk}\n\n¿Lo ponemos a la venta?")
    try:
        telegram("sendPhoto", {"chat_id": env("TELEGRAM_CHAT_ID"), "photo": photo_of(p), "caption": cap[:1000],
                               "reply_markup": buttons([[{"text": "✅ Sí", "callback_data": f"si:{p['id']}"[:64]},
                                                         {"text": "❌ No", "callback_data": f"no:{p['id']}"[:64]}]])})
        return True
    except Exception as e:
        print(f"[aprobación] no pude enviar {p.get('id')}: {str(e)[:120]}")
        return False


def apply_products(products, tag_hidden, seco=None):
    """Lo llama el motor de calidad al final. tag_hidden(p, motivo) oculta un producto (se revisa cada hora).
    NADA se propone ni sale solo a las 24 h sin pasar antes el filtro de producto (gate_producto.py):
    foto real (no dibujo plano), diseño sin caja ni logo diminuto/gigante, precio dentro de la banda de su categoría,
    no repetido y línea de marca coherente. Lo que no se puede verificar NO se propone.
    seco=True (o DPF_APROBACION_SECO=1): no oculta, no manda nada a Telegram y no guarda decisiones; solo informa.
    Devuelve cuántos esperan tu «sí»."""
    import gate_producto as gate
    seco = (os.environ.get("DPF_APROBACION_SECO") == "1") if seco is None else seco
    ap = load()
    ap.setdefault("auto", {})
    dec = ap["productos"]
    if not ap.get("inicio"):  # lo que ya estaba en la tienda antes de este sistema cuenta como aprobado
        for p in products:
            if str(p.get("created") or "") < TODAY:
                dec.setdefault(p["id"], "si")
        ap["inicio"] = TODAY
    gst = gate.cargar()
    presupuesto = gate.presupuesto_ia()
    now = time.time()
    waiting, to_send = 0, []
    vivos = [p for p in products if dec.get(p["id"]) == "si" and not p.get("hidden") and p.get("available") is not False]
    informe = {"fecha": TODAY, "seco": bool(seco), "propuestos": [], "rechazados": [], "sin_verificar": [],
               "aprobados_a_las_24h": [], "bloqueados_a_las_24h": []}
    for p in products:
        d = dec.get(p["id"])
        if d == "no":
            if not seco:
                p["hidden"], p["available"], p["hidden_reason"] = True, False, "rechazado por el dueño"
                p["owner_lock"] = p.get("owner_lock") or TODAY
            continue
        if d == "si" or p.get("hidden") or str(p.get("id", "")).startswith("productifi"):
            continue
        sent = ap["enviados"].get(p["id"])
        v = gate.veredicto(gst, p, vivos, presupuesto)
        nombre = (p.get("name_es") or p["id"])[:50]
        if v["estado"] == "rechazado":
            informe["rechazados"].append(f"{nombre} → {'; '.join(v['motivos'])[:140]}")
            if not seco:
                tag_hidden(p, gate.TAG + "; ".join(v["motivos"])[:160])
            continue
        if v["estado"] == "sin_verificar":
            informe["sin_verificar"].append(f"{nombre} → {'; '.join(v['motivos'])[:100]}")
            if not seco:
                tag_hidden(p, gate.TAG + "sin verificar (" + "; ".join(v["motivos"])[:100] + ")")
            continue
        if sent and now - sent > AUTO_PRODUCT_H * 3600:
            # sin respuesta en 24 h: sale solo, pero SOLO porque ha pasado todas las comprobaciones (vigentes hoy)
            informe["aprobados_a_las_24h"].append(nombre)
            if not seco:
                dec[p["id"]] = "si"
                ap["auto"][p["id"]] = now
            vivos.append(p)
            continue
        if not seco:
            tag_hidden(p, "esperando tu sí en Telegram")
        vivos.append(p)
        waiting += 1
        informe["propuestos"].append(nombre)
        if not sent:
            to_send.append((p, v))
    gst["ultimo_apply"] = informe
    gate.guardar(gst)
    if seco:
        print(f"[aprobación][SECO] propondría {len(to_send)} · rechazados {len(informe['rechazados'])} · "
              f"sin verificar {len(informe['sin_verificar'])} · saldrían a las 24 h {len(informe['aprobados_a_las_24h'])}")
        return waiting
    if tg_ready() and to_send:
        n = 0
        for p, v in to_send[:SEND_PER_RUN]:
            if send_product(p, v):
                ap["enviados"][p["id"]] = now
                n += 1
            time.sleep(1.1)
        if n:
            try:
                telegram("sendMessage", {"chat_id": env("TELEGRAM_CHAT_ID"),
                                         "text": f"Tienes {waiting} producto(s) nuevos esperando tu respuesta. "
                                                 f"Si no contestas, salen solos en 24 horas (solo si siguen pasando la revisión).",
                                         "reply_markup": buttons([[{"text": "✅ Sí a todos", "callback_data": "si:todos"}]])})
            except Exception:
                pass
    save(ap)
    return waiting


# ------------------------------------------------------------------ redes: revisión + 2 horas para «No publicar»
def _hora_es(ts):
    """Hora en España para los mensajes (ej. «19:05»)."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(ts, ZoneInfo("Europe/Madrid")).strftime("%H:%M")
    except Exception:
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M UTC")


def _estado(post):
    """Traduce los estados del sistema antiguo («pendiente», «si», «no») al nuevo."""
    if not post:
        return None
    e = post.get("estado")
    if e in POST_ESTADOS:
        return e
    if e == "no":
        return "cancelada"
    if e == "si":  # ya lo habías aprobado con el botón antiguo: sale (pasando antes la revisión)
        return "en_espera"
    return None  # «pendiente» antiguo: se vuelve a preparar con la regla nueva


def estado_post(slot):
    return _estado(load()["posts"].get(slot))


def post(slot):
    return load()["posts"].get(slot)


def puede_publicar(slot):
    """Threads y TikTok solo publican un turno que ya salió en Facebook/Instagram (revisado y sin «No publicar»)."""
    e = (load()["posts"].get(slot) or {}).get("estado")
    if e is None:
        return True  # turnos de antes de esta regla
    return e in ("publicada", "si")


def marcar(slot, estado, **extra):
    ap = load()
    p = ap["posts"].setdefault(slot, {"ids": extra.get("ids", [])})
    p["estado"] = estado
    p.update(extra)
    if estado == "publicada":
        p["publicada_ts"] = time.time()
    save(ap)
    return p


def historial(extra=None):
    """Publicaciones de los últimos 14 días (para no repetir). extra = registro de meta_publisher.json."""
    ap = load()
    lim = time.time() - HISTORY_DAYS * 86400
    out = [{"huella": p.get("huella"), "texto": p.get("texto_h"), "ts": p.get("publicada_ts")}
           for p in ap["posts"].values() if p.get("estado") == "publicada" and (p.get("publicada_ts") or 0) >= lim]
    today = datetime.now(timezone.utc)
    for x in extra or []:
        try:
            day = datetime.strptime(str(x.get("slot", ""))[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if (today - day).days <= HISTORY_DAYS and x.get("ids"):
            out.append({"huella": "|".join(sorted(x["ids"])), "texto": None, "ts": day.timestamp()})
    return out


def _preview(slot, p, items, caption_text, preview_jpg=None):
    """Vista previa con un solo botón: «🚫 No publicar». Devuelve el id del mensaje o None."""
    names = "\n".join("• " + (x.get("name_es") or x.get("id", "")) for x in items)
    cap = (f"📣 Publicación revisada para Instagram, Facebook, Threads y TikTok\n\n{names}\n\n{caption_text[:450]}\n\n"
           f"✅ Ha pasado la revisión automática.\n"
           f"⏰ Se publica sola a las {_hora_es(p['publicar_en'])} (hora de España).\n"
           "Si no quieres que salga, pulsa «🚫 No publicar».")
    kb = buttons([[{"text": "🚫 No publicar", "callback_data": f"veto:post:{slot}"[:64]}]])
    fields = {"chat_id": env("TELEGRAM_CHAT_ID"), "caption": cap[:1000], "reply_markup": kb}
    try:
        if preview_jpg and os.path.exists(preview_jpg):
            r = telegram("sendPhoto", fields, files={"photo": preview_jpg})
        else:
            r = telegram("sendPhoto", {**fields, "photo": photo_of(items[0])})
        return ((r or {}).get("result") or {}).get("message_id") or True
    except Exception as e:
        print(f"[aprobación] no pude enviar la vista previa: {str(e)[:150]}")
        return None


def proponer(slot, items, motivos, caption_text="", preview_jpg=None, huella=None, texto_h=None):
    """Nueva publicación ya revisada.
    - Con motivos (la revisión encontró algo): no se publica y te llega un mensaje corto con el motivo.
    - Sin motivos: vista previa con «🚫 No publicar»; sale sola a las 2 horas.
    Devuelve el estado: «fallida» o «en_espera»."""
    ap = load()
    now = time.time()
    rec = {"ids": [p["id"] for p in items], "ts": now, "huella": huella, "texto_h": texto_h}
    if motivos:
        rec.update({"estado": "fallida", "motivos": motivos[:5]})
        ap["posts"][slot] = rec
        ap["posts"] = dict(list(ap["posts"].items())[-60:])
        save(ap)
        if tg_ready():
            more = f" (y {len(motivos) - 1} cosa(s) más)" if len(motivos) > 1 else ""
            try:
                telegram("sendMessage", {"chat_id": env("TELEGRAM_CHAT_ID"),
                                         "text": f"🔎 La revisión automática ha parado una publicación de redes.\n"
                                                 f"Motivo: {motivos[0]}{more}.\n"
                                                 "En el próximo turno preparo otra nueva."})
            except Exception as e:
                print(f"[aprobación] no pude avisar del motivo: {str(e)[:120]}")
        return "fallida"
    # sale sola a las 2 horas (sin Telegram configurado también espera esas 2 horas)
    rec.update({"estado": "en_espera", "publicar_en": now + VETO_H * 3600, "caption": caption_text[:600]})
    if tg_ready():
        mid = _preview(slot, rec, items, caption_text, preview_jpg)
        if mid:
            rec["aviso_ts"], rec["msg_id"] = now, mid if mid is not True else None
        else:
            rec["publicar_en"] = None  # la vista previa no llegó: se reintenta y las 2 horas cuentan desde que llegue
    ap["posts"][slot] = rec
    ap["posts"] = dict(list(ap["posts"].items())[-60:])
    save(ap)
    return "en_espera"


def reintentar_vistas(products_by_id):
    """Si alguna vista previa no llegó a Telegram, se vuelve a mandar (y las 2 horas empiezan entonces)."""
    if not tg_ready():
        return
    ap = load()
    changed = False
    for slot, p in ap["posts"].items():
        if p.get("estado") == "en_espera" and not p.get("publicar_en"):
            items = [products_by_id[i] for i in p.get("ids", []) if i in products_by_id]
            if not items:
                continue
            now = time.time()
            p["publicar_en"] = now + VETO_H * 3600
            mid = _preview(slot, p, items, p.get("caption", ""))
            if mid:
                p["aviso_ts"], p["msg_id"] = now, mid if mid is not True else None
            else:
                p["publicar_en"] = None
            changed = True
    if changed:
        save(ap)


def listos(now=None):
    """Turnos que ya pasaron la revisión y las 2 horas sin «🚫 No publicar» (el más antiguo primero)."""
    now = now or time.time()
    out = []
    for slot, p in load()["posts"].items():
        e = _estado(p)
        if e != "en_espera":
            continue
        when = p.get("publicar_en")
        if p.get("estado") == "si":  # aprobada con el botón antiguo
            when = p.get("ts", 0)
        if when and now >= when + GRACE_S:
            out.append((when, slot))
    return [s for _, s in sorted(out)]


def vetada_en_github(slot):
    """Justo antes de publicar mira la última copia guardada en GitHub por si pulsaste «No publicar» hace un momento."""
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=root, capture_output=True, timeout=60)
        r = subprocess.run(["git", "show", f"origin/main:data/{FILE}"], cwd=root, capture_output=True, text=True,
                           timeout=30)
        if r.returncode:
            return False
        remote = json.loads(r.stdout or "{}").get("posts", {}).get(slot) or {}
        return _estado(remote) == "cancelada"
    except Exception:
        return False


def anotar_publicado(slot, red, enlace, nombres=""):
    """Guarda el aviso de «publicado» (se mandan todos juntos al final de la vuelta)."""
    q = load_json(AVISOS_FILE, {"pendientes": []})
    q.setdefault("pendientes", []).append({"slot": slot, "red": red, "enlace": enlace or "", "nombres": nombres,
                                           "ts": time.time()})
    q["pendientes"] = q["pendientes"][-200:]
    save_json(AVISOS_FILE, q)


def enviar_avisos():
    """Un mensaje por publicación con todos sus enlaces. Como mucho 10 mensajes por vuelta."""
    q = load_json(AVISOS_FILE, {"pendientes": []})
    pend = q.get("pendientes", [])
    if not pend or not tg_ready():
        return 0
    groups = {}
    for a in pend:
        groups.setdefault(a.get("slot", ""), []).append(a)
    sent, done_slots = 0, set()
    for slot, avs in groups.items():
        if sent >= AVISOS_MAX:
            break
        names = next((a.get("nombres") for a in avs if a.get("nombres")), "")
        lines = [f"✅ Publicado{': ' + names if names else ''}"]
        for a in avs:
            lines.append(f"• {a.get('red')}: {a.get('enlace') or 'en tu perfil'}")
        try:
            telegram("sendMessage", {"chat_id": env("TELEGRAM_CHAT_ID"), "text": "\n".join(lines)[:3900],
                                     "disable_web_page_preview": "true"})
            sent += 1
            done_slots.add(slot)
        except Exception as e:
            print(f"[avisos] no pude enviar: {str(e)[:120]}")
            break
    q["pendientes"] = [a for a in pend if a.get("slot", "") not in done_slots]
    save_json(AVISOS_FILE, q)
    return sent


def decide(data):
    """El bot de Telegram llama aquí al pulsar un botón. Devuelve el texto de respuesta."""
    ap = load()
    parts = data.split(":", 2)
    verdict = parts[0]
    if len(parts) == 3 and parts[1] == "post":
        slot = parts[2]
        post = ap["posts"].get(slot)
        e = _estado(post)
        if not post:
            return "Esa publicación ya no está en la lista."
        if verdict == "si":  # botón antiguo «Publicar»: ya no hace falta, sale sola
            return "👍 Perfecto: sale sola a su hora, después de pasar la revisión."
        # «🚫 No publicar» (o el botón antiguo «Otra»)
        if e == "publicada":
            return "Esta publicación ya había salido. Si quieres quitarla, se borra desde la app de la red."
        if e in ("cancelada", "fallida"):
            return "🚫 Cancelada. No se publicará."
        post["estado"] = "cancelada"
        post["cancelada_ts"] = time.time()
        save(ap)
        return "🚫 Cancelada. Esta publicación no saldrá nunca."
    pid = parts[1] if len(parts) > 1 else ""
    if pid == "todos":
        import gate_producto as gate
        gst = gate.cargar()
        n = sin = 0
        for k in list(ap["enviados"]):
            if k not in ap["productos"]:
                if gate.aprobado(k, gst):   # «Sí a todos» solo aprueba lo que sigue pasando el filtro
                    ap["productos"][k] = "si"
                    n += 1
                else:
                    sin += 1
        save(ap)
        extra = f" {sin} se quedan esperando porque ya no pasan la revisión." if sin else ""
        return f"✅ {n} producto(s) aprobados. Salen en la tienda en la próxima vuelta (máx. 1 hora).{extra}"
    ap["productos"][pid] = "si" if verdict == "si" else "no"
    save(ap)
    return ("✅ Aprobado. Sale en la tienda en la próxima vuelta (máx. 1 hora)." if verdict == "si"
            else "❌ Descartado. No saldrá en la tienda.")


if __name__ == "__main__":
    if "--avisos" in sys.argv:
        print(f"[avisos] mensajes enviados: {enviar_avisos()}")
