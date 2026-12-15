#!/usr/bin/env python3
"""
DAZ Premium Fit — Estudio de diseño deportivo automático (gratis: solo Python + Pillow).

Cada día crea diseños ORIGINALES de la marca y los deja en la carpeta disenos/.
Después, design_factory.py los convierte en productos de Printify (camiseta, tirantes,
sudadera...) y el motor de la tienda los publica en dazpremiumfit.com.

Estilo de marca (como Gymshark, Nike o YoungLA): el diseño va en la ESPALDA y delante solo el logo DPF pequeño
(lo pone design_factory.py). Tonos sobrios: blanco, oro, gris y rojo DPF.
  - Bloque:     frase gigante en dos líneas (blanco + color neón) con barra y emblema.
  - Velocidad:  frase inclinada con raya de velocidad, como "Tough Bitch".
  - Eco:        frase repetida maciza + contorno (estilo marcas de gym actuales).
  - Atlético:   número grande de equipo con contorno y texto de club.
  - Escudo:     emblema hexagonal DPF grande con la frase debajo.
Colores: rojo neón, azul eléctrico, lima, naranja, oro y blanco.
Diseños de hombre (Immortal Warrior) y de mujer (Tough Bitch) alternados; los de escudo van a
la colección DPF Emblem. Todos llevan el emblema hexagonal DPF. Archivo: FECHA_coleccion-frase__plantillas.png
No usa marcas, personajes ni obras de nadie. Guarda lo hecho en data/design_studio.json.
"""

import json
import os
import random
import sys
from datetime import datetime, timezone

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diseno_reglas as dr  # noqa: E402  (PNG transparente sin caja, tamaño dentro de límites, sin marcas ajenas)
import equilibrio_catalogo  # noqa: E402  (solo lectura de data/prioridades_diseno.json; sin archivo no cambia nada)
import tendencias  # noqa: E402  (solo lectura de data/tendencias.json; sin archivo no cambia nada)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "disenos")
STATE = os.path.join(ROOT, "data", "design_studio.json")
CFG = os.path.join(ROOT, "data", "config.json")
FONTS = os.path.join(ROOT, "assets", "fonts")
F_BIG = os.path.join(FONTS, "Anton.ttf")
F_HEAVY = os.path.join(FONTS, "ArchivoBlack.ttf")
F_SMALL = os.path.join(FONTS, "Montserrat.ttf")
EMBLEM = os.path.join(ROOT, "assets", "brand", "dpf-hex.png")

W, H = 3600, 4320
WHITE = (255, 255, 255)
PALETTES = [  # (color principal, color de acento) — tonos de marca, sobrios (nada de neón de feria)
    (WHITE, (228, 0, 43)),          # blanco + rojo DPF
    ("gold", WHITE),                # oro + blanco
    (WHITE, (150, 150, 150)),       # blanco + gris
    ((210, 210, 210), (228, 0, 43)),  # gris claro + rojo
    ("gold", (228, 0, 43)),         # oro + rojo
]
GOLD_A, GOLD_B = (246, 214, 120), (176, 128, 40)

MEN = ["NO DAYS OFF", "BEAST MODE", "TRAIN INSANE", "IMMORTAL WARRIOR", "BORN TO FIGHT", "PR OR DIE",
       "DISCIPLINE > MOTIVATION", "EARN YOUR BODY", "IRON NEVER LIES", "LIFT HEAVY", "NO EXCUSES",
       "BUILT NOT BORN", "STAY HUNGRY", "OUTWORK EVERYONE"]
WOMEN = ["TOUGH BITCH", "STRONG IS SEXY", "SWEAT SLAY REPEAT", "GLUTES & GLORY", "QUEEN OF IRON",
         "STRONG GIRLS CLUB", "NO PAIN NO GAIN", "BUILT DIFFERENT", "LIFT LIKE A GIRL", "UNSTOPPABLE"]
TAGS = ["DAZ PREMIUM FIT", "BORN TO FIGHT · BUILT TO LAST", "TRAINING DEPT.", "EST. 2023 · USA",
        "PERFORMANCE DIVISION", "NO LIMITS · NO EXCUSES"]
# Productos que se crean (claves de data/plantillas.json)
TEMPLATES = {"men": "camiseta-tirantes-hombre-sudadera-capucha",
             "women": "tirantes-mujer-camiseta-mujer-sudadera-mujer"}
# PLAN DIARIO: cada sección de la tienda recibe como mínimo 2 productos nuevos cada día.
# (sección, línea, plantillas, diseños al día) → diseños × plantillas = productos nuevos en esa sección.
PLAN = [
    ("hombre-camisetas", "men", "camiseta-tirantes-hombre", 1),
    ("hombre-sudaderas", "men", "sudadera-capucha-sudadera", 1),
    ("hombre-chaquetas", "men", "chaqueta-cremallera-cortavientos", 1),
    ("hombre-manga-larga", "men", "manga-larga-compresion-hombre", 1),
    ("hombre-shorts", "men", "shorts-hombre-aop-shorts-hombre", 1),
    ("hombre-mallas", "men", "mallas-hombre", 2),
    ("hombre-joggers", "men", "joggers-hombre", 2),
    ("hombre-gorras", "men", "gorra-gorro", 1),
    ("mujer-camisetas", "women", "camiseta-mujer-tirantes-mujer", 1),
    ("mujer-tops", "women", "sujetador-aop-sujetador-deportivo", 1),
    ("mujer-leggings", "women", "leggings-aop-leggings-mujer", 1),
    ("mujer-shorts", "women", "shorts-mujer-biker-mujer", 1),
    ("mujer-sudaderas", "women", "sudadera-mujer-chaqueta-cremallera", 1),
    ("mujer-manga-larga", "women", "manga-larga-mujer", 2),
    ("mujer-monos", "women", "mono-deportivo-vestido-deportivo", 1),
    ("mujer-faldas", "women", "falda-deportiva-falda-deportiva-2", 1),
    ("mujer-joggers", "women", "joggers-mujer", 2),
    ("mujer-gorras", "women", "gorra-trucker-gorra-snapback", 1),
    ("calzado-hombre", "men", "zapatillas-hombre", 2),
    ("calzado-mujer", "women", "zapatillas-mujer", 2),
    ("accesorios-bolsas", "men", "bolsa-gimnasio-mochila", 1),
    ("accesorios-bolsas-mujer", "women", "bolsa-cuerdas", 2),
    ("accesorios-entreno", "women", "toalla-gimnasio-esterilla-yoga", 1),
    ("accesorios-botellas", "men", "botella-calcetines", 1),
]
STYLES = ["marca", "escudo", "marca", "bloque", "atletico"]  # sobrio primero: es la espalda de una prenda de marca


def font(path, size):
    try:
        f = ImageFont.truetype(path, size)
        if path == F_SMALL:
            try:
                f.set_variation_by_axes([800])
            except Exception:
                pass
        return f
    except Exception:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def fit(text, path, max_w, max_size):
    """La fuente más grande con la que el texto cabe en max_w."""
    size = max_size
    d = ImageDraw.Draw(Image.new("L", (10, 10)))
    while size > 60:
        f = font(path, size)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 12
    return font(path, size)


def mask_text(text, fnt, spacing=0, stroke=0):
    """Máscara recortada de un texto (blanco sobre negro)."""
    d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
    if spacing:
        w = int(sum(d0.textlength(c, font=fnt) for c in text) + spacing * (len(text) - 1)) + 4 * stroke + 20
    else:
        w = int(d0.textlength(text, font=fnt)) + 4 * stroke + 20
    asc, desc = fnt.getmetrics()
    m = Image.new("L", (w, asc + desc + 4 * stroke + 20), 0)
    d = ImageDraw.Draw(m)
    x = 10 + stroke
    if spacing:
        for c in text:
            d.text((x, 10 + stroke), c, font=fnt, fill=255, stroke_width=stroke, stroke_fill=255)
            x += d0.textlength(c, font=fnt) + spacing
    else:
        d.text((x, 10 + stroke), text, font=fnt, fill=255, stroke_width=stroke, stroke_fill=255)
    bb = m.getbbox()
    return m.crop(bb) if bb else m


def outline(mask, width):
    """Solo el contorno de una máscara."""
    w, h = mask.size
    pad = Image.new("L", (w + 2 * width, h + 2 * width), 0)
    pad.paste(mask, (width, width))
    big = pad
    k = width
    while k > 0:  # filtros pequeños repetidos: rápido y sin cortes en el borde
        step = min(k, 6)
        big = big.filter(ImageFilter.MaxFilter(step * 2 + 1))
        k -= step
    return ImageChops.subtract(big, pad)


def paint(canvas, mask, color, x, y, rng=None):
    """Pinta la máscara con un color (o degradado oro) en (x, y)."""
    w, h = mask.size
    if color == "gold":
        g = Image.new("RGB", (w, h))
        gd = ImageDraw.Draw(g)
        for yy in range(h):
            t = yy / max(1, h - 1)
            k = 1 - abs(t - 0.35) * 1.4
            k = max(0, min(1, k))
            gd.line([(0, yy), (w, yy)], fill=tuple(int(GOLD_B[i] + (GOLD_A[i] - GOLD_B[i]) * k) for i in range(3)))
        layer = g
    else:
        layer = Image.new("RGB", (w, h), color)
    rgba = layer.convert("RGBA")
    rgba.putalpha(mask)
    canvas.alpha_composite(rgba, (int(x), int(y)))


def skew(mask, k=0.22):
    w, h = mask.size
    nw = int(w + h * k)
    return mask.transform((nw, h), Image.AFFINE, (1, k, -h * k, 0, 1, 0), Image.BICUBIC)


def emblem(size):
    try:
        e = Image.open(EMBLEM).convert("RGBA")
        e = e.resize((size, int(size * e.height / e.width)), Image.LANCZOS)
        return e
    except Exception:
        return None


def split2(slogan):
    words = slogan.split()
    if len(words) == 1:
        return [slogan]
    best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    return [" ".join(words[:best]), " ".join(words[best:])]


def small_tag(canvas, text, y, color=WHITE, size=110, spacing=38):
    m = mask_text(text, font(F_SMALL, size), spacing=spacing)
    paint(canvas, m, color, (W - m.width) / 2, y)
    return y + m.height


def style_bloque(rng, slogan, pal):
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    main, acc = pal
    e = emblem(520)
    y = 240
    if e:
        c.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height + 120
    lines = split2(slogan)
    for i, ln in enumerate(lines):
        m = mask_text(ln, fit(ln, F_BIG, W - 300, 1300))
        paint(c, m, main if i == 0 else acc, (W - m.width) / 2, y)
        y += m.height + 70
        if i == 0 and len(lines) > 1:
            bar_w = int(W * 0.78)
            paint(c, Image.new("L", (bar_w, 46), 255), acc if acc != WHITE else (228, 0, 43), (W - bar_w) / 2, y)
            y += 46 + 70
    small_tag(c, rng.choice(TAGS), y + 60, acc if main == "gold" else (200, 200, 200))
    return c


def style_velocidad(rng, slogan, pal):
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    main, acc = pal
    y = 300
    small_tag(c, "DAZ PREMIUM FIT", y, "gold" if main != "gold" else WHITE, 120, 44)
    y += 260
    lines = split2(slogan)
    for i, ln in enumerate(lines):
        m = skew(mask_text(ln, fit(ln, F_HEAVY, W - 700, 1100)))
        paint(c, m, main if i == 0 else acc, (W - m.width) / 2, y)
        y += m.height + 40
    # raya de velocidad
    sw = Image.new("L", (int(W * 0.8), 60), 0)
    ImageDraw.Draw(sw).polygon([(0, 60), (sw.width, 0), (sw.width, 22), (40, 60)], fill=255)
    paint(c, sw, acc if acc != WHITE else (228, 0, 43), W * 0.1, y + 30)
    e = emblem(420)
    if e:
        c.alpha_composite(e, ((W - e.width) // 2, int(y + 260)))
    return c


def style_eco(rng, slogan, pal):
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    main, acc = pal
    fnt = fit(slogan, F_BIG, W - 300, 1000)
    m = mask_text(slogan, fnt)
    y = 300
    ol = outline(m, 9)
    for i in range(4):
        if i == 0:
            paint(c, m, main, (W - m.width) / 2, y)
        else:
            paint(c, ol, acc if i == 1 else (main if main != "gold" else WHITE), (W - ol.width) / 2, y - 9)
        y += m.height + 50
    y += 60
    e = emblem(360)
    if e:
        c.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height + 60
    small_tag(c, rng.choice(TAGS), y, (210, 210, 210))
    return c


def style_atletico(rng, slogan, pal):
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    main, acc = pal
    y = 260
    top = mask_text("DPF ATHLETICS", font(F_HEAVY, 260), spacing=30)
    paint(c, top, main, (W - top.width) / 2, y)
    y += top.height + 80
    num = rng.choice(["01", "07", "23", "44", "99", "144", "300"])
    nm = mask_text(num, font(F_BIG, 1800))
    fill = nm
    paint(c, outline(fill, 22), main, (W - nm.width) / 2 - 22, y - 22)
    paint(c, fill, acc, (W - nm.width) / 2, y)
    y += nm.height + 120
    m = mask_text(slogan, fit(slogan, F_BIG, W - 500, 380), spacing=18)
    paint(c, m, main, (W - m.width) / 2, y)
    y += m.height + 70
    y = small_tag(c, rng.choice(TAGS), y, (190, 190, 190), 100, 36)
    e = emblem(380)
    if e:
        c.alpha_composite(e, ((W - e.width) // 2, int(y + 90)))
    return c


def style_escudo(rng, slogan, pal):
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    main, acc = pal
    e = emblem(1500)
    y = 240
    if e:
        c.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height + 140
    m = mask_text(slogan, fit(slogan, F_BIG, W - 400, 560), spacing=24)
    paint(c, m, main, (W - m.width) / 2, y)
    y += m.height + 60
    small_tag(c, "DAZ PREMIUM FIT", y, acc, 120, 60)
    return c


def style_marca(rng, slogan, pal):
    """Diseño de marca para la espalda: emblema, nombre de la colección espaciado, línea fina y frase pequeña."""
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    main, acc = pal
    y = 200
    e = emblem(820)
    if e:
        c.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height + 150
    coll = "TOUGH BITCH" if slogan in WOMEN else "IMMORTAL WARRIOR"
    m = mask_text(coll, fit(coll, F_BIG, int(W * 0.80), 520), spacing=40)
    if m.width > int(W * 0.84):  # el espaciado nunca hace que se corte
        m = m.resize((int(W * 0.84), int(m.height * W * 0.84 / m.width)), Image.LANCZOS)
    paint(c, m, main, (W - m.width) / 2, y)
    y += m.height + 90
    line_w = int(W * 0.5)
    paint(c, Image.new("L", (line_w, 14), 255), acc if acc != WHITE else (228, 0, 43), (W - line_w) / 2, y)
    y += 14 + 90
    if slogan.upper() != coll:
        y = small_tag(c, slogan, y, acc if acc != (150, 150, 150) else WHITE, 150, 46) + 60
    small_tag(c, "DAZ PREMIUM FIT · EST. 2023 · USA", y, (160, 160, 160), 96, 34)
    return c


COLLECTIONS = {"men": "Immortal Warrior", "women": "Tough Bitch", "emblem": "DPF Emblem"}


WEEK = {}  # frases decididas en la reunión semanal (config.json → design_studio.slogans_semana)


TREND = None  # tendencias vigentes (data/tendencias.json, menos de 3 días). None = todo como siempre.

# color abstracto de tendencia → tono de acento (solo tonos que se leen bien sobre prendas oscuras)
TREND_RGB = {"red": (228, 0, 43), "burgundy": (190, 40, 70), "pink": (255, 120, 170), "purple": (170, 120, 230),
             "orange": (255, 130, 40), "yellow": (250, 210, 60), "green": (110, 200, 120), "teal": (60, 200, 190),
             "blue": (90, 160, 255), "beige": (225, 205, 170), "grey": (150, 150, 150), "neon": (190, 255, 60)}


def trend_pool(pool, v):
    """Frases que encajan con los temas en alza (si hay); si ninguna encaja, el mismo grupo de siempre.
    Las frases siguen siendo SOLO las de la marca DPF: la tendencia solo elige entre ellas."""
    words = set()
    for t in tendencias.nombres(v, "temas", 30):
        words.update(t.split())
    if "performance" in words:
        words |= {"lift", "train", "iron", "beast", "outwork", "hungry", "built", "strong"}
    if "dark" in words:
        words |= {"immortal", "warrior", "tough"}
    if "bold" in words:
        words |= {"insane", "unstoppable", "queen"}
    hits = [s for s in pool if any(w.lower() in s.lower() for w in words if len(w) > 2)]
    return hits or pool


def trend_palettes(v):
    """Paletas de siempre + una paleta (blanco + acento de moda) por cada color en alza que se lea bien."""
    extra = [(WHITE, TREND_RGB[c]) for c in tendencias.nombres(v, "colores", 50) if c in TREND_RGB][:2]
    return PALETTES + extra * 2 if extra else PALETTES


def make(rng, n, used, gender=None):
    gender = gender or ("women" if n % 2 else "men")
    pool = WOMEN if gender == "women" else MEN
    fresh = [s for s in WEEK.get(gender, []) if s and s not in used]
    if fresh:
        pool = fresh
    free = [s for s in pool if s not in used] or pool
    if TREND:
        free = trend_pool(free, TREND)
    slogan = rng.choice(free)
    style = STYLES[(n // 2) % len(STYLES)]
    pal = rng.choice(trend_palettes(TREND) if TREND else PALETTES)
    art = {"bloque": style_bloque, "velocidad": style_velocidad, "eco": style_eco, "marca": style_marca,
           "atletico": style_atletico, "escudo": style_escudo}[style](rng, slogan, pal)
    bb = art.getbbox()
    if bb:  # recorte justo: la fábrica lo coloca en la espalda sin salirse del área
        art = art.crop((max(0, bb[0] - 60), max(0, bb[1] - 60), min(W, bb[2] + 60), min(H, bb[3] + 60)))
    return slogan, style, gender, art


def slug(t):
    s = "".join(ch.lower() if ch.isalnum() else "-" for ch in t.replace(">", " over ").replace("&", " and "))
    while "--" in s:
        s = s.replace("--", "-")
    return s.strip("-")


def main():
    cfg = load(CFG, {})
    conf = cfg.get("design_studio", {})
    if conf.get("enabled", True) is False:
        print("[estudio] Desactivado en config.json")
        return 0
    WEEK.update(conf.get("slogans_semana") or {})
    global TREND
    TREND = tendencias.vigentes() if conf.get("tendencias", True) is not False else None
    extra = set(tendencias.secciones_en_alza(TREND, [x[0] for x in PLAN])) if TREND else set()
    if TREND:
        print(f"[estudio] Orientado por tendencias de hoy: colores {tendencias.nombres(TREND, 'colores')[:3]}, "
              f"temas {tendencias.nombres(TREND, 'temas')[:3]}, un diseño más en {sorted(extra) or 'ninguna sección'}")
    state = load(STATE, {"made": [], "days": {}})
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    plan_done = state.setdefault("plan", {}).setdefault(today, {})
    os.makedirs(OUT, exist_ok=True)
    used = {x.get("slogan") for x in state["made"][-40:]}  # no repetir las frases de los últimos días
    made = 0
    # Equilibrio del catálogo (data/prioridades_diseno.json, menos de 3 días): las secciones con hueco van primero
    # y hacen un diseño más. Sin archivo: plan_hoy es PLAN tal cual y no hay extras.
    try:
        plan_hoy, hueco = equilibrio_catalogo.ordenar_plan(PLAN)
    except Exception:
        plan_hoy, hueco = PLAN, set()
    extra = extra | hueco
    for sec, gender, tpls, per_day in plan_hoy:
        while plan_done.get(sec, 0) < per_day + (1 if sec in extra else 0):
            n = len(state["made"])
            slogan = None
            for intento in range(4):  # si un diseño no pasa las reglas (caja, borde, tamaño) se prueba otra frase/estilo
                rng = random.Random(f"dpf-sport-{n}-{today}-{sec}" + (f"-r{intento}" if intento else ""))
                slogan, style, gender_d, art = make(rng, n, used, gender)
                art, _cambios = dr.limpiar_png(art)                 # solo letras/dibujo, recortado y con margen
                ok, motivos = dr.validar_png(art)
                if ok:
                    break
                print(f"[estudio] Diseño descartado ({slogan}, {style}): {'; '.join(motivos)}")
                used.add(slogan)
                slogan = None
            if not slogan:
                print(f"[estudio] {sec}: ningún diseño pasó las reglas hoy; se reintenta en la próxima vuelta.")
                break
            edition = sum(1 for x in state["made"] if x.get("slogan") == slogan) + 1
            coll = COLLECTIONS["emblem"] if style == "escudo" else COLLECTIONS[gender_d]
            clean = slogan.replace(">", "over").replace("&", "and")
            title = f"{coll} {clean}" if clean.upper() != coll.upper() else coll
            title += "" if edition == 1 else f" {edition}"
            fname = f"{today}_{slug(title)}__{tpls}.png"
            art.save(os.path.join(OUT, fname), optimize=True)
            state["made"].append({"name": title, "collection": coll, "slogan": slogan, "style": style,
                                  "gender": gender_d, "file": fname, "date": today, "section": sec})
            used.add(slogan)
            plan_done[sec] = plan_done.get(sec, 0) + 1
            made += 1
            print(f"[estudio] Nuevo diseño para {sec}: {title} ({style}) → disenos/{fname}")
    if not made:
        print("[estudio] Hoy ya están hechos los diseños de todas las secciones.")
    state["plan"] = {k: v for k, v in state["plan"].items() if k >= today[:7]}
    state["days"] = {k: v for k, v in state["days"].items() if k >= today[:7]}
    state["days"][today] = state["days"].get(today, 0) + made
    state["made"] = state["made"][-3000:]
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
