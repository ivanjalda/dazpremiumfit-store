#!/usr/bin/env python3
"""
DAZ Premium Fit — Publicación automática en Instagram y en la página de Facebook (y deja el turno listo para
Threads y TikTok, que publican lo mismo).

Regla de publicación (desde diciembre de 2026):
  1. En cada turno (2 al día, a mediodía y por la noche de Estados Unidos) elige 3 productos distintos y prepara
     las piezas con el logo de DAZ Premium Fit y los textos en español e inglés.
  2. REVISIÓN AUTOMÁTICA (revision_redes.py): fotos de la tienda que cargan, logo, español e inglés, solo enlaces a
     dazpremiumfit.com, ninguna otra marca tuya, nada repetido en 14 días, largo correcto, precios reales y sin
     frases médicas. Si algo falla, no se publica y te llega el motivo a Telegram.
  3. Si pasa, te llega la vista previa con el botón «🚫 No publicar». A las 2 horas sin pulsarlo, se publica sola
     (la siguiente vuelta de cada hora la publica). Si lo pulsas, se cancela para siempre.
  4. Al publicar te llega un aviso corto con los enlaces.
Necesita el secreto META_PAGE_TOKEN (token permanente de la página). Sin él no hace nada.
Guarda lo publicado en data/meta_publisher.json.
"""

import json
import os
import random
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, notify, save_json  # noqa: E402

GRAPH = "https://graph.facebook.com/v23.0"
DEFAULTS = {
    "enabled": True,
    "page_id": "1491111907418427",   # página de Facebook "DAZ Premium Fit"
    "page_name": "DAZ Premium Fit",
    "ig_user_id": "",                # se busca solo: el Instagram conectado a la página
    "slots_utc": [17, 1],          # 12:00 y 20:00 en Nueva York (invierno)
    "products_per_post": 3,
}
TAGS = "#DAZPremiumFit #GymWear #Bodybuilding #CrossFit"
BRAND = "dpf"   # estilo de las piezas: dazmond (lujo) · dpf (deporte)
TAGLINE = "Built to train. Hecho para entrenar."   # cada texto va en inglés y en español
TIKTOK_TAGS = "#gym #fitness #gymwear #bodybuilding #crossfit #training #DAZPremiumFit"


def log(m):
    print(f"[meta] {m}", flush=True)


def api(path, params, method="POST"):
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:400])


def image_url(p, site, ig=False):
    """Primera foto pública del producto. Para Instagram solo valen JPG/PNG (no WEBP)."""
    cands = []
    for src in (p.get("display_images") or []) + (p.get("images_original") or []) + (p.get("raw_images") or []):
        if not src:
            continue
        cands.append(src if src.startswith("http") else f"{site}/{src.lstrip('/')}")
    if ig:
        good = [u for u in cands if u.split("?")[0].lower().endswith((".jpg", ".jpeg", ".png"))]
        return good[0] if good else None
    return cands[0] if cands else None


def variedad_reciente(max_dias=2):
    """data/redes_variedad.json si existe y tiene como mucho `max_dias` días; si no, None (se elige como siempre)."""
    try:
        v = load_json("redes_variedad.json", {})
        f = datetime.strptime(str(v.get("fecha", "")), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if v and 0 <= (datetime.now(timezone.utc) - f).days <= max_dias:
            return v
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- filtro de calidad (09/12/2026)
# Regla del dueño: en redes NUNCA dibujos digitales/planos ni productos sin el diseño DPF grande y visible.
# Cada foto la juzga Gemini (gratis) una sola vez y se guarda en data/redes_calidad.json.
# Lo que no se ha podido comprobar NO sale: mejor un turno con menos productos que una pieza mala.
JUEZ = ('Eres el director de arte de Nike y Gymshark. Mira SOLO esta foto de producto y responde SOLO JSON '
        '{"realista":true|false,"diseno_grande":true|false}. realista=true solo si parece una FOTO real de estudio '
        'o con modelo (tela, sombras y texturas reales); un render o dibujo digital plano, de tonos lisos y aspecto de '
        'plantilla es false. diseno_grande=true solo si se ve un logo, frase o ilustracion GRANDE y llamativa en el '
        'producto; un producto liso o con un logo diminuto es false.')


def juez_foto(url):
    try:
        import base64
        import tempfile
        import ai_vision
        if not ai_vision.ready():
            return None
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=40).read()
        fd, tmp = tempfile.mkstemp(suffix=".jpg")
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        small = ai_vision._shrink(tmp) if hasattr(ai_vision, "_shrink") else tmp
        with open(small, "rb") as fh:
            data = base64.b64encode(fh.read()).decode()
        out = ai_vision.generate_json({"contents": [{"role": "user", "parts": [
            {"text": JUEZ}, {"inline_data": {"mime_type": "image/jpeg", "data": data}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}) or {}
        r, d = out.get("realista"), out.get("diseno_grande")
        if not isinstance(r, bool) or not isinstance(d, bool):
            return None
        return r and d
    except Exception as e:
        log(f"filtro de calidad: {str(e)[:100]}")
        return None


def apta_redes(p, juicio, budget):
    u = image_url(p, "https://dazpremiumfit.com", ig=True)
    if not u:
        return False
    if u in juicio:
        return juicio[u]
    cur = load_json("curador_cache.json", {})
    if cur.get("plano", {}).get(u) or cur.get("collage", {}).get(u) or cur.get("diseno_grande", {}).get(u) is False:
        juicio[u] = False
        return False
    if budget[0] <= 0:
        return False
    budget[0] -= 1
    v = juez_foto(u)
    if v is not None:
        juicio[u] = v
    return bool(v)


def pick(products, state, n, rng):
    used = set(state.get("used", [])[-600:])
    ok = [p for p in products if p.get("available", True) and not p.get("hidden") and not p.get("draft")
          and p.get("price_usd", 0) > 0 and image_url(p, "https://dazpremiumfit.com", ig=True)]
    fresh = [p for p in ok if p["id"] not in used]
    if len(fresh) < n:
        state["used"] = []
        fresh = ok
    # variedad (motor redes_variedad.py): si hay recomendación reciente, evita lo publicado hace <14 días
    # (salvo que no queden otras piezas) y prefiere la línea menos publicada. Sin archivo: igual que siempre.
    var = variedad_reciente()
    if var:
        evitar = set(var.get("evitar") or [])
        otras = [p for p in fresh if p["id"] not in evitar]
        if len(otras) >= n:
            fresh = otras
    # primero diseños propios y novedades, luego el resto
    own = [p for p in fresh if "dazmond" in (p.get("source_text", "") + p.get("supplier", "")).lower()
           or p.get("badge") in ("new", "top1", "bestseller")]
    pool = own + [p for p in fresh if p not in own]
    orden = None
    if var:
        try:
            from redes_variedad import linea_de
            pref = (var.get("preferir") or {}).get("linea")
            if pref:  # la mitad de la tanda (mínimo 1) sale de la línea menos publicada; el resto, como siempre
                a = [p for p in pool if linea_de(p) == pref]
                b = [p for p in pool if linea_de(p) != pref]
                ha, hb = a[:40], b[:40]
                rng.shuffle(ha)
                rng.shuffle(hb)
                k = max(1, (n + 1) // 2)
                orden = ha[:k] + hb + b[40:] + ha[k:] + a[40:]
        except Exception:
            orden = None
    if orden is None:
        head = pool[:40]
        rng.shuffle(head)
        orden = head + pool[40:]
    out, fams = [], set()
    juicio = load_json("redes_calidad.json", {})
    budget = [30]
    for p in orden:
        if p.get("fam") in fams:
            continue
        if not apta_redes(p, juicio, budget):
            continue
        fams.add(p.get("fam"))
        out.append(p)
        if len(out) >= n:
            break
    save_json("redes_calidad.json", juicio)
    return out


def gancho_viral(items):
    """Frase de arranque del motor de viralidad (viralidad.py). Vacía si está apagado o falla: texto de siempre."""
    try:
        import viralidad
        return viralidad.gancho_texto(items)
    except Exception:
        return ""


def horarios(conf):
    """(horas de publicación, hora del vídeo). Con el motor de viralidad apagado son las de siempre."""
    slots, reel = list(conf["slots_utc"]), conf.get("reel_slot_utc", 1)
    try:
        import viralidad
        return viralidad.ajustar_slots(slots, reel)
    except Exception:
        return slots, reel


def formato_turno(n, hour, conf):
    """(número de productos, ¿vídeo?). Con el motor de viralidad apagado es lo de siempre."""
    reels = bool(conf.get("reels", True))
    reel_slot = horarios(conf)[1]
    try:
        import viralidad
        return viralidad.formato_publicacion(n, hour, reel_slot, reels)
    except Exception:
        return n, reels and hour == reel_slot


def caption(items, site):
    """Texto sobrio, como las grandes casas: el nombre, la firma y la web. Sin precios ni emojis."""
    names = [p.get("name_en") or "DAZMOND" for p in items]
    head = names[0] if len(names) == 1 else " · ".join(names[:3])
    if BRAND == "dpf":
        gancho = gancho_viral(items)  # solo con el motor de viralidad encendido; si no, vacío
        if gancho:
            head = f"{gancho}\n\n{head}"
        return f"{head}\n\n{TAGLINE}\nDAZ Premium Fit · {site.replace('https://', '')}\n\n{TAGS}"
    if BRAND == "valmont":
        return (f"{head}\n\nAprende a invertir con método · Learn to invest with a method.\n"
                f"Valmont & Co. · {site.replace('https://', '')}\n\n{TAGS}")
    return f"{head}\n\nDAZMOND — American Luxury House.\nMade to order · {site.replace('https://', '')}\n\n{TAGS}"


def _multipart(fields, file_field, filename, data, ctype="image/jpeg"):
    b = "----dz" + str(random.randint(10**9, 10**10))
    out = []
    for k, v in fields.items():
        out.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    out.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\n"
               f"Content-Type: {ctype}\r\n\r\n".encode() + data + b"\r\n")
    out.append(f"--{b}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={b}"


def upload_photo(page, ptoken, jpg_bytes, published=False, message=""):
    fields = {"access_token": ptoken, "published": "true" if published else "false"}
    if message:
        fields["message"] = message
    if not published:
        fields["temporary"] = "true"
    body, ctype = _multipart(fields, "source", "dz.jpg", jpg_bytes)
    req = urllib.request.Request(f"{GRAPH}/{page}/photos", data=body, method="POST",
                                 headers={"Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:400])


def kicker_for(p):
    if BRAND == "dpf":
        women = any(str(c).startswith("mujer") for c in p.get("categories") or [])
        return p.get("line") or ("TOUGH BITCH" if women else "IMMORTAL WARRIOR")
    if BRAND == "valmont":
        return {"book": "THE VALMONT LIBRARY", "guide": "VALMONT GUIDES", "course": "VALMONT ACADEMY",
                "free": "FREE RESOURCE", "subscription": "VALMONT MEMBERS"}.get(p.get("kind"), "VALMONT & CO.")
    return "NEW IN"


def campaign_cards(items, site):
    """Convierte la foto de cada producto en una pieza de campaña (estilo de la marca)."""
    import io
    from social_studio import card
    out = []
    for p in items:
        u = image_url(p, site, ig=True) or image_url(p, site)
        if not u:
            continue
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
            from PIL import Image
            img = Image.open(io.BytesIO(raw))
            kicker = kicker_for(p)
            pic = card(BRAND, img, p.get("name_en") or "", kicker)
            buf = io.BytesIO()
            pic.save(buf, "JPEG", quality=92)
            out.append((p, buf.getvalue()))
        except Exception as e:
            log(f"No pude preparar la pieza de {p.get('id')}: {str(e)[:120]}")
    return out


def fetch_image(p, site):
    import io
    from PIL import Image
    u = image_url(p, site, ig=True) or image_url(p, site)
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return Image.open(io.BytesIO(r.read()))


def publish_reel(page, ig, token, ptoken, items, site, seed):
    """Vídeo de marca (stock + productos + logo). Se sube a Facebook y desde ahí a Instagram Reels."""
    import tempfile
    from brand_reel import make_reel
    prods = []
    for p in items[:2]:
        try:
            prods.append((fetch_image(p, site), p.get("name_en") or ""))
        except Exception as e:
            log(f"Sin foto para el vídeo ({p.get('id')}): {str(e)[:80]}")
    out = os.path.join(tempfile.mkdtemp(), "reel.mp4")
    make_reel(BRAND, prods, out, seed=seed)
    data = open(out, "rb").read()
    cap = caption(items[:2], site)
    body, ctype = _multipart({"access_token": ptoken, "description": cap, "published": "true"},
                             "source", "reel.mp4", data, "video/mp4")
    req = urllib.request.Request(f"https://graph-video.facebook.com/v23.0/{page}/videos", data=body,
                                 method="POST", headers={"Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            vid = json.loads(r.read().decode())["id"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:400])
    res = {"facebook_video": vid}
    src = None
    for _ in range(36):  # hasta 6 minutos a que Facebook procese el vídeo
        info = api(vid, {"fields": "source,status", "access_token": ptoken}, "GET")
        src = info.get("source")
        if src and (info.get("status") or {}).get("video_status") in (None, "ready"):
            break
        time.sleep(10)
    if not src:
        raise RuntimeError("Facebook no devolvió la dirección del vídeo a tiempo")
    # 1.º subida DIRECTA del archivo a Instagram (método oficial «resumable»): Instagram no tiene que descargar
    #    el vídeo de una dirección temporal de Facebook, que era lo que fallaba («no pudo procesar el vídeo»).
    # 2.º si eso falla, el método de antes con la dirección del vídeo de Facebook.
    errores = []
    for metodo in ("directa", "enlace"):
        try:
            if metodo == "directa":
                c = api(f"{ig}/media", {"media_type": "REELS", "upload_type": "resumable", "caption": cap,
                                        "share_to_feed": "true", "access_token": token})
                up = urllib.request.Request(f"https://rupload.facebook.com/ig-api-upload/v23.0/{c['id']}", data=data,
                                            method="POST", headers={"Authorization": f"OAuth {token}", "offset": "0",
                                                                    "file_size": str(len(data))})
                with urllib.request.urlopen(up, timeout=300) as r:
                    json.loads(r.read().decode() or "{}")
            else:
                c = api(f"{ig}/media", {"media_type": "REELS", "video_url": src, "caption": cap, "share_to_feed": "true",
                                        "access_token": token})
            for _ in range(40):
                info = api(c["id"], {"fields": "status_code,status", "access_token": token}, "GET")
                st = info.get("status_code")
                if st == "FINISHED":
                    break
                if st == "ERROR":
                    raise RuntimeError(f"Instagram no pudo procesar el vídeo ({metodo}): {str(info.get('status'))[:160]}")
                time.sleep(10)
            else:
                raise RuntimeError(f"Instagram tardó demasiado en procesar el vídeo ({metodo})")
            res["instagram"] = api(f"{ig}/media_publish", {"creation_id": c["id"], "access_token": token}).get("id")
            res["reel_metodo"] = metodo
            return res
        except Exception as e:  # se prueba el siguiente método y se guarda el motivo exacto
            errores.append(str(e)[:220])
            log(f"Reel por subida {metodo}: {str(e)[:220]}")
    raise RuntimeError(" | ".join(errores))


def card_urls(page, ptoken, cards):
    """Sube las piezas a Facebook sin publicarlas y devuelve sus direcciones (Instagram las lee de ahí)."""
    urls = []
    for _, jpg in cards:
        r = upload_photo(page, ptoken, jpg, published=False)
        info = api(r["id"], {"fields": "images", "access_token": ptoken}, "GET")
        imgs = sorted(info.get("images", []), key=lambda x: -x.get("width", 0))
        if imgs:
            urls.append(imgs[0]["source"])
    return urls


def publish_instagram(ig, token, items, site, urls=None):
    urls = urls or [u for u in (image_url(p, site, ig=True) for p in items) if u]
    if not urls:
        raise RuntimeError("ningún producto tiene foto pública")
    cap = caption(items, site)
    if len(urls) == 1:
        c = api(f"{ig}/media", {"image_url": urls[0], "caption": cap, "access_token": token})
        cid = c["id"]
    else:
        kids = []
        for u in urls[:10]:
            k = api(f"{ig}/media", {"image_url": u, "is_carousel_item": "true", "access_token": token})
            kids.append(k["id"])
        c = api(f"{ig}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": cap,
                                "access_token": token})
        cid = c["id"]
    for _ in range(20):  # esperar a que Instagram procese las fotos
        st = api(cid, {"fields": "status_code", "access_token": token}, "GET").get("status_code")
        if st == "FINISHED":
            break
        if st == "ERROR":
            raise RuntimeError("Instagram no pudo procesar las fotos")
        time.sleep(5)
    r = api(f"{ig}/media_publish", {"creation_id": cid, "access_token": token})
    return r.get("id")


def page_token(page, token):
    """Facebook solo deja publicar en la página con la llave DE LA PÁGINA. Si la guardada es la de la
    persona, se saca aquí la de la página (y no caduca)."""
    try:
        me = api("me", {"fields": "id", "access_token": token}, "GET")
        if str(me.get("id")) == str(page):
            return token
        acc = api("me/accounts", {"fields": "id,access_token", "limit": 100, "access_token": token}, "GET")
        for a in acc.get("data", []):
            if str(a.get("id")) == str(page):
                return a["access_token"]
    except Exception as e:
        log(f"No pude sacar la llave de la página: {str(e)[:150]}")
    return token


def fb_message(p, site):
    link = f"{site}/p/{p['id']}/?lang=en&cur=USD"
    return f"{p.get('name_en') or p.get('name_es') or 'DAZ Premium Fit'}\n\n{TAGLINE}\nDAZ Premium Fit\n{link}"


def titulo_tiktok(items):
    name = items[0].get("name_en") or items[0].get("title") or "DAZ Premium Fit"
    return f"{name} 🔥 {TAGLINE} Shop / Tienda: dazpremiumfit.com {TIKTOK_TAGS}"


def textos(items, site):
    """Todos los textos de la publicación, uno por red (son los que pasan la revisión automática)."""
    cap = caption(items, site)
    return {"instagram": cap, "reel": caption(items[:2], site), "facebook": fb_message(items[0], site),
            "threads": cap[:490], "tiktok": titulo_tiktok(items)}


def publish_facebook(page, token, p, site, card_jpg=None):
    token = page_token(page, token)
    link = f"{site}/p/{p['id']}/?lang=en&cur=USD"
    msg = fb_message(p, site)
    if card_jpg:
        r = upload_photo(page, token, card_jpg, published=True, message=msg)
        return r.get("post_id") or r.get("id")
    url = image_url(p, site)
    if url:
        r = api(f"{page}/photos", {"url": url, "message": msg, "access_token": token})
    else:
        r = api(f"{page}/feed", {"message": msg, "link": link, "access_token": token})
    return r.get("post_id") or r.get("id")


SETUP_V = 1


def auto_setup(cfg):
    """Deja la publicación diaria activada (2 al día, con vídeo) sin tocar nada a mano."""
    mp = cfg.get("meta_publisher") or {}
    if mp.get("setup_v") == SETUP_V:
        return cfg
    mp.update({"enabled": True, "max_per_day": 2, "min_gap_hours": 5, "reels": True, "setup_v": SETUP_V})
    mp.setdefault("page_id", DEFAULTS["page_id"])
    cfg["meta_publisher"] = mp
    save_json("config.json", cfg)
    log("Publicación diaria activada en config.json.")
    return cfg


def discover(conf, token):
    """Encuentra la página por su nombre y el Instagram conectado a ella (no hace falta copiar números)."""
    try:
        acc = api("me/accounts", {"fields": "id,name,instagram_business_account", "limit": 100,
                                   "access_token": token}, "GET").get("data", [])
    except Exception as e:
        log(f"No pude listar las páginas: {str(e)[:120]}")
        return conf
    page = next((a for a in acc if str(a.get("id")) == str(conf.get("page_id"))), None) or \
        next((a for a in acc if (a.get("name") or "").strip().lower() == conf.get("page_name", "").lower()), None)
    if page:
        conf["page_id"] = page["id"]
        if not conf.get("ig_user_id") and page.get("instagram_business_account"):
            conf["ig_user_id"] = page["instagram_business_account"]["id"]
    return conf


def foto_por_producto(items, site):
    return {p["id"]: image_url(p, site, ig=True) or image_url(p, site) or "" for p in items}


def revisar_turno(items, products, state, cfg, site, cards=None):
    """Revisión automática (revision_redes.py) de todo lo que va a salir en las 4 redes."""
    import aprobacion
    import revision_redes
    extra_hosts = (cfg.get("revision_redes") or {}).get("hosts_fotos") or []
    byid = {p["id"]: p for p in products}
    logo_ok = bool(cards) and len(cards) == len(items) and os.path.exists(revision_redes.LOGO)
    fotos = foto_por_producto(items, site)
    loaded = {fotos.get(p["id"]) for p, _ in cards or []}  # estas ya se descargaron para hacer la pieza con el logo
    return revision_redes.revisar(items, textos(items, site), byid, aprobacion.historial(state.get("log", [])),
                                  fotos, logo_ok=logo_ok, extra_photo_hosts=extra_hosts,
                                  url_ok=lambda u: u in loaded or revision_redes.url_loads(u))


def preview_file(cards):
    """Guarda la primera pieza (con el logo) para enseñártela en Telegram."""
    if not cards:
        return None
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "vista_previa.jpg")
    with open(path, "wb") as f:
        f.write(cards[0][1])
    return path


def permalink_ig(media_id, token):
    try:
        return api(str(media_id), {"fields": "permalink", "access_token": token}, "GET").get("permalink") or ""
    except Exception:
        return "https://www.instagram.com/"


def main():
    token = os.environ.get("META_PAGE_TOKEN", "").strip()
    if not token:
        log("Falta el secreto META_PAGE_TOKEN: hoy no publico.")
        return 0
    import aprobacion
    cfg = auto_setup(load_json("config.json", {}))
    conf = {**DEFAULTS, **{k: v for k, v in cfg.get("meta_publisher", {}).items() if v not in ("", None)}}
    if not conf.get("enabled", True):
        return 0
    site = (cfg.get("site_url") or "https://dazpremiumfit.com").rstrip("/")
    now = datetime.now(timezone.utc)
    today = f"{now:%Y-%m-%d}"
    state = load_json("meta_publisher.json", {"done": [], "used": [], "log": []})
    products = load_json("products.json", {"products": []}).get("products", [])
    byid = {p["id"]: p for p in products}
    aprobacion.reintentar_vistas(byid)

    # 1) Lo que ya pasó la revisión y las 2 horas sin «🚫 No publicar» → se publica ahora
    for slot in aprobacion.listos():
        if slot in state["done"]:
            aprobacion.marcar(slot, "publicada")
            continue
        return publicar_turno(slot, token, conf, cfg, site, state, products)

    # 2) Turno nuevo: la última hora elegida que ya pasó hoy (si una ejecución se salta la hora exacta, sirve la siguiente)
    passed = [h for h in sorted(horarios(conf)[0]) if h <= now.hour]
    if not passed:
        log(f"No toca publicar ahora (hora UTC {now.hour}).")
        return 0
    slot = f"{today}-{passed[-1]}"
    if slot in state["done"]:
        log("Este turno ya está hecho.")
        return 0
    est = aprobacion.estado_post(slot)
    if est == "en_espera":
        log("Este turno ya pasó la revisión: espera las 2 horas por si pulsas «No publicar».")
        return 0
    if est in ("cancelada", "fallida", "publicada"):
        log(f"Este turno ya está cerrado ({est}).")
        return close_slot(state, slot, (aprobacion.post(slot) or {}).get("ids", []))
    today_posts = [x for x in state.get("log", []) if str(x.get("slot", "")).startswith(today)]
    if len(today_posts) >= conf.get("max_per_day", 2):
        log("Ya se hicieron las publicaciones de hoy.")
        return 0
    if time.time() - state.get("last_ts", 0) < conf.get("min_gap_hours", 5) * 3600:
        log("La última publicación fue hace poco; espero al siguiente turno.")
        return 0
    n_prod = formato_turno(conf["products_per_post"], passed[-1], conf)[0]
    items = pick(products, state, n_prod, random.Random(slot))
    if not items:
        log("No hay productos con foto para publicar.")
        return 0
    cards = []
    try:
        cards = campaign_cards(items, site)
    except Exception as e:
        log(f"No pude preparar las piezas con el logo: {str(e)[:150]}")
    if len(cards) != len(items):
        log("Sin pieza con el logo para cada producto: este turno no se publica (regla: todo con el logo).")
        return 0
    motivos = revisar_turno(items, products, state, cfg, site, cards)
    import revision_redes
    txt = textos(items, site)
    res = aprobacion.proponer(slot, items, motivos, txt["instagram"], preview_file(cards),
                              huella=revision_redes.huella([p["id"] for p in items]),
                              texto_h=revision_redes.huella_texto(txt["instagram"]))
    if res == "fallida":
        log(f"La revisión automática paró la publicación: {'; '.join(motivos)}")
        close_slot(state, slot, items)
    else:
        log("Publicación revisada y enviada a Telegram: sale sola en 2 horas si no pulsas «No publicar».")
    return 0


def close_slot(state, slot, items):
    """Turno cerrado sin publicar (revisión no superada o «No publicar»): no se vuelve a proponer
    y esos productos esperan a otro día."""
    state["done"] = (state["done"] + [slot])[-200:]
    state["used"] = (state.get("used", []) + [p["id"] if isinstance(p, dict) else p for p in items])[-600:]
    save_json("meta_publisher.json", state)
    return 0


def publicar_turno(slot, token, conf, cfg, site, state, products):
    """Publica un turno revisado cuyas 2 horas ya pasaron sin «🚫 No publicar»."""
    import aprobacion
    rec = aprobacion.post(slot) or {}
    if aprobacion.vetada_en_github(slot):
        aprobacion.marcar(slot, "cancelada")
        log("Pulsaste «No publicar» hace un momento: cancelada.")
        return close_slot(state, slot, rec.get("ids", []))
    byid = {p["id"]: p for p in products}
    items = [byid[i] for i in rec.get("ids", []) if i in byid]
    cards = []
    if items:
        try:
            cards = campaign_cards(items, site)
        except Exception as e:
            log(f"No pude preparar las piezas con el logo: {str(e)[:150]}")
    # se vuelve a revisar justo antes de publicar (por si algo cambió en estas 2 horas)
    motivos = revisar_turno(items, products, state, cfg, site, cards) if items else ["los productos ya no están en la tienda"]
    if items and not motivos:  # lo que ya estaba en cola también pasa el filtro de calidad nuevo
        juicio, budget = load_json("redes_calidad.json", {}), [10]
        malas = [p.get("name_en") or p["id"] for p in items if not apta_redes(p, juicio, budget)]
        save_json("redes_calidad.json", juicio)
        if malas:
            motivos = ["foto digital o sin el diseño DPF visible: " + ", ".join(malas)[:200]]
        elif len(cards) != len(items):
            motivos = ["falta la pieza con el logo de algún producto"]
    if motivos:
        aprobacion.marcar(slot, "fallida", motivos=motivos[:5])
        notify(f"🔎 La revisión automática ha parado una publicación de redes justo antes de salir.\n"
               f"Motivo: {motivos[0]}.\nEn el próximo turno preparo otra nueva.")
        return close_slot(state, slot, rec.get("ids", []))
    result = {"slot": slot, "ids": [p["id"] for p in items]}
    conf = discover(conf, token)
    ptoken = page_token(conf["page_id"], token)
    links = []
    if not conf.get("ig_user_id"):
        log("La página aún no tiene Instagram conectado: hoy publico solo en Facebook.")
    hour = int(slot.rsplit("-", 1)[1])
    usa_reel = formato_turno(len(items), hour, conf)[1]
    if usa_reel and conf.get("ig_user_id"):
        try:
            r = publish_reel(conf["page_id"], conf["ig_user_id"], token, ptoken, items, site, slot)
            result.update({"reel": True, "instagram": r.get("instagram"), "facebook": r.get("facebook_video")})
            anotar_viral(result, items, slot, site, "reel")
            log(f"Vídeo publicado: {r}")
            links = [("Instagram", permalink_ig(r.get("instagram"), token)),
                     ("Facebook", f"https://www.facebook.com/{r.get('facebook_video')}")]
            return finish(state, slot, result, items, links)
        except Exception as e:
            log(f"El vídeo falló, publico fotos en su lugar: {str(e)[:200]}")
            result["reel_error"] = str(e)[:450]
    anotar_viral(result, items, slot, site, "carrusel" if len(items) > 1 else "foto")
    urls = None
    try:
        urls = card_urls(conf["page_id"], ptoken, cards) or None
    except Exception as e:
        log(f"No pude subir las piezas con el logo: {str(e)[:150]}")
    try:
        if not conf.get("ig_user_id"):
            raise RuntimeError("sin Instagram conectado a la página")
        if not urls:  # solo se publican las piezas con el logo, nunca la foto suelta
            raise RuntimeError("no pude subir las fotos con el logo")
        result["instagram"] = publish_instagram(conf["ig_user_id"], token, items, site, urls)
        log(f"Instagram publicado: {result['instagram']}")
        links.append(("Instagram", permalink_ig(result["instagram"], token)))
    except Exception as e:
        result["instagram_error"] = str(e)[:300]
        log(f"Instagram falló: {e}")
    try:
        result["facebook"] = publish_facebook(conf["page_id"], token, items[0], site, cards[0][1])
        log(f"Facebook publicado: {result['facebook']}")
        links.append(("Facebook", f"https://www.facebook.com/{result['facebook']}"))
    except Exception as e:
        result["facebook_error"] = str(e)[:300]
        log(f"Facebook falló: {e}")
    return finish(state, slot, result, items, links)


def anotar_viral(result, items, slot, site, formato):
    """Guarda los rasgos de la publicación (gancho, formato, línea, prenda, hora) para que el motor de
    viralidad aprenda de ella. Solo si el motor está encendido; apagado no cambia nada."""
    try:
        import viralidad
        if viralidad.activo():
            result["viral"] = viralidad.rasgos(items, textos(items, site)["instagram"], slot, formato)
    except Exception as e:
        log(f"viralidad: no pude anotar los rasgos ({str(e)[:80]})")


def finish(state, slot, result, items, links=()):
    import aprobacion
    state["done"] = (state["done"] + [slot])[-200:]
    state["last_ts"] = time.time()
    state["used"] = (state.get("used", []) + result["ids"])[-600:]
    state["log"] = (state.get("log", []) + [result])[-100:]
    save_json("meta_publisher.json", state)
    aprobacion.marcar(slot, "publicada")  # Threads y TikTok publican después este mismo turno
    names = ", ".join(p.get("name_es", p["id"]) for p in items)
    for red, link in links:
        aprobacion.anotar_publicado(slot, red, link, names)
    errs = "; ".join(f"{k}: {v[:150]}" for k, v in result.items() if k.endswith("_error"))
    if errs and errs == state.get("last_err"):
        pass  # mismo fallo que la vez anterior: no repito el aviso
    elif errs:
        state["last_err"] = errs
        save_json("meta_publisher.json", state)
        notify("⚠️ Redes: " + errs)
    else:
        state["last_err"] = ""
        save_json("meta_publisher.json", state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
