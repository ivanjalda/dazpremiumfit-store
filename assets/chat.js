/* DAZ Premium Fit · chat de atención al cliente (inglés / español).
   Responde al momento con la información real de las políticas de la tienda.
   Lo que no resuelve lo pasa a una persona del equipo por Telegram (bot de la tienda) o por correo. */
(function () {
  'use strict';
  if (window.__dpfChat) return; window.__dpfChat = 1;
  var BOT = 'https://t.me/DAZPremiumFitBot?start=ayuda', MAIL = 'info@dazpremiumfit.com';
  var A = {
    envio: {
      en: 'Shipping is FREE on every order. Each piece is made to order: production takes 2–7 business days and tracked delivery usually 5–15 business days, depending on the destination. We ship to the US, Canada, the UK, the EU and most other countries. Import taxes outside the US, if any, are paid by the buyer.',
      es: 'El envío es GRATIS en todos los pedidos. Cada pieza se fabrica bajo pedido: la confección tarda de 2 a 7 días laborables y la entrega con seguimiento normalmente de 5 a 15 días laborables según el destino. Enviamos a EE. UU., Canadá, Reino Unido, la UE y la mayoría de países. Los aranceles fuera de EE. UU., si los hay, los paga el comprador.',
      link: 'policies/shipping/'
    },
    pedido: {
      en: 'As soon as your order ships you get the tracking number by email. If more than 7 business days have passed since payment and you have no tracking, message us with your order reference and we will check it.',
      es: 'En cuanto tu pedido sale te llega el número de seguimiento por correo. Si han pasado más de 7 días laborables desde el pago y no lo tienes, escríbenos con la referencia de tu pedido y lo revisamos.'
    },
    tallas: {
      en: 'Every product page has its own size guide with real measurements. Pieces are made to order, so please check it before buying; between two sizes, choose the larger one. Tell us your height, weight and the product and we will help you.',
      es: 'Cada producto tiene su guía de tallas con medidas reales en su página. Se fabrica bajo pedido, así que revísala antes de comprar; si dudas entre dos tallas, elige la mayor. Dinos tu altura, peso y el producto y te ayudamos.'
    },
    devolucion: {
      en: 'Each piece is made to order, so we cannot accept returns for change of mind or wrong size. If it arrived damaged, defective or wrong, send us your order number and a photo within 30 days of delivery: free replacement or full refund, nothing to send back. EU customers keep their legal 14-day withdrawal right.',
      es: 'Cada pieza se fabrica solo para ti, por eso no aceptamos devoluciones por cambio de opinión o de talla. Si llegó dañada, defectuosa o equivocada, envíanos el número de pedido y una foto en los 30 días siguientes a la entrega: otra gratis o reembolso completo, sin devolver nada. En la UE conservas tu derecho legal de 14 días.',
      link: 'policies/returns/'
    },
    pago: {
      en: 'Payments are processed securely by Stripe (cards, Apple Pay, Google Pay and other methods shown at checkout). We never see or store your card details.',
      es: 'El pago lo procesa Stripe de forma segura (tarjetas, Apple Pay, Google Pay y otros métodos que verás al pagar). Nunca vemos ni guardamos los datos de tu tarjeta.'
    }
  };
  var KEYS = [
    ['devolucion', /devol|reembols|refund|return|cambi|exchange|defect|roto|broken|damag|dañad|equivoc|wrong/],
    ['pedido', /pedido|order|track|seguimiento|where is|dónde|donde|llega|arriv|status|estado/],
    ['tallas', /talla|size|medida|fit|guía|guide/],
    ['envio', /env[ií]o|ship|deliver|entreg|plazo|tarda|how long|arancel|customs|aduana/],
    ['pago', /pago|pay|tarjeta|card|stripe|apple|google pay/]
  ];
  var T = {
    en: { title: 'Need help?', sub: 'Answers in seconds · a real person if needed', ph: 'Type your question…', send: 'Send',
      q: [['envio', 'Shipping & delivery'], ['tallas', 'Sizes'], ['pedido', 'Where is my order?'], ['devolucion', 'Returns'], ['pago', 'Payment']],
      hi: 'Hi! 👋 How can we help you? Pick a topic or type your question.',
      human: 'Talk to a person', more: 'More info', none: 'I could not find a clear answer to that. A person from our team will help you:',
      tg: 'Chat on Telegram', mail: 'Email us', open: 'Help' },
    es: { title: '¿Te ayudamos?', sub: 'Respuestas al momento · una persona si hace falta', ph: 'Escribe tu pregunta…', send: 'Enviar',
      q: [['envio', 'Envíos y plazos'], ['tallas', 'Tallas'], ['pedido', '¿Dónde está mi pedido?'], ['devolucion', 'Devoluciones'], ['pago', 'Pago']],
      hi: '¡Hola! 👋 ¿En qué te ayudamos? Elige un tema o escribe tu pregunta.',
      human: 'Hablar con una persona', more: 'Más información', none: 'No encuentro una respuesta clara. Te atiende una persona del equipo:',
      tg: 'Chat por Telegram', mail: 'Escríbenos', open: 'Ayuda' }
  };
  function lang() { var l = (document.documentElement.lang || navigator.language || 'en').toLowerCase(); return l.indexOf('es') === 0 ? 'es' : 'en'; }
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  var css = '.dpfc-btn{position:fixed;right:18px;bottom:18px;z-index:9998;background:#c8a24a;color:#000;border:0;border-radius:999px;padding:13px 18px;font:600 14px/1 Inter,system-ui,sans-serif;letter-spacing:.04em;box-shadow:0 8px 24px rgba(0,0,0,.45);cursor:pointer}' +
    '.dpfc-box{position:fixed;right:18px;bottom:76px;z-index:9999;width:min(380px,calc(100vw - 24px));max-height:min(560px,calc(100vh - 100px));display:none;flex-direction:column;background:#0b0b0b;color:#eee;border:1px solid #2a2a2a;border-radius:14px;overflow:hidden;box-shadow:0 18px 48px rgba(0,0,0,.6);font:14px/1.5 Inter,system-ui,sans-serif}' +
    '.dpfc-box.on{display:flex}.dpfc-h{padding:14px 16px;background:#000;border-bottom:1px solid #222;display:flex;gap:10px;align-items:center}.dpfc-h img{width:34px;height:34px;border-radius:8px}' +
    '.dpfc-h b{display:block;font-size:15px}.dpfc-h small{color:#aaa}.dpfc-x{margin-left:auto;background:none;border:0;color:#aaa;font-size:20px;cursor:pointer}' +
    '.dpfc-log{padding:14px;overflow:auto;flex:1;display:flex;flex-direction:column;gap:10px}.dpfc-m{max-width:88%;padding:10px 12px;border-radius:12px;background:#1a1a1a}.dpfc-m.me{align-self:flex-end;background:#c8a24a;color:#000}' +
    '.dpfc-m a{color:#e8c66a}.dpfc-q{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 10px}.dpfc-q button,.dpfc-act a{background:#151515;border:1px solid #333;color:#ddd;border-radius:999px;padding:7px 11px;font-size:13px;cursor:pointer;text-decoration:none}' +
    '.dpfc-act{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.dpfc-f{display:flex;border-top:1px solid #222}.dpfc-f input{flex:1;background:#0b0b0b;border:0;color:#fff;padding:13px 14px;font-size:14px;outline:none}.dpfc-f button{background:#c8a24a;border:0;color:#000;font-weight:600;padding:0 16px;cursor:pointer}';

  function init() {
    var st = el('style'); st.textContent = css; document.head.appendChild(st);
    var btn = el('button', 'dpfc-btn'); btn.type = 'button'; btn.setAttribute('aria-haspopup', 'dialog');
    var box = el('div', 'dpfc-box'); box.setAttribute('role', 'dialog');
    var started = false, L = lang();
    function head() {
      var t = T[L];
      box.innerHTML = '<div class="dpfc-h"><img src="/assets/brand/logo-512.jpg" alt="DPF"><div><b>' + t.title + '</b><small>' + t.sub + '</small></div><button class="dpfc-x" aria-label="Close">×</button></div>' +
        '<div class="dpfc-log" aria-live="polite"></div><div class="dpfc-q"></div>' +
        '<form class="dpfc-f"><input maxlength="300" aria-label="' + t.ph + '" placeholder="' + t.ph + '"><button>' + t.send + '</button></form>';
      var q = box.querySelector('.dpfc-q');
      t.q.forEach(function (x) { var b = el('button', '', x[1]); b.type = 'button'; b.onclick = function () { say(x[1], true); answer(x[0]); }; q.appendChild(b); });
      var hb = el('button', '', t.human); hb.type = 'button'; hb.onclick = function () { say(t.human, true); human(t.none); }; q.appendChild(hb);
      box.querySelector('.dpfc-x').onclick = toggle;
      box.querySelector('form').onsubmit = function (e) {
        e.preventDefault(); var i = box.querySelector('input'), v = i.value.trim(); if (!v) return; i.value = '';
        say(v, true); var low = v.toLowerCase(), k = null;
        KEYS.some(function (x) { if (x[1].test(low)) { k = x[0]; return true; } return false; });
        if (/[ñ¿¡áéíóú]|\b(hola|pedido|talla|gracias|quiero)\b/.test(low)) L = 'es'; else if (/\b(the|my|i|want|how|where|what|size|order|shipping|refund|hello|hi)\b/.test(low)) L = 'en';
        k ? answer(k) : human(T[L].none);
      };
      say(t.hi);
    }
    function say(text, me) { var m = el('div', 'dpfc-m' + (me ? ' me' : ''), me ? esc(text) : text); var log = box.querySelector('.dpfc-log'); log.appendChild(m); log.scrollTop = log.scrollHeight; return m; }
    function actions(m) {
      var t = T[L], a = el('div', 'dpfc-act');
      a.innerHTML = '<a href="' + BOT + '" target="_blank" rel="noopener">' + t.tg + '</a><a href="mailto:' + MAIL + '">' + t.mail + '</a>';
      m.appendChild(a);
    }
    function answer(k) {
      var x = A[k], m = say(esc(x[L]));
      if (x.link) { var a = el('div', 'dpfc-act'); a.innerHTML = '<a href="/' + x.link + '">' + T[L].more + '</a>'; m.appendChild(a); }
      if (k === 'devolucion' || k === 'pedido') actions(m);
    }
    function human(text) { actions(say(esc(text))); }
    function toggle() {
      L = lang(); btn.textContent = '💬 ' + T[L].open;
      if (!started || box.dataset.l !== L) { head(); started = true; box.dataset.l = L; }
      box.classList.toggle('on');
      if (box.classList.contains('on')) { var i = box.querySelector('input'); if (i && window.innerWidth > 700) i.focus(); }
    }
    btn.textContent = '💬 ' + T[L].open; btn.onclick = toggle;
    document.body.appendChild(btn); document.body.appendChild(box);
    new MutationObserver(function () { var n = lang(); if (n !== L && !box.classList.contains('on')) { L = n; btn.textContent = '💬 ' + T[L].open; } })
      .observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
