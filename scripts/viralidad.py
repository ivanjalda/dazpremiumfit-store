#!/usr/bin/env python3
"""
DAZ Premium Fit — Motor de viralidad (punto 24 del plan). APAGADO hasta que el dueño diga que sí.

Una vez al día, y solo si data/config.json → "viralidad": {"activo": true}:
  1. MIDE: pide a Meta (Instagram y Facebook, con la misma llave META_PAGE_TOKEN que usa meta_publisher.py)
     y a Threads (con su llave de threads_publisher.py) las métricas públicas de las publicaciones de los
     últimos 30 días que están en data/meta_publisher.json y data/threads.json. Si una métrica no existe para
     una publicación, se salta sin romper nada. No repite peticiones el mismo día.
  2. APRENDE: puntúa cada publicación (guardados y compartidos pesan más que los «me gusta») y agrupa por
     gancho, pregunta, formato, línea, tipo de prenda, hora y día. Con menos de 10 publicaciones medidas
     no saca ninguna conclusión.
  3. APLICA: escribe data/viralidad.json con las reglas ganadoras. meta_publisher.py las LEE (solo si está
     «activo»): hora de publicación dentro del horario permitido, tipo de gancho y formato.
     Todo sigue pasando por la revisión automática y por el veto «🚫 No publicar».
  4. AVISA: un informe corto por Telegram, en español sencillo, solo cuando hay reglas nuevas
     (como mucho una vez por semana).

Con «activo»: false (o sin data/viralidad.json) las funciones de lectura devuelven «nada» y el resto de
scripts funcionan EXACTAMENTE igual que antes.
No toca precios, Stripe ni pagos.
"""

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dz_common  # noqa: E402

GRAPH = "https://graph.facebook.com/v23.0"
THREADS = "https://graph.threads.net/v1.0"

# Cuánto pesa cada señal (guardar y compartir dicen más que un «me gusta»)
PESOS = {"guardados": 5, "compartidos": 5, "comentarios": 3, "clics": 3, "me_gusta": 1}

CONF_DEFECTO = {
    "activo": False,
    "dias": 30,                 # ventana de publicaciones que se miden
    "min_publicaciones": 10,    # con menos publicaciones medidas no se saca ninguna conclusión
    "min_por_grupo": 2,         # un grupo (p. ej. una hora) necesita al menos 2 publicaciones
    "mejora_minima_pct": 15,    # un grupo gana solo si supera al resto en al menos este %
    "min_horas": 24,            # una publicación de menos de 24 h aún no se puntúa (le falta recorrido)
    "explorar": True,           # sigue probando otros ganchos para poder seguir aprendiendo
    # Horario permitido (hora UTC): de 9:00 a 22:00 en Nueva York, invierno
    "horas_permitidas_utc": [14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1, 2],
    "separacion_min_horas": 5,  # entre dos publicaciones del mismo día (igual que min_gap_hours)
}

# --------------------------------------------------------------------------- ganchos (en español e inglés)
GANCHOS = {
    "pregunta": {"IMMORTAL WARRIOR": ["Ready to train? ¿Listo para entrenar?",
                                      "What's your excuse today? ¿Cuál es tu excusa hoy?"],
                 "TOUGH BITCH": ["Ready to dominate? ¿Lista para dominar?",
                                 "What's your excuse today? ¿Cuál es tu excusa hoy?"]},
    "afirmacion": {"IMMORTAL WARRIOR": ["Built for the ones who show up. Hecho para quienes cumplen.",
                                        "No days off in the mind. Sin días libres en la mente."],
                   "TOUGH BITCH": ["Built for the ones who show up. Hecho para las que cumplen.",
                                   "Strong is the only look. Fuerte es el único look."]},
}
TIPOS_GANCHO = ["nombre", "pregunta", "afirmacion"]   # «nombre» = el texto de siempre (nombre de la prenda)

PRENDAS = [("legging", "leggings"), ("jogger", "pantalon"), ("pant", "pantalon"), ("short", "shorts"),
           ("tank", "tirantes"), ("hoodie", "sudadera"), ("sweat", "sudadera"), ("jacket", "sudadera"),
           ("bra", "top deportivo"), ("crop", "top deportivo"), ("tee", "camiseta"), ("t-shirt", "camiseta"),
           ("shirt", "camiseta"), ("shoe", "calzado"), ("sneaker", "calzado"), ("bottle", "accesorio"),
           ("bag", "accesorio")]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def log(m):
    print(f"[viralidad] {m}", flush=True)


# =========================================================================== configuración y lectura
def conf(cfg=None):
    """Configuración con valores por defecto. cfg = contenido de config.json (si no se da, se lee)."""
    if cfg is None:
        cfg = dz_common.load_json("config.json", {})
    out = dict(CONF_DEFECTO)
    out.update({k: v for k, v in (cfg.get("viralidad") or {}).items() if v is not None})
    return out


def activo(cfg=None):
    return bool(conf(cfg).get("activo") is True)


def reglas(cfg=None):
    """Reglas ganadoras para aplicar HOY. Vacío si está apagado, no hay archivo o hay pocos datos.
    Así, con «activo»: false, todo funciona como siempre."""
    if not activo(cfg):
        return {}
    data = dz_common.load_json("viralidad.json", {})
    if not isinstance(data, dict) or not data.get("suficiente"):
        return {}
    r = data.get("reglas")
    return r if isinstance(r, dict) else {}


def _h(texto):
    return int(hashlib.md5(texto.encode("utf-8")).hexdigest(), 16)


def linea_de(p):
    women = any(str(c).startswith("mujer") for c in (p.get("categories") or []))
    return (p.get("line") or ("TOUGH BITCH" if women else "IMMORTAL WARRIOR")).upper()


def prenda_de(p):
    nombre = f"{p.get('name_en') or ''} {p.get('name_es') or ''} {p.get('id') or ''}".lower()
    for clave, tipo in PRENDAS:
        if clave in nombre:
            return tipo
    return "otro"


def tipo_gancho(items, cfg=None):
    """Tipo de gancho para esta publicación: 'nombre' (como siempre), 'pregunta' o 'afirmacion'.
    Apagado → siempre 'nombre'. Encendido: usa el gancho ganador la mayoría de las veces y, si «explorar»
    está activo, prueba otros de vez en cuando para seguir aprendiendo (se elige por las prendas, así es
    igual cada vez que se pregunta por la misma publicación)."""
    c = conf(cfg)
    if not c.get("activo") is True or not items:
        return "nombre"
    r = reglas(cfg)
    clave = _h("|".join(str(p.get("id")) for p in items)) % 10
    ganador = r.get("gancho_ganador")
    if ganador in TIPOS_GANCHO:
        if c.get("explorar") and clave < 2:   # 2 de cada 10 se prueba otro gancho
            otros = [t for t in TIPOS_GANCHO if t != ganador]
            return otros[clave % len(otros)]
        return ganador
    if c.get("explorar"):                      # aún sin ganador: reparte para poder comparar
        return TIPOS_GANCHO[clave % len(TIPOS_GANCHO)]
    return "nombre"


def gancho_texto(items, cfg=None):
    """Frase de gancho (en inglés y español) que va ANTES del texto de siempre, o '' si no toca."""
    tipo = tipo_gancho(items, cfg)
    if tipo == "nombre" or not items:
        return ""
    lista = GANCHOS[tipo].get(linea_de(items[0])) or GANCHOS[tipo]["IMMORTAL WARRIOR"]
    return lista[_h("|".join(str(p.get("id")) for p in items) + tipo) % len(lista)]


def ajustar_slots(slots, reel_slot, cfg=None):
    """Hora de publicación: si hay «hora_ganadora» y está dentro del horario permitido, sustituye al turno
    más cercano (si no rompe la separación mínima). Devuelve (slots, reel_slot). Apagado → igual que hoy."""
    slots = list(slots)
    r = reglas(cfg)
    c = conf(cfg)
    hora = r.get("hora_ganadora")
    if not isinstance(hora, int) or hora not in c["horas_permitidas_utc"] or hora in slots or not slots:
        return slots, reel_slot

    def dist(a, b):
        d = abs(a - b) % 24
        return min(d, 24 - d)
    viejo = min(slots, key=lambda s: dist(s, hora))
    nuevos = [hora if s == viejo else s for s in slots]
    for i, a in enumerate(nuevos):
        for b in nuevos[i + 1:]:
            if dist(a, b) < c["separacion_min_horas"]:
                return slots, reel_slot
    return nuevos, (hora if viejo == reel_slot else reel_slot)


def formato_publicacion(n_productos, hora, reel_slot, reels_activados, cfg=None):
    """Devuelve (n_productos, usa_reel). Apagado → igual que hoy: un reel solo en la hora del reel."""
    por_defecto = (n_productos, bool(reels_activados) and hora == reel_slot)
    r = reglas(cfg)
    f = r.get("formato_ganador")
    if f == "reel":
        return n_productos, bool(reels_activados)
    if f == "carrusel":
        return max(n_productos, 2), False
    if f == "foto":
        return 1, False
    return por_defecto


def rasgos(items, texto, slot, formato):
    """Lo que se guarda de cada publicación para poder aprender de ella (solo si está «activo»)."""
    primera = (texto or "").strip().split("\n")[0][:120]
    return {"gancho": tipo_gancho(items), "pregunta": "?" in primera, "primera_frase": primera,
            "formato": formato, "linea": linea_de(items[0]) if items else "",
            "prenda": prenda_de(items[0]) if items else "otro", "hora": int(str(slot).rsplit("-", 1)[-1])}


# =========================================================================== medición (API de Meta y Threads)
def _get(url, params):
    """GET sencillo. Se cambia en las pruebas por respuestas simuladas."""
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": dz_common.UA})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code}: {e.read().decode()[:200]}")


def _valor(m):
    """Valor de una métrica de insights (formatos antiguo y nuevo). Si es un desglose, suma."""
    v = None
    if isinstance(m.get("total_value"), dict):
        v = m["total_value"].get("value")
    elif m.get("values"):
        v = m["values"][0].get("value")
    if isinstance(v, dict):
        return v
    return v if isinstance(v, (int, float)) else None


def _insights(base, id_, metricas, token):
    """Pide varias métricas de golpe; si Meta rechaza alguna, las pide una a una y se queda con las buenas."""
    out = {}
    try:
        data = _get(f"{base}/{id_}/insights", {"metric": ",".join(metricas), "access_token": token})
        for m in data.get("data", []):
            out[m.get("name")] = _valor(m)
        return out
    except Exception:
        pass
    for nombre in metricas:
        try:
            data = _get(f"{base}/{id_}/insights", {"metric": nombre, "access_token": token})
            for m in data.get("data", []):
                out[m.get("name")] = _valor(m)
        except Exception:
            continue  # esa métrica no existe para esta publicación
    return out


def medir_instagram(id_, token):
    campos = {}
    try:
        campos = _get(f"{GRAPH}/{id_}", {"fields": "like_count,comments_count", "access_token": token})
    except Exception as e:
        log(f"Instagram {id_}: sin recuento básico ({str(e)[:80]})")
    ins = _insights(GRAPH, id_, ["reach", "views", "saved", "shares", "likes", "comments"], token)
    if not ins and not campos:
        return None
    return {"red": "instagram", "id": id_, "alcance": ins.get("reach"), "impresiones": ins.get("views"),
            "guardados": ins.get("saved"), "compartidos": ins.get("shares"),
            "comentarios": campos.get("comments_count", ins.get("comments")),
            "me_gusta": campos.get("like_count", ins.get("likes")), "clics": None}


def medir_facebook(id_, ptoken):
    campos = {}
    try:
        campos = _get(f"{GRAPH}/{id_}", {"fields": "shares,comments.summary(true).limit(0),"
                                                   "reactions.summary(true).limit(0)", "access_token": ptoken})
    except Exception as e:
        log(f"Facebook {id_}: sin recuento básico ({str(e)[:80]})")
    ins = _insights(GRAPH, id_, ["post_impressions_unique", "post_impressions", "post_media_view",
                                 "post_clicks_by_type"], ptoken)
    if not ins and not campos:
        return None
    clics = ins.get("post_clicks_by_type")
    if isinstance(clics, dict):
        clics = clics.get("link clicks") or clics.get("link_clicks")
    return {"red": "facebook", "id": id_, "alcance": ins.get("post_impressions_unique"),
            "impresiones": ins.get("post_impressions") or ins.get("post_media_view"),
            "guardados": None, "compartidos": (campos.get("shares") or {}).get("count"),
            "comentarios": ((campos.get("comments") or {}).get("summary") or {}).get("total_count"),
            "me_gusta": ((campos.get("reactions") or {}).get("summary") or {}).get("total_count"),
            "clics": clics if isinstance(clics, (int, float)) else None}


def medir_threads(id_, ttoken):
    ins = _insights(THREADS, id_, ["views", "likes", "replies", "reposts", "quotes", "shares"], ttoken)
    if not ins:
        return None
    comp = sum(v for v in (ins.get("reposts"), ins.get("quotes"), ins.get("shares")) if isinstance(v, (int, float)))
    return {"red": "threads", "id": id_, "alcance": None, "impresiones": ins.get("views"), "guardados": None,
            "compartidos": comp or None, "comentarios": ins.get("replies"), "me_gusta": ins.get("likes"),
            "clics": None}


def _fecha_slot(slot):
    try:
        d = str(slot).rsplit("-", 1)
        return datetime.strptime(d[0], "%Y-%m-%d").replace(hour=int(d[1]), tzinfo=timezone.utc)
    except Exception:
        return None


def _tokens():
    """Llaves ya existentes (las mismas que usan los publicadores). Sin red ni llaves devuelve vacío."""
    meta = dz_common.env("META_PAGE_TOKEN")
    ptoken = ""
    if meta:
        try:
            import meta_publisher as m
            cfg = dz_common.load_json("config.json", {})
            page = (cfg.get("meta_publisher") or {}).get("page_id") or m.DEFAULTS["page_id"]
            ptoken = m.page_token(page, meta)
        except Exception as e:
            log(f"No pude sacar la llave de la página: {str(e)[:100]}")
            ptoken = meta
    tth = ""
    try:
        import threads_publisher as t
        tth = (t.load_token()[0] or "")
    except Exception:
        tth = ""
    return meta, ptoken, tth


def medir(hoy, ahora=None, tokens=None):
    """Mide las publicaciones recientes. Guarda en data/viralidad_metricas.json. Una sola vez al día."""
    ahora = ahora or datetime.now(timezone.utc)
    c = conf()
    est = dz_common.load_json("viralidad_metricas.json", {"medido_el": "", "posts": {}})
    if est.get("medido_el") == hoy:
        log("Hoy ya se midió: no repito peticiones.")
        return est, False
    meta, ptoken, tth = tokens if tokens is not None else _tokens()
    mp = dz_common.load_json("meta_publisher.json", {"log": []})
    th = dz_common.load_json("threads.json", {"log": []})
    th_por_slot = {x.get("slot"): x.get("id") for x in th.get("log", []) if x.get("id")}
    limite = ahora - timedelta(days=c["dias"])
    hubo = False
    for x in mp.get("log", []):
        slot = x.get("slot")
        f = _fecha_slot(slot)
        if not f or f < limite or not x.get("ids"):
            continue
        reg = est["posts"].setdefault(slot, {"ids": x["ids"], "redes": {}})
        reg["publicada"] = f.isoformat()
        reg["reel"] = bool(x.get("reel"))
        if x.get("viral"):
            reg["viral"] = x["viral"]
        if (ahora - f) < timedelta(hours=c["min_horas"]):
            continue   # demasiado reciente
        # ya estable: con más de 7 días y medida después del día 7 no se vuelve a pedir
        if (ahora - f).days >= 7 and reg.get("medido_el") and \
                (datetime.strptime(reg["medido_el"], "%Y-%m-%d").replace(tzinfo=timezone.utc) - f).days >= 7:
            continue
        pedidos = []
        if x.get("instagram") and meta:
            pedidos.append(("instagram", lambda i=x["instagram"]: medir_instagram(str(i), meta)))
        fb = x.get("facebook")
        if fb and ptoken:
            pedidos.append(("facebook", lambda i=fb: medir_facebook(str(i), ptoken)))
        if th_por_slot.get(slot) and tth:
            pedidos.append(("threads", lambda i=th_por_slot[slot]: medir_threads(str(i), tth)))
        for red, fn in pedidos:
            try:
                r = fn()
            except Exception as e:
                log(f"{red} {slot}: {str(e)[:100]}")
                continue
            if r:
                reg["redes"][red] = r
                hubo = True
        if pedidos:
            reg["medido_el"] = hoy
    # se olvidan las publicaciones fuera de la ventana
    est["posts"] = {s: v for s, v in est["posts"].items() if (_fecha_slot(s) or ahora) >= limite}
    est["medido_el"] = hoy
    dz_common.save_json("viralidad_metricas.json", est)
    log("Medidas guardadas." if hubo else "No se pudo medir ninguna publicación (sin llaves o sin respuesta).")
    return est, hubo


# =========================================================================== puntuación y aprendizaje
def _n(v):
    return float(v) if isinstance(v, (int, float)) else 0.0


def puntos(m):
    """Puntos de una medición de una red: guardados y compartidos pesan más que los «me gusta»."""
    return sum(PESOS[k] * _n(m.get(k)) for k in PESOS)


def puntuar(reg):
    """Puntuación de una publicación (todas sus redes juntas): puntos por cada 100 personas alcanzadas.
    Devuelve None si no hay forma de saber a cuánta gente llegó (no cuenta como medida)."""
    redes = (reg.get("redes") or {}).values()
    base = sum(_n(m.get("alcance")) or _n(m.get("impresiones")) for m in redes)
    if base <= 0:
        return None
    return {"score": round(sum(puntos(m) for m in redes) / base * 100, 3),
            "guardados_pct": round(sum(_n(m.get("guardados")) for m in redes) / base * 100, 3),
            "alcance": base}


def rasgos_de(slot, reg, productos):
    """Rasgos de la publicación: los guardados al publicar o, si faltan (publicaciones antiguas), los deducidos."""
    v = dict(reg.get("viral") or {})
    items = [productos[i] for i in reg.get("ids", []) if i in productos]
    f = _fecha_slot(slot)
    v.setdefault("gancho", "nombre")
    v.setdefault("pregunta", False)
    v.setdefault("formato", "reel" if reg.get("reel") else ("carrusel" if len(reg.get("ids", [])) > 1 else "foto"))
    v.setdefault("linea", linea_de(items[0]) if items else "")
    v.setdefault("prenda", prenda_de(items[0]) if items else "otro")
    v.setdefault("hora", f.hour if f else None)
    v["dia"] = DIAS[f.weekday()] if f else None
    v["pregunta"] = "sí" if v.get("pregunta") else "no"
    return v


def _media(xs):
    return sum(xs) / len(xs) if xs else 0.0


def aprender(est, productos, cfg=None, hoy=""):
    """Lee las mediciones y saca las reglas. Con menos publicaciones de las mínimas, no concluye nada."""
    c = conf(cfg)
    medidas = []
    for slot, reg in sorted((est.get("posts") or {}).items()):
        s = puntuar(reg)
        if s:
            medidas.append((slot, rasgos_de(slot, reg, productos), s))
    out = {"generado": hoy, "publicaciones_medidas": len(medidas), "minimo": c["min_publicaciones"],
           "suficiente": len(medidas) >= c["min_publicaciones"], "reglas": {}, "detalle": {}}
    if not out["suficiente"]:
        out["nota"] = (f"Solo {len(medidas)} publicaciones medidas; hacen falta {c['min_publicaciones']} "
                       "para sacar conclusiones.")
        return out

    def grupos(dim, clave="score"):
        g = {}
        for _, r, s in medidas:
            if r.get(dim) not in (None, ""):
                g.setdefault(r[dim], []).append(s[clave])
        return {k: v for k, v in g.items() if len(v) >= c["min_por_grupo"]}

    def ganador(dim, clave="score"):
        """(grupo, mejora_pct) si un grupo supera al resto en el % mínimo; si no, None."""
        g = grupos(dim, clave)
        if len(g) < 2:
            return None
        out["detalle"].setdefault(dim, {k: {"n": len(v), "media": round(_media(v), 3)} for k, v in g.items()})
        mejor = max(g, key=lambda k: _media(g[k]))
        resto = [x for k, v in g.items() if k != mejor for x in v]
        base = _media(resto)
        if base <= 0:
            return (mejor, None) if _media(g[mejor]) > 0 else None
        pct = round((_media(g[mejor]) / base - 1) * 100)
        return (mejor, pct) if pct >= c["mejora_minima_pct"] else None

    r = out["reglas"]
    g = ganador("hora")
    if g:
        r["hora_ganadora"], r["hora_mejora_pct"] = int(g[0]), g[1]
    g = ganador("gancho")
    if g:
        r["gancho_ganador"], r["gancho_mejora_pct"] = g
    g = ganador("pregunta")
    if g and g[0] == "sí":
        r["pregunta_mejora_pct"] = g[1]
    g = ganador("formato")
    if g:
        r["formato_ganador"], r["formato_mejora_pct"] = g
    g = ganador("linea", "guardados_pct")
    if g:
        r["linea_que_mas_guarda"] = g[0]
    g = ganador("prenda")
    if g:
        r["prenda_ganadora"] = g[0]
    g = ganador("dia")
    if g:
        r["dia_ganador"] = g[0]
    return out


# =========================================================================== informe por Telegram
def _hora_ny(h):
    try:
        from zoneinfo import ZoneInfo
        d = datetime(2026, 1, 15, int(h), tzinfo=timezone.utc).astimezone(ZoneInfo("America/New_York"))
        return f"{d.hour}:00 de Nueva York"
    except Exception:
        return f"{int(h)}:00 UTC"


def informe(nuevo):
    """Texto corto en español sencillo con las reglas de hoy. Vacío si no hay reglas."""
    r = nuevo.get("reglas") or {}
    if not r:
        return ""
    ln = [f"📈 Lo que mejor funciona en tus redes ({nuevo['publicaciones_medidas']} publicaciones medidas)"]
    if "hora_ganadora" in r:
        ln.append(f"• Mejor hora para publicar: {_hora_ny(r['hora_ganadora'])} (+{r.get('hora_mejora_pct')} %)")
    if r.get("pregunta_mejora_pct"):
        ln.append(f"• Los textos con pregunta funcionan un {r['pregunta_mejora_pct']} % mejor")
    elif "gancho_ganador" in r:
        ln.append(f"• Mejor tipo de frase de arranque: {r['gancho_ganador']}")
    if "formato_ganador" in r:
        ln.append(f"• Mejor formato: {r['formato_ganador']}")
    if "linea_que_mas_guarda" in r:
        ln.append(f"• La línea que más guardan: {r['linea_que_mas_guarda']}")
    if "prenda_ganadora" in r:
        ln.append(f"• Prenda que más gusta: {r['prenda_ganadora']}")
    if "dia_ganador" in r:
        ln.append(f"• Mejor día: {r['dia_ganador']}")
    ln.append("Desde mañana las uso solas. Todo sigue pasando por la revisión y el botón «🚫 No publicar».")
    return "\n".join(ln)


def _cambio(viejo, nuevo):
    return (viejo or {}).get("reglas") != (nuevo or {}).get("reglas") and bool((nuevo or {}).get("reglas"))


# =========================================================================== programa principal
def main():
    cfg = dz_common.load_json("config.json", {})
    if not activo(cfg):
        log("Apagado («viralidad»: «activo»: false). No mido ni cambio nada.")
        return 0
    hoy = dz_common.TODAY
    previo = dz_common.load_json("viralidad.json", {})
    if previo.get("generado") == hoy:
        log("Hoy ya está hecho.")
        return 0
    est, _ = medir(hoy)
    productos = {p["id"]: p for p in dz_common.load_json("products.json", {"products": []}).get("products", [])}
    nuevo = aprender(est, productos, cfg, hoy)
    nuevo["ultimo_informe"] = previo.get("ultimo_informe", "")
    if nuevo["suficiente"]:
        log(f"{nuevo['publicaciones_medidas']} publicaciones medidas; reglas: {nuevo['reglas'] or 'ninguna aún'}")
    else:
        log(nuevo["nota"])
    # informe semanal: solo con reglas nuevas y como mucho una vez cada 7 días
    if _cambio(previo, nuevo):
        ult = nuevo.get("ultimo_informe") or ""
        pasado = True
        if ult:
            try:
                pasado = (datetime.strptime(hoy, "%Y-%m-%d") - datetime.strptime(ult, "%Y-%m-%d")).days >= 7
            except ValueError:
                pasado = True
        if pasado:
            txt = informe(nuevo)
            if txt:
                dz_common.notify(txt)
                nuevo["ultimo_informe"] = hoy
    dz_common.save_json("viralidad.json", nuevo)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:   # nunca debe romper el flujo diario
        print(f"[viralidad] error controlado: {str(e)[:200]}")
        sys.exit(0)
