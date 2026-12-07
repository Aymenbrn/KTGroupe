/* KT Groupe Agencement — interactions */
(() => {
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const hasGsap = typeof window.gsap !== 'undefined';

  $$('[data-year]').forEach(el => (el.textContent = new Date().getFullYear()));

  /* ---------- Smooth scroll ---------- */
  let lenis = null;
  if (!reduce && window.Lenis) {
    lenis = new Lenis({ lerp: 0.09, smoothWheel: true });
    if (hasGsap) {
      gsap.registerPlugin(ScrollTrigger);
      lenis.on('scroll', ScrollTrigger.update);
      gsap.ticker.add(t => lenis.raf(t * 1000));
      gsap.ticker.lagSmoothing(0);
    } else {
      const raf = t => { lenis.raf(t); requestAnimationFrame(raf); };
      requestAnimationFrame(raf);
    }
  } else if (hasGsap) {
    gsap.registerPlugin(ScrollTrigger);
  }

  // Ancres internes
  $$('a[href^="#"]').forEach(a => a.addEventListener('click', e => {
    const id = a.getAttribute('href');
    const target = id === '#top' ? document.body : $(id);
    if (!target) return;
    e.preventDefault();
    closeMenu();
    if (lenis) lenis.scrollTo(target, { offset: id === '#top' ? 0 : -40, duration: 1.4 });
    else target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth' });
  }));

  /* ---------- Menu mobile ---------- */
  const burger = $('.nav__burger'), menu = $('.menu');
  function closeMenu() {
    burger.setAttribute('aria-expanded', 'false');
    menu.classList.remove('is-open'); menu.setAttribute('aria-hidden', 'true');
    lenis && lenis.start();
  }
  menu.addEventListener('click', e => { if (e.target === menu) closeMenu(); });
  burger.addEventListener('click', () => {
    const open = burger.getAttribute('aria-expanded') !== 'true';
    burger.setAttribute('aria-expanded', String(open));
    menu.classList.toggle('is-open', open); menu.setAttribute('aria-hidden', String(!open));
    lenis && (open ? lenis.stop() : lenis.start());
  });

  /* ---------- Nav au scroll ---------- */
  const nav = $('.nav'); let lastY = 0;
  const mobilebar = $('.mobilebar');
  const totop = $('.totop');
  const contactEl = $('#contact');
  const onScroll = y => {
    if (mobilebar) {
      const c = contactEl.getBoundingClientRect().top;
      mobilebar.classList.toggle('is-visible', y > innerHeight * .8 && c > innerHeight * .6);
    }
    nav.classList.toggle('is-scrolled', y > 40);
    totop && totop.classList.toggle('is-visible', y > innerHeight * .9);
    // l'en-tête reste toujours visible pendant le défilement
    lastY = y;
  };
  if (lenis) lenis.on('scroll', ({ scroll }) => onScroll(scroll));
  else addEventListener('scroll', () => onScroll(scrollY), { passive: true });

  /* ---------- Curseur ---------- */
  const cursor = $('.cursor');
  if (fine && cursor) {
    const label = $('.cursor__label', cursor);
    document.documentElement.classList.add('has-cursor');
    // Le point suit la souris 1:1, avec la vitesse et la sensibilité réglées par l'utilisateur
    let x = 0, y = 0, queued = false;
    const paint = () => { queued = false; cursor.style.transform = `translate3d(${x}px, ${y}px, 0)`; };
    addEventListener('pointermove', e => {
      if (e.pointerType !== 'mouse') return;
      x = e.clientX; y = e.clientY;
      cursor.classList.add('is-visible');
      if (!queued) { queued = true; requestAnimationFrame(paint); }
    }, { passive: true });
    document.addEventListener('mouseleave', () => cursor.classList.remove('is-visible'));
    document.addEventListener('mouseenter', () => cursor.classList.add('is-visible'));
    $$('a, button, [data-ba], .pair, summary, .choice').forEach(el => {
      el.addEventListener('mouseenter', () => {
        cursor.classList.add('is-hover');
        label.textContent = el.dataset.cursor || (el.matches('[data-ba]') ? 'Glisser' : '');
      });
      el.addEventListener('mouseleave', () => cursor.classList.remove('is-hover'));
    });
  }

  /* ---------- Avant / après ---------- */
  $$('[data-ba]').forEach(ba => {
    let drag = false, rect = null, cur = 50, target = 50, raf = 0;
    const render = () => {
      cur += (target - cur) * 0.38;
      if (Math.abs(target - cur) < 0.05) cur = target;
      ba.style.setProperty('--pos', cur.toFixed(2) + '%');
      raf = cur !== target ? requestAnimationFrame(render) : 0;
    };
    const to = p => { target = Math.min(100, Math.max(0, p)); if (!raf) raf = requestAnimationFrame(render); };
    const set = clientX => {
      const r = rect || ba.getBoundingClientRect();
      to(((clientX - r.left) / r.width) * 100);
    };
    ba.addEventListener('pointerdown', e => {
      drag = true; rect = ba.getBoundingClientRect(); set(e.clientX);
      try { ba.setPointerCapture(e.pointerId); } catch (_) {}
    });
    ba.addEventListener('pointermove', e => {
      if (!(drag || e.pointerType === 'mouse')) return;
      const evs = e.getCoalescedEvents ? e.getCoalescedEvents() : null;
      set(evs && evs.length ? evs[evs.length - 1].clientX : e.clientX);
    });
    const end = () => { drag = false; rect = null; };
    ba.addEventListener('pointerup', end);
    ba.addEventListener('pointercancel', end);
    ba.addEventListener('mouseleave', () => to(50));
    // Accessibilité clavier
    ba.tabIndex = 0; ba.setAttribute('role', 'slider'); ba.setAttribute('aria-label', 'Comparer avant et après');
    ba.addEventListener('keydown', e => {
      if (e.key === 'ArrowLeft') to(target - 5);
      if (e.key === 'ArrowRight') to(target + 5);
    });
  });

  /* ---------- Cartes préoccupation / solution (tactile) ---------- */
  $$('.pair').forEach(p => p.addEventListener('click', () => p.classList.toggle('is-on')));

  /* ---------- Cartes garanties : tilt + lumière ---------- */
  if (fine && !reduce) $$('[data-tilt]').forEach(card => {
    card.addEventListener('mousemove', e => {
      const r = card.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
      card.style.setProperty('--mx', px * 100 + '%'); card.style.setProperty('--my', py * 100 + '%');
      card.style.transform = `rotateY(${(px - .5) * 10}deg) rotateX(${(.5 - py) * 10}deg)`;
    });
    card.addEventListener('mouseleave', () => (card.style.transform = ''));
  });

  /* ---------- FAQ : un seul ouvert à la fois ---------- */
  $$('.qa').forEach(d => d.addEventListener('toggle', () => {
    if (d.open) $$('.qa').forEach(o => o !== d && (o.open = false));
  }));

  /* ---------- Réalisations : flèches sur mobile ---------- */
  (() => {
    const track = $('.works__track');
    const prev = $('[data-works-prev]'), next = $('[data-works-next]');
    if (!track || !prev || !next) return;
    const items = $$('.work', track);
    const cur = $('[data-works-current]');
    $('[data-works-total]').textContent = String(items.length).padStart(2, '0');
    const offset = it => { const t = track.getBoundingClientRect(), r = it.getBoundingClientRect(); return (r.left + r.width / 2) - (t.left + t.width / 2); };
    let target = null;
    const index = () => {
      let best = 0, d = Infinity;
      items.forEach((it, i) => { const dd = Math.abs(offset(it)); if (dd < d) { d = dd; best = i; } });
      return best;
    };
    const update = () => {
      const i = index();
      cur.textContent = String(i + 1).padStart(2, '0');
      prev.disabled = i === 0; next.disabled = i === items.length - 1;
    };
    const go = i => {
      target = Math.max(0, Math.min(items.length - 1, i));
      track.scrollBy({ left: offset(items[target]), behavior: reduce ? 'auto' : 'smooth' });
      cur.textContent = String(target + 1).padStart(2, '0');
      prev.disabled = target === 0; next.disabled = target === items.length - 1;
    };
    // pendant un défilement lancé par une flèche, on part de la cible déjà choisie
    const base = () => (target !== null ? target : index());
    prev.addEventListener('click', () => go(base() - 1));
    next.addEventListener('click', () => go(base() + 1));
    let idle;
    track.addEventListener('scroll', () => {
      clearTimeout(idle);
      idle = setTimeout(() => { target = null; update(); }, 140);
      if (target === null) requestAnimationFrame(update);
    }, { passive: true });
    update();
  })();

  /* ---------- Formulaire en étapes ---------- */
  const form = $('[data-wizard]');
  if (form) {
    const steps = $$('.wizard__step', form);
    const bar = $('.wizard__progress span', form);
    const prev = $('[data-prev]', form), next = $('[data-next]', form), submit = $('[data-submit]', form);
    let i = 0;
    const show = n => {
      i = n;
      steps.forEach((s, k) => s.classList.toggle('is-active', k === i));
      bar.style.width = ((i + 1) / steps.length) * 100 + '%';
      prev.hidden = i === 0; next.hidden = i === steps.length - 1; submit.hidden = i !== steps.length - 1;
    };
    const fail = el => { el.classList.remove('shake'); void el.offsetWidth; el.classList.add('shake'); };
    const valid = () => {
      const s = steps[i];
      if (i === 0 && !$('input:checked', s)) { fail(s); return false; }
      let ok = true;
      $$('input[required]', s).forEach(inp => {
        const bad = !inp.value.trim() || (inp.type === 'email' && !/^\S+@\S+\.\S+$/.test(inp.value));
        inp.closest('.field').classList.toggle('has-error', bad);
        if (bad) ok = false;
      });
      if (!ok) fail(s);
      return ok;
    };
    $$('input[type=radio]', form).forEach(r => r.addEventListener('change', () => setTimeout(() => valid() && show(1), 250)));
    next.addEventListener('click', () => valid() && show(i + 1));
    prev.addEventListener('click', () => show(i - 1));
    form.addEventListener('submit', e => {
      e.preventDefault();
      if (!valid()) return;
      const d = new FormData(form);
      const body = [
        `Situation : ${d.get('situation') || '-'}`,
        `Budget estimé : ${d.get('budget') || '-'}`,
        `Projet : ${d.get('projet') || '-'}`,
        '',
        `Nom : ${d.get('nom')}`,
        `Email : ${d.get('email')}`,
        `Téléphone : ${d.get('tel') || '-'}`
      ].join('\n');
      location.href = `mailto:ilyes.kaabeche@ktgroupe.fr?subject=${encodeURIComponent('Nouveau projet salle de sport - ' + d.get('nom'))}&body=${encodeURIComponent(body)}`;
    });
    show(0);
  }

  /* ---------- Découpage en mots ---------- */
  // Découpe chaque mot en <span class="w"> en conservant la mise en forme (dégradé, retours à la ligne)
  const wrapWords = node => {
    [...node.childNodes].forEach(n => {
      if (n.nodeType === 3) {
        const parts = n.textContent.split(/(\s+)/);
        const frag = document.createDocumentFragment();
        parts.forEach(p => {
          if (!p) return;
          if (/^\s+$/.test(p)) frag.appendChild(document.createTextNode(' '));
          else { const s = document.createElement('span'); s.className = 'w'; s.textContent = p; frag.appendChild(s); }
        });
        n.replaceWith(frag);
      } else if (n.nodeType === 1) wrapWords(n);
    });
  };
  $$('[data-words]').forEach(wrapWords);
  $$('[data-split]').forEach(el => {
    // un <br> dans le titre force un retour à la ligne
    const words = s => s.trim().split(/\s+/).filter(Boolean).map(w => `<span class="line" style="display:inline-block;vertical-align:top"><span>${w}</span></span>`).join(' ');
    el.innerHTML = el.innerHTML.split(/<br\s*\/?>/i).map(part => { const d = document.createElement('div'); d.innerHTML = part; return words(d.textContent); }).join('<br>');
  });

  /* ---------- Sans GSAP : afficher simplement ---------- */
  const loader = $('.loader');
  if (!hasGsap || reduce) {
    loader && loader.remove();
    document.body.classList.remove('is-loading');
    $$('.w').forEach(w => (w.style.opacity = 1));
    $$('.step').forEach(s => s.classList.add('is-active'));
    $$('[data-count]').forEach(el => (el.textContent = el.dataset.count));
    return;
  }

  /* ---------- Préchargement ---------- */
  const imgs = $$('img');
  let loaded = 0;
  const counter = $('[data-loader-count]');
  const prog = { v: 0 };
  const barFill = $('.loader__bar span');
  let started = false;
  const paint = () => { counter.textContent = Math.round(prog.v); barFill.style.width = prog.v + '%'; };
  const tick = () => {
    if (started) return;
    gsap.to(prog, { v: Math.round((loaded / imgs.length) * 100), duration: .4, overwrite: true, onUpdate: paint });
  };
  const done = () => { loaded++; tick(); };
  imgs.forEach(img => (img.complete ? done() : (img.addEventListener('load', done, { once: true }), img.addEventListener('error', done, { once: true }))));

  const start = () => {
    if (started) return; started = true;
    gsap.to(prog, { v: 100, duration: .4, overwrite: true, onUpdate: paint });
    const tl = gsap.timeline({ delay: .5 });
    tl.to('.loader__inner', { y: -30, opacity: 0, duration: .5, ease: 'power2.in' })
      .to(loader, { clipPath: 'inset(0 0 100% 0)', duration: 1, ease: 'expo.inOut' }, '-=.1')
      .add(() => { loader.remove(); document.body.classList.remove('is-loading'); ScrollTrigger.refresh(); })
      .from('[data-hero-img]', { scale: 1.25, duration: 2.2, ease: 'expo.out' }, '-=.9')
      .from('.hero__title .line > span', { yPercent: 110, duration: 1.2, stagger: .09, ease: 'expo.out' }, '-=2')
      .from('.hero [data-reveal]', { y: 30, opacity: 0, duration: 1, stagger: .12, ease: 'expo.out' }, '-=1.2')
      ;
  };
  const all = Promise.all(imgs.slice(0, 4).map(img => img.complete ? 1 : new Promise(r => { img.onload = img.onerror = r; })));
  all.then(start);
  setTimeout(start, 3500); // sécurité

  /* ---------- Hero carrousel ---------- */
  (() => {
    const box = document.querySelector('[data-hero-carousel]');
    if (!box) return;
    const slides = [...box.querySelectorAll('.hero__slide')];
    const dots = [...document.querySelectorAll('.hero__dot')];
    let i = 0, timer;
    const go = n => {
      slides[i].classList.remove('is-active'); dots[i] && dots[i].classList.remove('is-active');
      i = (n + slides.length) % slides.length;
      slides[i].classList.add('is-active'); dots[i] && dots[i].classList.add('is-active');
    };
    const play = () => { clearInterval(timer); timer = setInterval(() => go(i + 1), 5500); };
    dots.forEach((d, n) => d.addEventListener('click', () => { go(n); play(); }));
    document.addEventListener('visibilitychange', () => document.hidden ? clearInterval(timer) : play());
    play();
  })();

  /* ---------- Hero parallax ---------- */
  gsap.to('[data-hero-img]', { yPercent: 15, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
  gsap.to('.hero__content', { y: -80, opacity: .2, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'center center', end: 'bottom top', scrub: true } });

  /* ---------- Révélations génériques ---------- */
  $$('[data-reveal]').filter(el => !el.closest('.hero')).forEach(el => {
    gsap.from(el, { y: 50, opacity: 0, duration: 1.1, ease: 'expo.out', scrollTrigger: { trigger: el, start: 'top 88%' } });
  });
  $$('[data-split]').forEach(el => {
    gsap.from($$('.line > span', el), { yPercent: 110, duration: 1.1, stagger: .05, ease: 'expo.out', scrollTrigger: { trigger: el, start: 'top 85%' } });
  });

  /* ---------- Compteurs ---------- */
  $$('[data-count]').forEach(el => {
    const o = { v: 0 };
    gsap.to(o, { v: +el.dataset.count, duration: 2, ease: 'power3.out', scrollTrigger: { trigger: el, start: 'top 90%' }, onUpdate: () => (el.textContent = Math.round(o.v)) });
  });

  /* ---------- Réalisations : défilement horizontal épinglé ---------- */
  const mm = gsap.matchMedia();
  mm.add('(min-width: 901px)', () => {
    const track = $('.works__track');
    const dist = () => track.scrollWidth - innerWidth;
    gsap.to(track, {
      x: () => -dist(), ease: 'none',
      scrollTrigger: {
        trigger: '.works', pin: '.works__pin', start: 'top top', end: () => '+=' + dist(), scrub: 1, invalidateOnRefresh: true,
        onUpdate: s => gsap.set('.works__progress span', { scaleX: s.progress })
      }
    });
  });

  /* ---------- Méthode : ligne de progression ---------- */
  gsap.to('.steps__line i', { scaleY: 1, ease: 'none', scrollTrigger: { trigger: '.steps', start: 'top 60%', end: 'bottom 60%', scrub: true } });
  $$('.step').forEach(s => ScrollTrigger.create({ trigger: s, start: 'top 62%', onEnter: () => s.classList.add('is-active'), onLeaveBack: () => s.classList.remove('is-active') }));

  /* ---------- Citation & mission : mots qui s'allument ---------- */
  $$('[data-words]').forEach(el => {
    gsap.to($$('.w', el), { opacity: 1, stagger: .1, ease: 'none', scrollTrigger: { trigger: el, start: 'top 80%', end: 'bottom 45%', scrub: true } });
  });
  gsap.fromTo('.quote__bg img', { yPercent: -12 }, { yPercent: 0, ease: 'none', scrollTrigger: { trigger: '.quote', start: 'top bottom', end: 'bottom top', scrub: true } });

  /* ---------- Footer ---------- */
  gsap.from('.footer__big', { yPercent: 40, opacity: 0, ease: 'none', scrollTrigger: { trigger: '.footer', start: 'top bottom', end: 'bottom bottom', scrub: true } });

  addEventListener('load', () => ScrollTrigger.refresh());
})();
