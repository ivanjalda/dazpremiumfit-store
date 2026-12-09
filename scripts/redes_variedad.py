"""
DAZ Premium Fit — Motor 46: variedad de lo publicado en redes (una vez al día).

Lee data/meta_publisher.json (log de turnos con sus ids) y mira los últimos 30 días:
  · piezas repetidas en menos de 14 días,
  · reparto por línea (Immortal Warrior / Tough Bitch / suplementos),
  · tipos de prenda.
Escribe data/redes_variedad.json con:
  «evitar»  = ids publicados hace menos de 14 días,
  «preferir» = línea y tipos de prenda menos publicados.
meta_publisher.py lo lee (si existe y es reciente) para elegir productos. Solo lee y recomienda: no publica nada.
"""
import os
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import load_json, save_json  # noqa: E402

VENTANA_DIAS = 30
EVITAR_DIAS = 14
LINEAS = ("immortal_warrior", "tough_bitch", "suplementos")
NOMBRES_LINEA = {"immortal_warrior": "Immortal Warrior", "tough_bitch": "Tough Bitch", "suplementos": "Suplementos"}


def linea_de(p):
    """Línea de la marca de un producto (o 'otros' si no es ropa ni suplemento, p. ej. decoración)."""
    pid = str(p.get("id", ""))
    cat = (p.get("categories") or [""])[0].split("/")[0]
    if pid.startswith("productifi-"):
        return "suplementos"
    if cat in ("hombre", "calzado-hombre"):
        return "immortal_warrior"
    if cat in ("mujer", "calzado-mujer"):
        return "tough_bitch"
    return "otros"


def tipo_de(p):
    """Tipo de prenda: la subcategoría del catálogo (camiseta, leggings, falda…)."""
    cats = (p.get("categories") or [""])[0]
    if str(p.get("id", "")).startswith("productifi-"):
        return "suplementos"
    return cats.split("/")[1] if "/" in cats else (cats or "otros")


def _fecha_slot(slot):
    try:
        return date.fromisoformat(str(slot)[:10])
    except ValueError:
        return None


def publicaciones(estado, hoy):
    """[(fecha, id)] de los últimos 30 días, a partir del log de turnos."""
    desde = hoy - timedelta(days=VENTANA_DIAS)
    out = []
    for x in estado.get("log", []):
        d = _fecha_slot(x.get("slot", ""))
        if d is None or d < desde or d > hoy:
            continue
        out.extend((d, i) for i in x.get("ids", []))
    return out


def calcular(estado, productos, hoy):
    pubs = publicaciones(estado, hoy)
    por_id = {p["id"]: p for p in productos if p.get("id")}
    fechas = {}
    for d, i in pubs:
        fechas.setdefault(i, []).append(d)
    # repetidas en menos de 14 días (dos publicaciones de la misma pieza con menos de 14 días entre ellas)
    repetidas = []
    for i, ds in fechas.items():
        ds = sorted(ds)
        if any((b - a).days < EVITAR_DIAS for a, b in zip(ds, ds[1:])):
            repetidas.append({"id": i, "veces": len(ds), "fechas": [d.isoformat() for d in ds]})
    evitar = sorted(i for i, ds in fechas.items() if (hoy - max(ds)).days < EVITAR_DIAS)
    # reparto por línea y tipo (las piezas que ya no están en el catálogo cuentan como «otros»)
    lineas = {k: 0 for k in LINEAS}
    tipos = {}
    for _d, i in pubs:
        p = por_id.get(i)
        ln = linea_de(p) if p else "otros"
        lineas[ln] = lineas.get(ln, 0) + 1
        if p:
            t = tipo_de(p)
            tipos[t] = tipos.get(t, 0) + 1
    # la línea menos publicada (entre las que tienen producto a la venta) y los tipos menos publicados
    a_la_venta = [p for p in productos if p.get("available", True) and not p.get("hidden") and not p.get("draft")]
    con_stock = {linea_de(p) for p in a_la_venta}
    candidatas = [k for k in LINEAS if k in con_stock] or list(LINEAS)
    linea_pref = min(candidatas, key=lambda k: (lineas.get(k, 0), LINEAS.index(k)))
    tipos_venta = sorted({tipo_de(p) for p in a_la_venta if linea_de(p) != "otros"})
    tipos_pref = sorted(tipos_venta, key=lambda t: (tipos.get(t, 0), t))[:5]
    return {
        "fecha": hoy.isoformat(), "ventana_dias": VENTANA_DIAS, "publicaciones": len(pubs),
        "piezas_distintas": len(fechas), "repetidas_menos_14_dias": repetidas,
        "reparto_linea": lineas, "reparto_tipo": dict(sorted(tipos.items(), key=lambda kv: -kv[1])),
        "evitar": evitar,
        "preferir": {"linea": linea_pref, "linea_nombre": NOMBRES_LINEA[linea_pref], "tipos": tipos_pref},
    }



def lista_publicaciones(meta, dias=30):
    """Lista simple de lo publicado de verdad (una fila por red y turno) para los informes del CEO:
    {red, estado, post_id, publicado_en, piezas}. Solo cuenta lo que Instagram/Facebook/Threads devolvieron con id."""
    desde = (datetime.now(timezone.utc).date() - timedelta(days=dias)).isoformat()
    filas = []
    for e in meta.get("log", []):
        fecha = str(e.get("slot", ""))[:10]
        if fecha < desde:
            continue
        for red in ("instagram", "facebook", "threads"):
            pid = e.get(red)
            if pid:
                filas.append({"red": red, "estado": "publicado", "post_id": str(pid), "publicado_en": fecha,
                              "piezas": e.get("ids", [])})
    return {"actualizado": datetime.now(timezone.utc).isoformat(timespec="minutes"), "publicaciones": filas}


def main(hoy=None):
    hoy = hoy or datetime.now(timezone.utc).date()
    previo = load_json("redes_variedad.json", {})
    if previo.get("fecha") == hoy.isoformat():
        print("[variedad] ya calculado hoy.")
        return previo
    out = calcular(load_json("meta_publisher.json", {"log": []}),
                   load_json("products.json", {"products": []}).get("products", []), hoy)
    save_json("redes_variedad.json", out)
    save_json("publicaciones_redes.json", lista_publicaciones(load_json("meta_publisher.json", {"log": []})))
    print(f"[variedad] {out['publicaciones']} piezas en {VENTANA_DIAS} días · repetidas <14 d: "
          f"{len(out['repetidas_menos_14_dias'])} · evitar {len(out['evitar'])} · prefiere {out['preferir']['linea_nombre']}")
    return out


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # nunca rompe la vuelta diaria
        print(f"[variedad] aviso: {str(e)[:200]}")
