#!/usr/bin/env python3
"""
DAZ Premium Fit — Motor de TENDENCIAS (una vez al día, solo Python estándar).

Qué hace:
  1. Lee páginas PÚBLICAS de novedades («new arrivals», hombre y mujer) de grandes marcas deportivas y, como
     respaldo, titulares de feeds RSS públicos de moda deportiva. Con urllib, User-Agent normal, tiempo máximo
     corto y tolerante a fallos: si una fuente no responde, sigue con las demás.
  2. Del texto saca TENDENCIAS ABSTRACTAS (colores, prendas, estampados/acabados, siluetas, temas) con Gemini
     (si hay GEMINI_API_KEY) o, si no, contando palabras clave de un diccionario propio (sin IA).
  3. Guarda data/tendencias.json: fecha, fuentes que respondieron, tendencias puntuadas e histórico de 14 días.

REGLA ESTRICTA (propiedad de otras marcas):
  Nunca se guarda ni se usa un logo, un nombre de marca, un nombre de producto ni una frase protegida.
  El texto leído de las páginas NO se guarda nunca (solo se cuenta); y todo lo que sale pasa por
  limpiar_termino(), que descarta cualquier nombre de marca, marca de tejido o frase conocida.
  Las fuentes se anotan sin nombre de marca («hombre#1», «rss#2»).

Lo usa el estudio de diseño (design_studio.py) y la fábrica (design_factory.py) SOLO para orientar colores,
prendas y temas de diseños nuevos DENTRO de la identidad DPF (logo DPF, tigre/Immortal Warrior en hombre,
conejita/Tough Bitch en mujer). Si el archivo falta o tiene más de 3 días, todo funciona igual que antes.
"""

import html
import json
import math
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, save_json  # noqa: E402

FILE = "tendencias.json"
HIST_DAYS = 14          # días de histórico que se guardan
VIGENTE_DAYS = 3        # los diseños nuevos solo se orientan con tendencias de los últimos 3 días
TIMEOUT = 8             # segundos máximos por página
MAX_BYTES = 1_500_000   # no se lee más de esto de cada página
TOTAL_BUDGET = 120      # segundos máximos entre todas las fuentes
TOP_N = 8               # tendencias que se guardan por categoría
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36")

# ------------------------------------------------------------------ fuentes públicas
# (id sin nombre de marca, dirección). Se pueden cambiar sin tocar el código en config.json → tendencias.fuentes
# (lista de {"id": "...", "url": "..."}). Si una dirección cambia o no responde, simplemente se salta.
PAGINAS = [
    ("hombre", "https://www.nike.com/w/new-mens-3n82y"),
    ("mujer", "https://www.nike.com/w/new-womens-3n82y"),
    ("hombre", "https://www.adidas.com/us/men-new_arrivals"),
    ("mujer", "https://www.adidas.com/us/women-new_arrivals"),
    ("hombre", "https://www.gymshark.com/collections/new-releases/mens"),
    ("mujer", "https://www.gymshark.com/collections/new-releases/womens"),
    ("hombre", "https://shop.lululemon.com/c/men-whats-new/_/N-8s6"),
    ("mujer", "https://shop.lululemon.com/c/women-whats-new/_/N-8s5"),
    ("mujer", "https://www.aloyoga.com/collections/womens-new-arrivals"),
    ("hombre", "https://www.aloyoga.com/collections/mens-new-arrivals"),
    ("hombre", "https://www.underarmour.com/en-us/c/mens/new-arrivals/"),
    ("mujer", "https://www.underarmour.com/en-us/c/womens/new-arrivals/"),
    ("hombre", "https://us.puma.com/us/en/men/new-arrivals"),
    ("mujer", "https://us.puma.com/us/en/women/new-arrivals"),
    ("hombre", "https://vuoriclothing.com/collections/mens-new-arrivals"),
    ("mujer", "https://vuoriclothing.com/collections/womens-new-arrivals"),
]
RSS = [  # respaldo: titulares de noticias de moda deportiva (públicos)
    "https://news.google.com/rss/search?q=activewear+trends+new+collection&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=gym+wear+athleisure+trends+colors&hl=en-US&gl=US&ceid=US:en",
    "https://hypebeast.com/feed",
    "https://wwd.com/feed/",
]

# ------------------------------------------------------------------ nada de marcas ajenas
MARCAS = [
    "nike", "adidas", "gymshark", "lululemon", "lulu", "alo yoga", "alo", "under armour", "underarmour", "puma",
    "vuori", "reebok", "new balance", "asics", "hoka", "on running", "fila", "champion", "jordan", "yeezy",
    "converse", "vans", "skechers", "brooks", "salomon", "arcteryx", "arc'teryx", "patagonia", "north face",
    "columbia", "fabletics", "athleta", "youngla", "alphalete", "nvgtn", "ryderwear", "gymreapers", "bombshell",
    "tala", "set active", "sweaty betty", "outdoor voices", "beyond yoga", "girlfriend collective", "sports bra club",
    "amazon", "zara", "h&m", "uniqlo", "shein", "temu", "walmart", "target", "costco", "kith", "supreme", "stussy",
    "essentials", "fear of god", "off-white", "balenciaga", "gucci", "prada", "dior", "louis vuitton", "chanel",
    "hypebeast", "wwd", "highsnobiety", "google", "dpf",
]
# marcas de tejido, líneas y frases protegidas conocidas
PROTEGIDAS = [
    "dri-fit", "dri fit", "aeroready", "heatgear", "coldgear", "nulu", "luon", "everlux", "airlift", "airbrush",
    "swiftly", "wunder", "softstrike", "vital seamless", "air max", "air force", "ultraboost", "techfleece",
    "tech fleece", "powerblend", "just do it", "impossible is nothing", "three stripes", "3 stripes", "swoosh",
    "jumpman", "forever faster", "gore-tex", "gore tex", "primeknit", "flyknit", "zoomx", "metcon", "lunarlon",
    "cloudtec", "tech-fleece", "cloudfoam", "climacool", "climalite", "primegreen",
]
# nombres de línea que también son palabras corrientes: no se aceptan como tendencia de salida,
# pero no se borran de los textos que se leen
PROTEGIDAS_SUELTAS = ["align", "define", "scuba", "adapt", "flex", "dunk", "boost", "react", "supernova", "parley"]


def _norm(txt):
    return re.sub(r"[^a-z0-9&' +-]+", " ", (txt or "").lower())


def _marcas_extra():
    try:
        cfg = load_json("config.json", {}).get("tendencias", {})
        return [str(x).lower() for x in cfg.get("marcas_extra", []) if x]
    except Exception:
        return []


def tiene_marca(txt, estricto=True):
    """True si el texto contiene un nombre de marca o frase protegida (palabra completa).
    estricto=True añade los nombres de línea que también son palabras corrientes (para lo que SALE)."""
    t = " " + _norm(txt) + " "
    lista = MARCAS + PROTEGIDAS + _marcas_extra() + (PROTEGIDAS_SUELTAS if estricto else [])
    for m in lista:
        if re.search(r"(?<![a-z0-9])" + re.escape(m) + r"(?![a-z0-9])", t):
            return True
    return False


def quitar_marcas(txt):
    """Borra de un fragmento de texto los nombres de marca y frases protegidas (antes de mandarlo a la IA)."""
    t = str(txt or "")
    for m in sorted(MARCAS + PROTEGIDAS + _marcas_extra(), key=len, reverse=True):
        t = re.sub(r"(?<![A-Za-z0-9])" + re.escape(m).replace(r"\ ", r"[\s-]?") + r"(?![A-Za-z0-9])", " ", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip()


def limpiar_termino(txt):
    """Deja un término abstracto (1 a 3 palabras, minúsculas, solo letras) o None si no vale
    (marca, frase protegida, nombre propio probable, demasiado largo o con números)."""
    t = re.sub(r"\s+", " ", str(txt or "").strip().lower())
    if not t or len(t) > 24 or not re.fullmatch(r"[a-z][a-z -]*[a-z]|[a-z]", t):
        return None
    if len(t.split()) > 3 or tiene_marca(t):
        return None
    return t


# ------------------------------------------------------------------ diccionarios (respaldo sin IA)
# nombre abstracto → palabras que lo detectan en el texto
COLORES = {
    "black": ["black", "onyx", "jet", "noir"], "white": ["white", "ivory", "off-white"],
    "grey": ["grey", "gray", "charcoal", "heather", "slate", "graphite"],
    "navy": ["navy", "midnight", "indigo"], "blue": ["blue", "cobalt", "royal", "sky", "azure", "ocean"],
    "green": ["green", "olive", "sage", "moss", "forest", "khaki", "emerald", "mint", "military"],
    "red": ["red", "crimson", "scarlet", "cherry"], "burgundy": ["burgundy", "maroon", "wine", "oxblood", "merlot"],
    "pink": ["pink", "rose", "blush", "fuchsia", "magenta"], "purple": ["purple", "lilac", "lavender", "plum", "violet"],
    "orange": ["orange", "rust", "terracotta", "coral", "tangerine"], "yellow": ["yellow", "lemon", "mustard", "citron"],
    "brown": ["brown", "chocolate", "espresso", "mocha", "coffee", "chestnut"],
    "beige": ["beige", "sand", "cream", "stone", "oat", "taupe", "bone", "tan", "camel"],
    "gold": ["gold", "golden"], "silver": ["silver", "metallic"], "teal": ["teal", "turquoise", "aqua"],
    "neon": ["neon", "volt", "lime"],
}
PRENDAS = {
    "t-shirt": ["t-shirt", "tee", "tees", "t shirt"], "tank": ["tank", "singlet", "vest top", "sleeveless"],
    "hoodie": ["hoodie", "hooded"], "sweatshirt": ["sweatshirt", "crewneck", "crew neck", "pullover", "fleece"],
    "jacket": ["jacket", "windbreaker", "anorak", "bomber", "shell"], "zip-up": ["zip-up", "full zip", "quarter zip", "half zip", "1/4 zip"],
    "shorts": ["shorts", "short"], "joggers": ["joggers", "jogger", "sweatpants", "track pants", "trackpants"],
    "leggings": ["leggings", "legging"], "tights": ["tights", "compression"], "sports bra": ["sports bra", "bra", "bralette"],
    "crop top": ["crop top", "cropped tee", "crop"], "bodysuit": ["bodysuit", "unitard", "jumpsuit", "romper"],
    "skirt": ["skirt", "skort"], "dress": ["dress"], "long sleeve": ["long sleeve", "long-sleeve", "longsleeve"],
    "polo": ["polo"], "cap": ["cap", "hat", "beanie", "visor"], "bag": ["bag", "backpack", "duffel", "tote"],
    "sneakers": ["sneaker", "sneakers", "trainer", "trainers", "shoe", "shoes"], "tracksuit": ["tracksuit", "track suit"],
}
ACABADOS = {
    "ribbed": ["ribbed", "rib"], "seamless": ["seamless"], "mesh": ["mesh"], "washed": ["washed", "wash", "garment dyed"],
    "acid wash": ["acid wash", "acid-wash", "acid"], "tie dye": ["tie dye", "tie-dye", "dip dye", "ombre", "gradient"],
    "camo": ["camo", "camouflage"], "stripes": ["stripe", "stripes", "striped", "pinstripe"],
    "color block": ["color block", "colour block", "colorblock", "two-tone", "two tone"],
    "graphic print": ["graphic", "print", "printed"], "reflective": ["reflective"], "metallic": ["metallic", "shimmer", "foil"],
    "satin": ["satin", "silk"], "waffle": ["waffle", "textured", "quilted"], "terry": ["terry", "towelling", "toweling"],
    "distressed": ["distressed", "vintage wash", "faded"], "leopard": ["leopard", "animal print", "tiger print"],
    "floral": ["floral"], "plaid": ["plaid", "check", "checkered"], "velour": ["velour", "velvet"],
}
SILUETAS = {
    "oversized": ["oversized", "oversize", "over-sized"], "relaxed": ["relaxed", "loose", "easy fit"],
    "boxy": ["boxy", "box fit", "box-fit"], "cropped": ["cropped", "crop"], "fitted": ["fitted", "slim", "tailored", "muscle fit"],
    "baggy": ["baggy"], "wide leg": ["wide leg", "wide-leg", "flared", "flare"], "tapered": ["tapered", "taper"],
    "straight": ["straight leg", "straight-leg"], "high waist": ["high waist", "high-waist", "high rise", "high-rise"],
    "longline": ["longline", "long line", "longer length"], "cargo": ["cargo", "utility pocket"],
}
TEMAS = {
    "retro": ["retro", "throwback", "heritage", "90s", "80s", "y2k", "2000s", "archive"],
    "minimal": ["minimal", "minimalist", "essential", "essentials", "clean", "understated", "quiet"],
    "utility": ["utility", "workwear", "tactical", "functional"], "outdoor": ["outdoor", "trail", "hiking", "gorpcore", "mountain"],
    "running": ["running", "run", "marathon", "runner"], "yoga": ["yoga", "pilates", "studio", "barre"],
    "recovery": ["recovery", "lounge", "rest", "cozy", "cosy", "soft"], "sustainable": ["sustainable", "recycled", "eco", "organic"],
    "performance": ["performance", "training", "lift", "lifting", "gym", "strength", "crossfit"],
    "athleisure": ["athleisure", "everyday", "street", "streetwear", "casual"], "hybrid": ["hybrid", "versatile", "multi-sport"],
    "tennis": ["tennis", "court", "padel", "pickleball"], "football": ["football", "soccer", "terrace", "rugby"],
    "winter": ["winter", "snow", "thermal", "insulated", "puffer"], "summer": ["summer", "beach", "sun", "lightweight"],
    "luxury": ["luxury", "premium", "elevated"], "dark": ["dark", "stealth", "blackout", "tonal"],
    "bold": ["bold", "statement", "loud", "vibrant"], "pastel": ["pastel", "soft tone", "muted"],
}
CATEGORIAS = {"colores": COLORES, "prendas": PRENDAS, "estampados_acabados": ACABADOS, "siluetas": SILUETAS,
              "temas": TEMAS}


# ------------------------------------------------------------------ lectura de páginas (con la red simulable)
def fetch(url, timeout=TIMEOUT):
    """Descarga una página pública. Devuelve el texto o None si falla (nunca lanza error)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml,"
                                                   "application/xml,application/json;q=0.9,*/*;q=0.8",
                                                   "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(MAX_BYTES)
            return raw.decode(r.headers.get_content_charset() or "utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        print(f"[tendencias] fuente sin respuesta ({str(e)[:60]})")
        return None


def textos_de(raw):
    """Fragmentos de texto útiles de una página HTML, JSON o RSS: títulos, descripciones, nombres y colores.
    Se usan SOLO para contar palabras; no se guardan."""
    if not raw:
        return []
    out = []
    s = raw
    # RSS / Atom: títulos y descripciones
    out += [html.unescape(re.sub(r"<[^>]+>|<!\[CDATA\[|\]\]>", " ", m))
            for m in re.findall(r"<(?:title|description|summary)[^>]*>(.*?)</(?:title|description|summary)>", s, re.S | re.I)]
    # metadatos y encabezados
    out += [html.unescape(m) for m in re.findall(r'<meta[^>]+(?:og:title|og:description|name="description")[^>]*content="([^"]+)"', s, re.I)]
    out += [html.unescape(re.sub(r"<[^>]+>", " ", m)) for m in re.findall(r"<h[1-4][^>]*>(.*?)</h[1-4]>", s, re.S | re.I)]
    out += [html.unescape(m) for m in re.findall(r'(?:alt|aria-label|title)="([^"]{4,120})"', s, re.I)]
    # JSON incrustado (nombres de producto, colores, tipos)
    out += [html.unescape(m) for m in re.findall(r'"(?:name|title|color|colour|productType|product_type|category|description)"\s*:\s*"([^"]{3,140})"', s)]
    limpios = []
    for t in out:
        t = re.sub(r"\s+", " ", t).strip()
        if 3 <= len(t) <= 300:
            limpios.append(t)
    return limpios[:600]


def contar(textos, diccionario):
    """Cuántas veces aparece cada tendencia del diccionario en los textos (palabra completa)."""
    blob = " " + " | ".join(_norm(t) for t in textos) + " "
    res = {}
    for nombre, palabras in diccionario.items():
        n = 0
        for w in palabras:
            n += len(re.findall(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", blob))
        if n:
            res[nombre] = n
    return res


def puntuar(por_fuente, categoria):
    """Une los recuentos de todas las fuentes: cada fuente aporta como mucho 6 (nadie domina) y cuenta cuántas
    fuentes lo mencionan. Devuelve {nombre: 0..100}."""
    total = {}
    for cuentas in por_fuente:
        for nombre, n in cuentas.get(categoria, {}).items():
            tot = total.setdefault(nombre, [0, 0])
            tot[0] += min(n, 6)
            tot[1] += 1
    crudo = {k: v[0] * (1 + 0.5 * (v[1] - 1)) for k, v in total.items()}
    if not crudo:
        return {}
    mx = max(crudo.values())
    return {k: int(round(100 * v / mx)) for k, v in crudo.items()}


def top(puntos, n=TOP_N):
    """Lista ordenada [{nombre, puntos}] ya limpia de marcas."""
    out = []
    for nombre, p in sorted(puntos.items(), key=lambda kv: (-kv[1], kv[0])):
        t = limpiar_termino(nombre)
        if t and p > 0:
            out.append({"nombre": t, "puntos": int(p)})
        if len(out) >= n:
            break
    return out


# ------------------------------------------------------------------ con IA (opcional)
def analizar_con_ia(textos):
    """Pide a Gemini las tendencias abstractas. Devuelve {categoria: {nombre: puntos}} o None si no hay IA/fallo."""
    try:
        import ai_vision
        if not ai_vision.ready():
            return None
        muestra = "\n".join(quitar_marcas(t) for t in textos)[:7000]
        if len(muestra) < 200:
            return None
        prompt = (
            "You are a trend analyst for a sportswear brand. Below are loose fragments of public text about new sportswear "
            "arrivals. Extract ONLY abstract, generic trends. NEVER output brand names, product names, collection names, "
            "model names, fabric trademarks, slogans or any protected phrase. Use short lowercase generic words (1 to 3 words, "
            "letters only). Return ONLY JSON with these keys, each a list of up to 8 objects {\"name\": str, \"score\": 1-100}: "
            "\"colors\", \"garments\", \"prints_finishes\", \"silhouettes\", \"themes\".\n\nFRAGMENTS:\n" + muestra)
        res = ai_vision.generate_json({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
        if not res:
            return None
        claves = {"colors": "colores", "garments": "prendas", "prints_finishes": "estampados_acabados",
                  "silhouettes": "siluetas", "themes": "temas"}
        out = {}
        for k, cat in claves.items():
            d = {}
            for it in (res.get(k) or [])[:12]:
                if isinstance(it, dict):
                    t = limpiar_termino(it.get("name"))
                    try:
                        sc = max(1, min(100, int(it.get("score") or 50)))
                    except (TypeError, ValueError):
                        sc = 50
                    if t:
                        d[t] = max(d.get(t, 0), sc)
            out[cat] = d
        return out if any(out.values()) else None
    except Exception as e:  # noqa: BLE001
        print(f"[tendencias] IA no disponible: {str(e)[:80]}")
        return None


# ------------------------------------------------------------------ histórico y «qué sube»
def _compacto(tend):
    return {cat: {x["nombre"]: x["puntos"] for x in lista} for cat, lista in tend.items()}


def calcular_sube(tend, historico, hoy):
    """Lo que sube: puntos de hoy bastante por encima de la media de días anteriores (o que aparece nuevo)."""
    previos = [h for h in historico if h.get("fecha") != hoy]
    sube = {}
    for cat, lista in tend.items():
        s = []
        for x in lista:
            antes = [h.get("tendencias", {}).get(cat, {}).get(x["nombre"], 0) for h in previos]
            if not previos:
                continue
            media = sum(antes) / len(antes)
            if x["puntos"] - media >= 15:
                s.append(x["nombre"])
        sube[cat] = s
    return sube


def construir(por_fuente, textos, hoy, ids_ok, consultadas, anterior):
    """Arma el contenido de tendencias.json (sin guardar)."""
    metodo, tend = "palabras", None
    ia = analizar_con_ia(textos)
    if ia:
        tend, metodo = {cat: top(ia.get(cat, {})) for cat in CATEGORIAS}, "ia"
        if not any(tend.values()):
            tend = None
    if tend is None:  # respaldo sin IA: recuento de palabras clave
        metodo = "palabras"
        tend = {cat: top(puntuar(por_fuente, cat)) for cat in CATEGORIAS}
    hist = [h for h in (anterior.get("historico") or []) if h.get("fecha") != hoy]
    hist.append({"fecha": hoy, "tendencias": _compacto(tend)})
    corte = (datetime.strptime(hoy, "%Y-%m-%d") - timedelta(days=HIST_DAYS)).strftime("%Y-%m-%d")
    hist = [h for h in hist if h.get("fecha", "") > corte][-HIST_DAYS:]
    return {"version": 1, "fecha": hoy, "actualizado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "metodo": metodo, "fuentes": {"consultadas": consultadas, "respondieron": len(ids_ok), "ids": ids_ok},
            "tendencias": tend, "sube": calcular_sube(tend, hist, hoy), "historico": hist}


def fuentes_configuradas():
    """(id, url) de config.json si el dueño las cambió; si no, las de siempre."""
    try:
        extra = load_json("config.json", {}).get("tendencias", {}).get("fuentes")
        if extra:
            return [(str(x.get("id") or "web"), str(x["url"])) for x in extra if x.get("url")], []
    except Exception:
        pass
    return PAGINAS, RSS


def main(hoy=None):
    hoy = hoy or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    paginas, rss = fuentes_configuradas()
    anterior = load_json(FILE, {})
    inicio = time.time()
    por_fuente, textos, ids_ok, n = [], [], [], 0
    cont = {}

    def leer(sid, url):
        nonlocal n
        n += 1
        if time.time() - inicio > TOTAL_BUDGET:
            return False
        ts = textos_de(fetch(url))
        if len(ts) < 3:
            return False
        cont[sid] = cont.get(sid, 0) + 1
        ids_ok.append(f"{sid}#{cont[sid]}")
        textos.extend(ts)
        por_fuente.append({cat: contar(ts, dic) for cat, dic in CATEGORIAS.items()})
        return True

    for sid, url in paginas:
        leer(sid, url)
    if len(ids_ok) < 3:  # pocas páginas respondieron: se añaden los feeds de noticias
        for url in rss:
            leer("rss", url)
    if not ids_ok:
        print("[tendencias] Ninguna fuente respondió: se conserva el archivo anterior (si lo hay).")
        return 0
    res = construir(por_fuente, textos, hoy, ids_ok, n, anterior)
    save_json(FILE, res)
    t = res["tendencias"]
    print(f"[tendencias] {len(ids_ok)}/{n} fuentes · método {res['metodo']} · colores: "
          f"{', '.join(x['nombre'] for x in t['colores'][:4]) or '-'} · prendas: "
          f"{', '.join(x['nombre'] for x in t['prendas'][:4]) or '-'}")
    return 0


# ------------------------------------------------------------------ lo que usa el estudio y la fábrica
def vigentes(hoy=None, dias=VIGENTE_DAYS):
    """Las tendencias de data/tendencias.json si son de los últimos `dias` días; si no (o no hay archivo), None.
    Nunca lanza error: ante cualquier duda devuelve None y los diseños funcionan como siempre."""
    try:
        d = load_json(FILE, None)
        if not d or not d.get("tendencias"):
            return None
        hoy_d = datetime.strptime(hoy or datetime.now(timezone.utc).strftime("%Y-%m-%d"), "%Y-%m-%d")
        f = datetime.strptime(str(d.get("fecha")), "%Y-%m-%d")
        if not (0 <= (hoy_d - f).days <= dias):
            return None
        return d["tendencias"]
    except Exception:
        return None


def nombres(v, cat, minimo=40):
    """Nombres abstractos de una categoría con puntos suficientes, de más a menos."""
    return [x["nombre"] for x in (v or {}).get(cat, []) if x.get("puntos", 0) >= minimo]


# colores de Printify (nombre en inglés) → tendencia abstracta
_ALIAS_PRINTIFY = {"black": ["black"], "white": ["white"], "grey": ["grey", "gray", "charcoal", "heather", "ash"],
                   "navy": ["navy"], "blue": ["blue", "royal"], "green": ["green", "olive", "forest", "military"],
                   "red": ["red"], "burgundy": ["maroon", "burgundy", "wine"], "pink": ["pink", "rose"],
                   "purple": ["purple", "plum"], "orange": ["orange", "rust"], "yellow": ["yellow", "gold"],
                   "brown": ["brown", "chocolate", "coffee"], "beige": ["sand", "natural", "tan", "cream"],
                   "gold": ["gold"], "silver": ["silver"], "teal": ["teal"]}


def afinidad_color(color_printify, v):
    """0..100: cuánto está de moda un color de Printify (p. ej. «Military Green») según las tendencias vigentes."""
    if not v:
        return 0
    c = _norm(color_printify)
    mejor = 0
    for x in v.get("colores", []):
        if any(re.search(r"(?<![a-z])" + a + r"(?![a-z])", c) for a in _ALIAS_PRINTIFY.get(x["nombre"], [x["nombre"]])):
            mejor = max(mejor, x.get("puntos", 0))
    return mejor


# prenda abstracta → trozos del nombre de las secciones del plan del estudio (data: PLAN en design_studio.py)
PRENDA_SECCION = {"t-shirt": ["camisetas"], "tank": ["camisetas"], "hoodie": ["sudaderas"], "sweatshirt": ["sudaderas"],
                  "jacket": ["chaquetas"], "zip-up": ["chaquetas"], "shorts": ["shorts"], "joggers": ["joggers"],
                  "leggings": ["leggings", "mallas"], "tights": ["mallas"], "sports bra": ["tops"],
                  "crop top": ["tops", "camisetas"], "bodysuit": ["monos"], "skirt": ["faldas"], "dress": ["monos"],
                  "long sleeve": ["manga-larga"], "cap": ["gorras"], "bag": ["bolsas"], "sneakers": ["calzado"]}


def secciones_en_alza(v, secciones, max_extra=2, minimo=60):
    """Hasta `max_extra` secciones del plan cuyas prendas están en alza (para hacer un diseño más ese día)."""
    if not v:
        return []
    out = []
    for x in v.get("prendas", []):
        if x.get("puntos", 0) < minimo:
            continue
        for trozo in PRENDA_SECCION.get(x["nombre"], []):
            for s in secciones:
                if trozo in s and s not in out:
                    out.append(s)
    return out[:max_extra]


if __name__ == "__main__":
    sys.exit(main())
