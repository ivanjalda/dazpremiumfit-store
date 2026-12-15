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
  4. NOTA DE ATRACTIVO (nivel premium): la IA puntúa de 1 a 10 composición, nitidez, ausencia de distorsión,
     encuadre, armonía de color, modelo bien visto y «llamativo». La media ponderada es la nota del producto
     (p["atractivo"]). Si la foto principal no llega al mínimo (data/config.json → calidad.nota_minima_atractivo,
     7.0 por defecto) se prueba con sus otras fotos (hasta 3) y se pone la mejor primero; solo si ninguna llega,
     se oculta SIN BORRAR. Freno: en una vuelta no se oculta por atractivo más del 25 % de lo que está a la vista.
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
MAX_SAME_MODEL_CALZADO = 6      # zapatillas de marca (tigre / conejo): son 2 colores de suela por diseño
MODELOS_CALZADO = {"bp1219", "bp1072", "bp2768"}
CHECK_V = 3            # versión de la revisión (al subirla se vuelve a mirar todo). 3 = nota de atractivo
NOTA_MINIMA_DEFECTO = 7.0   # mínimo para publicar si config.json no dice otra cosa
MAX_FOTOS_REVISADAS = 3     # fotos de un mismo producto que se miran como máximo (la principal + 2)
FRENO_OCULTAR = 0.25        # tope: fracción de lo que está a la vista que puede ocultarse por atractivo en una vuelta

# Pesos de la nota de atractivo (suman 1.0). Lo que más duele al comprador es una prenda deformada o cortada;
# después, que la foto sea clara y llame la atención. «modelo» solo cuenta si hay modelo en la foto
# (en botes de suplementos o fotos sin persona se descarta y los demás pesos se reparten).
PESOS = {
    "composicion": 0.15,     # equilibrio, fondo limpio, protagonismo del producto
    "nitidez": 0.15,         # enfoque y detalle del tejido/estampado
    "sin_distorsion": 0.20,  # prenda, diseño o cuerpo sin deformaciones (defectos típicos de IA)
    "encuadre": 0.15,        # prenda entera, no cortada
    "armonia_color": 0.10,   # colores que combinan y fieles
    "modelo": 0.10,          # pose natural, cara y cuerpo sin defectos (N/A si no hay modelo)
    "llamativo": 0.15,       # para en seco el scroll
}
MIN_CRITERIOS = 3           # con menos criterios válidos no se fía de la respuesta (cuenta como «no pude mirar»)
SUPL = re.compile(r"protein|whey|creatin|supplement|suplement|vitamin|capsul|pre-?workout|bcaa|glutamin|electrolyte|"
                  r"proteina|proteína|wish4|productifi", re.I)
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


def nota_atractivo(p):
    """Nota de atractivo guardada del producto (0 si aún no se ha revisado con la versión actual)."""
    a = p.get("atractivo")
    try:
        return float(a.get("nota") or 0) if isinstance(a, dict) and a.get("v") == CHECK_V else 0.0
    except (TypeError, ValueError):
        return 0.0


def score(p):
    """Cuál se queda: el más atractivo, mejor valorado, con foto real, más vendido y más nuevo."""
    return (nota_atractivo(p), float(p.get("art_score") or 0), 1 if p.get("images_model") else 0,
            float(p.get("score") or 0), str(p.get("created") or ""))


def nota_minima():
    """Mínimo de atractivo para publicar (config.json → calidad.nota_minima_atractivo; 7.0 si falta o está mal)."""
    try:
        v = float(((load_json("config.json", {}) or {}).get("calidad") or {}).get("nota_minima_atractivo"))
        return v if 1 <= v <= 10 else NOTA_MINIMA_DEFECTO
    except (TypeError, ValueError):
        return NOTA_MINIMA_DEFECTO


def _num(v):
    """Número de 1 a 10 o None (acepta '8', 8.5; rechaza 'N/A', vacíos, booleanos y basura)."""
    if isinstance(v, bool) or v is None:
        return None
    try:
        x = float(str(v).strip().replace(",", ".")) if isinstance(v, str) else float(v)
    except ValueError:
        return None
    if x != x or x < 0:     # NaN o negativo
        return None
    return max(1.0, min(10.0, x))


def _bool(v, defecto=True):
    """Booleano tolerante: la IA a veces devuelve «false» como texto. Si falta, el valor por defecto SEGURO."""
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "false", "si", "sí", "no"):
        return v.strip().lower() in ("true", "si", "sí")
    return defecto


def interpretar(out, is_aop=False, is_cap=False, is_supp=False):
    """Convierte la respuesta de la IA en una revisión segura.
    Devuelve None si no hay respuesta útil (entonces NUNCA se oculta nada). Campos que faltan → valores seguros:
    banderas = True (no se castiga lo que no se sabe), criterios sin número = no cuentan en la media."""
    if not isinstance(out, dict) or not out:
        return None
    crit = {}
    hay_modelo = (not is_supp) and _bool(out.get("hay_modelo"), True)
    for k in PESOS:
        if k == "modelo" and not hay_modelo:
            continue                                   # N/A: suplementos o foto sin modelo
        v = _num(out.get(k))
        if v is not None:
            crit[k] = round(v, 1)
    if len(crit) < MIN_CRITERIOS:
        return None
    peso = sum(PESOS[k] for k in crit)
    nota = round(sum(PESOS[k] * v for k, v in crit.items()) / peso, 1)
    vieja = _num(out.get("nota"))                      # nota general de la versión anterior (sin ella no se castiga)
    ok = _bool(out.get("centrado")) and _bool(out.get("dentro")) and _bool(out.get("logo_grande")) \
        and (vieja is None or vieja >= 6)
    if is_cap:
        ok = ok and _bool(out.get("foto_real"))
    if is_aop:
        ok = ok and _bool(out.get("cubierta"))
    return {"ok": ok, "motivo": str(out.get("motivo") or "")[:120], "nota": nota, "criterios": crit,
            "fecha": TODAY}


def ai_review(url, is_aop, cache, budget, is_cap=False, is_supp=False):
    """La IA mira la foto como un jefe de calidad y la puntúa. Devuelve el dict de interpretar()
    o None si no se pudo mirar (sin foto, sin presupuesto, sin IA o respuesta rara): en ese caso no se oculta nada."""
    st = cache.setdefault("revision", {})
    key = f"v{CHECK_V}|{url}|{int(is_aop)}|{int(is_cap)}|{int(is_supp)}"
    if isinstance(st.get(key), dict):
        return st[key]
    if budget[0] <= 0:
        return None
    try:
        import base64
        import ai_vision
        if not ai_vision.ready():
            return None                      # sin clave de Gemini: ni se descarga la foto (y nunca se oculta)
        from curador import _local
        f = _local(url)
        if not f:
            return None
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
        if is_supp:
            extra += "Es un suplemento (foto de un bote o envase): hay_modelo=false y no puntúes «modelo». "
        out = ai_vision.generate_json({"contents": [{"role": "user", "parts": [
            {"text": "Eres el jefe de control de calidad de una marca deportiva de lujo (nivel Nike, Gymshark). "
                     "Mira esta foto de producto. " + extra +
                     "Comprueba: 1) el diseño/logo está centrado en la prenda; 2) el diseño no se corta ni se sale "
                     "por los bordes, costuras o la silueta; 3) logo_grande: el logo o diseño se ve GRANDE y se lee bien "
                     "en una miniatura (si es diminuto o casi no se ve, false); 4) se ve profesional y de tienda cara, "
                     "no de mercadillo. "
                     "Además puntúa de 1 a 10 (10 = nivel campaña de marca de lujo; sé exigente y usa todo el rango): "
                     "composicion (equilibrio y fondo limpio), nitidez (enfoque y detalle), sin_distorsion (ni la prenda, "
                     "ni el diseño, ni el cuerpo están deformados; 1 si hay manos, caras o letras deformes), "
                     "encuadre (prenda entera, no cortada), armonia_color, "
                     "modelo (solo si hay persona: pose natural, cara y cuerpo sin defectos de IA; si no hay persona "
                     "hay_modelo=false y omite modelo), llamativo (¿haría parar el scroll?). "
                     'Responde SOLO JSON: {"centrado":true|false,"dentro":true|false,"cubierta":true|false,'
                     '"logo_grande":true|false,"foto_real":true|false,"nota":1-10,"hay_modelo":true|false,'
                     '"composicion":1-10,"nitidez":1-10,"sin_distorsion":1-10,"encuadre":1-10,"armonia_color":1-10,'
                     '"modelo":1-10,"llamativo":1-10,"motivo":"frase corta en español sobre el mayor defecto"}'},
            {"inline_data": {"mime_type": "image/jpeg", "data": data}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}})
        res = interpretar(out, is_aop, is_cap, is_supp)
        if res:
            st[key] = res
        return res
    except Exception as e:
        log(f"revisión con IA: {str(e)[:100]}")
        return None


def ai_check(url, is_aop, cache, budget, is_cap=False):
    """Compatibilidad: (vale, motivo) con el mínimo de atractivo actual, o (None, '') si no se pudo mirar."""
    r = ai_review(url, is_aop, cache, budget, is_cap)
    if r is None:
        return None, ""
    return bool(r["ok"] and r["nota"] >= nota_minima()), r["motivo"]


def lista_fotos(p):
    """La lista de fotos que se muestra (la primera es la principal): display_images o, si no hay, images."""
    for k in ("display_images", "images"):
        if isinstance(p.get(k), list) and p[k]:
            return p[k]
    return []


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
    vis_ini = list(vis)                      # lo que está a la vista al empezar (base del progreso y del freno)
    out = defaultdict(int)
    examples = []

    def drop(p, why, clave=None):
        p["hidden"], p["available"], p["hidden_reason"] = True, False, TAG + why
        out[clave or why.split(":")[0]] += 1
        if len(examples) < 12:
            examples.append(f"{(p.get('name_es') or '')[:50]} → {why}")

    # 3) revisión de la foto con nota de atractivo (primero, para que los huecos los ocupen productos buenos)
    minimo = nota_minima()
    budget = [AI_BUDGET]
    n_vista = len(vis)                       # lo que está a la vista antes de revisar (base del freno del 25 %)
    tipo = {}
    for p in vis:
        kind = f"{p.get('source_title') or ''} {p.get('ai_type') or ''} {p.get('name_en') or ''}"
        tipo[p["id"]] = (bool(AOP.search(kind)), bool(CAP.search(kind)),
                         bool(SUPL.search(kind + " " + str(p.get("supplier") or "") + " " + str(p.get("id") or ""))))

    def mirar(p, url):
        aop, cap, supl = tipo[p["id"]]
        return ai_review(url, aop, cache, budget, cap, supl)

    def llega(r):
        return bool(r) and r["ok"] and r["nota"] >= minimo

    def guardar_nota(p, r, url):
        p["atractivo"] = {"nota": r["nota"], "criterios": r["criterios"], "v": CHECK_V, "fecha": TODAY,
                          "foto": url}

    # primero lo nunca revisado con la versión nueva, luego lo más antiguo; después lo más nuevo
    def prioridad(p):
        a = p.get("atractivo") if isinstance(p.get("atractivo"), dict) else {}
        return (1 if a.get("v") == CHECK_V else 0, str(a.get("fecha") or ""),
                "".join(chr(255 - ord(c)) if ord(c) < 255 else c for c in str(p.get("created") or "")))

    pend = []                                 # [(producto, {indice: revisión}, incompleto)]
    sin_ia = 0
    # 3a) la foto principal de TODOS (así el presupuesto de la vuelta cubre antes a más productos)
    for p in sorted(vis, key=prioridad):
        fotos = lista_fotos(p)
        if not fotos:
            continue
        r = mirar(p, fotos[0])
        if r is None:
            sin_ia += 1                       # no se pudo mirar → no se toca (ni se oculta)
            continue
        if llega(r):
            guardar_nota(p, r, fotos[0])
        else:
            pend.append((p, {0: r}))
    # 3b) los que no llegan: se miran sus otras fotos (hasta 3 en total) por si una sí llega
    candidatos = []                           # (nota, producto, motivo) para ocultar por atractivo
    for p, revs in pend:
        fotos = lista_fotos(p)
        incompleto = False
        for i in range(1, min(MAX_FOTOS_REVISADAS, len(fotos))):
            r = mirar(p, fotos[i])
            if r is None:
                incompleto = True             # sin presupuesto o sin IA: no se puede decidir
                break
            revs[i] = r
        buenas = [i for i, r in revs.items() if llega(r)]
        if buenas:                            # otra foto sí llega: se pone la mejor primero y no se oculta
            mejor = max(buenas, key=lambda i: (revs[i]["nota"], -i))
            if mejor:
                fotos.insert(0, fotos.pop(mejor))
                out["foto principal cambiada"] += 1
            guardar_nota(p, revs[mejor], fotos[0])
            continue
        guardar_nota(p, revs[0], fotos[0])    # lo que ve el cliente hoy es la principal
        if incompleto:
            sin_ia += 1
            continue
        if p.get("owner_lock"):
            continue                          # el dueño ya decidió sobre este producto
        validas = {i: r for i, r in revs.items() if r["ok"]}
        if not validas:                       # defecto grave en todas (descentrado, logo pequeño, no cubierta…)
            drop(p, f"foto no pasa la revisión: {revs[0]['motivo'] or 'diseño descentrado, logo pequeño o foto no real'}")
            continue
        i = max(validas, key=lambda k: validas[k]["nota"])
        candidatos.append((validas[i]["nota"], p, validas[i]["motivo"]))

    # freno de seguridad: como mucho el 25 % de lo que está a la vista; se ocultan solo los peores
    limite = int(n_vista * FRENO_OCULTAR)
    candidatos.sort(key=lambda c: c[0])
    for nota, p, motivo in candidatos[:limite]:
        drop(p, f"foto por debajo del nivel premium (nota {nota}/10: {motivo or 'poco atractiva'})",
             "foto por debajo del nivel premium")
    frenados = len(candidatos) - min(len(candidatos), limite)
    if frenados:
        out["frenados por el límite del 25 %"] = frenados
        log(f"FRENO: {frenados} fotos por debajo de {minimo} se quedan a la vista (límite {limite} de {n_vista})")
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
        lim = MAX_SAME_MODEL_CALZADO if m in MODELOS_CALZADO else MAX_SAME_MODEL
        if m and len(items) > lim:
            for p in sorted(items, key=score, reverse=True)[lim:]:
                drop(p, f"en espera: ya hay {lim} del mismo modelo")

    # 3c) FILTRO DE PRODUCTO (gate_producto.py): lo ya rechazado se vuelve a ocultar (el motor recalcula «hidden» cada
    #     hora) y se repasa lo que está a la vista (foto real, diseño sin caja, logo, línea de marca, repetidos).
    #     Se oculta SIN borrar. El precio solo se avisa: nunca se toca.
    try:
        import gate_producto as gate

        def ocultar_gate(p, why):
            p["hidden"], p["available"], p["hidden_reason"] = True, False, why
            out["filtro de producto"] += 1
        if os.environ.get("DPF_APROBACION_SECO") != "1":   # en modo seco no se oculta nada
            import aprobacion as _ap
            decididos = _ap.load()["productos"]
            gate.reaplicar_rechazos(products, gate.cargar(), ocultar_gate)
            # solo lo que YA está en la tienda (lo nuevo lo juzga la aprobación, con el precio también como bloqueo)
            en_tienda = [p for p in vis if not p.get("hidden") and decididos.get(p["id"]) == "si"]
            rc = gate.revisar_catalogo(en_tienda, ocultar_gate)
            log(f"filtro de producto: {rc['revisados']} revisados · {rc['rechazados']} no pasan · "
                f"{rc['sin_verificar']} sin verificar · {rc['ocultados']} ocultados · "
                f"{rc['fuera_de_banda']} con precio fuera de banda (solo aviso)")
        vis = [p for p in vis if not p.get("hidden")]
    except Exception as e:
        log(f"filtro de producto: {str(e)[:150]}")

    # 4) lo nuevo que ha pasado la revisión te llega a Telegram: hasta tu «sí» no sale (24 h sin respuesta → sale)
    try:
        import aprobacion

        def tag(p, why):
            p["hidden"], p["available"], p["hidden_reason"] = True, False, TAG + why
        out["esperando tu sí"] = aprobacion.apply_products(products, tag)
    except Exception as e:
        log(f"aprobación: {str(e)[:150]}")

    # progreso del repaso de todo el catálogo publicado con la versión actual de la revisión
    notas = [nota_atractivo(p) for p in vis_ini if nota_atractivo(p) > 0]
    hechos = len(notas)
    st["atractivo"] = {
        "version": CHECK_V, "fecha": TODAY, "nota_minima": minimo, "revisados": hechos, "de": len(vis_ini),
        "pendientes": len(vis_ini) - hechos,
        "vueltas_que_faltan": -(-(len(vis_ini) - hechos) // max(1, AI_BUDGET)),
        "nota_media": round(sum(notas) / len(notas), 2) if notas else None,
        "ocultos_por_atractivo": out.get("foto por debajo del nivel premium", 0),
        "frenados": frenados, "sin_poder_mirar": sin_ia}
    total = sum(v for k, v in out.items() if k not in ("esperando tu sí", "frenados por el límite del 25 %",
                                                       "foto principal cambiada"))
    st["days"][TODAY] = {"apartados": dict(out), "a_la_vista": sum(1 for p in products if not p.get("hidden")),
                         "ejemplos": examples}
    st["days"] = dict(sorted(st["days"].items())[-30:])
    log(f"{total} productos apartados · {dict(out)}")
    if (total or frenados) and st.get("last_report") != TODAY and NOW.hour >= 19:
        a = st["atractivo"]
        notify("🔍 Motor de calidad DPF\n" + "\n".join(f"• {k}: {v}" for k, v in out.items()) +
               f"\n\nNota de atractivo: {a['revisados']}/{a['de']} revisados, media {a['nota_media']} "
               f"(mínimo {a['nota_minima']})." +
               ("\nAviso: el freno de seguridad dejó a la vista fotos por debajo del mínimo; "
                "se irán apartando por tandas." if frenados else "") +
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
