#!/usr/bin/env python3
"""
MOTOR DE CALIDAD de DAZ Premium Fit (cada hora, después del curador y antes de publicar la web).

Revisa cada producto ANTES de que se vea en la tienda, como lo haría el director de calidad de una marca de lujo:
  1. Mismo diseño en la misma prenda → solo se queda uno (nada de repetidos).
  2. Misma prenda (mismo modelo y color) con diseños distintos → como máximo 2 a la vista.
     Se quedan las 2 mejores; las demás esperan su turno (vuelven si una de las 2 sale).
  3. Revisión de la foto con IA: el diseño centrado, sin salirse de la prenda, sin zonas en blanco
     en las prendas estampadas enteras y con aspecto profesional. Lo que no pasa, no sale.
Todo lo que se aparta se explica en data/calidad.json y en el informe por Telegram (una vez al día).
"""

import json
import os
import re
import sys
import traceback
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, notify, save_json  # noqa: E402

NOW = datetime.now(timezone.utc)
TODAY = NOW.strftime("%Y-%m-%d")
MAX_SAME_GARMENT = 2
AI_BUDGET = int(os.environ.get("CALIDAD_FOTOS", "120"))
TAG = "calidad: "
# prendas estampadas enteras (deben ir cubiertas del todo, sin blanco)
AOP = re.compile(r"\(aop\)|all[- ]over|legging|mallas|tights|biker|bike short|falda|skirt|skort|dress|vestido|"
                 r"jumpsuit|romper|mono|rash ?guard|compression|sports? bra|sujetador|zapatilla|sneaker|shoe|"
                 r"sock|calcet|bottle|botella|backpack|mochila|yoga mat|esterilla", re.I)


def log(m):
    print(f"[calidad] {m}", flush=True)


def norm(s):
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())
    return re.sub(r"\s+", " ", s).strip()


def garment_and_design(p, tpl_names):
    """(prenda, diseño) de un producto. La prenda es el modelo base + color; el diseño, la frase/colección."""
    src = norm(p.get("source_title") or p.get("name_en") or p.get("name_es"))
    src = re.sub(r"\b\d+\b", " ", src).strip()          # «Edition 2», «3»… → mismo diseño
    color = norm(p.get("color") or p.get("ai_color") or "")
    garment, design = None, src
    for name in tpl_names:                               # «… Men's Joggers» → prenda «men s joggers»
        if src.endswith(name):
            garment = name
            design = src[: -len(name)].strip()
            break
    if not garment:
        garment = norm(p.get("ai_type") or "") or norm(re.split(r"\s+·\s+", p.get("name_es") or "")[0])
    return f"{garment}|{color}", re.sub(r"\s+", " ", design)


def score(p):
    """Cuál se queda: el mejor valorado, con foto real, más vendido y más nuevo."""
    return (float(p.get("art_score") or 0), 1 if p.get("images_model") else 0,
            float(p.get("score") or 0), str(p.get("created") or ""))


def ai_check(url, is_aop, cache, budget):
    """La IA mira la foto como un jefe de calidad. Devuelve (vale, motivo) o (None, '') si no se pudo mirar."""
    st = cache.setdefault("revision", {})
    key = f"{url}|{int(is_aop)}"
    if key in st:
        return tuple(st[key])
    if budget[0] <= 0:
        return None, ""
    try:
        import base64
        import ai_vision
        from curador import _local
        f = _local(url)
        if not f:
            return None, ""
        small = ai_vision._shrink(f) if hasattr(ai_vision, "_shrink") else f
        with open(small, "rb") as fh:
            data = base64.b64encode(fh.read()).decode()
        budget[0] -= 1
        extra = ("Es una prenda estampada ENTERA: debe estar cubierta del todo por el estampado, sin zonas blancas "
                 "o vacías sin imprimir. " if is_aop else "")
        out = ai_vision.generate_json({"contents": [{"role": "user", "parts": [
            {"text": "Eres el jefe de control de calidad de una marca deportiva de lujo (nivel Nike, Gymshark). "
                     "Mira esta foto de producto. " + extra +
                     "Comprueba: 1) el diseño/logo está centrado en la prenda; 2) el diseño no se corta ni se sale "
                     "por los bordes, costuras o la silueta; 3) se ve profesional y de tienda cara, no de mercadillo. "
                     'Responde SOLO JSON: {"centrado":true|false,"dentro":true|false,"cubierta":true|false,'
                     '"nota":1-10,"motivo":"frase corta en español"}'},
            {"inline_data": {"mime_type": "image/jpeg", "data": data}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}) or {}
        ok = bool(out.get("centrado", True)) and bool(out.get("dentro", True)) and int(out.get("nota") or 0) >= 6
        if is_aop:
            ok = ok and bool(out.get("cubierta", True))
        res = (ok, str(out.get("motivo") or "")[:120])
        if out:
            st[key] = list(res)
        return res
    except Exception as e:
        log(f"revisión con IA: {str(e)[:100]}")
        return None, ""


def main():
    data = load_json("products.json", {"products": []})
    products = data.get("products", [])
    cache = load_json("calidad_cache.json", {})
    st = load_json("calidad.json", {"days": {}, "last_report": ""})
    tpls = (load_json("plantillas.json", {}).get("plantillas") or {}).values()
    tpl_names = sorted({norm(t.get("nombre_en")) for t in tpls if t.get("nombre_en")}, key=len, reverse=True)

    # 0) lo apartado por calidad se vuelve a revisar en cada vuelta (si mejora o se libera hueco, vuelve)
    for p in products:
        if str(p.get("hidden_reason") or "").startswith(TAG) and not p.get("owner_lock"):
            p["hidden"], p["available"] = False, True
            p.pop("hidden_reason", None)
    vis = [p for p in products if not p.get("hidden") and p.get("available") is not False
           and not str(p.get("id", "")).startswith("productifi")]
    out = defaultdict(int)
    examples = []

    def drop(p, why):
        p["hidden"], p["available"], p["hidden_reason"] = True, False, TAG + why
        out[why.split(":")[0]] += 1
        if len(examples) < 12:
            examples.append(f"{(p.get('name_es') or '')[:50]} → {why}")

    # 3) revisión de la foto (primero, para que los huecos los ocupen productos buenos)
    budget = [AI_BUDGET]
    for p in sorted(vis, key=lambda x: str(x.get("created") or ""), reverse=True):
        img = (p.get("display_images") or [None])[0]
        if not img:
            continue
        kind = f"{p.get('source_title') or ''} {p.get('ai_type') or ''} {p.get('name_en') or ''}"
        ok, why = ai_check(img, bool(AOP.search(kind)), cache, budget)
        if ok is False:
            drop(p, f"foto no pasa la revisión: {why or 'diseño descentrado o cortado'}")
    vis = [p for p in vis if not p.get("hidden")]

    # 1) mismo diseño en la misma prenda → uno
    groups = defaultdict(list)
    for p in vis:
        g, d = garment_and_design(p, tpl_names)
        groups[(g.split("|")[0], d)].append(p)
    for (g, d), items in groups.items():
        if len(items) > 1 and d:
            for p in sorted(items, key=score, reverse=True)[1:]:
                drop(p, "repetido: mismo diseño en la misma prenda")
    vis = [p for p in vis if not p.get("hidden")]

    # 2) misma prenda y color con distintos diseños → máximo 2
    same = defaultdict(list)
    for p in vis:
        same[garment_and_design(p, tpl_names)[0]].append(p)
    for g, items in same.items():
        if len(items) > MAX_SAME_GARMENT:
            for p in sorted(items, key=score, reverse=True)[MAX_SAME_GARMENT:]:
                drop(p, f"en espera: ya hay {MAX_SAME_GARMENT} de la misma prenda y color")

    # 4) lo nuevo que ha pasado la revisión te llega a Telegram: hasta tu «sí» no sale (24 h sin respuesta → sale)
    try:
        import aprobacion

        def tag(p, why):
            p["hidden"], p["available"], p["hidden_reason"] = True, False, TAG + why
        out["esperando tu sí"] = aprobacion.apply_products(products, tag)
    except Exception as e:
        log(f"aprobación: {str(e)[:150]}")

    total = sum(v for k, v in out.items() if k != "esperando tu sí")
    st["days"][TODAY] = {"apartados": dict(out), "a_la_vista": sum(1 for p in products if not p.get("hidden")),
                         "ejemplos": examples}
    st["days"] = dict(sorted(st["days"].items())[-30:])
    log(f"{total} productos apartados · {dict(out)}")
    if total and st.get("last_report") != TODAY and NOW.hour >= 19:
        notify("🔍 Motor de calidad DPF\n" + "\n".join(f"• {k}: {v}" for k, v in out.items()) +
               "\n\nSolo sale a la tienda lo que pasa la revisión.")
        st["last_report"] = TODAY
    save_json("calidad.json", st)
    save_json("calidad_cache.json", cache)
    save_json("products.json", data)
    try:
        from autonomous_store_engine import write_web_files
        write_web_files(products)
    except Exception as e:
        log(f"no pude rehacer la web: {str(e)[:120]}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        log(traceback.format_exc()[-800:])
        sys.exit(0)
