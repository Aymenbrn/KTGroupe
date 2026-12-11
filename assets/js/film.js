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

  // Chaque image est décodée avant d'être utilisée : aucun décodage pendant le scroll
  let loaded = 0, next = 0;
  const pump = () => {
    if (next >= order.length) return;
    const i = order[next++];
    const img = new Image();
    img.src = `${path}${String(i + 1).padStart(3, '0')}.webp`;
    img.decode().then(() => {
      imgs[i] = img; ready[i] = 1; loaded++;
      load.style.transform = `scaleX(${loaded / N})`;
      if (loaded === N) play.classList.add('is-loaded');
      dirty = true; wake();
    }, () => {}).finally(pump);
  };

  /* ---------- Dessin « cover » sur le canvas ----------
     Résolution plafonnée à celle des images : rien ne sert de peindre plus de pixels qu'elles n'en ont. */
  let cw = 0, ch = 0, dx = 0, dy = 0, dw = 0, dh = 0, dirty = true;
  const size = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    const src = imgs[0] || { width: hd ? 1280 : 640, height: hd ? 720 : 360 };
    const k = Math.min(devicePixelRatio || 1, 2, Math.max(1, (src.width * 1.15) / w));
    cw = canvas.width = Math.round(w * k);
    ch = canvas.height = Math.round(h * k);
    const s = Math.max(cw / src.width, ch / src.height);
    dw = src.width * s; dh = src.height * s; dx = (cw - dw) / 2; dy = (ch - dh) / 2;
    ctx.imageSmoothingQuality = 'high';
    dirty = true; wake();
  };
  const below = i => { for (let j = i; j >= 0; j--) if (ready[j]) return j; return -1; };
  const above = i => { for (let j = i; j < N; j++) if (ready[j]) return j; return -1; };

  // Position de lecture en images décimales : on peint l'image du dessous puis on fond la suivante par-dessus
  let cur = 0, target = 0, last = -1;
  function paint() {
    let a = below(Math.floor(cur)), b = above(Math.ceil(cur));
    if (a < 0) a = b; if (b < 0) b = a;
    if (a < 0) return;
    const t = b > a ? (cur - a) / (b - a) : 0;
    const key = a * 1e4 + Math.round(t * 32) * 100 + b;
    if (key === last && !dirty) return;
    ctx.globalAlpha = 1;
    ctx.drawImage(imgs[a], dx, dy, dw, dh);
    if (t > .02 && b !== a) { ctx.globalAlpha = t; ctx.drawImage(imgs[b], dx, dy, dw, dh); ctx.globalAlpha = 1; }
    if (last < 0) canvas.style.backgroundImage = 'none';
    last = key; dirty = false;
  }

  /* ---------- Scroll : intro 0 → 6 %, chantier 6 → 90 %, salle finie 90 → 100 % ---------- */
  let p = -1;
  const read = () => {
    const run = section.offsetHeight - innerHeight;
    const np = clamp(-section.getBoundingClientRect().top / (run || 1));
    if (np === p) return;
    p = np;
    const f = span(p, .06, .9);
    target = f * (N - 1);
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

  // Une seule boucle d'animation, active seulement quand la scène est à l'écran et que l'image doit bouger.
  // La lecture rattrape le scroll avec un léger amorti : pas de saut d'image, même sur un trackpad ou au doigt.
  let running = false, visible = true, prev = 0;
  const loop = now => {
    const dt = Math.min(64, now - (prev || now)); prev = now;
    read();
    const gap = target - cur;
    cur = Math.abs(gap) < .01 ? target : cur + gap * (1 - Math.pow(1 - .2, dt / 16.7));
    paint();
    if (visible && (Math.abs(target - cur) > .01 || dirty)) requestAnimationFrame(loop);
    else { running = false; prev = 0; }
  };
  function wake() { if (!running && visible) { running = true; requestAnimationFrame(loop); } }
  addEventListener('scroll', wake, { passive: true });
  addEventListener('resize', () => { size(); p = -1; });
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); }).observe(section);

  // Le bouton déroule le chantier jusqu'au bout ; « Revoir » remonte au début
  play.addEventListener('click', () => scrollToY(top() + (section.offsetHeight - innerHeight) * .95, 14));
  replay.addEventListener('click', () => scrollToY(top()));

  size();
  read(); cur = target;
  for (let k = 0; k < 6; k++) pump(); // six téléchargements en parallèle
})();
