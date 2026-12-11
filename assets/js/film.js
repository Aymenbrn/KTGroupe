/* KT Groupe — Hero film : le hangar devient une salle de sport, image par image, au fil du scroll.
   La scène reste fixe pendant que la section défile : le chantier avance quand on descend
   et recule quand on remonte. Étape en cours en bas à gauche, ligne de progression ambre,
   et à la fin la salle finie avec « Demander un devis ».
   Mouvement réduit : la page s'ouvre sur la salle finie, sans défilement d'images. */
(() => {
  const section = document.querySelector('[data-film]');
  if (!section) return;
  const canvas = section.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const intro = section.querySelector('[data-film-intro]');
  const play = section.querySelector('[data-film-play]');
  const load = section.querySelector('[data-film-load]');
  const caption = section.querySelector('[data-film-caption]');
  const progress = section.querySelector('[data-film-progress]');
  const replay = section.querySelector('[data-film-replay]');
  const stages = ['Le curage', 'La structure', 'Les sols', "L'équipement"];
  const N = +section.dataset.frames;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const span = (p, a, b) => clamp((p - a) / (b - a));

  const scrollToY = (y, d = 1.4) => (window.KTLenis ? window.KTLenis.scrollTo(y, { duration: d, easing: t => (d > 3 ? t : 1 - Math.pow(1 - t, 3)) }) : scrollTo({ top: y, behavior: 'smooth' }));
  const top = () => section.getBoundingClientRect().top + scrollY;

  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    section.classList.add('is-still', 'is-ended');
    canvas.style.backgroundImage = `url(${section.dataset.last})`;
    intro.hidden = true;
    replay.hidden = true;
    return;
  }

  /* ---------- Images : chargées par passes (1 sur 16, puis 1 sur 8…) pour un défilement tout de suite utilisable ---------- */
  const conn = navigator.connection || {};
  const hd = innerWidth * Math.min(devicePixelRatio || 1, 2) > 1100 && !conn.saveData;
  const path = hd ? section.dataset.pathHd : section.dataset.pathSd;
  const imgs = new Array(N);
  const ready = new Uint8Array(N);
  const order = [];
  const seen = new Uint8Array(N);
  const add = i => { if (!seen[i]) { seen[i] = 1; order.push(i); } };
  add(0); add(N - 1);
  for (let step = 16; step >= 1; step /= 2) for (let i = 0; i < N; i += step) add(i);

  let loaded = 0, next = 0, want = 0;
  const pump = () => {
    if (next >= order.length) return;
    const i = order[next++];
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => {
      imgs[i] = img; ready[i] = 1; loaded++;
      load.style.transform = `scaleX(${loaded / N})`;
      if (loaded === N) play.classList.add('is-loaded');
      if (Math.abs(i - want) < 20) draw(true);
      pump();
    };
    img.onerror = pump;
    img.src = `${path}${String(i + 1).padStart(3, '0')}.webp`;
  };

  /* ---------- Dessin « cover » sur le canvas ---------- */
  let cw = 0, ch = 0, shown = -1;
  const size = () => {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    cw = canvas.width = Math.round(canvas.clientWidth * dpr);
    ch = canvas.height = Math.round(canvas.clientHeight * dpr);
    shown = -1; draw(true);
  };
  const nearest = i => {
    for (let d = 0; d < N; d++) {
      if (i - d >= 0 && ready[i - d]) return i - d;
      if (i + d < N && ready[i + d]) return i + d;
    }
    return -1;
  };
  function draw(force) {
    const i = nearest(want);
    if (i < 0 || (i === shown && !force)) return;
    const img = imgs[i], s = Math.max(cw / img.width, ch / img.height);
    const w = img.width * s, h = img.height * s;
    ctx.drawImage(img, (cw - w) / 2, (ch - h) / 2, w, h);
    if (shown < 0) canvas.style.backgroundImage = 'none';
    shown = i;
  }

  /* ---------- Scroll : intro 0 → 6 %, chantier 6 → 90 %, salle finie 90 → 100 % ---------- */
  let p = -1;
  const update = () => {
    const run = section.offsetHeight - innerHeight;
    const np = clamp(-section.getBoundingClientRect().top / (run || 1));
    if (np === p) return;
    p = np;
    const f = span(p, .06, .9);
    want = Math.round(f * (N - 1));
    draw();
    progress.style.transform = `scaleX(${f})`;
    const out = span(p, .01, .07);
    intro.style.opacity = 1 - out;
    intro.style.transform = `translateY(${-out * 2}rem)`;
    intro.style.visibility = out >= 1 ? 'hidden' : '';
    section.classList.toggle('is-playing', p > .05 && p < .92);
    section.classList.toggle('is-ended', p >= .92);
    const label = p > .05 && p < .92 ? stages[Math.min(stages.length - 1, Math.floor(f * stages.length))] : '';
    if (caption.textContent !== label) caption.textContent = label;
  };

  let ticking = false;
  const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(() => { ticking = false; update(); }); } };
  addEventListener('scroll', onScroll, { passive: true });
  addEventListener('resize', () => { size(); p = -1; update(); });

  // Le bouton déroule le chantier jusqu'au bout ; « Revoir » remonte au début
  play.addEventListener('click', () => scrollToY(top() + (section.offsetHeight - innerHeight) * .95, 9));
  replay.addEventListener('click', () => scrollToY(top()));

  size();
  update();
  for (let k = 0; k < 6; k++) pump(); // six téléchargements en parallèle
})();
