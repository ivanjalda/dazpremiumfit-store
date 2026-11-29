/* DAZ Premium Fit — página «La marca DPF»: historia, manifiesto y valores. Se pinta sola en #/identidad. */
(function () {
  var T = '/disenos/immortal-warrior-tiger__camiseta-sudadera-capucha-tirantes-hombre-shorts-hombre.png';
  var B = '/disenos/tough-bitch-bunny-purple__camiseta-mujer-tirantes-mujer-sudadera-mujer-shorts-mujer.png';
  var css = '\
.dpfb{background:#070707;color:#f2f2f2;margin:0 calc(50% - 50vw);width:100vw;font-family:inherit}\
.dpfb *{box-sizing:border-box}\
.dpfb-hero{min-height:78vh;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:90px 6vw;\
background:radial-gradient(circle at 50% 30%,rgba(214,30,40,.35),transparent 60%),linear-gradient(180deg,#0b0b0b,#070707)}\
.dpfb-eye{letter-spacing:.45em;font-size:12px;color:#e0262f;text-transform:uppercase;margin-bottom:22px}\
.dpfb h1{font-family:Anton,Impact,"Arial Black",sans-serif;font-size:clamp(46px,9vw,140px);line-height:.92;margin:0;text-transform:uppercase;letter-spacing:.01em}\
.dpfb h1 span{color:#e0262f}\
.dpfb-lead{max-width:760px;margin:30px auto 0;font-size:clamp(16px,1.6vw,20px);line-height:1.7;color:#cfcfcf}\
.dpfb-sec{padding:90px 6vw;max-width:1500px;margin:0 auto}\
.dpfb h2{font-family:Anton,Impact,"Arial Black",sans-serif;font-size:clamp(32px,5vw,64px);text-transform:uppercase;margin:0 0 26px;line-height:1}\
.dpfb p{line-height:1.8;color:#d6d6d6;font-size:17px}\
.dpfb-quote{font-family:Anton,Impact,sans-serif;font-size:clamp(28px,4.4vw,58px);text-transform:uppercase;text-align:center;padding:80px 6vw;\
border-top:1px solid #222;border-bottom:1px solid #222;line-height:1.1}\
.dpfb-quote span{color:#e0262f}\
.dpfb-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:22px;margin-top:40px}\
.dpfb-card{background:#111;border:1px solid #222;padding:34px 28px;border-top:3px solid #e0262f}\
.dpfb-card b{display:block;font-family:Anton,Impact,sans-serif;font-size:26px;text-transform:uppercase;margin-bottom:12px;letter-spacing:.02em}\
.dpfb-card p{font-size:15px;margin:0}\
.dpfb-lines{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:0}\
.dpfb-line{padding:70px 6vw;text-align:center;min-height:560px;display:flex;flex-direction:column;justify-content:center;align-items:center}\
.dpfb-line img{max-width:300px;width:60%;margin-bottom:30px;filter:drop-shadow(0 10px 40px rgba(0,0,0,.6))}\
.dpfb-line.m{background:linear-gradient(160deg,#1a0506,#070707)}\
.dpfb-line.w{background:linear-gradient(160deg,#160823,#070707)}\
.dpfb-line h3{font-family:Anton,Impact,sans-serif;font-size:clamp(34px,4vw,56px);text-transform:uppercase;margin:0 0 14px}\
.dpfb-line.m h3{color:#e0262f}.dpfb-line.w h3{color:#a35cf0}\
.dpfb-line p{max-width:460px}\
.dpfb-btn{display:inline-block;margin-top:22px;padding:15px 34px;border:1px solid #fff;color:#fff;text-decoration:none;letter-spacing:.25em;font-size:12px;text-transform:uppercase}\
.dpfb-btn:hover{background:#e0262f;border-color:#e0262f}\
.dpfb-nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:22px;text-align:center;margin-top:30px}\
.dpfb-nums b{display:block;font-family:Anton,Impact,sans-serif;font-size:56px;color:#e0262f}\
.dpfb-nums span{letter-spacing:.2em;font-size:12px;text-transform:uppercase;color:#aaa}';

  function es() { try { return (document.documentElement.lang || 'es').slice(0, 2) !== 'en'; } catch (e) { return true; } }

  function html(E) {
    return '<div class="dpfb">' +
      '<section class="dpfb-hero"><div class="dpfb-eye">' + (E ? 'La marca DPF · Est. USA' : 'The DPF brand · Est. USA') + '</div>' +
      '<h1>' + (E ? 'No vendemos ropa.<br><span>Vestimos disciplina.</span>' : 'We don\'t sell clothes.<br><span>We wear discipline.</span>') + '</h1>' +
      '<p class="dpfb-lead">' + (E
        ? 'DAZ Premium Fit nació dentro de un gimnasio, no en una oficina. Su fundador es entrenador personal, coach deportivo y máster en nutrición deportiva: años escribiendo rutinas, planes y dietas para personas reales que querían cambiar de verdad. DPF es eso convertido en marca.'
        : 'DAZ Premium Fit was born inside a gym, not an office. Its founder is a personal trainer, sports coach and holds a master\'s in sports nutrition: years of writing routines, plans and diets for real people who wanted real change. DPF is that, turned into a brand.') + '</p></section>' +

      '<section class="dpfb-sec"><h2>' + (E ? 'Nuestra historia' : 'Our story') + '</h2>' +
      (E
        ? '<p>Las grandes marcas te venden un logo y una promesa. Nosotros empezamos al revés: primero el entrenamiento, la técnica, la nutrición y la constancia; después, la ropa que acompaña a quien lo da todo cada día. Por eso cada prenda DPF lleva un mensaje que se gana sudando, no comprando.</p>' +
          '<p>Cada pieza se fabrica bajo pedido, solo cuando alguien la elige. Sin montañas de stock, sin rebajas eternas, sin desperdicio. Diseños propios, ediciones que cambian cada semana y una sola regla: si no lo llevaríamos a entrenar nosotros, no se vende.</p>'
        : '<p>Big brands sell you a logo and a promise. We started the other way round: first the training, the technique, the nutrition and the consistency; then, the gear for those who give everything every day. That is why every DPF piece carries a message you earn by sweating, not by buying.</p>' +
          '<p>Every piece is made to order, only when someone chooses it. No mountains of stock, no endless sales, no waste. Original designs, drops that change every week and one rule: if we would not train in it, we do not sell it.</p>') + '</section>' +

      '<div class="dpfb-quote">' + (E ? 'Nadie nace inmortal.<br><span>Se construye cada repetición.</span>' : 'Nobody is born immortal.<br><span>It is built rep by rep.</span>') + '</div>' +

      '<div class="dpfb-lines">' +
      '<div class="dpfb-line m"><img src="' + T + '" alt="Immortal Warrior" loading="lazy" onerror="this.remove()"><h3>Immortal Warrior</h3><p>' +
      (E ? 'La línea de hombre. Para el que entrena cuando nadie mira, el que vuelve después de cada lesión y no entiende de días libres. Fuerza, carácter y un tigre que no se rinde.'
         : 'The men\'s line. For the one who trains when nobody is watching, who comes back after every injury and knows no days off. Strength, character and a tiger that never quits.') +
      '</p><a class="dpfb-btn" href="#/c/hombre">' + (E ? 'Ver Immortal Warrior' : 'Shop Immortal Warrior') + '</a></div>' +
      '<div class="dpfb-line w"><img src="' + B + '" alt="Tough Bitch" loading="lazy" onerror="this.remove()"><h3>Tough Bitch</h3><p>' +
      (E ? 'La línea de mujer. Para la que levanta pesado, la que no pide permiso y la que convierte cada «no puedes» en gasolina. Actitud, estilo y una coneja con más garra que nadie.'
         : 'The women\'s line. For the one who lifts heavy, who does not ask for permission and turns every "you can\'t" into fuel. Attitude, style and a bunny with more grit than anyone.') +
      '</p><a class="dpfb-btn" href="#/c/mujer">' + (E ? 'Ver Tough Bitch' : 'Shop Tough Bitch') + '</a></div></div>' +

      '<section class="dpfb-sec"><h2>' + (E ? 'Lo que nos hace distintos' : 'What makes us different') + '</h2><div class="dpfb-grid">' +
      card(E ? 'Hecho por entrenadores' : 'Made by coaches', E ? 'Detrás de DPF hay formación real en entrenamiento y nutrición deportiva, no un departamento de marketing.' : 'Behind DPF there is real training and sports-nutrition expertise, not a marketing department.') +
      card(E ? 'Bajo pedido' : 'Made to order', E ? 'Cada prenda se produce para ti. Menos desperdicio y diseños que no verás en todo el mundo.' : 'Every piece is produced for you. Less waste and designs you won\'t see on everyone.') +
      card(E ? 'Ropa + nutrición' : 'Gear + nutrition', E ? 'Ropa de entreno y suplementos propios (proteína, creatina, electrolitos) con suscripción mensual al 10 % menos.' : 'Training gear and our own supplements (protein, creatine, electrolytes) with a monthly subscription at 10% off.') +
      card(E ? 'Ediciones vivas' : 'Living drops', E ? 'Nuevos diseños cada semana. Cuando una edición se va, se va.' : 'New designs every week. When a drop is gone, it is gone.') +
      '</div></section>' +

      '<div class="dpfb-quote">' + (E ? 'La disciplina <span>no se negocia.</span>' : 'Discipline is <span>not negotiable.</span>') + '</div>' +

      '<section class="dpfb-sec" style="text-align:center"><h2>' + (E ? 'Únete al club DPF' : 'Join the DPF club') + '</h2><p style="max-width:700px;margin:0 auto">' +
      (E ? 'No somos la marca más grande. Queremos ser la que más se gana su sitio en tu entrenamiento.' : 'We are not the biggest brand. We want to be the one that earns its place in your training.') +
      '</p><a class="dpfb-btn" href="#/">' + (E ? 'Entrar en la tienda' : 'Enter the store') + '</a></section></div>';
  }

  function card(t, d) { return '<div class="dpfb-card"><b>' + t + '</b><p>' + d + '</p></div>'; }

  function paint() {
    if (!/^#\/identidad/.test(location.hash)) return;
    var app = document.getElementById('app') || document.querySelector('main');
    if (!app || app.querySelector('.dpfb')) return;
    if (!document.getElementById('dpfb-css')) {
      var s = document.createElement('style'); s.id = 'dpfb-css'; s.textContent = css; document.head.appendChild(s);
    }
    app.innerHTML = html(es());
    window.scrollTo(0, 0);
  }

  // El menú «La marca DPF» siempre lleva a esta página
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a,button,li,span,div');
    if (!a) return;
    var txt = (a.textContent || '').trim().toUpperCase();
    if ((txt === 'LA MARCA DPF' || txt === 'THE DPF BRAND') && a.children.length < 3) {
      e.preventDefault();
      location.hash = '#/identidad';
      setTimeout(paint, 60);
    }
  }, true);
  window.addEventListener('hashchange', function () { setTimeout(paint, 60); setTimeout(paint, 400); });
  setTimeout(paint, 300); setTimeout(paint, 1200);
})();
