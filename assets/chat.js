/* DAZ Premium Fit · «Coach DPF», el asistente propio de la marca (inglés / español).
   Todo funciona en el navegador y sin servidor de pago:
   - responde con la información REAL de las políticas (envío, plazos con fecha, tallas, devoluciones, pago, pedido);
   - «Ayúdame a elegir»: 3 preguntas cortas y 3-4 productos reales del catálogo (data/index.json) con foto, precio y enlace;
   - en una ficha de prenda, «¿Qué talla me pido?» lleva al recomendador de talla que ya existe en la página;
   - «Cómo empezar»: Club DPF gratis y suscripción de suplementos si la ficha la tiene;
   - lo que no sabe, lo dice y lo pasa a una persona (Telegram o correo) con la pregunta ya preparada.
   IA opcional: solo si data/config.json trae asistente.ia_url (endpoint propio). Sin URL, todo va con reglas. */
(function () {
  'use strict';
  if (window.__dpfChat) return; window.__dpfChat = 1;

  var BOT = 'https://t.me/DAZPremiumFitBot?start=ayuda', BOT_CLUB = 'https://t.me/DAZPremiumFitBot?start=club', MAIL = 'info@dazpremiumfit.com';
  var SUPP_OK = { 'productifi-advanced-whey-protein-chocolate': 1, 'productifi-wish4-2562': 1, 'productifi-wish4-2563': 1, 'productifi-wish4-2564': 1 };

  /* ---------- Raíz del sitio (funciona igual en /, /p/x/, /shop/x/, /es/x/) ---------- */
  var ME = document.currentScript, ROOT = '/';
  try { if (ME && ME.src) ROOT = new URL('../', ME.src).href; else ROOT = new URL(window.DZ_BASE || '/', location.href).href; } catch (e) { ROOT = '/'; }

  /* ---------- Respuestas fijas (políticas reales de la web) ---------- */
  var A = {
    envio: {
      en: 'Shipping is FREE on every order, and the price you see is the final price. Each piece is made to order: production takes 2–7 business days, then tracked delivery takes usually 5–15 business days depending on the destination. We ship to the US, Canada, the UK, the EU and most other countries. Import taxes outside the US, if any, are paid by the buyer.',
      es: 'El envío es GRATIS en todos los pedidos y el precio que ves es el final. Cada pieza se fabrica bajo pedido: la confección tarda de 2 a 7 días laborables y la entrega con seguimiento, normalmente de 5 a 15 días laborables según el destino. Enviamos a EE. UU., Canadá, Reino Unido, la UE y la mayoría de países. Los aranceles fuera de EE. UU., si los hay, los paga el comprador.',
      link: 'policies/shipping/'
    },
    pedido: {
      en: 'As soon as your order ships you get the tracking number by email. If more than 7 business days have passed since payment and you have no tracking, message us with your order reference and we will check it.',
      es: 'En cuanto tu pedido sale te llega el número de seguimiento por correo. Si han pasado más de 7 días laborables desde el pago y no lo tienes, escríbenos con la referencia de tu pedido y lo revisamos.'
    },
    tallas: {
      en: 'Each product page has its own size guide with real measurements. Pieces are made to order, so check it before buying; between two sizes, choose the larger one.',
      es: 'Cada producto tiene su guía de tallas con medidas reales en su página. Se fabrica bajo pedido, así que revísala antes de comprar; si dudas entre dos tallas, elige la mayor.'
    },
    devolucion: {
      en: 'Every piece is made to order just for you, so we cannot accept returns for change of mind or wrong size. If it arrives damaged, defective or wrong, email us your order number and a photo within 30 days of delivery: free replacement or full refund, your choice, and you do not send anything back. Refunds go to the original payment method in 5–10 business days after approval. EU customers keep their legal 14-day withdrawal right.',
      es: 'Cada pieza se fabrica solo para ti, por eso no aceptamos devoluciones por cambio de opinión o de talla. Si llega dañada, defectuosa o equivocada, escríbenos con el número de pedido y una foto en los 30 días siguientes a la entrega: otra gratis o reembolso completo, como prefieras, y no devuelves nada. Los reembolsos van al mismo medio de pago en 5–10 días laborables tras la aprobación. En la UE conservas tu derecho legal de 14 días.',
      link: 'policies/returns/'
    },
    pago: {
      en: 'Payments are processed securely by Stripe (cards, Apple Pay, Google Pay and other methods shown at checkout). We never see or store your card details.',
      es: 'El pago lo procesa Stripe de forma segura (tarjetas, Apple Pay, Google Pay y otros métodos que verás al pagar). Nunca vemos ni guardamos los datos de tu tarjeta.'
    },
    contacto: {
      en: 'You can write to ' + MAIL + ' or message our Telegram bot. We answer within 24–48 hours, Monday to Friday.',
      es: 'Puedes escribir a ' + MAIL + ' o hablar con nuestro bot de Telegram. Respondemos en 24–48 horas, de lunes a viernes.'
    }
  };

  var T = {
    en: {
      title: 'Coach DPF', sub: 'Your DPF training partner', ph: 'Ask Coach DPF…', send: 'Send', open: 'Coach DPF', close: 'Close',
      hi: 'Hey, I\'m Coach DPF. Short answers, real info, zero fluff. What do you need?',
      hiProd: 'You\'re looking at <b>{n}</b>. Want me to help with the size or the delivery date?',
      chips: { elegir: 'Help me choose', talla: 'Which size should I get?', envio: 'Shipping & delivery date', devolucion: 'Returns', pago: 'Payment', pedido: 'My order', empezar: 'How to start', humano: 'Talk to a person' },
      eta: 'Order today and you would get it between <b>{a}</b> and <b>{b}</b> (estimate: 2–7 business days to make it + 5–15 business days of tracked shipping).',
      more: 'More info',
      who: 'Who is it for?', men: 'Men', women: 'Women', anyone: 'Either / a gift',
      what: 'What are you looking for?', cat: { tee: 'T-shirt / top', legg: 'Leggings / tights', hood: 'Hoodie / jacket', shoes: 'Sneakers', supp: 'Supplements', gift: 'A gift' },
      budget: 'What budget feels right?', b1: 'Up to {x}', b2: '{x} to {y}', b3: 'Over {y}', b4: 'Any budget',
      results: 'Good picks for you. Tap one to see photos, sizes and the size calculator:', resultsNear: 'Nothing fits that exact budget, so these are the closest real options:', resultsNone: 'I do not see anything available for that right now. Let me pass you to the team, or try another option.',
      again: 'Start over', seeAll: 'See all of them',
      sizeGo: 'Done. I took you to the size calculator on this page: type your height and weight and it gives you your size.',
      sizeNoCalc: 'This product does not use a size calculator (or it is still loading). Check the size list and the size guide on its page.',
      sizeNoProd: 'Open any garment and I will take you straight to its size calculator. Meanwhile: every product page has a size guide with real measurements, and between two sizes choose the larger one.',
      sizeOpen: 'Open the product',
      clubTitle: 'Two easy ways to start:',
      club: '<b>1 · DPF Club (free).</b> Sign up with your email and you get early access to drops{off}.',
      clubOff: ' plus {n}% off your first order', clubJoin: 'Join the Club', clubTg: 'Get it on Telegram',
      subs: '<b>2 · Supplement subscription.</b> Some supplement pages have a "Subscribe & save" box: monthly delivery, cancel anytime.',
      subHere: 'Go to the subscription', subSee: 'See supplements',
      none: 'I do not know that one, and I will not guess. A person from the team will help you:',
      tg: 'Chat on Telegram', mail: 'Email us', copy: 'Copy my question', copied: 'Copied. Paste it in the chat.',
      mailSubject: 'Question from the DPF website', mailBody: 'Hi DPF team,\n\nMy question: {q}\n\nPage: {u}\n',
      ia: 'Free-text answers use AI and only the store information. If it sounds off, ask a person.', iaWait: 'Thinking…',
      thanks: 'Anytime. Keep training.', free: 'Free'
    },
    es: {
      title: 'Coach DPF', sub: 'Tu compañero de entreno DPF', ph: 'Pregunta a Coach DPF…', send: 'Enviar', open: 'Coach DPF', close: 'Cerrar',
      hi: 'Hola, soy Coach DPF. Respuestas cortas, información real y sin rodeos. ¿Qué necesitas?',
      hiProd: 'Estás viendo <b>{n}</b>. ¿Te ayudo con la talla o con la fecha de entrega?',
      chips: { elegir: 'Ayúdame a elegir', talla: '¿Qué talla me pido?', envio: 'Envío y fecha de entrega', devolucion: 'Devoluciones', pago: 'Pago', pedido: 'Mi pedido', empezar: 'Cómo empezar', humano: 'Hablar con una persona' },
      eta: 'Si pides hoy, lo recibirías entre el <b>{a}</b> y el <b>{b}</b> (estimado: 2–7 días laborables de confección + 5–15 días laborables de envío con seguimiento).',
      more: 'Más información',
      who: '¿Para quién es?', men: 'Hombre', women: 'Mujer', anyone: 'Da igual / regalo',
      what: '¿Qué buscas?', cat: { tee: 'Camiseta / top', legg: 'Leggings / mallas', hood: 'Sudadera / chaqueta', shoes: 'Zapatillas', supp: 'Suplementos', gift: 'Un regalo' },
      budget: '¿Qué presupuesto te encaja?', b1: 'Hasta {x}', b2: 'De {x} a {y}', b3: 'Más de {y}', b4: 'Cualquiera',
      results: 'Buenas opciones para ti. Toca una para ver fotos, tallas y la calculadora de talla:', resultsNear: 'Nada encaja justo con ese presupuesto, así que estas son las opciones reales más cercanas:', resultsNone: 'Ahora mismo no veo nada disponible para eso. Te paso con el equipo o prueba otra opción.',
      again: 'Empezar de nuevo', seeAll: 'Ver todos',
      sizeGo: 'Hecho. Te he llevado a la calculadora de talla de esta página: escribe tu altura y tu peso y te da tu talla.',
      sizeNoCalc: 'Este producto no usa calculadora de talla (o aún está cargando). Mira la lista de tallas y la guía en su página.',
      sizeNoProd: 'Abre cualquier prenda y te llevo directo a su calculadora de talla. Mientras tanto: cada producto tiene guía de tallas con medidas reales y, entre dos tallas, elige la mayor.',
      sizeOpen: 'Abrir el producto',
      clubTitle: 'Dos formas fáciles de empezar:',
      club: '<b>1 · Club DPF (gratis).</b> Date de alta con tu correo y tienes acceso anticipado a lanzamientos{off}.',
      clubOff: ' y un {n} % en tu primer pedido', clubJoin: 'Unirme al Club', clubTg: 'Recíbelo en Telegram',
      subs: '<b>2 · Suscripción de suplementos.</b> Algunas fichas de suplementos tienen un cuadro «Suscríbete y ahorra»: entrega mensual y cancelas cuando quieras.',
      subHere: 'Ir a la suscripción', subSee: 'Ver suplementos',
      none: 'Eso no lo sé y no voy a inventarlo. Te atiende una persona del equipo:',
      tg: 'Chat por Telegram', mail: 'Escríbenos', copy: 'Copiar mi pregunta', copied: 'Copiada. Pégala en el chat.',
      mailSubject: 'Pregunta desde la web de DPF', mailBody: 'Hola equipo DPF,\n\nMi pregunta: {q}\n\nPágina: {u}\n',
      ia: 'Las respuestas libres usan IA y solo la información de la tienda. Si algo no cuadra, pregunta a una persona.', iaWait: 'Pensando…',
      thanks: 'Para eso estoy. A entrenar.', free: 'Gratis'
    }
  };

  /* ---------- Utilidades ---------- */
  function $(s, r) { return (r || document).querySelector(s); }
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function lsGet(k) { try { var v = localStorage.getItem(k); return v ? JSON.parse(v) : null; } catch (e) { return null; } }
  function lang() {
    var l = '';
    if ($('#langBtn')) l = document.documentElement.lang;
    else if (/^\/es\//.test(location.pathname)) l = 'es';
    else l = lsGet('dz_lang') || document.documentElement.lang || navigator.language || 'en';
    return String(l).toLowerCase().indexOf('es') === 0 ? 'es' : 'en';
  }
  var ST = { cfg: null, prods: null, loading: null };
  function getJSON(u) { return fetch(u, { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function load() {
    if (ST.loading) return ST.loading;
    ST.loading = Promise.all([getJSON(ROOT + 'data/config.json'), getJSON(ROOT + 'data/index.json')]).then(function (r) {
      ST.cfg = r[0] || {};
      var ps = ((r[1] && r[1].products) || []).slice().sort(function (a, b) { return (a.rank || 999) - (b.rank || 999); });
      var seenImg = {}, seenCg = {}, out = [];
      ps.forEach(function (p) {   // mismas reglas que la tienda: sin repetidos, sin lo que no es de la marca, un color por diseño
        if (/^productifi-/.test(p.id) && !SUPP_OK[p.id]) return;
        if (p.available === false || !(p.price_usd > 0)) return;
        var im = String(imgsOf(p)[0] || '').split('?')[0];
        if (im) { if (seenImg[im]) return; seenImg[im] = 1; }
        var k = p.cg || p.id; if (seenCg[k]) return; seenCg[k] = 1;
        out.push(p);
      });
      ST.prods = out; ST.all = ps;
      return ST;
    });
    return ST.loading;
  }
  function abs(u) { return (!u || /^(https?:|data:)/.test(u)) ? u : ROOT + u; }
  function imgsOf(p) { return (p.display_images || p.images || (p.img ? [p.img] : [])).map(abs); }
  function plink(p) { return p.page ? ROOT + 'p/' + p.id + '/' : ROOT + '#/p/' + p.id; }
  function isSupp(p) { return /^productifi-/.test(p.id || ''); }
  function cur() {
    var b = $('#curBtn'); if (b) return /EUR/.test(b.textContent) ? 'EUR' : 'USD';
    var c = lsGet('dz_cur'); if (c === 'EUR' || c === 'USD') return c;
    return 'USD';
  }
  function rate() { return cur() === 'EUR' ? ((ST.cfg && ST.cfg.fx && ST.cfg.fx.EUR) || 0.92) : 1; }
  function money(usd) {
    try { return new Intl.NumberFormat(cur() === 'USD' ? 'en-US' : (L === 'es' ? 'es-ES' : 'en-IE'), { style: 'currency', currency: cur(), minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(Math.round(usd * rate() * 100) / 100); }
    catch (e) { return '$' + usd; }
  }
  function priceNow(p) { return p.offer && p.offer.price_usd ? p.offer.price_usd : p.price_usd; }
  function usHolidays(y) {  /* festivos federales de EE. UU. (sin reparto), regla de «observado»; igual que scripts/calendario_campanas.py */
    var k = function (d) { return d.getFullYear() + '-' + d.getMonth() + '-' + d.getDate(); };
    var obs = function (m, day) { var d = new Date(y, m, day), w = d.getDay(); if (w === 6) d.setDate(day - 1); if (w === 0) d.setDate(day + 1); return d; };
    var nth = function (m, wd, n) { var d; if (n > 0) { d = new Date(y, m, 1); while (d.getDay() !== wd) d.setDate(d.getDate() + 1); d.setDate(d.getDate() + 7 * (n - 1)); } else { d = new Date(y, m + 1, 0); while (d.getDay() !== wd) d.setDate(d.getDate() - 1); } return d; };
    return [obs(0, 1), nth(0, 1, 3), nth(1, 1, 3), nth(4, 1, -1), obs(5, 19), obs(6, 4), nth(8, 1, 1), nth(9, 1, 2), obs(10, 11), nth(10, 4, 4), obs(11, 25)].map(k);
  }
  function addBizDays(d, n) { var x = new Date(d), hol = {}; [x.getFullYear(), x.getFullYear() + 1].forEach(function (y) { usHolidays(y).forEach(function (h) { hol[h] = 1; }); }); while (n > 0) { x.setDate(x.getDate() + 1); var w = x.getDay(); if (w && w < 6 && !hol[x.getFullYear() + '-' + x.getMonth() + '-' + x.getDate()]) n--; } return x; }
  function etaDates() {   // misma fórmula que etaText() de app.js: hoy + 7 y + 22 días laborables
    var f = function (d) { return d.toLocaleDateString(L === 'es' ? 'es-ES' : 'en-US', { month: 'short', day: 'numeric' }); }, now = new Date();
    return [f(addBizDays(now, 7)), f(addBizDays(now, 22))];
  }
  function currentProductId() {
    if (window.DZ_PRODUCT) return window.DZ_PRODUCT;
    var m = /^#\/p\/([^/#?]+)/.exec(location.hash); return m ? decodeURIComponent(m[1]) : null;
  }
  function currentProduct() { var id = currentProductId(); if (!id || !ST.all) return null; for (var i = 0; i < ST.all.length; i++) if (ST.all[i].id === id) return ST.all[i]; return null; }
  function clubCoupon() { var c = ((ST.cfg && ST.cfg.coupons) || []).filter(function (x) { return x.for === 'subscribers' && x.created; })[0]; return c || null; }

  var L = lang();

  /* ---------- Estilos (variables de la casa: --gold, --line2, --pearl…) ---------- */
  var css = [
    '.dpfc-btn{position:fixed;right:max(14px,env(safe-area-inset-right));bottom:max(14px,env(safe-area-inset-bottom));z-index:9998;display:inline-flex;align-items:center;gap:9px;min-height:48px;padding:0 20px 0 16px;background:var(--gold,#C5A059);color:#fff;border:1px solid rgba(255,255,255,.35);border-radius:999px;font:500 11px/1 var(--sans,Inter,system-ui,sans-serif);letter-spacing:.24em;text-transform:uppercase;box-shadow:0 10px 30px rgba(0,0,0,.55);cursor:pointer;transition:opacity .25s,transform .25s,background .25s}',
    '.dpfc-btn:hover{background:#fff;color:#000}.dpfc-btn svg{width:18px;height:18px;flex:none}',
    '.dpfc-btn:focus-visible,.dpfc-box button:focus-visible,.dpfc-box a:focus-visible,.dpfc-box input:focus-visible{outline:2px solid var(--ivory,#F5F1E8);outline-offset:2px}',
    '.dpfc-btn.hide{opacity:0;pointer-events:none;transform:translateY(8px)}',
    '.dpfc-box{position:fixed;right:max(14px,env(safe-area-inset-right));bottom:calc(max(14px,env(safe-area-inset-bottom)) + 60px);z-index:9999;width:min(400px,calc(100vw - 28px));height:min(620px,calc(100vh - 110px));height:min(620px,calc(100dvh - 110px));display:none;flex-direction:column;background:var(--bg,#000);color:var(--ivory,#F5F1E8);border:1px solid var(--line2,rgba(197,160,89,.5));overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.7);font:300 14px/1.55 var(--sans,Inter,system-ui,sans-serif)}',
    '.dpfc-box.on{display:flex;animation:dpfc-in .3s cubic-bezier(.2,.7,.1,1)}@keyframes dpfc-in{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}',
    '@media (prefers-reduced-motion:reduce){.dpfc-box.on{animation:none}.dpfc-btn{transition:none}}',
    '.dpfc-h{display:flex;align-items:center;gap:12px;padding:14px 16px;background:var(--card,#0A0A0A);border-bottom:1px solid var(--line,rgba(197,160,89,.18))}',
    '.dpfc-h img{width:36px;height:36px;object-fit:cover;border:1px solid var(--line2,rgba(197,160,89,.5))}',
    '.dpfc-h b{display:block;font:400 19px/1.1 var(--serif,Georgia,serif);letter-spacing:.14em;text-transform:uppercase;color:var(--gold,#C5A059)}',
    '.dpfc-h small{color:var(--pearl,#A0A0A0);font-size:11px;letter-spacing:.08em}',
    '.dpfc-x{margin-left:auto;width:40px;height:40px;background:none;border:0;color:var(--gold2,#fff);font-size:18px;cursor:pointer}',
    '.dpfc-log{flex:1;min-height:0;overflow-y:auto;overflow-x:hidden;padding:16px 14px 8px;display:flex;flex-direction:column;gap:10px;overscroll-behavior:contain}',
    '.dpfc-m{max-width:92%;padding:10px 13px;background:var(--card2,#111);border:1px solid var(--line,rgba(197,160,89,.18));overflow-wrap:anywhere}',
    '.dpfc-m.me{align-self:flex-end;background:var(--gold,#C5A059);border-color:var(--gold,#C5A059);color:#fff;font-weight:500}',
    '.dpfc-m b{font-weight:500;color:var(--gold2,#D4AF37)}.dpfc-m.me b{color:#fff}.dpfc-m a{color:var(--gold2,#D4AF37)}',
    '.dpfc-note{font-size:11.5px;color:var(--pearl,#A0A0A0);margin-top:6px}',
    '.dpfc-opts,.dpfc-act{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}',
    '.dpfc-opts button,.dpfc-act a,.dpfc-act button,.dpfc-chips button{min-height:36px;background:transparent;border:1px solid var(--line2,rgba(197,160,89,.5));color:var(--gold2,#fff);padding:6px 12px;font:500 12px/1.2 var(--sans,Inter,system-ui,sans-serif);letter-spacing:.06em;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}',
    '.dpfc-opts button:hover,.dpfc-act a:hover,.dpfc-act button:hover,.dpfc-chips button:hover{background:var(--gold,#C5A059);color:#fff}',
    '.dpfc-act .pri{background:var(--gold,#C5A059);color:#fff}',
    '.dpfc-ps{display:flex;flex-direction:column;gap:8px;margin-top:10px}',
    '.dpfc-p{display:grid;grid-template-columns:64px 1fr;gap:12px;align-items:center;padding:6px;border:1px solid var(--line,rgba(197,160,89,.18));background:var(--bg,#000);color:var(--ivory,#F5F1E8)!important;text-decoration:none}',
    '.dpfc-p:hover{border-color:var(--gold,#C5A059)}.dpfc-p img{width:64px;height:76px;object-fit:cover;background:var(--card2,#111);display:block}',
    '.dpfc-p b{display:block;font-weight:400;color:var(--ivory,#F5F1E8);font-size:13px;line-height:1.3}.dpfc-p span span{color:var(--gold2,#fff);font-size:14px;font-weight:500}.dpfc-p s{color:var(--pearl,#A0A0A0);margin-left:6px;font-size:11px}',
    '.dpfc-chips{display:flex;flex-wrap:wrap;gap:6px;padding:6px 14px 10px}',
    '.dpfc-f{display:flex;border-top:1px solid var(--line2,rgba(197,160,89,.5));background:var(--card,#0A0A0A)}',
    '.dpfc-f input{flex:1;min-width:0;background:transparent;border:0;color:var(--ivory,#F5F1E8);padding:14px;font:300 16px/1.2 var(--sans,Inter,system-ui,sans-serif);outline:none}',
    '.dpfc-f input::placeholder{color:var(--pearl,#A0A0A0)}',
    '.dpfc-f button{background:var(--gold,#C5A059);border:0;color:#fff;padding:0 18px;font:500 11px/1 var(--sans,Inter,system-ui,sans-serif);letter-spacing:.24em;text-transform:uppercase;cursor:pointer;min-width:72px}',
    '@media (max-width:560px){.dpfc-btn{padding:0;width:52px;height:52px;justify-content:center;border-radius:50%}.dpfc-btn span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}.dpfc-btn svg{width:22px;height:22px}',
    '.dpfc-box{right:8px;left:8px;bottom:8px;width:auto;height:min(78vh,640px);height:min(78dvh,640px)}.dpfc-btn.open{opacity:0;pointer-events:none}}'
  ].join('');

  var ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/><path d="M8.5 10h7"/></svg>';

  /* ---------- Intenciones por palabras clave ---------- */
  var KEYS = [
    ['devolucion', /devol|reembols|refund|return|cambi[oa]r? |exchange|defect|roto|broken|damag|dañad|equivoc|wrong (item|size)/],
    ['eta', /how long|cu[aá]nto tarda|cu[aá]nto tard|when.*(arrive|get it|receive|deliver)|cu[aá]ndo (llega|lo recib|recib)|fecha|delivery (time|date)|plazo|arrive by|llegar[aá]/],
    ['pedido', /pedido|my order|track|seguimiento|where is|d[oó]nde est|status|estado de/],
    ['talla', /talla|\bsize|sizing|medida|\bfit\b|guía de|guide|which size|what size/],
    ['envio', /env[ií]o|shipping|ship |deliver|entreg|arancel|customs|aduana|tax/],
    ['pago', /pago|\bpay|tarjeta|card|stripe|apple|google pay|paypal/],
    ['empezar', /club|descuento|discount|cup[oó]n|coupon|c[oó]digo|promo|10 ?%|suscrib|subscri|newsletter|empezar|start|get started|c[oó]mo empiezo|how do i start/],
    ['elegir', /ayuda.*(elegir|escoger)|help me (choose|pick|find)|recomi|recommend|suggest|sugier|what should i|qu[eé] me (compro|pongo|recomiendas)|busco|looking for|regalo|gift|quiero (una|un|unas|unos)|i want (a|an|some)|i need (a|an|some)|necesito (una|un|unas|unos)/],
    ['humano', /persona|human|agent|agente|hablar con|talk to|someone|alguien|telegram|tel[eé]fono|phone|contact|email|correo/],
    ['gracias', /^(gracias|thanks|thank you|thx|genial|perfecto|ok|vale)\b/]
  ];
  function intent(low) { for (var i = 0; i < KEYS.length; i++) if (KEYS[i][1].test(low)) return KEYS[i][0]; return null; }
  function needs(low) {   // saca del texto libre para quién y qué, para saltarse preguntas
    var n = {};
    if (/\b(mujer|mujeres|chica|femenin|women|woman|womens|female|girl|her|she|novia|girlfriend|mi madre|wife|esposa)\b/.test(low)) n.who = 'w';
    else if (/\b(hombre|hombres|chico|masculin|men|man|mens|male|guy|him|he|novio|boyfriend|marido|husband)\b/.test(low)) n.who = 'm';
    if (/legging|mallas|tights|shorts? de compresi/.test(low)) n.what = 'legg';
    else if (/sudadera|hoodie|chaqueta|jacket|chandal|chándal|sweat/.test(low)) n.what = 'hood';
    else if (/zapatill|sneaker|shoe|calzado/.test(low)) n.what = 'shoes';
    else if (/suplement|supplement|prote[ií]n|protein|creatin|whey|electrol/.test(low)) n.what = 'supp';
    else if (/camiseta|t-?shirt|\btee\b|\btop\b|tank|tirantes|blusa/.test(low)) n.what = 'tee';
    else if (/regalo|gift/.test(low)) n.what = 'gift';
    return n;
  }

  /* ---------- Selección de productos reales ---------- */
  function pick(who, what, budget) {
    var rt = rate(), res = (ST.prods || []).filter(function (p) {
      var c = (p.categories || [])[0] || '', g = /^mujer|^calzado-mujer/.test(c) ? 'w' : /^hombre|^calzado-hombre/.test(c) ? 'm' : 'x';
      if (isSupp(p)) return what === 'supp' || (what === 'gift' && who === 'x');
      if (what === 'supp') return false;
      if (who !== 'x' && g !== who && !(g === 'x' && what === 'gift')) return false;
      if (what === 'tee') return /camiseta|top|blusa|tank|polo/.test(c) && !/pantalon/.test(c);
      if (what === 'legg') return /leggings|mallas/.test(c);
      if (what === 'hood') return /sudadera|chandal|chaqueta|abrigo/.test(c);
      if (what === 'shoes') return /^calzado/.test(c);
      if (what === 'gift') return true;
      return true;
    });
    var inB = function (p) { var v = priceNow(p) * rt; return !budget || (budget[0] <= v && v <= budget[1]); };
    var ok = res.filter(inB);
    if (ok.length) return { list: ok.slice(0, 4), near: false };
    if (!res.length || !budget) return { list: [], near: false };
    var mid = isFinite(budget[1]) ? (budget[0] + budget[1]) / 2 : budget[0] * 1.3;
    res.sort(function (a, b) { return Math.abs(priceNow(a) * rt - mid) - Math.abs(priceNow(b) * rt - mid); });
    return { list: res.slice(0, 3), near: true };
  }
  function budgetBands() {
    var s = cur() === 'EUR' ? '€' : '$', x = 30, y = 60, f = function (n) { return cur() === 'EUR' ? n + ' €' : '$' + n; };
    return [[[0, x], 'b1'], [[x, y], 'b2'], [[y, Infinity], 'b3'], [null, 'b4']].map(function (b) { return { r: b[0], k: b[1], x: f(x), y: f(y), s: s }; });
  }

  /* ---------- Montaje ---------- */
  function init() {
    var st = el('style'); st.textContent = css; document.head.appendChild(st);
    var btn = el('button', 'dpfc-btn'); btn.type = 'button'; btn.setAttribute('aria-haspopup', 'dialog'); btn.setAttribute('aria-expanded', 'false');
    var box = el('div', 'dpfc-box'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-labelledby', 'dpfcT');
    var started = false, flow = {}, lastQ = '', hist = [];
    var logEl, chipsEl, inputEl;

    function setBtn() { L = lang(); btn.innerHTML = ICON + '<span>' + T[L].open + '</span>'; btn.setAttribute('aria-label', T[L].open + (L === 'es' ? ' · asistente de DAZ Premium Fit' : ' · DAZ Premium Fit assistant')); }

    function build() {
      var t = T[L];
      box.innerHTML = '<div class="dpfc-h"><img src="' + ROOT + 'assets/brand/logo-512.jpg" alt="" width="36" height="36"><div><b id="dpfcT">' + t.title + '</b><small>' + t.sub + '</small></div><button type="button" class="dpfc-x" aria-label="' + t.close + '">✕</button></div>' +
        '<div class="dpfc-log" role="log" aria-live="polite"></div><div class="dpfc-chips" role="group"></div>' +
        '<form class="dpfc-f"><input maxlength="300" autocomplete="off" aria-label="' + esc(t.ph) + '" placeholder="' + esc(t.ph) + '"><button type="submit">' + t.send + '</button></form>';
      logEl = $('.dpfc-log', box); chipsEl = $('.dpfc-chips', box); inputEl = $('input', box);
      $('.dpfc-x', box).onclick = toggle;
      $('form', box).onsubmit = function (e) { e.preventDefault(); var v = inputEl.value.trim(); if (!v) return; inputEl.value = ''; free(v); };
      hist = []; flow = {};
      var p = currentProduct();
      say(p ? t.hiProd.replace('{n}', esc(p['name_' + L] || p.name_en)) : t.hi);
      chips();
    }
    function chips() {
      var t = T[L], c = t.chips, keys = ['elegir'];
      if (currentProductId()) keys.push('talla');
      keys = keys.concat(['envio', 'empezar', 'devolucion', 'pago', 'pedido', 'humano']);
      chipsEl.innerHTML = '';
      keys.forEach(function (k) { var b = el('button', '', esc(c[k])); b.type = 'button'; b.onclick = function () { say(esc(c[k]), true); route(k, c[k]); }; chipsEl.appendChild(b); });
    }
    function say(html, me) { var m = el('div', 'dpfc-m' + (me ? ' me' : ''), html); logEl.appendChild(m); logEl.scrollTop = logEl.scrollHeight; if (!me) hist.push({ role: 'assistant', content: m.textContent.slice(0, 400) }); else hist.push({ role: 'user', content: m.textContent.slice(0, 300) }); return m; }
    function addActs(m, items) {
      var a = el('div', 'dpfc-act');
      items.forEach(function (i) {
        var n;
        if (i.href) { n = el('a', i.cls || '', esc(i.t)); n.href = i.href; if (/^https?:/.test(i.href) && i.href.indexOf(location.origin) !== 0) { n.target = '_blank'; n.rel = 'noopener'; } }
        else { n = el('button', i.cls || '', esc(i.t)); n.type = 'button'; }
        if (i.on) n.addEventListener('click', i.on);
        a.appendChild(n);
      });
      m.appendChild(a); logEl.scrollTop = logEl.scrollHeight; return a;
    }
    function opts(m, items) {
      var o = el('div', 'dpfc-opts');
      items.forEach(function (i) { var b = el('button', '', esc(i[0])); b.type = 'button'; b.onclick = function () { o.querySelectorAll('button').forEach(function (x) { x.disabled = true; x.style.opacity = '.45'; }); say(esc(i[0]), true); i[1](); }; o.appendChild(b); });
      m.appendChild(o); logEl.scrollTop = logEl.scrollHeight;
    }
    function human(text) {
      var t = T[L], m = say(esc(text || t.none)), q = lastQ || '';
      var body = t.mailBody.replace('{q}', q || '…').replace('{u}', location.href);
      addActs(m, [
        { t: t.tg, href: BOT, cls: 'pri', on: function () { if (q) copy(q, m); } },
        { t: t.mail, href: 'mailto:' + MAIL + '?subject=' + encodeURIComponent(t.mailSubject) + '&body=' + encodeURIComponent(body) }
      ].concat(q ? [{ t: t.copy, on: function () { copy(q, m); } }] : []));
    }
    function copy(q, m) {
      try { navigator.clipboard.writeText(q).then(function () { note(m, T[L].copied); }, function () {}); } catch (e) {}
    }
    function note(m, txt) { if (m.querySelector('.dpfc-note')) return; m.appendChild(el('p', 'dpfc-note', esc(txt))); }

    /* ----- respuestas ----- */
    function answer(k) {
      var x = A[k], t = T[L], m = say(esc(x[L]));
      if (x.link) addActs(m, [{ t: t.more, href: ROOT + x.link }]);
      if (k === 'devolucion' || k === 'pedido') addActs(m, [{ t: t.tg, href: BOT }, { t: t.mail, href: 'mailto:' + MAIL }]);
      return m;
    }
    function eta() {
      var d = etaDates(), t = T[L], m = say(t.eta.replace('{a}', d[0]).replace('{b}', d[1]) + '<p class="dpfc-note">' + esc(A.envio[L].split('. ')[0] + '.') + '</p>');
      addActs(m, [{ t: t.more, href: ROOT + A.envio.link }]);
    }
    function sizeHelp() {
      var t = T[L], sg = document.getElementById('sg');
      if (currentProductId() && sg) {
        sg.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth', block: 'start' });
        var i = sg.querySelector('input'); if (i) setTimeout(function () { try { i.focus({ preventScroll: true }); } catch (e) {} }, 400);
        say(esc(t.sizeGo));
        toggle(false);
      } else if (currentProductId()) {
        answer('tallas'); say(esc(t.sizeNoCalc));
      } else {
        var m = say(esc(t.sizeNoProd));
        addActs(m, [{ t: t.cat.legg + ' · ' + t.cat.tee, on: function () { say(esc(T[L].chips.elegir), true); route('elegir'); } }]);
      }
    }
    function start() {
      var t = T[L], m = say('…');
      var cc = clubCoupon(), off = cc ? t.clubOff.replace('{n}', cc.percent_off || 10) : '';
      m.innerHTML = t.clubTitle + '<br><br>' + t.club.replace('{off}', off) + '<br><br>' + t.subs;
      var subBox = document.querySelector('.sub-box'), subBtn = document.getElementById('subBtn');
      var acts = [{ t: t.clubJoin, cls: 'pri', on: function () { goTo('#subscribe'); } }, { t: t.clubTg, href: BOT_CLUB }];
      if (subBtn && subBox) acts.push({ t: t.subHere, on: function () { goTo(subBox); } });
      acts.push({ t: t.subSee, href: ROOT + '#/c/suplementos' });
      addActs(m, acts);
    }
    function goTo(target) {
      var n = typeof target === 'string' ? $(target) : target;
      if (!n) { location.href = ROOT + '#subscribe'; return; }
      n.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth', block: 'center' });
      var i = n.querySelector && n.querySelector('input'); if (i) setTimeout(function () { try { i.focus({ preventScroll: true }); } catch (e) {} }, 400);
      toggle(false);
    }

    /* ----- «Ayúdame a elegir» ----- */
    function elegir(pre) {
      flow = { who: pre && pre.who || null, what: pre && pre.what || null };
      stepWho();
    }
    function stepWho() {
      var t = T[L];
      if (flow.what === 'supp') flow.who = flow.who || 'x';
      if (flow.who) return stepWhat();
      var m = say(esc(t.who));
      opts(m, [[t.men, function () { flow.who = 'm'; stepWhat(); }], [t.women, function () { flow.who = 'w'; stepWhat(); }], [t.anyone, function () { flow.who = 'x'; if (!flow.what) flow.what = 'gift'; stepWhat(); }]]);
    }
    function stepWhat() {
      var t = T[L];
      if (flow.what) return stepBudget();
      var m = say(esc(t.what)), c = t.cat, items = [];
      ['tee', 'legg', 'hood', 'shoes', 'supp', 'gift'].forEach(function (k) { items.push([c[k], function () { flow.what = k; if (k === 'supp') flow.who = 'x'; stepBudget(); }]); });
      opts(m, items);
    }
    function stepBudget() {
      var t = T[L]; if (flow.budgetDone) return results();
      var m = say(esc(t.budget)), items = [];
      budgetBands().forEach(function (b) { var label = t[b.k].replace('{x}', b.x).replace('{y}', b.y); items.push([label, function () { flow.budget = b.r; flow.budgetDone = 1; results(); }]); });
      opts(m, items);
    }
    function results() {
      var t = T[L], r = pick(flow.who || 'x', flow.what || 'gift', flow.budget);
      if (!r.list.length) { var m0 = say(esc(t.resultsNone)); addActs(m0, [{ t: t.again, on: function () { elegir(); } }, { t: t.chips.humano, on: function () { human(); } }]); return; }
      var m = say(esc(r.near ? t.resultsNear : t.results)), box2 = el('div', 'dpfc-ps');
      r.list.forEach(function (p) {
        var a = el('a', 'dpfc-p'); a.href = plink(p);
        var im = imgsOf(p)[0], nm = p['name_' + L] || p.name_en;
        a.innerHTML = '<img src="' + esc(im || '') + '" alt="" width="64" height="76" loading="lazy" decoding="async"><span><b>' + esc(nm) + '</b><span>' + esc(money(priceNow(p))) + (p.offer && p.offer.ref_price_usd ? '<s>' + esc(money(p.offer.ref_price_usd)) + '</s>' : '') + '</span></span>';
        box2.appendChild(a);
      });
      m.appendChild(box2);
      addActs(m, [{ t: t.again, on: function () { say(esc(t.again), true); elegir(); } }, { t: t.chips.humano, on: function () { human(); } }]);
    }

    /* ----- entrada de texto ----- */
    function route(k, label) {
      if (k === 'elegir') return elegir();
      if (k === 'talla') return sizeHelp();
      if (k === 'envio') { answer('envio'); return eta(); }
      if (k === 'eta') return eta();
      if (k === 'empezar') return start();
      if (k === 'humano') return human();
      if (k === 'gracias') return say(esc(T[L].thanks));
      if (A[k]) return answer(k);
    }
    function free(v) {
      lastQ = v; say(esc(v), true);
      var low = v.toLowerCase();
      if (/[ñ¿¡áéíóú]|\b(hola|pedido|talla|gracias|quiero|busco|necesito|regalo)\b/.test(low)) L = 'es'; else if (/\b(the|my|i|want|how|where|what|size|order|shipping|refund|hello|hi|need|looking)\b/.test(low)) L = 'en';
      var k = intent(low), n = needs(low);
      if (k === 'elegir' || (!k && (n.what || n.who))) {
        return elegir({ who: n.who || (n.what === 'supp' ? 'x' : null), what: n.what || null });
      }
      if (k === 'talla' && !currentProductId() && n.what) return elegir({ who: n.who, what: n.what });
      if (k) return route(k);
      ask(v);
    }
    function ask(v) {   // pregunta libre que ninguna regla resuelve: IA opcional o persona
      var t = T[L], url = ST.cfg && ST.cfg.asistente && ST.cfg.asistente.ia_url;
      if (!url) return human();
      var w = say(esc(t.iaWait)), ctl = window.AbortController ? new AbortController() : null, to = setTimeout(function () { if (ctl) ctl.abort(); }, 15000);
      var msgs = hist.slice(-6, -1).concat([{ role: 'user', content: v }]);
      fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: ctl ? ctl.signal : undefined,
        body: JSON.stringify({ system: iaSystem(v), messages: msgs, question: v, lang: L, page: location.pathname }) })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          clearTimeout(to);
          var txt = d && (d.answer || d.reply || d.response || (d.result && d.result.response) || (d.choices && d.choices[0] && d.choices[0].message && d.choices[0].message.content) || '');
          txt = String(txt || '').trim().slice(0, 900);
          w.remove(); hist.pop();
          if (!txt || /^(no lo s[eé]|i (do not|don't) know)/i.test(txt)) return human();
          var m = say(esc(txt).replace(/\n/g, '<br>')); m.appendChild(el('p', 'dpfc-note', esc(t.ia)));
          addActs(m, [{ t: t.chips.humano, on: function () { human(); } }]);
        }).catch(function () { clearTimeout(to); w.remove(); hist.pop(); human(); });
    }
    function iaSystem(q) {
      var words = (q || '').toLowerCase().split(/[^a-záéíóúñ0-9]+/).filter(function (x) { return x.length > 3; });
      var prods = (ST.prods || []).map(function (p) {
        var nm = p['name_' + L] || p.name_en, s = words.filter(function (w) { return nm.toLowerCase().indexOf(w) > -1; }).length;
        return { p: p, s: s };
      }).sort(function (a, b) { return b.s - a.s; }).slice(0, 12).map(function (x) { return '- ' + (x.p['name_' + L] || x.p.name_en) + ' · ' + money(priceNow(x.p)) + ' · ' + plink(x.p); });
      var pol = ['shipping', 'returns', 'pago', 'tallas', 'contacto'].map(function (k) { return (A[k === 'shipping' ? 'envio' : k === 'returns' ? 'devolucion' : k] || A[k])[L]; }).join('\n');
      return (L === 'es'
        ? 'Eres Coach DPF, el asistente de DAZ Premium Fit (ropa de gimnasio y suplementos). Tono: entrenador cercano, directo y motivador, frases cortas, sin exagerar. Responde SOLO con las políticas y los productos de abajo. Si la respuesta no está ahí, responde exactamente: "No lo sé". No inventes precios, plazos, descuentos ni políticas. No prometas nada que no esté escrito. Responde en español, máximo 4 frases.\n\nPOLÍTICAS:\n'
        : 'You are Coach DPF, the assistant of DAZ Premium Fit (gym apparel and supplements). Tone: close, direct, motivating coach, short sentences, no hype. Answer ONLY with the policies and products below. If the answer is not there, reply exactly: "I don\'t know". Never invent prices, delivery times, discounts or policies. Promise nothing that is not written. Answer in English, 4 sentences max.\n\nPOLICIES:\n') +
        pol + '\n\n' + (L === 'es' ? 'PRODUCTOS (reales):\n' : 'PRODUCTS (real):\n') + prods.join('\n') + '\n\nContact: ' + MAIL;
    }

    function toggle(force) {
      var open = typeof force === 'boolean' ? force : !box.classList.contains('on');
      if (open) {
        try { document.dispatchEvent(new CustomEvent('dz:chat')); } catch (e) {}  // aviso para la analítica propia (solo actúa con permiso)
        var nl = lang(); if (!started || nl !== L || box.dataset.l !== nl) { L = nl; setBtn(); build(); started = true; box.dataset.l = nl; }
        else chips();
        load().then(function () { if (box.dataset.p !== String(currentProductId())) { box.dataset.p = String(currentProductId()); chips(); } });
      }
      box.classList.toggle('on', open); btn.classList.toggle('open', open); btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) { if (innerWidth > 560) setTimeout(function () { if (inputEl) inputEl.focus(); }, 50); }
      else if (force === undefined || force === false) { try { btn.focus({ preventScroll: true }); } catch (e) {} }
    }
    btn.onclick = function () { toggle(); };
    box.addEventListener('keydown', function (e) { if (e.key === 'Escape') toggle(false); });
    setBtn(); document.body.appendChild(btn); document.body.appendChild(box);
    load();

    /* El botón no tapa nada: se aparta si hay aviso de cookies o si el botón de compra está a la vista en móvil */
    var buyEls = [];
    function watch() {
      var up = $('.consent'); btn.style.bottom = up ? (up.offsetHeight + 24) + 'px' : '';
      if (!up) box.style.bottom = ''; else if (innerWidth > 560) box.style.bottom = (up.offsetHeight + 84) + 'px';
    }
    var io = window.IntersectionObserver ? new IntersectionObserver(function (es) {
      es.forEach(function (e) { e.target.__dpfcSeen = e.isIntersecting; });
      btn.classList.toggle('hide', innerWidth <= 560 && !box.classList.contains('on') && buyEls.some(function (x) { return x.__dpfcSeen; }));
    }) : null;
    function scanBuy() {
      if (!io) return; var n = document.querySelectorAll('.pdp-info .btn-block, .pdp-info #addBtn, .pdp-info .btn-solid, .pdp-info a[href*="stripe.com"]');
      n.forEach(function (x) { if (buyEls.indexOf(x) < 0) { buyEls.push(x); io.observe(x); } });
    }
    new MutationObserver(function () { watch(); scanBuy(); }).observe(document.body, { childList: true, subtree: true });
    window.addEventListener('resize', watch); window.addEventListener('hashchange', function () { buyEls = []; btn.classList.remove('hide'); if (box.classList.contains('on')) { box.dataset.p = ''; load().then(chips); } });
    watch(); scanBuy();
    new MutationObserver(function () { var n = lang(); if (n !== L && !box.classList.contains('on')) { L = n; setBtn(); } })
      .observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
