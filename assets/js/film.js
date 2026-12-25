/* KT Groupe — Hero film : le hangar devient une salle de sport, au fil du scroll.
   Images calculées dans Blender (assets/3d/blender/hangar_film.py), dessinées sur un canvas fixe :
   le chantier avance quand on descend et recule quand on remonte.
   Trois jeux d'images : `hd` (grand écran), `sd` (petit écran ou économie de données), `portrait` (téléphone tenu droit).
   Arrivé au bout, une vidéo de 5 s prend le relais en boucle : les sportifs continuent à s'entraîner.
   Mouvement réduit : la page s'ouvre sur la salle finie, sans défilement d'images. */
(() => {
  const section = document.querySelector('[data-film]');
  if (!section) return;
  const $ = s => section.querySelector(s);
  const canvas = $('canvas');
  const intro = $('[data-film-intro]'), play = $('[data-film-play]'), load = $('[data-film-load]'), replay = $('[data-film-replay]');
  const stages = [...section.querySelectorAll('[data-stage]')];
  const steps = [...section.querySelectorAll('[data-step]')];
  const from = steps.map(b => +b.dataset.step).concat(1);        // début de chaque étape, en part du film
  // Le film compte 299 pas de caméra ; `densite` dit combien d'images chaque pas contient, davantage là où la caméra va vite
  const DENSITY = section.dataset.densite.split(',').map(q => q.split(':').map(Number));
  const LAST = DENSITY[DENSITY.length - 1][1];
  const place = g => { let a = 0, k = 0; for (const [d, b] of DENSITY) { if (g <= b) return k + (g - a) * d; k += (b - a) * d; a = b; } return k; };     // pas -> image
  const stepOf = i => { let a = 0, k = 0; for (const [d, b] of DENSITY) { const n = (b - a) * d; if (i <= k + n) return a + (i - k) / d; k += n; a = b; } return LAST; };     // image -> pas
  const N = place(LAST) + 1;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const span = (p, a, b) => clamp((p - a) / (b - a));
  const portrait = matchMedia('(max-aspect-ratio: 4/5)');

  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    section.classList.add('is-still', 'is-ended');
    canvas.style.backgroundImage = `url(${portrait.matches ? section.dataset.lastPortrait : section.dataset.last})`;
    intro.hidden = true;
    replay.hidden = true;
    return;
  }
  const ctx = canvas.getContext('2d', { alpha: false });           // après la sortie ci-dessus : opaque, il masquerait l'image de fond

  const START = .06, STOP = .9;                                    // intro, chantier, salle finie
  const run = () => section.offsetHeight - innerHeight;
  const top = () => section.getBoundingClientRect().top + scrollY;
  const scrollToY = (y, d = 1.4) => (window.KTLenis ? window.KTLenis.scrollTo(y, { duration: d, easing: t => (d > 3 ? t : 1 - Math.pow(1 - t, 3)) }) : scrollTo({ top: y, behavior: 'smooth' }));

  /* ---------- Images ----------
     Tous les fichiers sont téléchargés par passes (1 sur 16, puis 1 sur 8…), avec priorité à ce qui vient juste devant la lecture, mais seules les images proches
     de la position de lecture restent décodées : la mémoire reste stable et rien ne se décode pendant le dessin. */
  const NEAR = 16, KEEP = 24, COARSE = 16;
  let set = '', gen = 0, blobs, maps, busy, asked, order, next, loaded;
  const pickSet = () => {
    const c = navigator.connection || {}, small = innerWidth * Math.min(devicePixelRatio || 1, 2) <= 1100 || c.saveData;
    return portrait.matches ? 'portrait' : small ? 'sd' : 'hd';
  };
  const start = () => {
    const s = pickSet(); if (s === set) return;
    set = s; gen++;
    if (maps) maps.forEach(m => m && m.close());
    blobs = new Array(N); maps = new Array(N); busy = new Uint8Array(N); asked = new Uint8Array(N); order = []; next = 0; loaded = 0;
    const seen = new Uint8Array(N), add = i => { if (!seen[i]) { seen[i] = 1; order.push(i); } };
    for (let i = 0; i < 6; i++) add(i);
    add(N - 1);
    for (let step = COARSE; step >= 1; step /= 2) for (let i = 0; i < N; i += step) add(i);
    play.classList.remove('is-loaded');
    for (let k = 0; k < 10; k++) pump(gen);
  };
  const pick = () => {
    if (next > N / COARSE + 7) {                                   // l'ensemble est couvert : d'abord ce qui arrive, de plus en plus serré
      const c = Math.round(cur), way = target < cur - 1 ? -1 : 1;
      for (const [step, ahead] of [[8, 160], [4, 96], [2, 64], [1, 48]]) for (let d = 0; d < ahead; d++) { const i = c + way * d; if (i >= 0 && i < N && i % step === 0 && !asked[i]) return i; }
    }
    while (next < order.length && asked[order[next]]) next++;
    return next < order.length ? order[next] : -1;
  };
  const pump = g => {
    if (g !== gen) return;
    const i = pick(); if (i < 0) return;
    asked[i] = 1;
    fetch(`${section.dataset.path}${set}/${String(i + 1).padStart(3, '0')}.webp`)
      .then(r => (r.ok ? r.blob() : Promise.reject()))
      .then(b => {
        if (g !== gen) return;
        blobs[i] = b; loaded++;
        load.style.transform = `scaleX(${loaded / N})`;
        if (loaded === N) play.classList.add('is-loaded');
        if (wanted(i)) decode(i);
      })
      .catch(() => {})
      .finally(() => pump(g));
  };
  let stride = 1;                                                  // défilement rapide : une image sur 2, 4 ou 8, jamais plus que le décodage n'en suit
  const wanted = i => i % COARSE === 0 || i === N - 1 || Math.abs(i - cur) <= (i % stride ? 1 : NEAR * stride) || Math.abs(i - target) <= NEAR;
  const decode = i => {
    if (!blobs[i] || maps[i] || busy[i]) return;
    busy[i] = 1; const g = gen;
    createImageBitmap(blobs[i]).then(m => {
      if (g !== gen) return m.close();
      maps[i] = m; busy[i] = 0; dirty = true; wake();
    }, () => { busy[i] = 0; });
  };
  let lastWin = -1;
  const windowed = () => {                                         // décode autour de la lecture, libère le reste
    const c = Math.round(cur); if (c === lastWin) return;
    const v = Math.abs(c - lastWin); stride = lastWin < 0 || v < 2 ? 1 : v < 4 ? 2 : v < 8 ? 4 : 8; lastWin = c;
    const c0 = c - c % stride;
    for (let d = 0; d <= NEAR * stride; d += stride) { if (c0 + d < N) decode(c0 + d); if (c0 - d >= 0) decode(c0 - d); }
    const t = Math.round(target); for (let d = -3; d <= 3; d++) if (t + d >= 0 && t + d < N) decode(t + d);
    for (let i = 0; i < N; i++) if (maps[i] && !wanted(i) && Math.abs(i - c) > KEEP * stride) { maps[i].close(); maps[i] = undefined; }
  };

  /* ---------- Dessin « cover » ---------- */
  let dirty = true, last = -1, cur = 0, target = 0, pos = 0, goal = 0;     // cur, target : en images ; pos, goal : en pas de caméra, pour une vitesse régulière
  const SIZE = { hd: [1600, 900], sd: [1120, 630], portrait: [720, 1280] };
  let dx, dy, dw, dh;
  const size = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight, [sw, sh] = SIZE[set];
    const k = Math.min(devicePixelRatio || 1, 2, Math.max(1, (Math.max(sw / w, sh / h)) * 1.1));
    canvas.width = Math.round(w * k); canvas.height = Math.round(h * k);
    const s = Math.max(canvas.width / sw, canvas.height / sh);
    dw = sw * s; dh = sh * s; dx = (canvas.width - dw) / 2; dy = (canvas.height - dh) / 2;
    ctx.imageSmoothingQuality = 'high';
    dirty = true;
  };
  const below = i => { for (let j = i; j >= 0; j--) if (maps[j]) return j; return -1; };
  /* Entre deux images, chacune suit le mouvement de la caméra (agrandissement et décalage mesurés par tools/film-mouvement.py) :
     elles se recouvrent au lieu de se dédoubler. */
  let moves = null;
  fetch(section.dataset.path + 'mouvement.json').then(r => (r.ok ? r.json() : null)).then(m => { moves = m; dirty = true; wake(); }).catch(() => {});
  const travel = (a, c) => {                                       // mouvement cumulé de l'image a jusqu'à l'instant c, même si des images manquent encore
    const m = moves && moves[set === 'portrait' ? 'portrait' : 'paysage']; let k = 1, x = 0, y = 0;
    for (let i = a; m && i < c; i++) { const t = Math.min(1, c - i), [s, u, v] = m[i], r = 1 + (s - 1) * t; k *= r; x = x * r + u * t; y = y * r + v * t; }
    return [k, x, y];
  };
  const draw = (m, s, x, y) => ctx.drawImage(m, dx + dw * ((1 - s) / 2 + x), dy + dh * (1 - s) / 2 + dw * y, dw * s, dh * s);
  const above = i => { for (let j = i; j < N; j++) if (maps[j]) return j; return -1; };
  function paint() {
    let a = below(Math.floor(cur)), b = above(Math.ceil(cur));
    if (a < 0) a = b; if (b < 0) b = a;
    if (a < 0) return;
    let t = b > a ? (cur - a) / (b - a) : 0;
    const key = a + (b - a) * t;
    if (Math.abs(key - last) < .004 && !dirty) return;
    const [k, x, y] = travel(a, cur), [s, u, v] = travel(a, b), q = k / s;     // q : l'image suivante ramenée en arrière
    const mix = clamp((t - .5) * 2 / Math.sqrt(b - a || 1) + .5);  // fondu resserré autour du milieu
    const one = () => draw(maps[a], k, x, y), two = () => draw(maps[b], q, x - u * q, y - v * q);
    const [near, far, part] = mix < .5 ? [one, two, mix] : [two, one, 1 - mix];
    if (t) far();                                                  // dessous, elle comble le bord que l'autre découvre en glissant
    near();
    if (part) { ctx.globalAlpha = part; far(); ctx.globalAlpha = 1; }
    if (last < 0) canvas.style.backgroundImage = 'none';
    last = key; dirty = false;
  }

  /* ---------- Salle finie : la boucle vidéo part exactement de la dernière image du film ---------- */
  const loopVideo = $('[data-film-loop]'), saver = (navigator.connection || {}).saveData;
  let looping = false;
  const setLoop = (f, on) => {
    if (saver) return;
    const src = loopVideo.dataset[portrait.matches ? 'portrait' : 'hd'];
    if (f > .7 && loopVideo.getAttribute('src') !== src) { loopVideo.classList.remove('is-on'); loopVideo.src = src; loopVideo.preload = 'auto'; loopVideo.load(); looping = false; }
    if (on === looping) return;
    looping = on;
    if (on) loopVideo.play().catch(() => { looping = false; });     // lecture refusée (économie d'énergie) : l'image fixe reste
    else { loopVideo.classList.remove('is-on'); loopVideo.pause(); if (loopVideo.readyState) loopVideo.currentTime = 0; }
  };
  // On la montre dès sa première image, identique à la dernière du film : le passage ne se voit pas
  const shown = () => { if (looping) loopVideo.classList.add('is-on'); };
  loopVideo.addEventListener('playing', () => loopVideo.requestVideoFrameCallback ? loopVideo.requestVideoFrameCallback(shown) : shown());

  /* ---------- Scroll ---------- */
  let p = -1, stage = -2, moved = 0;
  const read = () => {
    const np = clamp(-section.getBoundingClientRect().top / (run() || 1));
    if (np === p) return;
    p = np;
    const f = span(p, START, STOP);
    goal = f * LAST; target = place(goal); moved = performance.now();
    const out = span(p, .01, .06);
    intro.style.opacity = 1 - out;
    intro.style.transform = `translateY(${-out * 2}rem)`;
    intro.style.visibility = out >= 1 ? 'hidden' : '';
    const playing = p > .055 && p < .925;
    section.classList.toggle('is-playing', playing);
    section.classList.toggle('is-ended', p >= .925);
    steps.forEach((b, i) => b.style.setProperty('--p', span(f, from[i], from[i + 1])));
    let s = -1; if (playing) while (s < stages.length - 1 && f >= from[s + 1]) s++;
    if (s !== stage) {
      stage = s;
      stages.forEach((el, i) => { el.classList.toggle('is-on', i === s); el.classList.toggle('is-past', i < s); el.setAttribute('aria-hidden', i !== s); });
      steps.forEach((el, i) => (i === s ? el.setAttribute('aria-current', 'step') : el.removeAttribute('aria-current')));
    }
  };

  // Une seule boucle, active seulement quand la scène est à l'écran et que l'image doit bouger ; léger amorti sur le scroll
  let running = false, visible = true, prev = 0;
  const loop = now => {
    const dt = Math.min(64, now - (prev || now)); prev = now;
    read();
    if (now - moved > 120) { target = Math.round(target); goal = stepOf(target); }            // scroll arrêté : on se pose sur une vraie image, parfaitement nette
    const gap = goal - pos;
    pos = Math.abs(gap) < .005 ? goal : pos + gap * (1 - Math.pow(1 - .12, dt / 16.7));
    cur = pos === goal ? target : place(pos);
    windowed(); paint();
    setLoop(cur / (N - 1), visible && cur > N - 1.02);
    if (visible && ((Math.abs(target - cur) > .01 || target % 1) || dirty && last < 0)) requestAnimationFrame(loop);
    else { running = false; prev = 0; }
  };
  function wake() { if (!running && visible) { running = true; requestAnimationFrame(loop); } }
  addEventListener('scroll', wake, { passive: true });
  addEventListener('resize', () => { start(); size(); p = -1; lastWin = -1; wake(); });
  new IntersectionObserver(([e]) => {
    visible = e.isIntersecting; document.body.classList.toggle('in-film', visible);
    if (visible) wake(); else setLoop(1, false);
  }, { rootMargin: '-72px 0px 0px 0px' }).observe(section);

  // Le bouton déroule le chantier jusqu'au bout ; chaque étape de la frise y mène directement
  const at = f => top() + run() * (START + f * (STOP - START));
  play.addEventListener('click', () => scrollToY(top() + run() * .96, 22));
  replay.addEventListener('click', () => scrollToY(top()));
  steps.forEach((b, i) => b.addEventListener('click', () => scrollToY(at(from[i] + .012), 1.8)));

  start(); size(); read(); pos = goal; cur = target; wake();
})();
