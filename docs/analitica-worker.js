/**
 * DAZ Premium Fit · Recolector de analítica propia (Cloudflare Worker, plan gratuito).
 *
 * Qué hace: recibe eventos anónimos de la web (solo de visitantes que pulsaron «Aceptar» en el aviso de
 * cookies) y guarda CONTADORES por día y por producto. Devuelve un resumen JSON a quien tenga el token de lectura.
 *
 * Qué NO hace: no guarda IP, ni cookies, ni nombre, ni correo, ni nada personal. El id de sesión es un
 * texto al azar que la web crea al abrir la pestaña y borra al cerrarla; aquí solo sirve para contar
 * sesiones distintas del embudo y caduca a los 2 días.
 *
 * Configuración (todo en el panel de Cloudflare, sin código extra):
 *   - Un espacio KV enlazado al Worker con el nombre  DPF_KV
 *   - Un secreto  READ_TOKEN  (un texto largo al azar; el mismo que va en el secreto ANALITICA_TOKEN de GitHub)
 *   - Opcional: una variable  ORIGENES  con los sitios permitidos separados por comas
 *     (por defecto: https://dazpremiumfit.com y https://www.dazpremiumfit.com)
 *
 * Rutas:
 *   POST /e                         → guarda un evento  {e, t, id, s}
 *   GET  /resumen?dias=35           → resumen por día (cabecera  Authorization: Bearer <READ_TOKEN>)
 *
 * Límite honesto: KV no suma de forma atómica; si dos eventos llegan en el mismo instante puede perderse
 * alguno. Para tendencias y rankings es suficiente; no es contabilidad.
 */
const EVENTOS = ['view', 'buy', 'cart', 'chat', 'pay', 'nosize'];  // nosize = pulsó comprar/añadir sin elegir talla (solo cuenta el intento)
const TIPOS = ['home', 'cat', 'p', 'x'];
// Pasos del embudo por sesión: visita → ficha → añadir → pagar
const PASO_DE = { view: 'visita', buy: 'ficha', cart: 'cart', pay: 'pay' };
const BIT = { visita: 1, ficha: 2, cart: 4, pay: 8 };
const TTL_DIA = 60 * 60 * 24 * 45;   // los contadores diarios se borran solos a los 45 días
const TTL_SESION = 60 * 60 * 24 * 2; // las sesiones, a los 2 días

function origenes(env) {
  return String(env.ORIGENES || 'https://dazpremiumfit.com,https://www.dazpremiumfit.com').split(',').map(s => s.trim()).filter(Boolean);
}
function cors(req, env) {
  const o = req.headers.get('Origin') || '';
  const ok = origenes(env).includes(o);
  return { ok, headers: ok ? { 'Access-Control-Allow-Origin': o, 'Vary': 'Origin', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type' } : {} };
}
const hoy = () => new Date().toISOString().slice(0, 10);
const limpio = (s, n) => String(s || '').replace(/[^A-Za-z0-9/_.-]/g, '').slice(0, n);
const suma = (obj, k, n = 1) => { obj[k] = (obj[k] || 0) + n; };

async function guardar(env, ev) {
  const dia = hoy();
  const clave = 'd:' + dia;
  const reg = JSON.parse((await env.DPF_KV.get(clave)) || '{"ev":{},"ses":{}}');
  const e = ev.e;
  if (e === 'view') {
    reg.ev.view = reg.ev.view || {};
    if (ev.t === 'home') suma(reg.ev.view, 'home');
    else if (ev.t === 'cat' || ev.t === 'p') { reg.ev.view[ev.t] = reg.ev.view[ev.t] || {}; suma(reg.ev.view[ev.t], ev.id || '?'); }
  } else if (e === 'chat') {
    suma(reg.ev, 'chat');
  } else {
    reg.ev[e] = reg.ev[e] || {};
    suma(reg.ev[e], ev.id || '?');
  }
  // Embudo por sesión distinta: cada paso se cuenta una sola vez por sesión
  const paso = PASO_DE[e] || null;
  if (paso && ev.s) {
    const ks = 's:' + dia + ':' + limpio(ev.s, 40);
    let mask = parseInt((await env.DPF_KV.get(ks)) || '0', 10);
    const pasos = e === 'view' ? ['visita'].concat(ev.t === 'p' ? ['ficha'] : []) : [paso];
    let cambio = false;
    for (const p of pasos) if (!(mask & BIT[p])) { mask |= BIT[p]; suma(reg.ses, p); cambio = true; }
    if (cambio) await env.DPF_KV.put(ks, String(mask), { expirationTtl: TTL_SESION });
  }
  await env.DPF_KV.put(clave, JSON.stringify(reg), { expirationTtl: TTL_DIA });
}

const handler = {
  async fetch(req, env) {
    const url = new URL(req.url);
    const c = cors(req, env);
    if (req.method === 'OPTIONS') return new Response(null, { status: c.ok ? 204 : 403, headers: c.headers });

    if (req.method === 'POST' && url.pathname === '/e') {
      if (!c.ok) return new Response('no', { status: 403 });
      let ev;
      try { ev = JSON.parse(await req.text()); } catch (e) { return new Response('mal', { status: 400, headers: c.headers }); }
      if (!ev || !EVENTOS.includes(ev.e)) return new Response('mal', { status: 400, headers: c.headers });
      ev = { e: ev.e, t: TIPOS.includes(ev.t) ? ev.t : 'x', id: limpio(ev.id, 120), s: limpio(ev.s, 40) };
      try { await guardar(env, ev); } catch (e) { /* nunca devuelve detalles */ }
      return new Response(null, { status: 204, headers: c.headers });
    }

    if (req.method === 'GET' && url.pathname === '/resumen') {
      const t = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
      if (!env.READ_TOKEN || t !== env.READ_TOKEN) return new Response('no', { status: 401 });
      const n = Math.max(1, Math.min(45, parseInt(url.searchParams.get('dias') || '35', 10) || 35));
      const dias = {};
      for (let i = 0; i < n; i++) {
        const d = new Date(Date.now() - i * 86400000).toISOString().slice(0, 10);
        const r = await env.DPF_KV.get('d:' + d);
        if (r) dias[d] = JSON.parse(r);
      }
      return new Response(JSON.stringify({ version: 1, dias }), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    }
    return new Response('DPF analitica', { status: 404 });
  }
};

export default handler;
