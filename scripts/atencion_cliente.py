#!/usr/bin/env python3
"""ATENCIÓN AL CLIENTE de DAZ Premium Fit (inglés y español), por el mismo bot de Telegram de la tienda.

- Un cliente escribe al bot (desde el chat de la web: t.me/DAZPremiumFitBot?start=ayuda).
- El bot le contesta al momento con la información REAL de la tienda (envíos, plazos, tallas, devoluciones,
  estado del pedido, pagos). Los datos salen de las políticas publicadas en la web: nada inventado.
- Todo lo que no sabe resolver (y TODO lo que sea reembolso, devolución, cambio o queja) se pasa al dueño
  por Telegram. El dueño contesta respondiendo a ese mensaje y el bot se lo hace llegar al cliente.
- Reembolsos y devoluciones NUNCA se ejecutan aquí: solo se avisan al dueño.
- No se guarda ningún dato del cliente en el repositorio (es público): el número de chat va solo dentro
  del propio mensaje de Telegram que recibe el dueño.
"""
import json
import os
import re

EMAIL = "info@dazpremiumfit.com"
SITE = "https://dazpremiumfit.com"
MARCA = "💬 Cliente"

# Respuestas basadas en policies/shipping, policies/returns y la ficha de cada producto.
FAQ = {
    "envio": {
        "en": "🚚 Shipping is FREE on every order (the price you see is the final price). Every piece is made to order: "
              "production takes 2–7 business days and tracked delivery usually 5–15 business days, depending on the "
              "destination. We ship to the US, Canada, the UK, the EU and most other countries. Import taxes outside the "
              f"US, if any, are paid by the buyer. More: {SITE}/policies/shipping/",
        "es": "🚚 El envío es GRATIS en todos los pedidos (el precio que ves es el final). Cada pieza se fabrica bajo pedido: "
              "la confección tarda de 2 a 7 días laborables y la entrega con seguimiento normalmente de 5 a 15 días "
              "laborables según el destino. Enviamos a EE. UU., Canadá, Reino Unido, la Unión Europea y la mayoría de "
              "países. Los aranceles fuera de EE. UU., si los hay, los paga el comprador. Más: "
              f"{SITE}/policies/shipping/",
    },
    "pedido": {
        "en": "📦 As soon as your order ships you receive the tracking number by email. If it has been more than 7 "
              "business days since you paid and you have no tracking yet, reply here with your order reference (it "
              "starts with “cs_” or appears in your Stripe receipt) and the team will check it for you.",
        "es": "📦 En cuanto tu pedido sale, te llega el número de seguimiento por correo. Si han pasado más de 7 días "
              "laborables desde el pago y aún no lo tienes, contesta aquí con la referencia de tu pedido (empieza por "
              "«cs_» o aparece en tu recibo de Stripe) y el equipo lo revisa.",
    },
    "tallas": {
        "en": "📏 Each product page has its own size guide with real measurements. Pieces are made to order, so please "
              "check it before buying; if you are between two sizes, we recommend the larger one. Tell us your height, "
              "weight and the product and we will help you choose.",
        "es": "📏 Cada producto tiene su guía de tallas con medidas reales en su página. Se fabrica bajo pedido, así que "
              "revísala antes de comprar; si dudas entre dos tallas, te recomendamos la mayor. Dinos tu altura, peso y "
              "el producto y te ayudamos a elegir.",
    },
    "devolucion": {
        "en": "↩️ Every piece is made to order for you, so we cannot accept returns for change of mind or wrong size. "
              "If your item arrived damaged, defective or wrong, send us your order number and a photo within 30 days "
              "of delivery: you get a free replacement or a full refund, without sending anything back. EU customers "
              f"keep their legal 14-day withdrawal right. More: {SITE}/policies/returns/",
        "es": "↩️ Cada pieza se fabrica solo para ti, por eso no aceptamos devoluciones por cambio de opinión o de talla. "
              "Si llegó dañada, defectuosa o equivocada, envíanos el número de pedido y una foto en los 30 días "
              "siguientes a la entrega: te mandamos otra gratis o te devolvemos todo el dinero, sin devolver nada. En la "
              f"UE conservas tu derecho legal de 14 días. Más: {SITE}/policies/returns/",
    },
    "pago": {
        "en": "💳 Payment is processed securely by Stripe (cards, Apple Pay, Google Pay and other local methods shown at "
              "checkout). We never see or store your card details.",
        "es": "💳 El pago lo procesa Stripe de forma segura (tarjetas, Apple Pay, Google Pay y otros métodos que verás al "
              "pagar). Nunca vemos ni guardamos los datos de tu tarjeta.",
    },
    "contacto": {
        "en": f"✉️ You can also write to {EMAIL}. We answer within 24–48 hours, Monday to Friday.",
        "es": f"✉️ También puedes escribirnos a {EMAIL}. Respondemos en 24–48 horas, de lunes a viernes.",
    },
}

CLAVES = [
    ("devolucion", r"devol|reembols|refund|return|cambi|exchange|defect|roto|broken|damag|dañad|equivoc|wrong item|queja|complain"),
    ("pedido", r"pedido|order|track|seguimiento|where is|dónde está|donde esta|llega|arriv|status|estado"),
    ("tallas", r"talla|size|medida|fit|guía|guide|xl|\bxs\b|\bs\b|\bm\b|\bl\b"),
    ("envio", r"env[ií]o|shipping|ship|deliver|entreg|plazo|cuánto tarda|cuanto tarda|how long|arancel|customs|aduana"),
    ("pago", r"pago|pay|tarjeta|card|stripe|paypal|apple pay|google pay"),
    ("contacto", r"contact|email|correo|tel[eé]fono|phone|hablar|human|persona|agent"),
]
SIEMPRE_AL_DUENO = {"devolucion"}  # reembolsos/devoluciones: se avisan siempre, nunca se ejecutan


def idioma(text, lang_code=""):
    t = (text or "").lower()
    if re.search(r"[ñ¿¡áéíóú]|\b(hola|pedido|talla|envío|envio|cuánto|gracias|quiero|dónde|donde)\b", t):
        return "es"
    if re.search(r"\b(hello|hi|order|size|shipping|thanks|where|how|want)\b", t):
        return "en"
    return "es" if (lang_code or "").lower().startswith("es") else "en"


def temas(text):
    t = (text or "").lower()
    return [k for k, rx in CLAVES if re.search(rx, t)]


def bienvenida(lang):
    if lang == "es":
        return ("👋 ¡Hola! Soy el asistente de DAZ Premium Fit. Pregúntame por envíos, plazos, tallas, devoluciones, "
                "pagos o el estado de tu pedido. Si hace falta, te atiende una persona del equipo aquí mismo.")
    return ("👋 Hi! I'm the DAZ Premium Fit assistant. Ask me about shipping, delivery times, sizes, returns, payments "
            "or your order status. If needed, a person from the team will answer you right here.")


def club(lang):
    """Alta en el Club DPF desde la web (t.me/DAZPremiumFitBot?start=club): código real del club."""
    code, pct = "", 10
    try:
        cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "config.json"), encoding="utf-8"))
        cc = next((x for x in cfg.get("coupons", []) if x.get("for") == "subscribers" and x.get("created")), None)
        if cc:
            code, pct = cc.get("code", ""), cc.get("percent_off", 10)
    except Exception:
        pass
    if lang == "es":
        base = "🎉 ¡Bienvenido al Club DPF! Aquí te avisamos antes que a nadie de lanzamientos y ofertas."
        return base + (f"\n\nTu código: {code} → {pct} % en tu primer pedido en dazpremiumfit.com (escríbelo al pagar)." if code else "")
    base = "🎉 Welcome to the DPF Club! You'll hear about new drops and offers here before anyone else."
    return base + (f"\n\nYour code: {code} → {pct}% off your first order at dazpremiumfit.com (enter it at checkout)." if code else "")


def responder(text, lang_code=""):
    """Devuelve (respuesta_para_el_cliente, pasar_al_dueño: bool)."""
    lang = idioma(text, lang_code)
    t = (text or "").strip()
    if t.lower().startswith("/start club"):
        return club(lang), False
    if t.lower().startswith("/start"):
        return bienvenida(lang), False
    found = temas(t)
    if not found:
        msg = ("🙌 Gracias. He pasado tu mensaje al equipo y te contestamos aquí mismo lo antes posible."
               if lang == "es" else
               "🙌 Thanks. I've passed your message to the team and we'll reply right here as soon as possible.")
        return msg, True
    partes = [FAQ[k][lang] for k in found[:2]]
    al_dueno = any(k in SIEMPRE_AL_DUENO for k in found) or "pedido" in found and re.search(r"cs_|\d{5,}", t)
    if al_dueno:
        partes.append("👤 He avisado al equipo y te contestan aquí mismo." if lang == "es"
                      else "👤 I've notified the team and they will reply right here.")
    return "\n\n".join(partes), bool(al_dueno)


def aviso_dueno(chat_id, nombre, text, motivo):
    return (f"{MARCA} (ID {chat_id}) · {nombre or 'sin nombre'}\n{motivo}\n\n«{(text or '')[:1500]}»\n\n"
            "↩️ Responde a ESTE mensaje y tu respuesta le llega al cliente. "
            "(Reembolsos y devoluciones: solo se apuntan, nada se paga solo.)")


def destino_de_respuesta(reply_text):
    """Si el dueño responde a un aviso de cliente, devuelve el chat del cliente."""
    m = re.match(rf"^{re.escape(MARCA)} \(ID (-?\d+)\)", reply_text or "")
    return m.group(1) if m else None
