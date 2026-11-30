#!/usr/bin/env python3
"""
MOTOR DE CALIDAD de DAZ Premium Fit (cada hora, después del curador y antes de publicar la web).

Revisa cada producto ANTES de que se vea en la tienda, como lo haría el director de calidad de una marca de lujo:
  1. Mismo diseño en la misma prenda → solo se queda uno (nada de repetidos).
  2. Mismo modelo de prenda → como máximo 3 a la vista, aunque cambie el color o el logo (variedad, no mercadillo).
     Y del mismo modelo y color, como mucho 2. Se quedan los mejores; los demás esperan su turno.
  3. Revisión de la foto con IA: el diseño centrado, sin salirse de la prenda, sin zonas en blanco
     en las prendas estampadas enteras, el logo grande y bien visible, y aspecto profesional.
     Las gorras solo salen con una foto real (no un dibujo digital plano). Lo que no pasa, no sale.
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
MAX_SAME_GARMENT = 2   # mismo modelo y color
MAX_SAME_MODEL = 3     # mismo modelo, cualquier color o logo
CHECK_V = 2            # versión de la revisión (al subirla se vuelve a mirar todo)
CAP = re.compile(r"\b(cap|caps|snapback|trucker|gorra|gorras|hat|dad hat|visor)\b", re.I)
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


def model_of(p, tpl_names):
    """El modelo base de la prenda (sin color ni diseño). Si viene de Printify, el número del modelo."""
    bp = p.get("blueprint_id") or (p.get("supplier_meta") or {}).get("blueprint_id")
    if bp:
        return f"bp{bp}"
    return garment_and_design(p, tpl_names)[0].split("|")[0]


def score(p):
    """Cuál se queda: el mejor valorado, con foto real, más vendido y más nuevo."""
    return (float(p.get("art_score") or 0), 1 if p.get("images_model") else 0,
            float(p.get("score") or 0), str(p.get("created") or ""))


def ai_check(url, is_aop, cache, budget, is_cap=False):
    """La IA mira la foto como un jefe de calidad. Devuelve (vale, motivo) o (None, '') si no se pudo mirar."""
    st = cache.setdefault("revision", {})
    key = f"v{CHECK_V}|{url}|{int(is_aop)}|{int(is_cap)}"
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
        extra = ("Es una prenda estampada ENTERA: debe estar cubierta del todo por el estampado o un color de fondo; "
                 "si la prenda se ve blanca o casi toda blanca, sin estampar, cubierta=false. " if is_aop else "")
        if is_cap:
            extra += ("Es una gorra: foto_real=true solo si parece una foto real de producto (de frente, con el logo "
                      "a la vista, o puesta en una persona); si es un dibujo digital plano o se ve por detrás sin logo, "
                      "foto_real=false. ")
        out = ai_vision.generate_json({"contents": [{"role": "user", "parts": [
            {"text": "Eres el jefe de control de calidad de una marca deportiva de lujo (nivel Nike, Gymshark). "
                     "Mira esta foto de producto. " + extra +
                     "Comprueba: 1) el diseño/logo está centrado en la prenda; 2) el diseño no se corta ni se sale "
                     "por los bordes, costuras o la silueta; 3) logo_grande: el logo o diseño se ve GRANDE y se lee bien "
                     "en una miniatura (si es diminuto o casi no se ve, false); 4) se ve profesional y de tienda cara, "
                     "no de mercadillo. "
                     'Responde SOLO JSON: {"centrado":true|false,"dentro":true|false,"cubierta":true|false,'
                     '"logo_grande":true|false,"foto_real":true|false,"nota":1-10,"motivo":"frase corta en español"}'},
            {"inline_data": {"mime_type": "image/jpeg", "data": data}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}) or {}
        ok = bool(out.get("centrado", True)) and bool(out.get("dentro", True)) and int(out.get("nota") or 0) >= 6 \
            and bool(out.get("logo_grande", True))
        if is_cap:
            ok = ok and bool(out.get("foto_real", True))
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
        is_aop, is_cap = bool(AOP.search(kind)), bool(CAP.search(kind))
        ok, why = ai_check(img, is_aop, cache, budget, is_cap)
        if ok is False and is_cap:
            # gorra: se busca entre sus otras fotos una real, de frente y con el logo, y se pone de portada
            for alt in (p.get("display_images") or [])[1:5]:
                ok2, _ = ai_check(alt, is_aop, cache, budget, True)
                if ok2:
                    imgs = p["display_images"]
                    imgs.remove(alt)
                    imgs.insert(0, alt)
                    ok = True
                    break
                if ok2 is None:
                    break
        if ok is False:
            drop(p, f"foto no pasa la revisión: {why or 'diseño descentrado, logo pequeño o foto no real'}")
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

    # 2a) misma prenda y color con distintos diseños → máximo 2
    same = defaultdict(list)
    for p in vis:
        same[garment_and_design(p, tpl_names)[0]].append(p)
    for g, items in same.items():
        if len(items) > MAX_SAME_GARMENT:
            for p in sorted(items, key=score, reverse=True)[MAX_SAME_GARMENT:]:
                drop(p, f"en espera: ya hay {MAX_SAME_GARMENT} de la misma prenda y color")
    vis = [p for p in vis if not p.get("hidden")]

    # 2b) mismo modelo (aunque cambie el color o el logo) → máximo 3: variedad de modelos
    model = defaultdict(list)
    for p in vis:
        model[model_of(p, tpl_names)].append(p)
    for m, items in model.items():
        if m and len(items) > MAX_SAME_MODEL:
            for p in sorted(items, key=score, reverse=True)[MAX_SAME_MODEL:]:
                drop(p, f"en espera: ya hay {MAX_SAME_MODEL} del mismo modelo")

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
