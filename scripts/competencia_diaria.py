#!/usr/bin/env python3
"""
Motor 5 — Mejora diaria con ESTUDIO DE LA COMPETENCIA (una vez al día).

Lee SOLO páginas públicas de tres competidores de EE. UU. (Gymshark, YoungLA, Alphalete; la lista se
cambia en data/config.json -> "competencia" -> "fuentes") y saca únicamente datos medibles:
  • umbral de envío gratis anunciado en la portada,
  • promociones de la portada (porcentaje máximo y tipo),
  • rango y mediana de precios por tipo de prenda (camisetas, leggings, sudaderas, shorts, sujetadores),
  • cuántos productos son nuevos,
  • palabras genéricas de los titulares (lista cerrada: nunca nombres de producto).
NUNCA guarda textos largos, logos ni nombres de producto de ellos: solo cifras y palabras genéricas.

Lo compara con DPF y guarda data/competencia.json (fecha, fuentes, tabla comparativa, histórico de 30 días).
Aplica como mucho UNA mejora al día, solo si es segura y reversible y NO toca precios: hoy, destacar en la
barra superior de la web una ventaja real (envío gratis sin mínimo frente a su umbral) mediante
data/web_tuning.json. Si la diferencia está en los precios, no cambia nada: lo deja escrito en
"para_el_dueno". Jamás toca precios, Stripe, cupones ni políticas.
"""

import os
import re
import sys
import traceback
import urllib.request
from datetime import datetime, timedelta, timezone
from statistics import median

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dz_common  # noqa: E402
from dz_common import load_json, notify, save_json  # noqa: E402

UA_WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

# Fuentes por defecto si en config.json no hay lista.
FUENTES_DEFECTO = [
    {"id": "gymshark", "nombre": "Gymshark", "portada": "https://us.shop.gymshark.com/",
     "productos_json": "https://us.shop.gymshark.com/products.json?limit=250"},
    {"id": "youngla", "nombre": "YoungLA", "portada": "https://www.youngla.com/",
     "productos_json": "https://www.youngla.com/products.json?limit=250"},
    {"id": "alphalete", "nombre": "Alphalete", "portada": "https://alphaleteathletics.com/",
     "productos_json": "https://alphaleteathletics.com/products.json?limit=250"},
]

TIPOS = ("camisetas", "leggings", "sudaderas", "shorts", "sujetadores")
TIPO_ES = {"camisetas": "Camisetas", "leggings": "Leggings/mallas", "sudaderas": "Sudaderas",
           "shorts": "Shorts", "sujetadores": "Sujetadores deportivos"}

# Lista CERRADA de palabras genéricas de titulares que se pueden guardar (nada de nombres de producto).
PALABRAS_OK = {"new", "sale", "free", "shipping", "restock", "drop", "limited", "essentials", "seamless",
               "training", "gym", "lifting", "performance", "comfort", "men", "women", "mens", "womens",
               "summer", "winter", "holiday", "gift", "gifts", "black", "friday", "cyber", "bundle", "save",
               "off", "oversized", "fit", "collection", "arrivals", "best", "sellers", "premium", "stretch"}


def log(m):
    print(f"[competencia] {m}", flush=True)


# ------------------------------------------------------------------ red
def descargar(url, timeout=10):
    """Página pública con User-Agent normal y 10 s de espera. Devuelve texto o None (nunca lanza)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA_WEB, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
                                                   "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(3_000_000).decode("utf-8", "ignore")
    except Exception as e:
        log(f"sin respuesta de {url.split('/')[2] if '//' in url else url}: {str(e)[:80]}")
        return None


# ------------------------------------------------------- clasificación
def clasificar(texto):
    """Tipo de prenda a partir de título/tipo/etiquetas (inglés o español). Misma regla para DPF y competidores."""
    t = f" {(texto or '').lower()} "
    if re.search(r"\b(sports? bra|bralette|bra|sujetador(es)?|bustier)\b", t):
        return "sujetadores"
    if re.search(r"\b(leggings?|tights?|mallas?)\b", t):
        return "leggings"
    if re.search(r"\b(shorts?|pantal(o|ó)n(es)? cortos?|bermudas?)\b", t):
        return "shorts"
    if re.search(r"\b(hoodies?|sweatshirts?|sudaderas?|crewneck|pullover|chandal|chándal)\b", t):
        return "sudaderas"
    if re.search(r"\b(t-?shirts?|tees?|tanks?|tank tops?|camisetas?|tirantes|muscle|singlets?)\b", t):
        return "camisetas"
    return None


def resumen_precios(lista):
    """Rango y mediana de una lista de precios (solo cifras)."""
    v = sorted(float(x) for x in lista if x and float(x) > 0)
    if not v:
        return None
    return {"n": len(v), "min": round(v[0], 2), "max": round(v[-1], 2), "mediana": round(median(v), 2)}


def precios_por_tipo(pares):
    """pares = [(tipo, precio)] -> {tipo: resumen}."""
    por = {}
    for tipo, precio in pares:
        if tipo in TIPOS:
            por.setdefault(tipo, []).append(precio)
    return {t: r for t, v in por.items() if (r := resumen_precios(v))}


# ------------------------------------------- products.json de Shopify
def analizar_products_json(texto, hoy, dias_nuevo=14):
    """Del /products.json público saca precios por tipo y nº de productos nuevos. No guarda títulos."""
    import json
    try:
        productos = (json.loads(texto) or {}).get("products") or []
    except Exception:
        return None
    if not isinstance(productos, list):
        return None
    limite = hoy - timedelta(days=dias_nuevo)
    pares, nuevos, total = [], 0, 0
    for p in productos:
        if not isinstance(p, dict):
            continue
        total += 1
        tipo = clasificar(f"{p.get('title', '')} {p.get('product_type', '')}")
        precios = []
        for v in p.get("variants") or []:
            try:
                precios.append(float(v.get("price")))
            except (TypeError, ValueError):
                pass
        if tipo and precios:
            pares.append((tipo, min(precios)))  # precio "desde" del producto
        fecha = p.get("published_at") or p.get("created_at") or ""
        try:
            d = datetime.fromisoformat(fecha.replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            if d >= limite:
                nuevos += 1
        except Exception:
            pass
    if not total:
        return None
    return {"productos_leidos": total, "nuevos": nuevos, "precios": precios_por_tipo(pares)}


# ------------------------------------------------------------ portada
def _texto_visible(html):
    html = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html or "")
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    html = html.replace("&amp;", "&").replace("&nbsp;", " ").replace("&#36;", "$").replace("&dollar;", "$")
    return re.sub(r"\s+", " ", html).strip()


def umbral_envio_gratis(texto):
    """Devuelve {"anunciado": bool, "umbral_usd": número|None}. 0 = sin mínimo. None = no se pudo leer."""
    t = texto or ""
    m = re.search(r"free\s+(?:\w+\s+){0,3}(?:shipping|delivery)|(?:ship|ships|shipping|delivery)\s+free", t, re.I)
    if not m:
        return {"anunciado": False, "umbral_usd": None}
    # ventana alrededor de la frase de envío gratis, para buscar el importe mínimo
    for mm in re.finditer(r"free\s+(?:\w+\s+){0,3}(?:shipping|delivery)|(?:ship|ships|shipping|delivery)\s+free", t, re.I):
        ventana = t[max(0, mm.start() - 70): mm.end() + 90]
        cifra = re.search(r"\$\s?(\d{2,3})(?:\.\d\d)?\b", ventana)
        if cifra:
            return {"anunciado": True, "umbral_usd": int(cifra.group(1))}
        if re.search(r"(on )?(all|every|any) orders?|no minimum|sin m[ií]nimo", ventana, re.I):
            return {"anunciado": True, "umbral_usd": 0}
    return {"anunciado": True, "umbral_usd": None}


def promociones(texto):
    """Porcentaje máximo de descuento anunciado y tipos de promoción (solo etiquetas genéricas)."""
    t = texto or ""
    pcts = [int(x) for x in re.findall(r"(\d{1,2})\s?%\s*off", t, re.I)] + \
           [int(x) for x in re.findall(r"(?:up to|save|extra)\s+(\d{1,2})\s?%", t, re.I)]
    pcts = [p for p in pcts if 5 <= p <= 90]
    tipos = []
    for etiqueta, patron in (("rebajas", r"\bsale\b"), ("compra_y_ahorra", r"\bbuy\s+\d+\s+get|\bbogo\b|bundle"),
                             ("codigo", r"\b(?:use )?code\b"), ("viernes_negro", r"black friday|cyber"),
                             ("nuevos", r"new arrivals|\bnew drop|just dropped")):
        if re.search(patron, t, re.I):
            tipos.append(etiqueta)
    return {"descuento_max_pct": max(pcts) if pcts else 0, "tipos": tipos}


def palabras_titulares(html):
    """Cuenta palabras genéricas (lista cerrada) de <title>, h1, h2 y h3. Nunca guarda frases ni productos."""
    trozos = re.findall(r"(?is)<(?:title|h1|h2|h3)[^>]*>(.*?)</(?:title|h1|h2|h3)>", html or "")
    cuenta = {}
    for tr in trozos:
        for w in re.findall(r"[a-z]+", _texto_visible(tr).lower()):
            if w in PALABRAS_OK:
                cuenta[w] = cuenta.get(w, 0) + 1
    return dict(sorted(cuenta.items(), key=lambda kv: -kv[1])[:10])


def analizar_portada(html):
    visible = _texto_visible(html)
    return {"envio_gratis": umbral_envio_gratis(visible), "promos": promociones(visible),
            "palabras": palabras_titulares(html)}


# ------------------------------------------------------------ fuentes
def estudiar_fuente(f, hoy, cfg, fetch):
    """Lee una fuente. Devuelve dict con lo medido o None si no respondió nada."""
    t = int(cfg.get("timeout_s", 10))
    out = {"id": f["id"], "nombre": f.get("nombre", f["id"]), "fuentes_leidas": []}
    if f.get("portada"):
        html = fetch(f["portada"], t)
        if html:
            out.update(analizar_portada(html))
            out["fuentes_leidas"].append("portada")
    for clave, etiqueta in (("productos_json", "products.json"),):
        if f.get(clave):
            txt = fetch(f[clave], t)
            res = analizar_products_json(txt, hoy, int(cfg.get("dias_producto_nuevo", 14))) if txt else None
            if res:
                out["productos"] = res
                out["fuentes_leidas"].append(etiqueta)
    if f.get("coleccion") and "productos" not in out:  # colección HTML: solo se cuentan precios "$NN" cerca del tipo
        html = fetch(f["coleccion"], t)
        if html:
            precios = [float(x) for x in re.findall(r"\$\s?(\d{1,3}(?:\.\d\d)?)", _texto_visible(html))]
            r = resumen_precios([p for p in precios if 8 <= p <= 300])
            if r:
                out["coleccion"] = r
                out["fuentes_leidas"].append("coleccion")
    return out if out["fuentes_leidas"] else None


# ---------------------------------------------------------------- DPF
def precios_dpf():
    """Precios de DPF por tipo con la misma clasificación (solo productos visibles y a la venta)."""
    productos = load_json("products.json", {"products": []}).get("products", [])
    pares = []
    for p in productos:
        if p.get("available") is False or p.get("hidden") or p.get("draft"):
            continue
        tipo = clasificar(f"{p.get('name_en', '')} {p.get('name_es', '')}")
        try:
            pr = float(p.get("price_usd"))
        except (TypeError, ValueError):
            continue
        if tipo:
            pares.append((tipo, pr))
    return precios_por_tipo(pares)


def tabla_comparativa(dpf, fuentes, alerta_pct):
    """Por tipo: DPF vs mediana de medianas de los competidores. Solo cifras."""
    filas, alertas = {}, []
    for tipo in TIPOS:
        d = dpf.get(tipo)
        comp = {f["id"]: f["productos"]["precios"][tipo] for f in fuentes
                if tipo in (f.get("productos") or {}).get("precios", {})}
        if not d and not comp:
            continue
        fila = {"dpf": d, "competidores": comp}
        meds = [c["mediana"] for c in comp.values() if c["n"] >= 3]
        if d and d["n"] >= 3 and meds:
            m = round(median(meds), 2)
            dif = round((d["mediana"] / m - 1) * 100, 1)
            fila.update({"mediana_competidores": m, "dpf_vs_competencia_pct": dif})
            if abs(dif) >= alerta_pct:
                alertas.append(f"{TIPO_ES[tipo]}: DPF mediana ${d['mediana']:.2f} frente a ${m:.2f} de la competencia "
                               f"({dif:+.0f} %). Solo observación: no se ha cambiado ningún precio.")
        filas[tipo] = fila
    return filas, alertas


# ------------------------------------------------------------- mejora
def elegir_mejora(fuentes, cfg, tuning):
    """UNA mejora segura y reversible que no toca precios. Devuelve (dict de cambios en web_tuning, registro) o None."""
    minimo_dpf = cfg.get("dpf_envio_gratis_minimo_usd", None)
    if minimo_dpf != 0:  # solo se presume la ventaja si DPF de verdad no pide mínimo
        return None
    umbrales = [(f["nombre"], f["envio_gratis"]["umbral_usd"]) for f in fuentes
                if (f.get("envio_gratis") or {}).get("umbral_usd") and f["envio_gratis"]["umbral_usd"] > 0]
    if not umbrales:
        return None
    nombre, minimo = min(umbrales, key=lambda x: x[1])
    es = f"Envío gratis sin mínimo, sin letra pequeña · otras marcas lo piden desde ${minimo}"
    en = f"Free shipping, no minimum · other brands ask for ${minimo}+"
    nuevo = {"text_es": es, "text_en": en}
    if (tuning.get("topbar") or {}) == nuevo:
        return None  # ya está puesto, nada que hacer hoy
    registro = {
        "tipo": "barra_superior_envio_gratis",
        "texto_es": es,
        "prueba": {"competidor": nombre, "umbral_envio_gratis_usd": minimo,
                   "dpf_envio_gratis_minimo_usd": 0,
                   "fuente": "portada pública de " + nombre},
        "reversible": "se restaura el valor anterior de topbar en data/web_tuning.json",
        "antes": tuning.get("topbar"),
    }
    return {"topbar": nuevo}, registro


def main(fetch=None, hoy=None):
    fetch = fetch or descargar
    ahora = hoy or datetime.now(timezone.utc)
    fecha = ahora.strftime("%Y-%m-%d")
    estado = load_json("competencia.json", {})
    if estado.get("fecha") == fecha and os.environ.get("COMPETENCIA_YA") != "1":
        log("hoy ya se estudió la competencia")
        return 0
    cfg = load_json("config.json", {}).get("competencia") or {}
    lista = cfg.get("fuentes") or FUENTES_DEFECTO

    fuentes = []
    for f in lista:
        try:
            r = estudiar_fuente(f, ahora, cfg, fetch)
        except Exception as e:  # una fuente rota no tumba a las demás
            log(f"{f.get('id')}: error {str(e)[:80]}")
            r = None
        if r:
            fuentes.append(r)
    if not fuentes:
        log("ninguna fuente respondió (sin red o bloqueo): no se cambia nada y se reintenta en la próxima pasada")
        return 0

    dpf = precios_dpf()
    tabla, alertas = tabla_comparativa(dpf, fuentes, float(cfg.get("alerta_precio_pct", 30)))

    # histórico de 30 días: solo cifras
    hist = [h for h in (estado.get("historico") or []) if h.get("fecha") != fecha]
    hist.append({"fecha": fecha, "fuentes_ok": [f["id"] for f in fuentes],
                 "envio_gratis_usd": {f["id"]: (f.get("envio_gratis") or {}).get("umbral_usd") for f in fuentes},
                 "nuevos": {f["id"]: (f.get("productos") or {}).get("nuevos") for f in fuentes},
                 "mediana_por_tipo": {t: {"dpf": (fila["dpf"] or {}).get("mediana"), "competencia": fila.get("mediana_competidores")}
                                      for t, fila in tabla.items()}})
    hist = hist[-30:]

    # una mejora al día, sin tocar precios
    mejoras = list(estado.get("mejoras") or [])[-60:]
    aplicada = None
    tuning = load_json("web_tuning.json", {})
    elegida = elegir_mejora(fuentes, cfg, tuning)
    if elegida:
        cambios, registro = elegida
        tuning.update(cambios)
        save_json("web_tuning.json", tuning)
        registro["fecha"] = fecha
        mejoras.append(registro)
        aplicada = registro
        log("mejora aplicada: " + registro["tipo"])

    nuevo_estado = {
        "fecha": fecha,
        "fuentes_respondieron": [f["id"] for f in fuentes],
        "fuentes_sin_respuesta": [f["id"] for f in lista if f["id"] not in [x["id"] for x in fuentes]],
        "fuentes": fuentes,
        "tabla_comparativa": tabla,
        "mejoras": mejoras,
        "para_el_dueno": alertas,
        "historico": hist,
        "nota": "Solo cifras y palabras genéricas de páginas públicas. Los precios de DPF no se tocan nunca desde este motor.",
    }
    save_json("competencia.json", nuevo_estado)

    # un solo aviso al día y solo si aporta algo
    lineas = []
    if aplicada:
        p = aplicada["prueba"]
        lineas.append(f"• Mejora en la web: la barra superior destaca que nuestro envío es gratis sin mínimo "
                      f"(otras marcas piden desde ${p['umbral_envio_gratis_usd']}).")
    for a in alertas:
        lineas.append("• " + a)
    if lineas:
        notify("🔎 Estudio de la competencia · DAZ Premium Fit\n" + "\n".join(lineas))
    log("estudio guardado")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        print("[competencia] fallo controlado:\n" + traceback.format_exc()[-600:])
        sys.exit(0)
