#!/usr/bin/env python3
"""Threads de DAZ Premium Fit (@dpf_dazpremiumfit): publica lo mismo que acaba de salir en Facebook/Instagram.

- Se ejecuta después de meta_publisher.py y publica el mismo turno, que ya pasó la revisión automática y las
  2 horas sin que pulsaras «🚫 No publicar» en Telegram. Un turno cancelado o parado por la revisión no sale aquí.
- Al publicar deja el enlace para el aviso de Telegram (te llega junto con el de Instagram y Facebook).
- La llave de Threads dura 60 días, pero aquí se RENUEVA SOLA cada semana: la nueva se guarda cifrada en
  data/threads_token.enc (cifrada con una clave sacada de los secretos; nadie puede leerla desde la web).
  Así nunca caduca y no hay que volver a ponerla.
- Primera vez: el secreto THREADS_TOKEN (lo pegas tú una vez).
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import DATA, load_json, notify, save_json  # noqa: E402

API = "https://graph.threads.net/v1.0"
ENC = os.path.join(DATA, "threads_token.enc")
REFRESH_DAYS = 7


def log(m):
    print(f"[threads] {m}", flush=True)


def call(path, params, method="POST"):
    url = path if path.startswith("http") else f"{API}/{path}"
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code}: {e.read().decode()[:300]}")


def _key():
    base = (os.environ.get("THREADS_TOKEN", "") + "|" + os.environ.get("TELEGRAM_BOT_TOKEN", "")).encode()
    return hashlib.sha256(b"dpf-threads|" + base[:40]).hexdigest()


def _openssl(args, data):
    p = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-a", "-A", "-pass", "env:DPF_TK"] + args,
                       input=data, capture_output=True, env={**os.environ, "DPF_TK": _key()})
    if p.returncode:
        raise RuntimeError(p.stderr.decode()[:200])
    return p.stdout


def load_token():
    st = load_json("threads.json", {})
    if os.path.exists(ENC):
        try:
            tok = _openssl(["-d"], open(ENC, "rb").read()).decode().strip()
            if tok:
                return tok, st
        except Exception as e:
            log(f"no pude leer la llave guardada ({e}); uso la del secreto")
    return os.environ.get("THREADS_TOKEN", "").strip(), st


def save_token(tok, st):
    with open(ENC, "wb") as f:
        f.write(_openssl(["-e"], tok.encode()))
    st["refreshed"] = time.time()
    save_json("threads.json", st)


def refresh(tok, st):
    if time.time() - st.get("refreshed", 0) < REFRESH_DAYS * 86400 and os.path.exists(ENC):
        return tok
    r = call("https://graph.threads.net/refresh_access_token",
             {"grant_type": "th_refresh_token", "access_token": tok}, "GET")
    new = r.get("access_token")
    if new:
        save_token(new, st)
        log("llave de Threads renovada (60 días más)")
        return new
    return tok


def main():
    tok, st = load_token()
    if not tok:
        log("Falta el secreto THREADS_TOKEN: Threads aún no conectado.")
        return 0
    try:
        tok = refresh(tok, st)
    except Exception as e:
        log(f"renovación fallida: {e}")
        if "expired" in str(e).lower() or "190" in str(e):
            notify("⚠️ Threads: la llave caducó. Hay que generar una nueva una sola vez.")
            return 0
    mp = load_json("meta_publisher.json", {"log": []})
    last = (mp.get("log") or [None])[-1]
    if not last or not last.get("ids"):
        return 0
    slot = last["slot"]
    if slot in st.get("done", []):
        log("este turno ya está en Threads")
        return 0
    import aprobacion
    if not aprobacion.puede_publicar(slot):
        log("este turno no está liberado (revisión no superada o «No publicar»)")
        return 0
    import meta_publisher as m
    cfg = load_json("config.json", {})
    site = (cfg.get("site_url") or "https://dazpremiumfit.com").rstrip("/")
    prods = {p["id"]: p for p in load_json("products.json", {"products": []}).get("products", [])}
    items = [prods[i] for i in last["ids"] if i in prods]
    if not items:
        return 0
    urls = [u for u in (m.image_url(p, site, ig=True) for p in items) if u][:10]
    text = m.textos(items, site)["threads"]  # el mismo texto que pasó la revisión
    try:
        if len(urls) > 1:
            kids = [call("me/threads", {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true",
                                        "access_token": tok})["id"] for u in urls]
            time.sleep(20)
            c = call("me/threads", {"media_type": "CAROUSEL", "children": ",".join(kids), "text": text,
                                    "access_token": tok})
        elif urls:
            c = call("me/threads", {"media_type": "IMAGE", "image_url": urls[0], "text": text, "access_token": tok})
        else:
            c = call("me/threads", {"media_type": "TEXT", "text": text, "access_token": tok})
        time.sleep(30)  # Threads pide esperar a que procese la foto
        r = call("me/threads_publish", {"creation_id": c["id"], "access_token": tok})
        st["done"] = (st.get("done", []) + [slot])[-200:]
        st.setdefault("log", []).append({"slot": slot, "id": r.get("id"), "ts": time.time()})
        st["log"] = st["log"][-100:]
        save_json("threads.json", st)
        log(f"publicado en Threads: {r.get('id')}")
        try:
            link = call(str(r.get("id")), {"fields": "permalink", "access_token": tok}, "GET").get("permalink")
        except Exception:
            link = ""
        aprobacion.anotar_publicado(slot, "Threads", link or "https://www.threads.net/@dpf_dazpremiumfit",
                                    ", ".join(p.get("name_es", p["id"]) for p in items))
    except Exception as e:
        log(f"Threads falló: {e}")
        if st.get("last_err") != str(e)[:120]:
            st["last_err"] = str(e)[:120]
            save_json("threads.json", st)
            notify(f"⚠️ Threads: {str(e)[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
