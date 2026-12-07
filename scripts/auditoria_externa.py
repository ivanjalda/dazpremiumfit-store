#!/usr/bin/env python3
"""
AUDITORÍA DE TODO LO PUBLICADO FUERA (punto 25 del plan). Corre cada hora con el médico y avisa una vez al día.

Revisa lo que ven Google Merchant, Bing (Microsoft Merchant), Pinterest y Meta, que leen los catálogos
feeds/catalogo-en.xml y feeds/catalogo-es.xml, y lo que ya se publicó en redes (Instagram, Facebook y Threads):

  Catálogos, artículo por artículo:
    1. el enlace lleva a una pieza que está a la vista en la tienda y tiene su página;
    2. marca «DAZ Premium Fit» y ningún nombre de otra marca en el título ni en la descripción;
    3. el precio es el mismo que en la tienda (y que en Stripe);
    4. coherencia de línea: Tough Bitch (mujer) nunca como hombre e Immortal Warrior (hombre) nunca como mujer;
    5. título limpio: sin palabras en el otro idioma, sin MAYÚSCULAS a gritos, ni demasiado corto o largo;
    6. foto principal que responde (solo en GitHub, donde hay internet; como mucho 80 fotos por vuelta).
  Lo que falla se ARREGLA solo: la pieza sale del catálogo externo (data/auditoria.json → «excluir»)
  hasta que vuelva a estar bien; en la tienda no se toca nada. Nunca se borra nada.
  Redes: publicaciones de los últimos 30 días que enseñan piezas que ya no están a la vista
  (no se borran solas: borrar algo publicado necesita tu permiso; te llega la lista).
  Fuera: robots.txt deja pasar a Googlebot y Googlebot-Image y el catálogo publicado responde.
Resultado en data/auditoria.json y un aviso corto por Telegram solo si hay algo (máximo uno al día).
"""

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, load_json, notify, save_json  # noqa: E402

NOW = datetime.now(timezone.utc)
TODAY = NOW.strftime("%Y-%m-%d")
SITE = "https://dazpremiumfit.com"
ONLINE = os.environ.get("GITHUB_ACTIONS") == "true" or os.environ.get("AUDITORIA_ONLINE") == "1"
MAX_FOTOS = 80
OTRAS_MARCAS = re.compile(
    r"\b(nike|adidas|gymshark|under ?armour|puma|reebok|lululemon|alo yoga|vuori|champion|fila|new balance|"
    r"asics|jordan|yeezy|supreme|gildan|bella ?\+? ?canvas|comfort colors|next level apparel|hanes|printify|printful|"
    r"interestprint|aliexpress|shein|temu|dazmond)\b", re.I)
ES_WORDS = re.compile(r"\b(mujer|hombre|camiseta|sudadera|zapatillas|mallas|pantal[oó]n|falda|sujetador|calcetines)\b", re.I)
EN_WORDS = re.compile(r"\b(women'?s|men'?s|t-shirt|hoodie|sneakers|skirt|sports bra|socks)\b", re.I)  # «leggings» y «shorts» también se dicen así en español


def log(m):
    print(f"[auditoría] {m}", flush=True)


def items_of(path):
    try:
        xml = open(path, encoding="utf-8").read()
    except OSError:
        return []
    out = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        g = lambda tag: (re.search(rf"<{tag}>(.*?)</{tag}>", it, re.S) or [None, ""])[1]
        link = g("link")
        m = re.search(r"/p/([^/?]+)/", link)
        out.append({"id": g("g:id"), "pid": m.group(1) if m else "", "title": g("title"), "desc": g("description"),
                    "price": g("g:price"), "sale": g("g:sale_price"), "brand": g("g:brand"), "gender": g("g:gender"),
                    "img": g("g:image_link"), "link": link})
    return out


def head_ok(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0 (DPF auditoría)"})
        with urllib.request.urlopen(req, timeout=12) as r:
            return 200 <= r.status < 400
    except Exception:
        try:  # algunos servidores de fotos no aceptan HEAD
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DPF auditoría)", "Range": "bytes=0-64"})
            with urllib.request.urlopen(req, timeout=12) as r:
                return 200 <= r.status < 400
        except Exception:
            return False


def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
            return r.read().decode("utf-8", "ignore")
    except Exception:
        return None


def revisar_articulo(it, lang, prod):
    """Lista de problemas de un artículo del catálogo (vacía si está perfecto)."""
    fallos = []
    if not prod:
        return ["enlace a una pieza que no existe"]
    if prod.get("hidden") or prod.get("available") is False:
        fallos.append("pieza oculta en la tienda")
    if not os.path.exists(os.path.join(ROOT, "p", it["pid"], "index.html")):
        fallos.append("sin página de producto")
    if it["brand"] != "DAZ Premium Fit":
        fallos.append("marca distinta de DAZ Premium Fit")
    texto = f"{it['title']} {it['desc']}"
    if OTRAS_MARCAS.search(texto):
        fallos.append(f"nombra otra marca ({OTRAS_MARCAS.search(texto).group(0)})")
    try:
        precio = float(it["price"].split()[0])
        if abs(precio - float(prod.get("price_usd") or 0)) > 0.01:
            fallos.append(f"precio {precio:.2f} distinto del de la tienda {float(prod.get('price_usd') or 0):.2f}")
    except (ValueError, IndexError):
        fallos.append("precio vacío")
    t = it["title"]
    nombre = f"{prod.get('name_en', '')} {t}".lower()
    if ("tough bitch" in nombre or "bunny" in nombre) and it["gender"] == "male":
        fallos.append("Tough Bitch (mujer) marcado como hombre")
    if "immortal warrior" in nombre and it["gender"] == "female":
        fallos.append("Immortal Warrior (hombre) marcado como mujer")
    if lang == "en" and ES_WORDS.search(t):
        fallos.append("título en inglés con palabras en español")
    if lang == "es" and EN_WORDS.search(t) and not re.search(r"immortal warrior|tough bitch", t, re.I):
        fallos.append("título en español con palabras en inglés")
    letras = re.sub(r"[^A-Za-z]", "", t)
    if len(letras) > 12 and sum(c.isupper() for c in letras) / len(letras) > 0.7:
        fallos.append("título en mayúsculas")
    if len(t) < 12 or len(t) > 150:
        fallos.append("título demasiado corto o largo")
    if not it["img"].startswith("https://"):
        fallos.append("foto sin https")
    return fallos


def main():
    products = {p["id"]: p for p in (load_json("products.json", {}) or {}).get("products", [])}
    prev = load_json("auditoria.json", {}) or {}
    fotos_ok = prev.get("fotos_ok", {})          # url -> fecha comprobada (no se repite en 7 días)
    excluir, motivos, total = {}, {}, 0
    feeds = {"en": "feeds/catalogo-en.xml", "es": "feeds/catalogo-es.xml"}
    revisadas = 0
    for lang, rel in feeds.items():
        for it in items_of(os.path.join(ROOT, rel)):
            total += 1
            fallos = revisar_articulo(it, lang, products.get(it["pid"]))
            if ONLINE and it["img"] and revisadas < MAX_FOTOS:
                vista = fotos_ok.get(it["img"], "")
                if not vista or vista < (NOW - timedelta(days=7)).strftime("%Y-%m-%d"):
                    revisadas += 1
                    if head_ok(it["img"]):
                        fotos_ok[it["img"]] = TODAY
                    else:
                        fallos.append("la foto principal no carga")
            if fallos and it["pid"]:
                excluir.setdefault(it["pid"], set()).update(fallos)
    for pid, f in excluir.items():
        motivos[f"{pid}"] = sorted(f)
    # Lo que la propia tienda ya oculta no hace falta excluirlo dos veces: se queda fuera solo con la regeneración.
    excl = sorted(pid for pid, f in motivos.items() if f != ["pieza oculta en la tienda"])

    # Redes: piezas publicadas en los últimos 30 días que ya no están a la vista
    desde = (NOW - timedelta(days=30)).strftime("%Y-%m-%d")
    redes = []
    for entry in (load_json("meta_publisher.json", {}) or {}).get("log", []):
        if str(entry.get("slot", ""))[:10] < desde:
            continue
        for pid in entry.get("ids", []):
            p = products.get(pid)
            if not p or p.get("hidden") or p.get("available") is False:
                redes.append({"fecha": entry.get("slot", "")[:10], "pieza": pid, "instagram": entry.get("instagram"),
                              "facebook": entry.get("facebook")})
    fuera = {}
    if ONLINE:
        rb = get(f"{SITE}/robots.txt") or ""
        fuera["robots_google"] = bool(re.search(r"User-agent:\s*Googlebot\s*\n\s*Allow:\s*/", rb)) and \
            bool(re.search(r"User-agent:\s*Googlebot-Image", rb))
        live = get(f"{SITE}/feeds/catalogo-en.xml") or ""
        fuera["catalogo_publicado"] = live.count("<item>")
    out = {"fecha": NOW.isoformat(timespec="minutes"), "articulos": total, "excluir": excl, "motivos": motivos,
           "redes_piezas_retiradas": redes[-40:], "fuera": fuera,
           "fotos_ok": {u: d for u, d in fotos_ok.items() if d >= (NOW - timedelta(days=14)).strftime("%Y-%m-%d")},
           "aviso": prev.get("aviso", "")}
    resumen = []
    if excl:
        tipos = {}
        for pid in excl:
            for f in motivos[pid]:
                tipos[f] = tipos.get(f, 0) + 1
        resumen.append(f"{len(excl)} piezas fuera de Google, Bing y Pinterest hasta que estén perfectas: "
                       + "; ".join(f"{k} ({v})" for k, v in sorted(tipos.items(), key=lambda x: -x[1])[:5]))
    if redes:
        resumen.append(f"{len(redes)} publicaciones recientes en Instagram/Facebook enseñan piezas que ya no están a la "
                       "venta (no las borro sin tu permiso)")
    if fuera and not fuera.get("robots_google", True):
        resumen.append("robots.txt no deja pasar a Googlebot por nombre")
    if fuera and fuera.get("catalogo_publicado") == 0:
        resumen.append("el catálogo publicado no responde")
    log(f"{total} artículos revisados · {len(excl)} piezas excluidas · {len(redes)} publicaciones con piezas retiradas")
    if resumen and out["aviso"] != TODAY:
        notify("🔎 Auditoría de Google, Bing, Pinterest y redes (DPF):\n• " + "\n• ".join(resumen))
        out["aviso"] = TODAY
    save_json("auditoria.json", out)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # la auditoría nunca para la tienda
        log(f"fallo: {e}")
