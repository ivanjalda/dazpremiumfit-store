"""Prueba EN SECO del camino de un pedido: pago (Stripe) → taller → correo al cliente → aviso a Telegram.
No llama a ninguna web: Stripe, Printify, Brevo y Telegram se sustituyen por imitaciones."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import dz_common  # noqa: E402
import order_router as r  # noqa: E402

SESION = {"id": "cs_test_ABCDEFGHIJKLMNOPQRSTUV", "payment_status": "paid", "payment_intent": "pi_1", "status": "complete",
          "amount_total": 3990, "currency": "usd", "locale": "es", "metadata": {"dpf_id": "camiseta"},
          "custom_fields": [{"key": "talla", "dropdown": {"value": "M"}}],
          "customer_details": {"email": "cliente@example.com", "name": "Ana Prueba", "phone": "",
                               "address": {"line1": "Calle 1", "city": "Madrid", "postal_code": "28001", "country": "ES"}},
          "line_items": {"data": [{"quantity": 1}]}}
PRODUCTOS = {"products": [{"id": "camiseta", "name_es": "Camiseta", "name_en": "T-shirt", "supplier": "printify",
                           "supplier_product_id": "p1", "variant_map": {"M": 111}}]}


class Mundo:
    def __init__(self, tmp, fallo_marcar=False):
        self.meta, self.pedidos, self.correos, self.avisos = {}, [], [], []
        self.fallo_marcar = fallo_marcar
        dz_common.DATA = tmp
        os.environ.update({"STRIPE_SECRET_KEY": "sk_test", "PRINTIFY_TOKEN": "t", "PRINTIFY_SHOP_ID": "9", "BREVO_API_KEY": "k"})
        r.load_json = lambda n, d: PRODUCTOS if n == "products.json" else self._load(n, d)
        r.save_json = self._save
        self.files = {}
        r.stripe, r.printify, r.notify = self.stripe, self.printify, self.avisos.append
        dz_common.brevo = lambda path, body=None, method=None: self.correos.append(body) or {"messageId": "x"}

    def _load(self, n, d):
        return self.files.get(n, d)

    def _save(self, n, o):
        import copy
        self.files[n] = copy.deepcopy(o)

    def stripe(self, path, form=None):
        if path.startswith("/checkout/sessions?"):
            return {"data": [SESION], "has_more": False}
        if path.startswith("/checkout/sessions/"):
            return SESION
        if path.startswith("/payment_intents/"):
            if form:
                if self.fallo_marcar:
                    raise RuntimeError("HTTP 500: Stripe caído")
                self.meta.update({k[9:-1]: v for k, v in form.items()})
            return {"metadata": dict(self.meta)}
        if path.startswith("/invoices"):
            return {"data": []}
        return {}

    def printify(self, path, body=None):
        self.pedidos.append(path)
        return {"id": "ord1"}


def test_pedido_completo():
    with tempfile.TemporaryDirectory() as tmp:
        m = Mundo(tmp)
        r.main()
        assert m.pedidos == ["/shops/9/orders.json", "/shops/9/orders/ord1/send_to_production.json"]
        assert m.meta[r.FLAG] == "printify:ord1"
        assert len(m.correos) == 1 and m.correos[0]["to"][0]["email"] == "cliente@example.com"
        assert "Camiseta" in m.correos[0]["htmlContent"] and "Talla: M" in m.correos[0]["htmlContent"]
        assert any("NUEVA VENTA" in a for a in m.avisos)
        r.main()  # segunda hora: no repite nada
        assert len(m.pedidos) == 2 and len(m.correos) == 1


def test_no_duplica_si_stripe_falla_al_marcar():
    with tempfile.TemporaryDirectory() as tmp:
        m = Mundo(tmp, fallo_marcar=True)
        r.main()
        r.main()
        assert len(m.pedidos) == 2, "el taller solo debe recibir el pedido una vez"
        assert len(m.correos) == 1
        m.fallo_marcar = False
        r.main()
        assert m.meta[r.FLAG] == "printify:ord1" and len(m.pedidos) == 2


def test_correo_en_ingles_y_sin_llave():
    a = {"email": "x@example.com", "first": "Bob", "name": "Bob"}
    os.environ.pop("BREVO_API_KEY", None)
    assert r.correo_cliente(a, "Camiseta", "T-shirt", "L", 1, "cs_123456789012", "en", {}) == "sin-llave"
    os.environ["BREVO_API_KEY"] = "k"
    enviados = []
    dz_common.brevo = lambda path, body=None, method=None: enviados.append(body)
    assert r.correo_cliente(a, "Camiseta", "T-shirt", "L", 1, "cs_123456789012", "en", {}) == "enviado"
    assert "T-shirt" in enviados[0]["htmlContent"] and "received your order" in enviados[0]["subject"]
