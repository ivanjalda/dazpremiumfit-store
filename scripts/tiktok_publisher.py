#!/usr/bin/env python3
"""TikTok de DAZ Premium Fit: publica un vídeo vertical de marca (con el logo) con los productos del turno.

- Se ejecuta después de meta_publisher.py, una vez al día, con el mismo turno que ya pasó la revisión automática
  y las 2 horas sin que pulsaras «🚫 No publicar» en Telegram. Un turno cancelado o parado no sale aquí.
- Al publicar deja el enlace para el aviso de Telegram.
- Conexión: la página https://dazpremiumfit.com/tiktok/ da un código de un solo uso; se pega UNA vez como
  secreto TIKTOK_AUTH_CODE y el flujo "Conectar TikTok" lo cambia por la llave de larga duración.
- La llave de TikTok dura 1 día y la de renovación 1 año, pero aquí se RENUEVA SOLA en cada uso y se guarda
  cifrada en data/tiktok_token.enc. Así nunca caduca y no hay que volver a ponerla.
- Mientras TikTok no apruebe la app, solo deja publicar en privado ("solo yo"); al aprobarla pasa a público solo.

Uso:  python tiktok_publisher.py            -> publica (si toca)
      python tiktok_publisher.py --connect  -> cambia el código TIKTOK_AUTH_CODE por la llave
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import DATA, load_json, notify, save_json  # noqa: E402

API = "https://open.tiktokapis.com/v2"
ENC = os.path.join(DATA, "tiktok_token.enc")
REDIRECT = "https://dazpremiumfit.com/tiktok/"
MIN_GAP_H = 20  # un vídeo al día


def log(m):
    print(f"[tiktok] {m}", flush=True)


def ck():
    return os.environ.get("TIKTOK_CLIENT_KEY", "").strip()


def cs():
    return os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()


def http(url, data=None, headers=None, method=None, raw=False):
    h = dict(headers or {})
    if isinstance(data, dict):
        if h.get("Content-Type", "").startswith("application/json"):
            body = json.dumps(data).encode()
        else:
            body = urllib.parse.urlencode(data).encode()
            h.setdefault("Content-Type", "application/x-www-form-urlencoded")
    else:
        body = data
    req = urllib.request.Request(url, data=body, headers=h, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = r.read().decode() or "{}"
            return txt if raw else json.loads(txt)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code}: {e.read().decode()[:300]}")


# ---------- llave cifrada ----------
def _key():
    base = (cs() + "|" + os.environ.get("TELEGRAM_BOT_TOKEN", "")).encode()
    return hashlib.sha256(b"dpf-tiktok|" + base[:40]).hexdigest()


def _openssl(args, data):
    p = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-a", "-A", "-pass", "env:DPF_TT"] + args,
                       input=data, capture_output=True, env={**os.environ, "DPF_TT": _key()})
    if p.returncode:
        raise RuntimeError(p.stderr.decode()[:200])
    return p.stdout


def load_tokens():
    if not os.path.exists(ENC):
        return {}
    try:
        return json.loads(_openssl(["-d"], open(ENC, "rb").read()).decode())
    except Exception as e:
        log(f"no pude leer la llave guardada: {e}")
        return {}


def save_tokens(t):
    with open(ENC, "wb") as f:
        f.write(_openssl(["-e"], json.dumps(t).encode()))


def oauth(params):
    r = http(f"{API}/oauth/token/", {"client_key": ck(), "client_secret": cs(), **params},
             headers={"Cache-Control": "no-cache"})
    if not r.get("access_token"):
        raise RuntimeError(json.dumps(r)[:300])
    r["got"] = time.time()
    return r


def connect():
    code = os.environ.get("TIKTOK_AUTH_CODE", "").strip()
    if not (ck() and cs() and code):
        log("Faltan TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET o TIKTOK_AUTH_CODE")
        return 1
    st = load_json("tiktok.json", {})
    h = hashlib.sha256(code.encode()).hexdigest()[:16]
    if st.get("code_used") == h and os.path.exists(ENC):
        log("ese código ya se usó y TikTok ya está conectado")
        return 0
    code = urllib.parse.unquote(code)
    t = oauth({"code": code, "grant_type": "authorization_code", "redirect_uri": REDIRECT})
    save_tokens(t)
    st.update({"code_used": h, "connected": time.time(), "open_id": t.get("open_id"), "scope": t.get("scope")})
    save_json("tiktok.json", st)
    try:
        u = http(f"{API}/user/info/?fields=display_name,username",
                 headers={"Authorization": f"Bearer {t['access_token']}"})
        name = (u.get("data") or {}).get("user", {})
        st["account"] = name.get("username") or name.get("display_name")
        save_json("tiktok.json", st)
    except Exception as e:
        log(f"no pude leer el nombre de la cuenta: {e}")
    notify(f"✅ TikTok conectado a DAZ Premium Fit ({st.get('account') or 'cuenta'}). La llave se renueva sola.")
    log("TikTok conectado")
    return 0


def access_token():
    t = load_tokens()
    if not t.get("refresh_token"):
        return None
    if time.time() - t.get("got", 0) > (int(t.get("expires_in", 86400)) - 900):
        t = oauth({"grant_type": "refresh_token", "refresh_token": t["refresh_token"]})
        save_tokens(t)
        log("llave de TikTok renovada")
    return t["access_token"]


# ---------- publicar ----------
def publish_video(tok, path, title):
    auth = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}
    info = http(f"{API}/post/publish/creator_info/query/", {}, headers=auth).get("data") or {}
    opts = info.get("privacy_level_options") or ["SELF_ONLY"]
    privacy = "PUBLIC_TO_EVERYONE" if "PUBLIC_TO_EVERYONE" in opts else opts[0]
    size = os.path.getsize(path)
    init = http(f"{API}/post/publish/video/init/", {
        "post_info": {"title": title[:2000], "privacy_level": privacy, "disable_duet": False,
                      "disable_comment": False, "disable_stitch": False, "brand_content_toggle": False,
                      "brand_organic_toggle": True},
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1},
    }, headers=auth)
    d = init.get("data") or {}
    if not d.get("upload_url"):
        raise RuntimeError(json.dumps(init)[:300])
    data = open(path, "rb").read()
    http(d["upload_url"], data, headers={"Content-Type": "video/mp4", "Content-Length": str(size),
                                          "Content-Range": f"bytes 0-{size - 1}/{size}"}, method="PUT", raw=True)
    pid = d.get("publish_id")
    for _ in range(30):
        time.sleep(10)
        s = http(f"{API}/post/publish/status/fetch/", {"publish_id": pid}, headers=auth).get("data") or {}
        if s.get("status") in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            return pid, privacy, s.get("status")
        if s.get("status") == "FAILED":
            raise RuntimeError(f"TikTok rechazó el vídeo: {s.get('fail_reason')}")
    return pid, privacy, "PROCESSING"


def main():
    if "--connect" in sys.argv:
        return connect()
    if not (ck() and cs()):
        log("TikTok aún sin claves")
        return 0
    st = load_json("tiktok.json", {})
    try:
        tok = access_token()
    except Exception as e:
        log(f"renovación fallida: {e}")
        if st.get("last_err") != "refresh":
            st["last_err"] = "refresh"
            save_json("tiktok.json", st)
            notify("⚠️ TikTok: no pude renovar la llave. Hay que volver a conectar una vez en dazpremiumfit.com/tiktok/")
        return 0
    if not tok:
        log("TikTok aún no conectado (falta el paso de dazpremiumfit.com/tiktok/)")
        return 0
    if time.time() - st.get("last_post", 0) < MIN_GAP_H * 3600:
        log("hoy ya se publicó en TikTok")
        return 0
    mp = load_json("meta_publisher.json", {"log": []})
    last = (mp.get("log") or [None])[-1]
    if not last or not last.get("ids") or last["slot"] in st.get("done", []):
        return 0
    import aprobacion
    if not aprobacion.puede_publicar(last["slot"]):
        log("este turno no está liberado (revisión no superada o «No publicar»)")
        return 0
    import meta_publisher as m
    from brand_reel import make_reel
    cfg = load_json("config.json", {})
    site = (cfg.get("site_url") or "https://dazpremiumfit.com").rstrip("/")
    prods = {p["id"]: p for p in load_json("products.json", {"products": []}).get("products", [])}
    items = [prods[i] for i in last["ids"] if i in prods]
    if not items:
        return 0
    try:
        pics = []
        for p in items[:2]:
            try:
                pics.append((m.fetch_image(p, site), p.get("name_en") or ""))
            except Exception as e:
                log(f"sin foto para el vídeo ({p.get('id')}): {str(e)[:80]}")
        out = os.path.join(tempfile.mkdtemp(), "tiktok.mp4")
        make_reel("dpf", pics, out, seed=int(time.time()) // 86400)
        title = m.textos(items, site)["tiktok"]  # el mismo texto que pasó la revisión (español e inglés)
        pid, privacy, status = publish_video(tok, out, title)
        st["done"] = (st.get("done", []) + [last["slot"]])[-200:]
        st["last_post"] = time.time()
        st.setdefault("log", []).append({"slot": last["slot"], "id": pid, "privacy": privacy, "status": status,
                                         "ts": time.time()})
        st["log"] = st["log"][-100:]
        st.pop("last_err", None)
        save_json("tiktok.json", st)
        log(f"publicado en TikTok ({privacy}, {status}): {pid}")
        acc = st.get("account")
        link = f"https://www.tiktok.com/@{acc}" if acc else "https://www.tiktok.com/"
        if privacy != "PUBLIC_TO_EVERYONE":
            link += " (de momento en privado, hasta que TikTok apruebe la app)"
        aprobacion.anotar_publicado(last["slot"], "TikTok", link, ", ".join(p.get("name_es", p["id"]) for p in items))
    except Exception as e:
        log(f"TikTok falló: {e}")
        if st.get("last_err") != str(e)[:120]:
            st["last_err"] = str(e)[:120]
            save_json("tiktok.json", st)
            notify(f"⚠️ TikTok: {str(e)[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
