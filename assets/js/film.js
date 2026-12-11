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
