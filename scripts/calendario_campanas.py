"""
DAZ Premium Fit — Motor 45: calendario de campañas de EE. UU. (una vez al día).

Guarda el calendario fijo en data/calendario.json y cada día decide la campaña activa, que escribe en
data/web_tuning.json en una clave propia «campana» {id, text_en, text_es, desde, hasta} (NO toca «topbar»).
La web la pinta como una franja discreta (assets/mejora-web.js) y es reversible: se guarda «antes».

REGLAS DE HONESTIDAD
- Si la campaña depende de recibir antes de una fecha (Navidad, San Valentín, Día de la Madre/del Padre),
  se cuenta con días laborables reales: hoy + 22 laborables (peor caso: confección 7 + envío 15). Si no llega,
  NO se promete: esa campaña no se activa y pasa la siguiente (tras el corte de Navidad: «Año nuevo, entreno nuevo»).
- Nunca se menciona un descuento: solo lo que existe hoy (envío gratis a EE. UU. sin mínimo, hecho a pedido).
- No toca precios, cupones ni Stripe.
"""
import os
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, save_json  # noqa: E402

DIAS_PEOR_CASO = 22          # 7 días de confección + 15 de envío, laborables (plazo real de la tienda)
DIAS_MEJOR_CASO = 7          # 2 de confección + 5 de envío


# ------------------------------------------------------------------ fechas
def n_dia_semana(anio, mes, dia_sem, n):
    """El n-ésimo día de la semana (0=lunes) del mes; n=-1 es el último."""
    if n > 0:
        d = date(anio, mes, 1)
        d += timedelta(days=(dia_sem - d.weekday()) % 7 + 7 * (n - 1))
        return d
    d = date(anio + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - dia_sem) % 7)


def _observado(d):
    """Festivo federal que cae en fin de semana: sábado -> viernes, domingo -> lunes."""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def festivos(anio):
    """Festivos federales de EE. UU. (sin reparto de paquetería), con la regla de «observado»."""
    return {
        _observado(date(anio, 1, 1)), n_dia_semana(anio, 1, 0, 3), n_dia_semana(anio, 2, 0, 3),
        n_dia_semana(anio, 5, 0, -1), _observado(date(anio, 6, 19)), _observado(date(anio, 7, 4)),
        n_dia_semana(anio, 9, 0, 1), n_dia_semana(anio, 10, 0, 2), _observado(date(anio, 11, 11)),
        n_dia_semana(anio, 11, 3, 4), _observado(date(anio, 12, 25)),
    }


def es_laborable(d):
    return d.weekday() < 5 and d not in festivos(d.year) and d not in festivos(d.year + 1)


def sumar_laborables(inicio, n):
    """Fecha tras contar n días laborables a partir de `inicio` (el propio día de hoy no cuenta)."""
    d, hechos = inicio, 0
    while hechos < n:
        d += timedelta(days=1)
        if es_laborable(d):
            hechos += 1
    return d


def llega_a_tiempo(hoy, limite, dias=DIAS_PEOR_CASO):
    """True si un pedido de HOY llega antes o el mismo día del límite incluso en el peor caso."""
    return sumar_laborables(hoy, dias) <= limite


def ultimo_dia_para_pedir(limite, dias=DIAS_PEOR_CASO):
    """Último día en el que pedir todavía llega a tiempo en el peor caso."""
    d = limite
    while llega_a_tiempo(d, limite, dias) is False:
        d -= timedelta(days=1)
    return d


# ---------------------------------------------------------------- campañas
def campanas_del_anio(y):
    """Campañas de un año natural, de MÁS a MENOS prioridad. «entrega» = fecha límite de recibo (o None).
    Una campaña con «entrega» solo se activa si el pedido de hoy llega a tiempo en el peor caso."""
    tg = n_dia_semana(y, 11, 3, 4)               # Acción de Gracias
    bf, cm = tg + timedelta(days=1), tg + timedelta(days=4)
    madre = n_dia_semana(y, 5, 6, 2)             # Día de la Madre: 2.º domingo de mayo
    padre = n_dia_semana(y, 6, 6, 3)             # Día del Padre: 3.er domingo de junio
    memorial = n_dia_semana(y, 5, 0, -1)
    return [
        {"id": "black_friday", "nombre": "Black Friday y Cyber Monday", "desde": bf, "hasta": cm, "entrega": None,
         "text_en": "Black Friday week: free shipping to the USA on every order, no minimum.",
         "text_es": "Semana de Black Friday: envío gratis a EE. UU. en todos los pedidos, sin mínimo."},
        {"id": "navidad", "nombre": "Navidad", "desde": date(y, 11, 1), "hasta": date(y, 12, 24),
         "entrega": date(y, 12, 24),
         "text_en": "Gym gifts that arrive in time for Christmas. Free shipping to the USA.",
         "text_es": "Regalos de gimnasio que llegan a tiempo para Navidad. Envío gratis a EE. UU."},
        {"id": "san_valentin", "nombre": "San Valentín", "desde": date(y, 1, 2), "hasta": date(y, 2, 14),
         "entrega": date(y, 2, 14),
         "text_en": "Valentine's Day gym gifts, ordered today and delivered before February 14.",
         "text_es": "Regalos de gimnasio para San Valentín: pídelo hoy y llega antes del 14 de febrero."},
        {"id": "dia_madre", "nombre": "Día de la Madre", "desde": date(y, 3, 20), "hasta": madre, "entrega": madre,
         "text_en": "Mother's Day gym gifts, ordered today and delivered before the big day.",
         "text_es": "Regalos de gimnasio para el Día de la Madre: pídelo hoy y llega antes del día."},
        {"id": "dia_padre", "nombre": "Día del Padre", "desde": date(y, 5, 1), "hasta": padre, "entrega": padre,
         "text_en": "Father's Day gym gifts, ordered today and delivered before the big day.",
         "text_es": "Regalos de gimnasio para el Día del Padre: pídelo hoy y llega antes del día."},
        {"id": "memorial_day", "nombre": "Memorial Day", "desde": memorial - timedelta(days=4), "hasta": memorial,
         "entrega": None,
         "text_en": "Memorial Day weekend: free shipping to the USA, no minimum.",
         "text_es": "Fin de semana de Memorial Day: envío gratis a EE. UU., sin mínimo."},
        {"id": "vuelta_al_cole", "nombre": "Vuelta al cole", "desde": date(y, 8, 1), "hasta": date(y, 9, 10),
         "entrega": None,
         "text_en": "Back to school, back to routine: gym gear made to order, free shipping to the USA.",
         "text_es": "Vuelta al cole, vuelta a la rutina: ropa de gimnasio hecha a pedido, envío gratis a EE. UU."},
        {"id": "summer_body", "nombre": "Primavera y «summer body»", "desde": date(y, 3, 1), "hasta": date(y, 6, 20),
         "entrega": None,
         "text_en": "Summer body season: train in gear made to order, free shipping to the USA.",
         "text_es": "Temporada de «summer body»: entrena con ropa hecha a pedido, envío gratis a EE. UU."},
        {"id": "ano_nuevo", "nombre": "Año Nuevo y propósitos", "desde": date(y - 1, 12, 1), "hasta": date(y, 1, 31),
         "entrega": None,
         "text_en": "New year, new training: start your resolutions in gear made to order.",
         "text_es": "Año nuevo, entreno nuevo: empieza tus propósitos con ropa hecha a pedido."},
    ]


def construir_calendario(anios):
    """Calendario fijo (fechas) para guardar en data/calendario.json."""
    ev = []
    for y in anios:
        for c in campanas_del_anio(y):
            e = {"id": c["id"], "nombre": c["nombre"], "anio": y, "desde": c["desde"].isoformat(),
                 "hasta": c["hasta"].isoformat(), "entrega_antes_de": c["entrega"].isoformat() if c["entrega"] else None}
            if c["entrega"]:
                e["ultimo_dia_para_pedir_peor_caso"] = ultimo_dia_para_pedir(c["entrega"]).isoformat()
            ev.append(e)
    ev.sort(key=lambda e: (e["desde"], e["id"]))
    return {"zona": "EE. UU.", "dias_laborables_peor_caso": DIAS_PEOR_CASO,
            "nota": "Calendario fijo. La campaña de cada día la decide scripts/calendario_campanas.py.",
            "eventos": ev}


def campana_activa(hoy):
    """Primera campaña por prioridad cuya ventana incluye hoy y, si depende de una entrega, llega a tiempo."""
    for y in (hoy.year, hoy.year + 1):
        for c in campanas_del_anio(y):
            if not c["desde"] <= hoy <= c["hasta"]:
                continue
            if c["entrega"] and not llega_a_tiempo(hoy, c["entrega"]):
                continue
            return c
    return None


def razon(hoy, c):
    """Frase corta en español de por qué esta campaña (o ninguna) está activa hoy."""
    if c is None:
        return "Sin campaña: hoy no hay fecha relevante de EE. UU. en ventana."
    if c["entrega"]:
        return (f"{c['nombre']}: llega a tiempo (hoy + {DIAS_PEOR_CASO} laborables = "
                f"{sumar_laborables(hoy, DIAS_PEOR_CASO).isoformat()} <= {c['entrega'].isoformat()}).")
    # ¿hay una campaña de entrega en ventana que no llega? Se explica por qué no se promete.
    omitidas = []
    for y in (hoy.year, hoy.year + 1):
        for o in campanas_del_anio(y):
            if o["entrega"] and o["desde"] <= hoy <= o["hasta"] and not llega_a_tiempo(hoy, o["entrega"]):
                omitidas.append(f"{o['nombre']} no se promete (hoy + {DIAS_PEOR_CASO} laborables = "
                                f"{sumar_laborables(hoy, DIAS_PEOR_CASO).isoformat()} > {o['entrega'].isoformat()})")
    return f"{c['nombre']}: dentro de su ventana." + ((" " + "; ".join(omitidas) + ".") if omitidas else "")


def main(hoy=None, ruta_tuning="web_tuning.json", ruta_calendario="calendario.json"):
    hoy = hoy or datetime.now(timezone.utc).date()
    anios = list(range(hoy.year, hoy.year + 3))
    cal = construir_calendario(anios)
    if load_json(ruta_calendario, {}) != cal:
        save_json(ruta_calendario, cal)
    tuning = load_json(ruta_tuning, {})
    previa = tuning.get("campana") or {}
    if previa.get("fecha") == hoy.isoformat():
        print("[campañas] ya decidido hoy.")
        return previa
    c = campana_activa(hoy)
    nueva = {"id": c["id"] if c else "", "text_en": c["text_en"] if c else "", "text_es": c["text_es"] if c else "",
             "desde": c["desde"].isoformat() if c else "", "hasta": c["hasta"].isoformat() if c else "",
             "fecha": hoy.isoformat(), "razon": razon(hoy, c)}
    if previa:  # guarda «antes» para poder revertir (sin encadenar historiales)
        nueva["antes"] = {k: v for k, v in previa.items() if k != "antes"}
    tuning["campana"] = nueva
    save_json(ruta_tuning, tuning)
    print(f"[campañas] {hoy}: {nueva['id'] or 'ninguna'} — {nueva['razon']}")
    return nueva


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # nunca rompe la vuelta diaria
        print(f"[campañas] aviso: {str(e)[:200]}")
