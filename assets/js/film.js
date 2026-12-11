/* KT Groupe — Hero film : le hangar devient une salle de sport, en un seul plan.
   Au repos : la première image. Au clic : lecture avec le son, étape en cours en bas à droite,
   barre de progression ; à la fin, la dernière image reste avec les appels à l'action.
   Mouvement réduit : la page s'ouvre directement sur la dernière image. */
(() => {
  const section = document.querySelector('[data-film]');
  if (!section) return;
  const video = section.querySelector('video');
  const intro = section.querySelector('[data-film-intro]');
  const play = section.querySelector('[data-film-play]');
  const load = section.querySelector('[data-film-load]');
  const caption = section.querySelector('[data-film-caption]');
  const progress = section.querySelector('[data-film-progress]');
  const end = section.querySelector('[data-film-end]');
  const replay = section.querySelector('[data-film-replay]');
  const stages = ['Le curage', 'La structure', 'Les sols', "L'équipement"];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const conn = navigator.connection || {};
  const hd = innerWidth * Math.min(devicePixelRatio || 1, 2) > 1300 && !conn.saveData;

  const setSrc = () => {
    if (video.getAttribute('src')) return;
    video.src = hd ? section.dataset.srcHd : section.dataset.srcSd;
    video.preload = 'auto';
    video.load();
  };

  // Barre de chargement du bouton : part de la vidéo déjà en mémoire
  const showBuffered = () => {
    const d = video.duration;
    if (!d || !video.buffered.length) return;
    const f = Math.min(1, video.buffered.end(video.buffered.length - 1) / d);
    load.style.transform = `scaleX(${f})`;
    if (f >= .999) play.classList.add('is-loaded');
  };
  video.addEventListener('progress', showBuffered);
  video.addEventListener('loadedmetadata', showBuffered);

  const showEnd = () => {
    section.classList.remove('is-playing');
    section.classList.add('is-ended');
    end.hidden = false;
    caption.textContent = '';
  };

  const start = () => {
    setSrc();
    section.classList.add('is-playing');
    section.classList.remove('is-ended');
    end.hidden = true;
    video.muted = false;
    video.currentTime = 0;
    const p = video.play();
    if (p && p.catch) p.catch(() => { video.muted = true; video.play().catch(() => {}); });
  };

  video.addEventListener('timeupdate', () => {
    const d = video.duration || 1, t = video.currentTime / d;
    progress.style.transform = `scaleX(${t})`;
    const label = stages[Math.min(stages.length - 1, Math.floor(t * stages.length))];
    if (section.classList.contains('is-playing') && caption.textContent !== label) caption.textContent = label;
  });
  video.addEventListener('ended', showEnd);
  play.addEventListener('click', start);
  replay.addEventListener('click', start);

  if (reduce) {
    video.poster = section.dataset.last;
    intro.hidden = true;
    showEnd();
    return;
  }

  // Précharge la vidéo une fois la page affichée, pour un départ immédiat au clic
  const idle = window.requestIdleCallback || (cb => setTimeout(cb, 1200));
  addEventListener('load', () => idle(setSrc), { once: true });
})();

/* Avant / après : curseur et deux points de vue */
(() => {
  const box = document.querySelector('[data-renov]');
  if (!box) return;
  const range = box.querySelector('input');
  const before = box.querySelector('[data-renov-before]');
  const after = box.querySelector('[data-renov-after]');
  const views = [
    { before: 'assets/img/renov/mur-avant.webp', after: 'assets/img/renov/mur-structure.webp', label: 'Structure refaite',
      altBefore: 'Le hangar avant travaux : bardage arraché, charpente rouillée, sol fissuré',
      altAfter: 'La même vue après la structure : charpente noire, plafond, gaine, brique et enduit' },
    { before: 'assets/img/renov/axe-avant.webp', after: 'assets/img/renov/axe-apres.webp', label: 'Ouverture',
      altBefore: "Dans l'axe du hangar avant travaux : rayonnages effondrés, débris, toiture percée",
      altAfter: "La même vue après travaux : piste turf, racks devant les miroirs, rangée de tapis de course" }
  ];
  range.addEventListener('input', () => box.style.setProperty('--pos', range.value + '%'));
  const tabs = document.querySelectorAll('[data-renov-tab]');
  tabs.forEach(tab => tab.addEventListener('click', () => {
    const v = views[+tab.dataset.renovTab];
    tabs.forEach(t => t.setAttribute('aria-selected', String(t === tab)));
    before.src = v.before; before.alt = v.altBefore;
    after.src = v.after; after.alt = v.altAfter;
    box.querySelector('[data-renov-after-label]').textContent = v.label;
  }));
})();
