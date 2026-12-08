"""Pruebas del motor de competencia con HTML y JSON simulados (sin red)."""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import competencia_diaria as cd  # noqa: E402
import dz_common  # noqa: E402

HOY = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)

PRODUCTOS = json.dumps({"products": [
    {"title": "Vital Seamless Tee", "product_type": "T-Shirts", "published_at": "2026-12-01T10:00:00Z",
     "variants": [{"price": "35.00"}, {"price": "38.00"}]},
    {"title": "Arrival Tank Top", "product_type": "", "published_at": "2025-01-01T10:00:00Z", "variants": [{"price": "25.00"}]},
    {"title": "Crest Tee", "product_type": "Tees", "published_at": "2026-12-05T10:00:00Z", "variants": [{"price": "45.00"}]},
    {"title": "Power Leggings", "product_type": "Leggings", "published_at": "2025-03-01T00:00:00Z", "variants": [{"price": "60.00"}]},
    {"title": "Flex Hoodie", "product_type": "Hoodies", "published_at": "2025-03-01T00:00:00Z", "variants": [{"price": "70.00"}]},
    {"title": "Run Shorts", "product_type": "Shorts", "published_at": "2025-03-01T00:00:00Z", "variants": [{"price": "30.00"}]},
    {"title": "Sports Bra", "product_type": "", "published_at": "2025-03-01T00:00:00Z", "variants": [{"price": "40.00"}]},
    {"title": "Gift card", "product_type": "Gift", "variants": [{"price": "50.00"}]},
]})

PORTADA = """<html><head><title>New Arrivals | Training Gear</title><style>.x{}</style></head><body>
<div class="bar">Free shipping on orders over $75</div><h1>Black Friday: up to 40% off</h1>
<h2>Seamless Collection</h2><script>var a="free shipping $5"</script></body></html>"""


def red(portada=PORTADA, productos=PRODUCTOS):
    def fetch(url, timeout):
        if "products.json" in url:
            return productos
        return portada
    return fetch


def preparar(tmp_path, monkeypatch, config=None):
    """Datos en carpeta temporal para no tocar los reales."""
    datos = tmp_path / "data"
    datos.mkdir()
    monkeypatch.setattr(dz_common, "DATA", str(datos))
    cfg = {"competencia": {"fuentes": [{"id": "a", "nombre": "MarcaA", "portada": "https://a.example/",
                                         "productos_json": "https://a.example/products.json?limit=250"}],
                           "dpf_envio_gratis_minimo_usd": 0, "alerta_precio_pct": 30}}
    cfg["competencia"].update(config or {})
    (datos / "config.json").write_text(json.dumps(cfg))
    prods = [{"name_en": f"Immortal Tee {i}", "name_es": "Camiseta", "price_usd": 21.99, "available": True} for i in range(3)]
    prods.append({"name_en": "Hidden Tee", "price_usd": 1.0, "available": False})
    (datos / "products.json").write_text(json.dumps({"products": prods}))
    (datos / "web_tuning.json").write_text(json.dumps({"date": "x", "topbar": {"text_es": "viejo", "text_en": "old"}}))
    monkeypatch.delenv("COMPETENCIA_YA", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    return datos


def test_precios_products_json_shopify():
    r = cd.analizar_products_json(PRODUCTOS, HOY)
    cam = r["precios"]["camisetas"]
    assert cam == {"n": 3, "min": 25.0, "max": 45.0, "mediana": 35.0}  # usa el precio "desde" de cada producto
    assert r["precios"]["leggings"]["mediana"] == 60.0
    assert r["precios"]["sudaderas"]["mediana"] == 70.0
    assert r["precios"]["shorts"]["mediana"] == 30.0
    assert r["precios"]["sujetadores"]["mediana"] == 40.0
    assert r["nuevos"] == 2 and r["productos_leidos"] == 8
    assert "Vital" not in json.dumps(r)  # nunca guarda nombres de producto


def test_json_roto_no_rompe():
    assert cd.analizar_products_json("<html>no es json</html>", HOY) is None


def test_umbral_envio_gratis():
    p = cd.analizar_portada(PORTADA)
    assert p["envio_gratis"] == {"anunciado": True, "umbral_usd": 75}  # ignora el "$5" del script
    assert p["promos"]["descuento_max_pct"] == 40 and "viernes_negro" in p["promos"]["tipos"]
    assert p["palabras"].get("new") and "collection" in p["palabras"]
    assert cd.umbral_envio_gratis("Free shipping on all orders")["umbral_usd"] == 0
    assert cd.umbral_envio_gratis("Orders over $99 ship free")["umbral_usd"] == 99
    assert cd.umbral_envio_gratis("Nothing here")["anunciado"] is False


def test_clasificacion_igual_para_dpf():
    assert cd.clasificar("Tough Bitch Sports Bra Gold") == "sujetadores"
    assert cd.clasificar("Leggings Yoga Tough Bitch") == "leggings"
    assert cd.clasificar("Immortal Warrior Tee · Gold") == "camisetas"
    assert cd.clasificar("Sudadera corta mujer") == "sudaderas"
    assert cd.clasificar("Zapatillas Tiger") is None


def test_aplica_mejora_y_una_vez_al_dia(tmp_path, monkeypatch):
    datos = preparar(tmp_path, monkeypatch)
    assert cd.main(fetch=red(), hoy=HOY) == 0
    est = json.loads((datos / "competencia.json").read_text())
    assert est["fecha"] == "2026-12-08" and est["fuentes_respondieron"] == ["a"]
    assert est["mejoras"][0]["prueba"]["umbral_envio_gratis_usd"] == 75
    tun = json.loads((datos / "web_tuning.json").read_text())
    assert "sin mínimo" in tun["topbar"]["text_es"] and "$75" in tun["topbar"]["text_en"]
    assert est["mejoras"][0]["antes"] == {"text_es": "viejo", "text_en": "old"}  # reversible
    assert len(est["historico"]) == 1

    # segunda pasada el mismo día: no hace nada aunque haya red
    antes = (datos / "competencia.json").read_text()
    llamadas = []
    cd.main(fetch=lambda u, t: llamadas.append(u), hoy=HOY)
    assert not llamadas and (datos / "competencia.json").read_text() == antes


def test_no_toca_precios_y_deja_observacion(tmp_path, monkeypatch):
    datos = preparar(tmp_path, monkeypatch)
    huella = lambda f: hashlib.sha1((datos / f).read_bytes()).hexdigest()
    prods, cfg_antes = huella("products.json"), json.loads((datos / "config.json").read_text())
    cd.main(fetch=red(), hoy=HOY)
    assert huella("products.json") == prods  # precios intactos
    cfg = json.loads((datos / "config.json").read_text())
    assert cfg == cfg_antes
    est = json.loads((datos / "competencia.json").read_text())
    assert est["tabla_comparativa"]["camisetas"]["dpf_vs_competencia_pct"] < -30
    assert any("Camisetas" in x and "no se ha cambiado ningún precio" in x for x in est["para_el_dueno"])
    assert est["tabla_comparativa"]["camisetas"]["dpf"]["n"] == 3  # el producto no disponible no cuenta


def test_sin_red_no_rompe(tmp_path, monkeypatch):
    datos = preparar(tmp_path, monkeypatch)
    tun_antes = (datos / "web_tuning.json").read_text()
    assert cd.main(fetch=lambda u, t: None, hoy=HOY) == 0
    assert not (datos / "competencia.json").exists()  # no marca el día: reintenta en la siguiente hora
    assert (datos / "web_tuning.json").read_text() == tun_antes

    def explota(u, t):
        raise RuntimeError("boom")
    assert cd.main(fetch=explota, hoy=HOY) == 0


def test_no_repite_la_misma_mejora(tmp_path, monkeypatch):
    datos = preparar(tmp_path, monkeypatch)
    cd.main(fetch=red(), hoy=HOY)
    manana = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    cd.main(fetch=red(), hoy=manana)
    est = json.loads((datos / "competencia.json").read_text())
    assert len(est["mejoras"]) == 1 and len(est["historico"]) == 2
