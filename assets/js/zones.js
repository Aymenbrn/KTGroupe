/* KT Groupe — Univers : la salle rénovée, visitée zone par zone au scroll.
   La section s'« allume » en entrant (le noir du hangar se dissipe), puis le plan
   en perspective se centre sur chaque zone pendant que le panneau décrit la discipline. */
(() => {
  if (window.KT3D) return; // la scène 3D (world.js) remplace cette section
  const section = document.querySelector('[data-zones]');
  if (!section) return;
  const floor = section.querySelector('[data-zones-floor]');
  const zones = [...section.querySelectorAll('[data-zone]')];
  const infos = [...section.querySelectorAll('[data-zinfo]')];
  const btns = [...section.querySelectorAll('[data-zgo]')];
  const night = section.querySelector('.zones__night');
  const n = zones.length;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hasGsap = typeof window.gsap !== 'undefined' && typeof window.ScrollTrigger !== 'undefined';
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

  let current = -2;
  function show(i) {
    if (i === current) return;
    current = i;
    section.dataset.active = i;
    infos.forEach(el => el.classList.toggle('is-on', +el.dataset.zinfo === i));
    zones.forEach(el => el.classList.toggle('is-on', +el.dataset.zone === i));
    btns.forEach(el => el.classList.toggle('is-on', +el.dataset.zgo === i));
    section.classList.toggle('has-focus', i >= 0);
    // caméra : la zone active vient au centre du plan et s'approche
    let tx = 0, ty = 0, s = 1;
    if (i >= 0) {
      const z = zones[i].style;
      const cx = +z.getPropertyValue('--x') + +z.getPropertyValue('--w') / 2;
      const cy = +z.getPropertyValue('--y') + +z.getPropertyValue('--h') / 2;
      tx = 50 - cx; ty = 50 - cy; s = 1.35;
    }
    floor.style.setProperty('--tx', tx + '%');
    floor.style.setProperty('--ty', ty + '%');
    floor.style.setProperty('--s', s);
  }

  if (reduce || !hasGsap) {
    section.classList.add('is-static');
    show(-1);
    return;
  }

  gsap.registerPlugin(ScrollTrigger);
  const steps = n + 1; // vue d'ensemble + une étape par zone
  const st = ScrollTrigger.create({
    trigger: section,
    start: 'top top',
    end: () => '+=' + innerHeight * steps * .5,
    pin: section.querySelector('.zones__stage'),
    pinSpacing: true,
    onUpdate: self => show(Math.min(n, Math.floor(self.progress * steps * .999)) - 1)
  });
  show(-1);

  // la lumière s'allume pendant que la section monte dans l'écran
  if (night) ScrollTrigger.create({
    trigger: section,
    start: 'top 85%',
    end: 'top 5%',
    onUpdate: self => {
      const p = self.progress;
      // petit vacillement de néon au milieu de l'allumage
      const flick = p > .35 && p < .55 ? (Math.sin(p * 90) > .2 ? .25 : 0) : 0;
      night.style.opacity = clamp(1 - p + flick);
    },
    onLeave: () => { night.style.opacity = 0; },
    onLeaveBack: () => { night.style.opacity = 1; }
  });

  btns.forEach(b => b.addEventListener('click', () => {
    const i = +b.dataset.zgo;
    const y = st.start + ((i + 1.5) / steps) * (st.end - st.start);
    window.KTLenis ? window.KTLenis.scrollTo(y, { duration: 1.2 }) : scrollTo({ top: y, behavior: 'smooth' });
  }));
})();
