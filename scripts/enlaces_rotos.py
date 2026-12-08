#!/usr/bin/env python3
"""
MOTOR 39 · ENLACES ROTOS (una vez al día, con el médico).

Revisa TODAS las páginas publicadas (portada, fichas p/, páginas de búsqueda shop/ y es/, políticas,
contacto, about) y cada enlace interno, imagen, script y hoja de estilos que apunta a la propia web:
si el archivo no existe en lo que se publica, es un enlace roto. También revisa que cada página
del mapa del sitio exista. Resultado en data/enlaces.json (cuántos enlaces, cuántos rotos y dónde);
aviso por Telegram solo si hay rotos y como mucho una vez al día. No cambia nada por su cuenta.
"""
import os
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, load_json, notify, save_json  # noqa: E402

TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
HOST = "dazpremiumfit.com"
SKIP_DIRS = {".git", ".github", "scripts", "tests", "node_modules", "__pycache__", "out", "docs", "yarvis"}
ATTR = re.compile(r'''(?:href|src)\s*=\s*["']([^"'#][^"']*)["']''', re.I)


def pages(root=ROOT):
    for d, subs, files in os.walk(root):
        subs[:] = [s for s in subs if s not in SKIP_DIRS and not s.startswith(".")]
        for f in files:
            if f.endswith(".html"):
                yield os.path.join(d, f)


def target_path(url, page, root=ROOT):
    """Ruta local a la que apunta un enlace interno, o None si es externo o no comprobable."""
    u = urlparse(url)
    if u.scheme in ("mailto", "tel", "javascript", "data") or url.startswith(("{", "$")):
        return None
    if u.scheme in ("http", "https"):
        if u.netloc not in (HOST, "www." + HOST):
            return None
        path = u.path
    elif u.scheme:
        return None
    else:
        path = u.path
    if not path:
        return None
    path = unquote(path)
    if path.startswith("/"):
        full = os.path.join(root, path.lstrip("/"))
    else:
        full = os.path.normpath(os.path.join(os.path.dirname(page), path))
    if path.endswith("/") or os.path.isdir(full):
        full = os.path.join(full, "index.html")
    return full


def check(root=ROOT):
    total, broken = 0, []
    for page in pages(root):
        try:
            html = open(page, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for url in set(ATTR.findall(html)):
            if "${" in url:
                continue
            tp = target_path(url, page, root)
            if tp is None:
                continue
            total += 1
            if not os.path.exists(tp):
                broken.append({"pagina": os.path.relpath(page, root), "enlace": url})
    try:  # cada página del mapa del sitio tiene que existir
        sm = open(os.path.join(root, "sitemap.xml"), encoding="utf-8").read()
        for loc in re.findall(r"<loc>([^<]+)</loc>", sm):
            total += 1
            tp = target_path(loc, os.path.join(root, "sitemap.xml"), root)
            if tp and not os.path.exists(tp):
                broken.append({"pagina": "sitemap.xml", "enlace": loc})
    except OSError:
        pass
    return total, broken


def main():
    prev = load_json("enlaces.json", {}) or {}
    if prev.get("fecha") == TODAY and not os.environ.get("ENLACES_YA"):
        return
    total, broken = check()
    out = {"fecha": TODAY, "enlaces": total, "rotos": len(broken), "detalle": broken[:200],
           "historico": (prev.get("historico", []) + [{"fecha": TODAY, "enlaces": total, "rotos": len(broken)}])[-30:]}
    save_json("enlaces.json", out)
    print(f"[enlaces] {total} enlaces internos revisados · {len(broken)} rotos")
    if broken:
        ej = "; ".join(f"{b['pagina']} → {b['enlace']}" for b in broken[:5])
        notify(f"🔗 Web DPF: {len(broken)} enlaces rotos (de {total}). Ejemplos: {ej}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # nunca para al médico
        print(f"[enlaces] fallo: {e}")
