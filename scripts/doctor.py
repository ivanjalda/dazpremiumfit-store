#!/usr/bin/env python3
"""
Motor de mantenimiento ("el médico de la tienda"). Se ejecuta cada hora, al final de todo.

Revisa la tienda entera, ARREGLA SOLO lo que se puede arreglar y te avisa por Telegram
solo cuando encuentra algo (como mucho un resumen cada 6 horas si todo está bien).

Revisa:
  1. Que el vigilante haya funcionado. Si falló, lo vuelve a lanzar y te manda el motivo exacto.
  2. La lista de la web (index.json): productos sin foto, sin precio, repetidos o sin ficha → fuera.
  3. Los menús (catalog.json): menús vacíos, secciones sin productos o sin apartados → se rehacen.
  4. Reglas de la marca (DPF: solo suplementos de wish4).
  5. Botones de pago: productos visibles sin enlace de pago.
  6. Catálogos para Google, Pinterest, Bing y Meta: que existan y no estén vacíos.
  7. La web en vivo: que abra la portada, la lista, el programa de la tienda y una muestra de fotos.
Solo usa Python estándar (gratis).
"""

import json
import re
import os
import sys
import traceback
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import DATA, NOW, ROOT, load_json, notify, save_json  # noqa: E402

FIXES, PROBLEMS = [], []
SUPP_OK = {"productifi-advanced-whey-protein-chocolate", "productifi-wish4-2562",
           "productifi-wish4-2563", "productifi-wish4-2564"}


def log(msg):
    print(f"[médico] {msg}", flush=True)


def url_ok(url, timeout=20):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 store-doctor"}, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 400
    except Exception:
        return False


def store_kind(cfg):
    site = (cfg.get("site_url") or cfg.get("domain") or "").lower()
    return "dpf" if "dazpremiumfit" in site or os.path.exists(os.path.join(ROOT, "scripts", "dpf_settings.py")) else "dazmond"


def check_vigilante():
    """El vigilante va con 'continue-on-error': si falla nadie se entera. Aquí se comprueba y se repite."""
    st = load_json("vigilante.json", {})
    try:
        import vigilante
        vigilante.main()
        log("vigilante revisado y aplicado")
    except SystemExit:
        pass
    except Exception:
        tb = traceback.format_exc()[-700:]
        PROBLEMS.append("El vigilante falla. Motivo técnico:\n" + tb)
    return st


def check_index(kind):
    idx = load_json("index.json", {"products": []})
    items_dir = os.path.join(DATA, "items")
    keep, seen, removed = [], set(), 0
    for x in idx.get("products", []):
        pid = x.get("id")
        why = None
        if not pid or pid in seen:
            why = "repetido"
        elif not x.get("img"):
            why = "sin foto"
        elif not (x.get("price_usd") or 0) > 0:
            why = "sin precio"
        elif os.path.isdir(items_dir) and not os.path.exists(os.path.join(items_dir, f"{pid}.json")):
            why = "sin ficha"
        elif kind == "dpf" and pid.startswith("productifi-") and pid not in SUPP_OK and not pid.startswith("productifi-wish4-"):
            why = "suplemento no autorizado"
        if why:
            removed += 1
            continue
        seen.add(pid)
        keep.append(x)
    if removed:
        idx["products"] = keep
        save_json("index.json", idx)
        FIXES.append(f"quitados de la web {removed} productos rotos (sin foto, sin precio, repetidos o sin ficha)")
    if len(keep) < 10:
        PROBLEMS.append(f"La web solo muestra {len(keep)} productos: revisa el motor de la tienda.")
    return keep


def check_menus(products):
    cat = load_json("catalog.json", {"menus": []})
    count = {}
    for x in products:
        for c in x.get("categories") or []:
            count[c] = count.get(c, 0) + 1
            top = c.split("/")[0]
            count[top] = count.get(top, 0) + 1
            if top.startswith("calzado-"):
                count["calzado"] = count.get("calzado", 0) + 1
    changed, menus = False, []
    for m in cat.get("menus", []):
        if m.get("page") or m.get("direct") or m.get("id") in ("identidad", "decor"):
            menus.append(m)  # 'decor' (accesorios y suplementos) lo monta la propia web con sus apartados
            continue
        groups = []
        for g in m.get("groups") or []:
            items = [i for i in g.get("items") or [] if count.get(f"{g.get('id')}/{i.get('id')}")]
            if len(items) != len(g.get("items") or []):
                changed = True
            if items:
                groups.append(dict(g, items=items))
        if not groups:
            changed = True
            continue
        menus.append(dict(m, groups=groups))
    if changed:
        cat["menus"] = menus
        save_json("catalog.json", cat)
        FIXES.append("menús rehechos: fuera las secciones vacías (así ningún menú se abre sin productos)")


def check_payments(products, kind):
    if not os.environ.get("STRIPE_SECRET_KEY"):
        return
    full = {p["id"]: p for p in load_json("products.json", {"products": []}).get("products", [])}
    missing = [x["id"] for x in products if not (full.get(x["id"]) or {}).get("stripe_payment_link")
               and not (full.get(x["id"]) or {}).get("manual_payment_link")]
    if len(missing) > max(5, len(products) // 10):
        PROBLEMS.append(f"{len(missing)} productos visibles todavía sin botón de pago (el motor los va creando por tandas).")


def check_feeds():
    fdir = os.path.join(ROOT, "feeds")
    if not os.path.isdir(fdir):
        PROBLEMS.append("No existen los catálogos para Google/Pinterest/Bing/Meta.")
        return
    small = [f for f in os.listdir(fdir) if f.endswith(".xml") and os.path.getsize(os.path.join(fdir, f)) < 2000]
    if small:
        PROBLEMS.append("Catálogos casi vacíos: " + ", ".join(small[:5]))


def check_live(cfg, products):
    site = "https://" + (cfg.get("domain") or cfg.get("site_url") or "").replace("https://", "").replace("http://", "").strip("/")
    if site == "https://":
        return
    bad = [u for u in ("/", "/data/index.json", "/data/catalog.json", "/assets/app.js", "/assets/style.css")
           if not url_ok(site + u)]
    if bad:
        PROBLEMS.append(f"La web en vivo no abre: {', '.join(bad)} ({site})")
    # muestra de fotos, rotando cada hora
    if products:
        start = (NOW.hour * 7) % len(products)
        sample = (products[start:] + products[:start])[:12]
        broken = []
        for x in sample:
            img = x.get("img") or ""
            u = img if img.startswith("http") else f"{site}/{img.lstrip('/')}"
            if img and not url_ok(u):
                broken.append(x["id"])
        if broken:
            PROBLEMS.append(f"Fotos que no cargan en la web: {len(broken)} de 12 revisadas (el vigilante las sustituye o las oculta).")



# ---------- Guardián de los motores: si un motor falla o no ha trabajado, se relanza solo ----------
GH_API = "https://api.github.com"


def _gh(path, data=None, method=None, raw=False):
    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        return None
    req = urllib.request.Request(f"{GH_API}/repos/{repo}{path}",
                                 data=json.dumps(data).encode() if data is not None else None,
                                 method=method or ("POST" if data is not None else "GET"),
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "dpf-medico"})
    with urllib.request.urlopen(req, timeout=40) as r:
        body = r.read()
    if raw:
        return body.decode("utf-8", "replace")
    return json.loads(body or b"{}")


def _last_error(run_id):
    """Las líneas exactas del fallo (para el aviso por Telegram)."""
    try:
        jobs = _gh(f"/actions/runs/{run_id}/jobs").get("jobs", [])
        for j in jobs:
            if j.get("conclusion") == "failure":
                step = next((s["name"] for s in j.get("steps", []) if s.get("conclusion") == "failure"), "")
                txt = _gh(f"/actions/jobs/{j['id']}/logs", raw=True) or ""
                lines = [ln.split("Z ", 1)[-1] for ln in txt.splitlines()
                         if re.search(r"Error|Traceback|Exception|exit code", ln)]
                return step, " | ".join(lines[-3:])[:400]
    except Exception as e:
        return "", f"(sin detalle: {str(e)[:80]})"
    return "", ""


# motor → (archivo, horas máximas sin un trabajo bueno, hora UTC de su vuelta diaria o None)
# GitHub retrasa o se salta a veces las vueltas programadas: un motor diario que a las 3 h de su hora
# no ha trabajado hoy se lanza solo (antes esperaba 26 h y se perdía el día entero).
ENGINES = {"Tienda cada hora": ("tienda-cada-hora.yml", 3, None),
           "Motor diario (contenido de redes, tendencias, retirada)": ("motor-diario.yml", 26, 5),
           "Director (informa a YARVIS)": ("director-yarvis.yml", 5, None),
           "Publicación en redes con veto": ("publicar-redes.yml", 3, None),
           "Bot de Telegram (clientes y botones)": ("bot-telegram.yml", 2, None)}


def _late_daily(last_ok_h, hour_utc):
    """True si hoy ya pasaron 3 h desde la hora del motor diario y no ha trabajado bien desde entonces."""
    slot = NOW.replace(hour=hour_utc, minute=17, second=0, microsecond=0)
    if NOW < slot + timedelta(hours=3):
        return False
    return last_ok_h > (NOW - slot).total_seconds() / 3600


def guard_engines():
    if not os.environ.get("GITHUB_TOKEN"):
        return
    st = load_json("guardian.json", {"rerun": [], "dispatch": {}})
    for name, (wf, max_h, daily) in ENGINES.items():
        try:
            runs = _gh(f"/actions/workflows/{wf}/runs?per_page=6").get("workflow_runs", [])
        except Exception as e:
            log(f"guardián: no pude mirar {wf}: {str(e)[:80]}")
            continue
        if any(r.get("status") in ("queued", "in_progress", "waiting", "pending") for r in runs):
            continue  # ya está trabajando
        ok = [r for r in runs if r.get("conclusion") == "success"]
        last_ok_h = 9999
        if ok:
            t = datetime.strptime(ok[0]["updated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            last_ok_h = (NOW - t).total_seconds() / 3600
        last = runs[0] if runs else None
        if last and last.get("conclusion") == "failure" and last["id"] not in st["rerun"]:
            step, err = _last_error(last["id"])
            try:
                _gh(f"/actions/runs/{last['id']}/rerun-failed-jobs", {})
                st["rerun"] = (st["rerun"] + [last["id"]])[-100:]
                FIXES.append(f"{name} falló en «{step or 'un paso'}»: relanzado solo. Motivo: {err or 'sin detalle'}")
            except Exception as e:
                PROBLEMS.append(f"{name} falló en «{step}»: {err} (relanzar: {str(e)[:80]})")
            continue
        if last_ok_h > max_h or (daily is not None and _late_daily(last_ok_h, daily)):
            hour_key = NOW.strftime("%Y-%m-%d %H")
            if st["dispatch"].get(wf) != hour_key:
                try:
                    _gh(f"/actions/workflows/{wf}/dispatches", {"ref": "main"})
                    st["dispatch"][wf] = hour_key
                    FIXES.append(f"{name} llevaba {int(last_ok_h) if last_ok_h < 9999 else 'mucho'} h sin trabajar bien: lanzado ahora.")
                except Exception as e:
                    PROBLEMS.append(f"{name} sin trabajar {int(last_ok_h)} h (lanzar: {str(e)[:80]})")
    save_json("guardian.json", st)


def main():
    cfg = load_json("config.json", {})
    kind = store_kind(cfg)
    check_vigilante()
    products = check_index(kind)
    check_menus(products)
    check_payments(products, kind)
    check_feeds()
    check_live(cfg, products)
    try:
        guard_engines()
    except Exception as e:
        log(f"guardián: {str(e)[:120]}")

    st = load_json("medico.json", {"last_ok": "", "history": []})
    name = "DAZ Premium Fit" if kind == "dpf" else "DAZMOND"
    st["history"] = (st.get("history") or [])[-200:] + [{"t": NOW.strftime("%Y-%m-%d %H:%M"),
                                                          "fixes": len(FIXES), "problems": len(PROBLEMS)}]
    if FIXES or PROBLEMS:
        msg = f"🩺 Médico de {name}\n"
        if FIXES:
            msg += "\n✅ Arreglado solo:\n" + "\n".join("• " + f for f in FIXES)
        if PROBLEMS:
            msg += "\n\n⚠️ Revisado y en marcha:\n" + "\n".join("• " + p for p in PROBLEMS)
        notify(msg)
    elif NOW.strftime("%Y-%m-%d %H")[:13] != st.get("last_ok", "")[:13] and NOW.hour % 6 == 0:
        notify(f"🩺 Médico de {name}: todo correcto ({len(products)} productos en la web).")
        st["last_ok"] = NOW.strftime("%Y-%m-%d %H")
    save_json("medico.json", st)
    log(f"{len(FIXES)} arreglos · {len(PROBLEMS)} avisos · {len(products)} productos en la web")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        notify("🩺 El médico de la tienda tuvo un fallo:\n" + traceback.format_exc()[-600:])
        sys.exit(0)
