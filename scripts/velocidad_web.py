#!/usr/bin/env python3
"""
MOTOR 40 · VELOCIDAD DE LA WEB (una vez al día, con el médico).

Mide lo que pesa cada tipo de página antes de que el cliente vea algo (HTML + JavaScript + estilos que
carga) y las fotos que se cargan de entrada (sin «loading=lazy»), con presupuestos de una tienda rápida
en móvil. Guarda el peso de cada página tipo en data/velocidad.json con su histórico, para ver si la
web engorda, y avisa por Telegram solo si una página pasa de su presupuesto (como mucho una vez al día).
No cambia nada por su cuenta: el médico y la mejora diaria usan el informe.
"""
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, load_json, notify, save_json  # noqa: E402

TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
PRESUPUESTO_KB = {"codigo": 350, "fotos_entrada": 1500}   # KB antes de ver la página en móvil
SRC = re.compile(r'''<(script|link)[^>]+(?:src|href)=["']([^"':]+?\.(?:js|css))(?:\?[^"']*)?["']''', re.I)
IMG = re.compile(r"<img\b[^>]*>", re.I)


def kb(path):
    try:
        return os.path.getsize(path) / 1024
    except OSError:
        return 0.0


def medir(page, root=ROOT):
    html = open(page, encoding="utf-8", errors="ignore").read()
    codigo = len(html.encode()) / 1024
    for _, ref in SRC.findall(html):
        p = os.path.join(root, ref.lstrip("/")) if ref.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(page), ref))
        codigo += kb(p)
    fotos = 0.0
    for tag in IMG.findall(html):
        if "lazy" in tag.lower():
            continue
        m = re.search(r'src=["\']([^"\':]+)["\']', tag)
        if m:
            ref = m.group(1)
            p = os.path.join(root, ref.lstrip("/")) if ref.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(page), ref))
            fotos += kb(p)
    return round(codigo, 1), round(fotos, 1)


def tipos(root=ROOT):
    """Una página de cada tipo: portada, ficha, búsqueda en inglés y en español, política."""
    out = {"portada": os.path.join(root, "index.html")}
    for nombre, carpeta in (("ficha", "p"), ("busqueda_en", "shop"), ("busqueda_es", "es"), ("politica", "policies")):
        d = os.path.join(root, carpeta)
        if os.path.isdir(d):
            subs = sorted(x for x in os.listdir(d) if os.path.isfile(os.path.join(d, x, "index.html")))
            f = os.path.join(d, subs[0], "index.html") if subs else os.path.join(d, "index.html")
            if os.path.isfile(f):
                out[nombre] = f
    return out


def main():
    prev = load_json("velocidad.json", {}) or {}
    if prev.get("fecha") == TODAY and not os.environ.get("VELOCIDAD_YA"):
        return
    res, avisos = {}, []
    for nombre, f in tipos().items():
        c, ft = medir(f)
        res[nombre] = {"codigo_kb": c, "fotos_entrada_kb": ft}
        if c > PRESUPUESTO_KB["codigo"]:
            avisos.append(f"{nombre}: {c:.0f} KB de código (máx. {PRESUPUESTO_KB['codigo']})")
        if ft > PRESUPUESTO_KB["fotos_entrada"]:
            avisos.append(f"{nombre}: {ft:.0f} KB de fotos de entrada (máx. {PRESUPUESTO_KB['fotos_entrada']})")
    out = {"fecha": TODAY, "presupuesto_kb": PRESUPUESTO_KB, "paginas": res, "avisos": avisos,
           "historico": (prev.get("historico", []) + [{"fecha": TODAY, **{k: v["codigo_kb"] for k, v in res.items()}}])[-30:]}
    save_json("velocidad.json", out)
    print("[velocidad] " + " · ".join(f"{k} {v['codigo_kb']} KB" for k, v in res.items()))
    if avisos:
        notify("🐢 Web DPF más pesada de la cuenta: " + "; ".join(avisos))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[velocidad] fallo: {e}")
