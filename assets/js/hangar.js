/* KT Groupe — Hangar : du bâtiment abandonné à la salle de sport
   Rendu 3D léger (projection perspective sur canvas 2D), piloté par le scroll.
   Phases : 0 → .22 existant · .22 → .48 chantier · .48 → .72 finitions · .72 → 1 ouverture */
(() => {
  if (window.KT3D) return; // la scène 3D (world.js) remplace cette section
  const section = document.querySelector('[data-build]');
  if (!section) return;
  const canvas = section.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hasGsap = typeof window.gsap !== 'undefined' && typeof window.ScrollTrigger !== 'undefined';

  /* ---------- Outils ---------- */
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = t => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const ph = (p, a, b) => clamp((p - a) / (b - a));
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;

  /* ---------- Monde (mètres) ---------- */
  const W = 15, WALL = 8, RISE = 6, LEN = 80, BAY = 8;
  const ARC = 14; // points de l'arc de toiture
  const archPt = k => { // k : 0 → ARC+2 (pied gauche → pied droit)
    if (k === 0) return [-W, 0];
    if (k === ARC + 2) return [W, 0];
    const a = Math.PI - ((k - 1) / ARC) * Math.PI;
    return [W * Math.cos(a), WALL + RISE * Math.sin(a)];
  };
  const archPts = Array.from({ length: ARC + 3 }, (_, k) => archPt(k));
  const frames = Array.from({ length: LEN / BAY + 1 }, (_, i) => i * BAY);

  // Segments cassés (structure) et trous de toiture (abandon)
  const broken = frames.map(() => archPts.map(() => rnd() < .22));
  const roofHoles = [];
  for (let i = 0; i < frames.length - 1; i++) for (let k = 1; k < ARC + 1; k++) if (rnd() < .2) roofHoles.push([i, k, rnd()]);
  const holeSet = new Set(roofHoles.map(h => h[0] + ':' + h[1]));

  // Débris
  const debris = Array.from({ length: 46 }, () => {
    const big = rnd() < .3;
    return { x: lerp(-13, 13, rnd()), z: lerp(3, 76, rnd()), w: big ? lerp(1.2, 2.6, rnd()) : lerp(.4, 1.1, rnd()), h: big ? lerp(.5, 1.4, rnd()) : lerp(.15, .6, rnd()), d: lerp(.5, 1.8, rnd()), r: rnd() };
  });
  // Fissures au sol
  const cracks = Array.from({ length: 22 }, () => {
    let x = lerp(-13, 13, rnd()), z = lerp(2, 78, rnd());
    const pts = [[x, z]];
    for (let s = 0; s < 5; s++) { x += lerp(-1.6, 1.6, rnd()); z += lerp(-1.4, 2.2, rnd()); pts.push([x, z]); }
    return pts;
  });
  // Échafaudages
  const scaff = [];
  [10, 26, 42, 58, 70].forEach((z, i) => [-1, 1].forEach(s => scaff.push({ x: s * 12.6, z: z + (s > 0 ? 4 : 0), h: 9 + (i % 2) * 1.5, d: rnd() })));
  // Poussière 3D
  const dust = Array.from({ length: 260 }, () => ({ x: lerp(-14, 14, rnd()), y: lerp(0, 13, rnd()), z: lerp(-4, 80, rnd()), v: lerp(.2, .8, rnd()), o: rnd() }));
  // Équipements
  const eq = [];
  for (let z = 8; z <= 40; z += 4) [-12.2, -9.6].forEach(x => eq.push({ t: 'tread', x, z, d: z / 80 }));
  for (let z = 8; z <= 38; z += 6) [8.8, 12.2].forEach(x => eq.push({ t: 'rack', x, z, d: z / 80 }));
  for (let z = 48; z <= 66; z += 6) [-11.5, -8.5].forEach(x => eq.push({ t: 'bike', x, z, d: z / 80 }));
  for (let z = 48; z <= 68; z += 5) [9, 12].forEach(x => eq.push({ t: 'bag', x, z, d: z / 80 }));
  for (let z = 12; z <= 64; z += 13) eq.push({ t: 'sled', x: 0, z, d: z / 80 });

  /* ---------- Caméra et projection ---------- */
  let w = 0, h = 0, dpr = 1, f = 600, cx = 0, cy = 0;
  const cam = { x: 0, y: 2, z: -14 };
  const NEAR = .35;
  const P = (x, y, z) => {
    const dz = z - cam.z;
    return [cx + (f * (x - cam.x)) / dz, cy - (f * (y - cam.y)) / dz, dz];
  };
  const fog = dz => clamp(1.2 - dz / 150, 0, 1);
  let FILL = 1, LINE = 1; // opacité des aplats et des traits (mélange avec les photos)

  function seg(a, b, col, lw, al) {
    let [x1, y1, z1] = a, [x2, y2, z2] = b;
    const n1 = z1 - cam.z, n2 = z2 - cam.z;
    if (n1 < NEAR && n2 < NEAR) return;
    if (n1 < NEAR) { const t = (NEAR - n1) / (n2 - n1); x1 += (x2 - x1) * t; y1 += (y2 - y1) * t; z1 = cam.z + NEAR; }
    else if (n2 < NEAR) { const t = (NEAR - n2) / (n1 - n2); x2 += (x1 - x2) * t; y2 += (y1 - y2) * t; z2 = cam.z + NEAR; }
    const p1 = P(x1, y1, z1), p2 = P(x2, y2, z2);
    const a2 = al * LINE * fog((p1[2] + p2[2]) / 2);
    if (a2 < .01) return;
    ctx.globalAlpha = a2; ctx.strokeStyle = col; ctx.lineWidth = lw;
    ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
  }
  function poly(pts, fill, al, stroke, lw) {
    // découpe au plan proche
    const out = [];
    for (let i = 0; i < pts.length; i++) {
      const a = pts[i], b = pts[(i + 1) % pts.length];
      const ia = a[2] - cam.z >= NEAR, ib = b[2] - cam.z >= NEAR;
      if (ia) out.push(a);
      if (ia !== ib) { const t = (cam.z + NEAR - a[2]) / (b[2] - a[2]); out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, cam.z + NEAR]); }
    }
    if (out.length < 3) return;
    let dz = 0; out.forEach(p => (dz += p[2] - cam.z)); dz /= out.length;
    const a2 = al * fog(dz) * (fill ? FILL : LINE);
    if (a2 < .01) return;
    ctx.globalAlpha = a2;
    ctx.beginPath();
    out.forEach((p, i) => { const q = P(p[0], p[1], p[2]); i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]); });
    ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 1; ctx.stroke(); }
  }
  function box(x, y, z, bw, bh, bd, col, lw, al, fill) {
    const X = [x - bw / 2, x + bw / 2], Y = [y, y + bh], Z = [z - bd / 2, z + bd / 2];
    if (fill) {
      poly([[X[0], Y[1], Z[0]], [X[1], Y[1], Z[0]], [X[1], Y[1], Z[1]], [X[0], Y[1], Z[1]]], fill, al * .9);
      poly([[X[0], Y[0], Z[0]], [X[1], Y[0], Z[0]], [X[1], Y[1], Z[0]], [X[0], Y[1], Z[0]]], fill, al);
      const sx = x < cam.x ? X[1] : X[0];
      poly([[sx, Y[0], Z[0]], [sx, Y[0], Z[1]], [sx, Y[1], Z[1]], [sx, Y[1], Z[0]]], fill, al * .8);
    }
    for (const a of X) for (const b of Y) seg([a, b, Z[0]], [a, b, Z[1]], col, lw, al);
    for (const a of X) for (const c of Z) seg([a, Y[0], c], [a, Y[1], c], col, lw, al);
    for (const b of Y) for (const c of Z) seg([X[0], b, c], [X[1], b, c], col, lw, al);
  }
  function glowSeg(a, b, col, lw, al) {
    ctx.globalCompositeOperation = 'lighter';
    seg(a, b, col, lw * 7, al * .07);
    seg(a, b, col, lw * 3, al * .18);
    seg(a, b, '#fff6e6', lw, al * .9);
    ctx.globalCompositeOperation = 'source-over';
  }
  function label(x, y, z, txt, al) {
    if (z - cam.z < 1) return;
    const q = P(x, y, z);
    const a2 = al * fog(q[2]);
    if (a2 < .02) return;
    ctx.globalAlpha = a2; ctx.fillStyle = '#e8a83b';
    ctx.font = `600 ${Math.max(10, Math.min(15, 900 / q[2])) * dpr}px Inter, sans-serif`;
    ctx.fillText(txt, q[0], q[1]);
  }

  /* ---------- Couleurs ---------- */
  const mixA = (c1, c2, t) => c1.map((v, i) => Math.round(v + (c2[i] - v) * t));
  const mix = (c1, c2, t) => `rgb(${mixA(c1, c2, t).join(',')})`;
  const STEEL = [138, 150, 168], AMBER = [232, 168, 59], DARK = [70, 82, 100];

  /* ---------- Rendu ---------- */
  let mx = 0, my = 0, smx = 0, smy = 0, time = 0;
  function render(p) {
    const pA = ph(p, 0, .22), pW = ph(p, .2, .5), pF = ph(p, .46, .74), pO = ph(p, .7, .95);
    const clean = ease(ph(p, .22, .4));    // débris évacués
    const repair = ease(ph(p, .24, .46));  // structure réparée
    const roofOn = ease(ph(p, .34, .52));  // toiture refermée
    const scafIn = ease(ph(p, .22, .34)), scafOut = ease(ph(p, .5, .6));
    const floorOn = ease(ph(p, .5, .64));
    const ledOn = ease(ph(p, .58, .74));
    const portal = ease(ph(p, .66, .8));
    const gear = ph(p, .72, .94);
    const works = Math.sin(Math.PI * clamp(pW)) ; // intensité chantier

    // caméra : de l'extérieur vers le cœur du hangar
    const travel = ease(p);
    cam.z = lerp(-18, 6, travel) + Math.sin(time * .25) * .25;
    cam.y = lerp(3.2, 1.75, ease(ph(p, 0, .5))) + smy * .5;
    cam.x = smx * 1.1 + Math.sin(time * .2) * .15;

    // fond
    ctx.globalAlpha = FILL; ctx.globalCompositeOperation = 'source-over';
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, mix([26, 36, 54], [10, 12, 18], roofOn));
    g.addColorStop(.55, mix([12, 16, 24], [7, 9, 14], roofOn));
    g.addColorStop(1, '#07090e');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);

    // parvis extérieur
    poly([[-70, -.01, -60], [70, -.01, -60], [70, -.01, 0], [-70, -.01, 0]], '#0e1117', 1);
    // sol
    const floorCol = mix([20, 22, 27], [13, 14, 18], floorOn);
    poly([[-W, 0, 0], [W, 0, 0], [W, 0, LEN], [-W, 0, LEN]], floorCol, 1);
    // flaques et fissures (abandon)
    const old = 1 - clean;
    if (old > .01) {
      cracks.forEach(c => { for (let i = 0; i < c.length - 1; i++) seg([c[i][0], 0, c[i][1]], [c[i + 1][0], 0, c[i + 1][1]], '#05070a', 1.4 * dpr, .8 * old); });
      for (let i = 0; i < 6; i++) { const x = -8 + i * 3.4, z = 14 + i * 9.5; poly([[x - 2, .01, z - 1], [x + 1.6, .01, z - 1.3], [x + 2.2, .01, z + 1.2], [x - 1.4, .01, z + 1.4]], 'rgba(90,110,140,.25)', old); }
    }
    // sol fini : zones et piste centrale
    if (floorOn > .01) {
      const zf = LEN * floorOn;
      poly([[-2.6, .01, 2], [2.6, .01, 2], [2.6, .01, Math.max(2, zf - 4)], [-2.6, .01, Math.max(2, zf - 4)]], '#1b2a22', floorOn);
      [-2.6, 2.6].forEach(x => seg([x, .02, 2], [x, .02, Math.max(2, zf - 4)], '#e9edf2', 1.2 * dpr, .55 * floorOn));
      for (let z = 6; z < zf - 4; z += 6) seg([-2.6, .02, z], [2.6, .02, z], '#e9edf2', 1 * dpr, .25 * floorOn);
      for (let z = 0; z <= zf; z += 2) seg([-W, .01, z], [-3.6, .01, z], '#262b35', 1 * dpr, .6 * floorOn);
      for (let x = -W; x <= -3.6; x += 2.3) seg([x, .01, 0], [x, .01, zf], '#262b35', 1 * dpr, .6 * floorOn);
      poly([[4, .01, 2], [W - .4, .01, 2], [W - .4, .01, Math.max(2, zf - 2)], [4, .01, Math.max(2, zf - 2)]], '#0a0b0e', floorOn);
    }

    // murs latéraux
    [-W, W].forEach(x => {
      poly([[x, 0, 0], [x, 0, LEN], [x, WALL, LEN], [x, WALL, 0]], mix([28, 31, 38], [14, 17, 23], floorOn), .95);
      // bande vitrée haute
      for (let i = 0; i < frames.length - 1; i++) {
        const z0 = frames[i] + .6, z1 = frames[i + 1] - .6;
        const cassé = broken[i][2] && old > .5;
        poly([[x, 5.6, z0], [x, 5.6, z1], [x, 7.2, z1], [x, 7.2, z0]], cassé ? 'rgba(120,150,190,.28)' : mix([42, 56, 78], [18, 22, 30], roofOn), .9);
      }
    });
    // mur du fond
    poly(archPts.map(([x, y]) => [x, y, LEN]), mix([24, 28, 36], [22, 26, 34], floorOn), 1);
    const glowBack = ease(ph(p, .78, .97));
    if (glowBack > .01) {
      ctx.globalCompositeOperation = 'lighter';
      const q = P(0, 7.2, LEN);
      const r = (f * 9) / q[2];
      const gr = ctx.createRadialGradient(q[0], q[1], 0, q[0], q[1], r);
      gr.addColorStop(0, 'rgba(213,60,52,.35)'); gr.addColorStop(1, 'rgba(213,60,52,0)');
      ctx.globalAlpha = glowBack; ctx.fillStyle = gr; ctx.fillRect(q[0] - r, q[1] - r, r * 2, r * 2);
      ctx.globalCompositeOperation = 'source-over';
    }

    // toiture (panneaux)
    for (let i = 0; i < frames.length - 1; i++) {
      for (let k = 1; k < ARC + 1; k++) {
        const isHole = holeSet.has(i + ':' + k);
        const holeA = isHole ? roofOn : 1;
        if (holeA < .02) continue;
        const [x0, y0] = archPts[k], [x1, y1] = archPts[k + 1];
        const z0 = frames[i], z1 = frames[i + 1];
        poly([[x0, y0, z0], [x1, y1, z0], [x1, y1, z1], [x0, y0, z1]], mix([30, 33, 40], [12, 14, 19], roofOn), .96 * holeA);
      }
    }
    // rais de lumière à travers les trous
    const shaft = (1 - roofOn) * (.55 + .45 * (1 - pW));
    if (shaft > .02) {
      ctx.globalCompositeOperation = 'lighter';
      roofHoles.forEach(([i, k, r]) => {
        const [x0, y0] = archPts[k], [x1, y1] = archPts[k + 1];
        const z0 = frames[i], z1 = frames[i + 1];
        const sx = -3.5, sz = 5;
        poly([[x0, y0, z0], [x1, y1, z0], [x1 + sx, 0, z0 + sz], [x0 + sx, 0, z0 + sz]], 'rgba(232,168,59,.05)', shaft);
        poly([[x0, y0, z1], [x1, y1, z1], [x1 + sx, 0, z1 + sz], [x0 + sx, 0, z1 + sz]], 'rgba(232,168,59,.04)', shaft);
        poly([[x0 + sx, .02, z0 + sz], [x1 + sx, .02, z0 + sz], [x1 + sx, .02, z1 + sz], [x0 + sx, .02, z1 + sz]], 'rgba(255,214,150,.14)', shaft * (.6 + .4 * r));
      });
      ctx.globalCompositeOperation = 'source-over';
    }

    // portiques (structure)
    const lw = 1.3 * dpr;
    frames.forEach((z, i) => {
      for (let k = 0; k < archPts.length - 1; k++) {
        const isBroken = broken[i][k];
        const [x0, y0] = archPts[k], [x1, y1] = archPts[k + 1];
        if (isBroken) {
          const t = clamp(repair * 1.6 - (i / frames.length) * .6);
          if (t <= 0) {
            // tronçon pendant / tordu
            seg([x0, y0, z], [lerp(x0, x1, .45), lerp(y0, y1, .45) - 1.2, z + .3], mix(STEEL, [110, 80, 60], .4), lw, .55 * old);
            continue;
          }
          seg([x0, y0, z], [lerp(x0, x1, t), lerp(y0, y1, t), z], mix(AMBER, DARK, portal), lw * 1.4, .95);
          if (t < 1 && works > .05) sparksAt(lerp(x0, x1, t), lerp(y0, y1, t), z);
        } else {
          seg([x0, y0, z], [x1, y1, z], mix(mixA(STEEL, AMBER, works * .55), DARK, portal * .7), lw * (1 + .3 * works), .9);
        }
      }
      // portique lumineux (ouverture)
      if (portal > .01 && i > 0) {
        const t = clamp(portal * 1.4 - (i / frames.length) * .4);
        const n = Math.floor((archPts.length - 1) * t);
        for (let k = 1; k < Math.min(n, archPts.length - 2); k++) glowSeg([archPts[k][0], archPts[k][1] - .3, z], [archPts[k + 1][0], archPts[k + 1][1] - .3, z], '#e8a83b', 1.1 * dpr, .55 * t);
      }
    });
    // pannes longitudinales
    [1, 4, 7, 8, 11, 14].forEach(k => {
      const [x, y] = archPts[k];
      for (let i = 0; i < frames.length - 1; i++) {
        const missing = (broken[i][k] || holeSet.has(i + ':' + k)) && repair < .5 + i / 40;
        if (missing) continue;
        seg([x, y, frames[i]], [x, y, frames[i + 1]], mix(mixA(STEEL, AMBER, works * .4), DARK, portal * .7), lw * .8, .7);
      }
    });

    // échafaudages
    const sc = scafIn * (1 - scafOut);
    if (sc > .01) scaff.forEach(s => {
      const hh = s.h * clamp(scafIn * 1.4 - s.d * .4);
      const col = 'rgb(232,168,59)';
      for (let y = 0; y <= hh; y += 2) {
        seg([s.x - 1, y, s.z - 1.3], [s.x + 1, y, s.z - 1.3], col, lw * .8, .75 * sc);
        seg([s.x - 1, y, s.z + 1.3], [s.x + 1, y, s.z + 1.3], col, lw * .8, .75 * sc);
        seg([s.x - 1, y, s.z - 1.3], [s.x - 1, y, s.z + 1.3], col, lw * .8, .6 * sc);
        seg([s.x + 1, y, s.z - 1.3], [s.x + 1, y, s.z + 1.3], col, lw * .8, .6 * sc);
      }
      [[-1, -1.3], [1, -1.3], [-1, 1.3], [1, 1.3]].forEach(([dx, dz]) => seg([s.x + dx, 0, s.z + dz], [s.x + dx, hh, s.z + dz], col, lw * .9, .85 * sc));
      seg([s.x - 1, 0, s.z - 1.3], [s.x + 1, Math.min(2, hh), s.z + 1.3], col, lw * .6, .45 * sc);
    });

    // poutre levée par la grue
    const lift = ease(ph(p, .28, .46));
    const liftA = Math.sin(Math.PI * ph(p, .26, .52));
    if (liftA > .01) {
      const by = lerp(.4, 10.6, lift), bz = 32;
      seg([0, 14, bz], [0, by + .6, bz], '#c9cfd8', lw * .7, .8 * liftA);
      seg([-.1, by + .6, bz], [-3, by + .3, bz], '#c9cfd8', lw * .6, .6 * liftA);
      seg([.1, by + .6, bz], [3, by + .3, bz], '#c9cfd8', lw * .6, .6 * liftA);
      box(0, by, bz, 7, .35, .35, 'rgb(232,168,59)', lw, liftA, 'rgba(60,44,20,.9)');
    }

    // cotes de plan au sol
    const dim = Math.sin(Math.PI * ph(p, .24, .56));
    if (dim > .02) {
      const dl = lerp(0, 1, ease(clamp(dim * 1.5)));
      ctx.setLineDash([8 * dpr, 6 * dpr]);
      seg([-W + .5, .05, 4], [lerp(-W + .5, W - .5, dl), .05, 4], '#e8a83b', lw, dim);
      seg([W - 1, .05, 4], [W - 1, .05, lerp(4, LEN - 2, dl)], '#e8a83b', lw, dim);
      ctx.setLineDash([]);
      label(-1.6, .3, 4, '30,00 m', dim);
      label(W - 3.4, .3, 22, '80,00 m', dim);
      if (w / dpr > 700) {
        label(-12, .3, 24, 'ZONE CARDIO', dim * .9);
        label(6, .3, 18, 'ZONE FORCE', dim * .9);
        label(-1.8, .3, 46, 'PISTE TURF', dim * .9);
      }
    }

    // débris (évacués pendant le chantier)
    debris.forEach(d => {
      const t = clamp(clean * 1.6 - d.z / 80 * .6);
      if (t >= 1) return;
      const s = 1 - ease(t);
      box(d.x, 0, d.z, d.w, d.h * s, d.d, d.r < .5 ? '#5d6470' : '#6d5a48', lw * .8, .85 * s, d.r < .5 ? '#22262d' : '#2b241d');
    });

    // LED linéaires de toiture
    if (ledOn > .01) {
      [5, 8, 11].forEach((k, j) => {
        const [x, y] = archPts[k];
        const zEnd = lerp(0, LEN, clamp(ledOn * 1.25 - j * .1));
        if (zEnd > .5) glowSeg([x, y - .4, 0], [x, y - .4, zEnd], '#ffd9a0', 1.3 * dpr, .9);
      });
      // bandeaux rouges muraux
      [-W + .05, W - .05].forEach(x => {
        const zEnd = lerp(0, LEN, ledOn);
        glowSeg([x, 2.6, 0], [x, 2.6, zEnd], '#d53c34', 1 * dpr, .75);
      });
      // halo au sol
      ctx.globalCompositeOperation = 'lighter';
      poly([[-6, .02, 0], [6, .02, 0], [6, .02, LEN * ledOn], [-6, .02, LEN * ledOn]], 'rgba(255,190,110,.06)', ledOn);
      ctx.globalCompositeOperation = 'source-over';
    }

    // équipements (du fond vers l'avant)
    if (gear > 0) {
      eq.slice().sort((a, b) => b.z - a.z).forEach(e => {
        const t = ease(clamp(gear * 1.7 - e.d * .7));
        if (t <= 0) return;
        drawGear(e, t, lw);
      });
    }

    // emblème néon au fond
    const neon = ease(ph(p, .82, .97));
    if (neon > .01) {
      const R = 3.2, cy0 = 7.2, N = 40;
      for (let i = 0; i < N; i++) {
        const a0 = (i / N) * Math.PI * 2, a1 = ((i + 1) / N) * Math.PI * 2;
        if (i / N > neon) break;
        glowSeg([Math.cos(a0) * R, cy0 + Math.sin(a0) * R, LEN - .1], [Math.cos(a1) * R, cy0 + Math.sin(a1) * R, LEN - .1], '#d53c34', 1.4 * dpr, .9);
      }
      glowSeg([-1.6, cy0, LEN - .1], [1.6, cy0, LEN - .1], '#e8a83b', 1.4 * dpr, neon);
    }

    // poussière / étincelles
    const dustA = .5 * (1 - pF) + .25 * works;
    if (dustA > .02) {
      ctx.globalCompositeOperation = 'lighter';
      dust.forEach(d => {
        const y = (d.y + time * d.v * .25) % 13;
        const dz = d.z - cam.z;
        if (dz < NEAR) return;
        const q = P(d.x + Math.sin(time * .3 + d.o * 6) * .3, y, d.z);
        const r = Math.max(.6, (40 / dz)) * dpr * (.4 + d.o * .6);
        ctx.globalAlpha = dustA * fog(dz) * (.3 + .7 * d.o);
        ctx.fillStyle = '#ffdcae';
        ctx.fillRect(q[0], q[1], r, r);
      });
      ctx.globalCompositeOperation = 'source-over';
    }
    drawSparks();
    ctx.globalAlpha = 1;
  }

  function drawGear(e, t, lw) {
    const col = 'rgb(150,160,176)';
    const fill = 'rgba(16,19,25,.95)';
    const a = t;
    if (e.t === 'tread') {
      box(e.x, 0, e.z, .85, .28 * t, 2, col, lw * .8, a, fill);
      seg([e.x - .35, .28, e.z - .9], [e.x - .35, 1.35 * t, e.z - .9], col, lw, a);
      seg([e.x + .35, .28, e.z - .9], [e.x + .35, 1.35 * t, e.z - .9], col, lw, a);
      if (t > .6) { box(e.x, 1.25 * t, e.z - .95, .7, .4, .08, '#3b5fa0', lw * .7, a, 'rgba(59,95,160,.65)'); glowSeg([e.x - .3, 1.45 * t, e.z - 1.0], [e.x + .3, 1.45 * t, e.z - 1.0], '#7fa6ff', .7 * dpr, (t - .6) * 2); }
    } else if (e.t === 'rack') {
      const H = 2.4 * t;
      [[-.65, -.65], [.65, -.65], [-.65, .65], [.65, .65]].forEach(([dx, dz]) => seg([e.x + dx, 0, e.z + dz], [e.x + dx, H, e.z + dz], col, lw * 1.2, a));
      box(e.x, H, e.z, 1.3, .02, 1.3, col, lw, a);
      if (t > .5) {
        seg([e.x - 1.2, 1.4 * t, e.z - .65], [e.x + 1.2, 1.4 * t, e.z - .65], '#dfe3ea', lw * 1.3, a);
        [-1, 1].forEach(s => box(e.x + s * 1, 1.15 * t, e.z - .65, .08, .5, .5, '#d53c34', lw, a, 'rgba(120,30,26,.9)'));
      }
      box(e.x, 0, e.z, 1.6, .03, 2.2, '#3a404b', lw * .6, a, 'rgba(30,34,42,.9)');
    } else if (e.t === 'bike') {
      box(e.x, 0, e.z, .5, .2 * t, 1.1, col, lw * .8, a, fill);
      seg([e.x, .2, e.z + .3], [e.x, 1 * t, e.z + .1], col, lw, a);
      seg([e.x, .2, e.z - .3], [e.x, 1.1 * t, e.z - .45], col, lw, a);
      box(e.x, 1 * t, e.z + .1, .3, .06, .35, '#d53c34', lw * .8, a, 'rgba(213,60,52,.8)');
    } else if (e.t === 'bag') {
      const top = WALL - .2;
      seg([e.x, top, e.z], [e.x, lerp(top, 2.4, t), e.z], '#8c939f', lw * .6, a);
      if (t > .3) box(e.x, lerp(top - 1.3, 1.1, t), e.z, .45, 1.3, .45, '#d53c34', lw * .8, a, 'rgba(70,18,16,.95)');
    } else if (e.t === 'sled') {
      box(e.x, 0, e.z, .9, .35 * t, 1.2, '#e8a83b', lw * .9, a, 'rgba(70,50,18,.9)');
      seg([e.x - .3, .35 * t, e.z - .5], [e.x - .3, 1.1 * t, e.z - .7], '#e8a83b', lw, a);
      seg([e.x + .3, .35 * t, e.z - .5], [e.x + .3, 1.1 * t, e.z - .7], '#e8a83b', lw, a);
    }
  }

  /* ---------- Étincelles de soudure ---------- */
  const sparks = [];
  function sparksAt(x, y, z) {
    if (sparks.length > 220 || Math.random() > .35) return;
    for (let i = 0; i < 2; i++) sparks.push({ x, y, z, vx: (Math.random() - .5) * 3, vy: Math.random() * 2.5, vz: (Math.random() - .5) * 2, l: 1 });
  }
  let lastT = 0;
  function drawSparks() {
    if (!sparks.length) return;
    ctx.globalCompositeOperation = 'lighter';
    for (let i = sparks.length - 1; i >= 0; i--) {
      const s = sparks[i];
      s.l -= .03; s.vy -= .12; s.x += s.vx * .04; s.y += s.vy * .04; s.z += s.vz * .04;
      if (s.l <= 0 || s.y < 0 || s.z - cam.z < NEAR) { sparks.splice(i, 1); continue; }
      const q = P(s.x, s.y, s.z);
      ctx.globalAlpha = s.l;
      ctx.fillStyle = s.l > .6 ? '#fff4d6' : '#e8a83b';
      const r = Math.max(1, 60 / q[2]) * dpr;
      ctx.fillRect(q[0], q[1], r, r);
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  /* ---------- Photos réelles mêlées au dessin ----------
     <img data-build-photo="avant|apres" data-focus="x,y"> dans la section (x, y : point de fuite, en fraction de l'image) */
  const photos = {};
  section.querySelectorAll('[data-build-photo]').forEach(img => {
    const [fx, fy] = (img.dataset.focus || '.5,.5').split(',').map(Number);
    const ph2 = { img, fx, fy, tint: null };
    photos[img.dataset.buildPhoto] = ph2;
    const ready = () => { ph2.tint = tinted(img); draw(); };
    img.complete && img.naturalWidth ? setTimeout(ready) : img.addEventListener('load', ready, { once: true });
  });
  // version « plan » de la photo : bleu acier sombre
  function tinted(img) {
    const c = document.createElement('canvas');
    const k = Math.min(1, 900 / img.naturalWidth);
    c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
    const g = c.getContext('2d');
    g.drawImage(img, 0, 0, c.width, c.height);
    try {
      const d = g.getImageData(0, 0, c.width, c.height), a = d.data;
      for (let i = 0; i < a.length; i += 4) {
        const l = Math.pow((a[i] * .3 + a[i + 1] * .59 + a[i + 2] * .11) / 255, 1.3);
        a[i] = 8 + l * 80; a[i + 1] = 14 + l * 112; a[i + 2] = 26 + l * 150;
      }
      g.putImageData(d, 0, 0);
    } catch (_) { /* image d'une autre origine : on garde la photo */ }
    return c;
  }
  function drawPhoto(ph2, src, alpha, zoom) {
    if (!ph2 || alpha <= .005) return;
    const img = src || ph2.img;
    const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
    if (!iw) return;
    const s = Math.max(w / iw, h / ih) * zoom;
    const dw = iw * s, dh = ih * s;
    // place le point de fuite de la photo sur celui du dessin, sans laisser de bord vide
    let x = cx - ph2.fx * dw - smx * w * .012, y = cy - ph2.fy * dh + smy * h * .012;
    x = Math.min(0, Math.max(w - dw, x)); y = Math.min(0, Math.max(h - dh, y));
    ctx.globalAlpha = alpha; ctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(img, x, y, dw, dh);
  }
  const tagEl = section.querySelector('[data-build-tag]');
  let lastTag = '';
  function layer(ph2, alpha, zoom, dark) {
    if (!ph2 || alpha <= .005) return;
    drawPhoto(ph2, null, alpha, zoom);
    if (dark > .005) { ctx.globalAlpha = alpha * dark; ctx.fillStyle = '#05070b'; ctx.fillRect(0, 0, w, h); }
  }
  function renderMix(p) {
    const A = photos.avant, V = photos.visite, B = photos.apres, C = photos.apres2;
    if (!A && !B) { FILL = LINE = 1; render(p); return; }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = '#07090e'; ctx.fillRect(0, 0, w, h);

    // 1. existant → 2. chantier (visite) → 3. la lumière s'allume → 4. salles livrées
    const toV = ease(ph(p, .2, .32)), toB = ease(ph(p, .48, .58)), toC = ease(ph(p, .88, .97));
    const lightsOn = ease(ph(p, .58, .76));
    // allumage façon néon : quelques à-coups
    const k = ph(p, .56, .64);
    const flicker = k > 0 && k < 1 ? (Math.sin(k * 40) > .2 ? .25 : 0) : 0;
    layer(A, 1 - toV, 1.02 + .2 * ease(ph(p, 0, .34)), .05);
    layer(V || A, toV * (1 - toB), 1.04 + .14 * ease(ph(p, .2, .58)), .18 + .45 * ease(ph(p, .36, .5)));
    layer(B, toB * (1 - toC), lerp(1.22, 1.02, ease(ph(p, .5, .9))), clamp(lerp(.88, 0, lightsOn) + flicker));
    layer(C || B, toC, lerp(1.12, 1.02, ease(ph(p, .88, 1))), 0);
    // halo chaud quand la lumière arrive
    if (lightsOn > 0 && lightsOn < 1 && B) {
      ctx.globalCompositeOperation = 'lighter';
      drawPhoto(B, null, .35 * Math.sin(Math.PI * lightsOn) * (1 - toC), lerp(1.22, 1.02, ease(ph(p, .5, .9))));
      ctx.globalCompositeOperation = 'source-over';
    }

    // le dessin ne reste qu'en légère surcouche (relevé, chantier)
    FILL = 0;
    LINE = .14 * ease(ph(p, .04, .16)) * (1 - toV) + .32 * toV * (1 - ease(ph(p, .46, .56)));
    render(p);

    // vignette cinéma
    const vg = ctx.createRadialGradient(cx, h * .5, Math.min(w, h) * .35, cx, h * .5, Math.max(w, h) * .75);
    vg.addColorStop(0, 'rgba(5,7,11,0)'); vg.addColorStop(1, 'rgba(5,7,11,.55)');
    ctx.globalAlpha = 1; ctx.fillStyle = vg; ctx.fillRect(0, 0, w, h);

    if (tagEl) {
      const t = p < .26 ? 'Photo réelle · avant travaux' : p < .52 ? 'Photo réelle · visite technique' : 'Photo réelle · salle livrée par KT';
      if (t !== lastTag) { tagEl.textContent = t; lastTag = t; }
    }
  }

  /* ---------- Taille ---------- */
  function resize() {
    dpr = Math.min(devicePixelRatio || 1, 2);
    const r = canvas.getBoundingClientRect();
    w = canvas.width = Math.round(r.width * dpr);
    h = canvas.height = Math.round(r.height * dpr);
    f = Math.min(h * .82, w * 1.05);
    cx = w / 2; cy = h * (w < h ? .4 : .5);
  }
  resize();
  addEventListener('resize', () => { resize(); draw(); });

  /* ---------- Séquence photo (si présente) ----------
     <section data-build data-frames="180" data-frames-src="assets/img/hangar/f_{n}.webp">
     {n} est remplacé par le numéro sur 4 chiffres (0001…). Sans ces attributs, la scène dessinée est utilisée. */
  const nFrames = +section.dataset.frames || 0;
  const seqImgs = [];
  let seqReady = false;
  const frameSrc = i => section.dataset.framesSrc.replace('{n}', String(i + 1).padStart(4, '0'));
  // ordre de chargement : grossier puis fin (minStep = 4 → aperçu léger pendant que la vidéo arrive)
  function loadFrames(minStep) {
    const order = [];
    for (let step = 16; step >= minStep; step = step / 2 | 0) { for (let i = 0; i < nFrames; i += step) if (!order.includes(i) && !seqImgs[i]) order.push(i); if (step === 1) break; }
    order.forEach(i => {
      const im = new Image();
      im.decoding = 'async';
      im.onload = () => { seqImgs[i] = im; if (i === 0 && !seqReady) { seqReady = true; draw(); } };
      im.src = frameSrc(i);
    });
  }

  /* ---------- Vidéo 1080p pilotée par le scroll ----------
     Plutôt que de sauter d'image en image (saccadé), la vidéo est LUE normalement
     jusqu'à la position demandée par le scroll, à vitesse plafonnée (1×) et qui ralentit
     à l'approche : le mouvement reste fluide et posé même si on scrolle vite.
     Pour remonter, une copie inversée de la vidéo est lue dans l'autre sens.
     data-video-hd / data-video-sd (+ « -inverse » chargée ensuite). */
  const small = matchMedia('(max-width: 900px), (max-height: 600px)').matches || (navigator.connection && navigator.connection.saveData);
  const vSrc = small ? section.dataset.videoSd : section.dataset.videoHd;
  let vf = null, vr = null, shown = null, pending = null, videoReady = false;
  function mkVideo(src, ok, ko) {
    fetch(src).then(r => { if (!r.ok) throw 0; return r.blob(); }).then(blob => {
      const v = document.createElement('video');
      v.muted = true; v.playsInline = true; v.preload = 'auto';
      v.setAttribute('muted', ''); v.setAttribute('playsinline', '');
      v.addEventListener('error', ko, { once: true });
      v.addEventListener('loadeddata', () => {
        // iOS ne décode qu'après un premier play()
        const pr = v.play(); if (pr && pr.then) pr.then(() => v.pause()).catch(() => {}); else v.pause();
        ok(v);
      }, { once: true });
      v.src = URL.createObjectURL(blob);
      v.load();
    }).catch(ko);
  }
  if (vSrc && !reduce) {
    if (nFrames) loadFrames(4);
    mkVideo(vSrc, v => {
      vf = shown = v; videoReady = true; play();
      mkVideo(vSrc.replace(/\.mp4$/, '-inverse.mp4'), r => { vr = r; }, () => {});
    }, () => { videoReady = false; if (nFrames) loadFrames(1); });
  } else if (nFrames) loadFrames(1);

  const vTime = () => shown === vr ? Math.max(0, vr.duration - vr.currentTime) : vf.currentTime;
  const SPEED = 2, MAX_SPEED = 4; // vitesse de croisière, et plafond quand le scroll a de l'avance
  let lastRate = 0, smoothRate = .25;
  function driveVideo(t) {
    if (pending) return; // on attend que l'autre sens soit calé
    const T = vTime(), diff = t - T;
    if (Math.abs(diff) < .03) { if (!shown.paused) shown.pause(); smoothRate = .25; return; }
    const fwd = diff > 0;
    if (!fwd && !vr) { // copie inversée pas encore là : recul par petits pas
      if (!vf.paused) vf.pause();
      if (!vf.seeking) vf.currentTime = Math.max(t, T - .05);
      return;
    }
    const want = fwd ? vf : vr;
    if (want !== shown) {
      shown.pause(); smoothRate = .25;
      pending = want;
      want.addEventListener('seeked', () => { shown = want; pending = null; }, { once: true });
      want.currentTime = want === vr ? Math.max(0, vr.duration - T) : T;
      return;
    }
    // vitesse : la même pour tous les plans (vitesse réelle de la vidéo), avec une mise en
    // route et un freinage progressifs, pour que chaque scène ait le même rythme
    // plus le scroll a d'avance sur l'image, plus la vidéo accélère (jusqu'à MAX_SPEED)
    const a = Math.abs(diff);
    const desired = a < .6 ? SPEED * Math.max(.3, a / .6) : Math.min(MAX_SPEED, SPEED + (a - .6) * .9);
    smoothRate += (desired - smoothRate) * .18;
    const rate = Math.max(.3, Math.round(smoothRate * 10) / 10);
    if (rate !== lastRate) { want.playbackRate = rate; lastRate = rate; }
    if (want.paused) { const pr = want.play(); if (pr && pr.catch) pr.catch(() => {}); }
  }

  function nearestFrame(i) {
    if (seqImgs[i]) return seqImgs[i];
    for (let d = 1; d < nFrames; d++) { if (seqImgs[i - d]) return seqImgs[i - d]; if (seqImgs[i + d]) return seqImgs[i + d]; }
    return null;
  }
  /* Étapes : data-stops = instants (en secondes) de la vidéo où l'image marque un arrêt,
     data-duration = durée totale. Chaque arrêt reçoit un temps de pause (HOLD) et chaque
     transition une longueur de scroll proportionnelle à sa durée (PER_SEC), en hauteurs d'écran. */
  const HOLD = .55, PER_SEC = .12;
  const total = +section.dataset.duration || 1;
  const stops = (section.dataset.stops || '0,' + total).split(',').map(v => clamp(+v / total));
  const SEQ = []; // [début scroll, fin scroll, position de début (fraction), position de fin]
  let units = 0;
  stops.forEach((f, i) => {
    SEQ.push([units, units += HOLD * (i === 0 ? .6 : 1), f, f]);
    if (i < stops.length - 1) SEQ.push([units, units += (stops[i + 1] - f) * total * PER_SEC, f, stops[i + 1]]);
  });
  SEQ.forEach(r => { r[0] /= units; r[1] /= units; });
  const easeIO = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  function seqPos(p) {
    for (const [a, b, f0, f1] of SEQ) if (p <= b) return f1 === f0 ? f0 : lerp(f0, f1, easeIO(clamp((p - a) / (b - a))));
    return 1;
  }
  // position affichée → numéro d'étape continu (0 = premier arrêt, 1 = deuxième…)
  function stagePos(pos) {
    for (let i = 0; i < stops.length - 1; i++) if (pos <= stops[i + 1]) return i + clamp((pos - stops[i]) / (stops[i + 1] - stops[i] || 1));
    return stops.length - 1;
  }
  function cover(src, sw, sh, alpha) {
    const zoom = 1.03 + .05 * cur + .015 * Math.abs(smx);
    const s = Math.max(w / sw, h / sh) * zoom;
    const dw = sw * s, dh = sh * s;
    ctx.globalAlpha = alpha;
    ctx.drawImage(src, (w - dw) / 2 - smx * w * .01, (h - dh) / 2 + smy * h * .01, dw, dh);
  }
  function renderSeq(p) {
    const pos = seqPos(p);
    shownPos = pos;
    ctx.globalCompositeOperation = 'source-over';
    if (videoReady && shown.readyState >= 2) {
      driveVideo(Math.min(vf.duration - .04, pos * vf.duration));
      cover(shown, shown.videoWidth, shown.videoHeight, 1);
      shownPos = vTime() / vf.duration;
    } else {
      // images : fondu entre les deux images voisines pour lisser
      const f = pos * (nFrames - 1), i0 = Math.floor(f), i1 = Math.min(nFrames - 1, i0 + 1);
      const a = nearestFrame(i0), b = seqImgs[i1];
      if (!a) return false;
      cover(a, a.naturalWidth, a.naturalHeight, 1);
      if (b && b !== a && f - i0 > .02) cover(b, b.naturalWidth, b.naturalHeight, f - i0);
      ctx.globalAlpha = 1;
    }
    const vg = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * .4, w / 2, h / 2, Math.max(w, h) * .75);
    vg.addColorStop(0, 'rgba(5,7,11,0)'); vg.addColorStop(1, 'rgba(5,7,11,.5)');
    ctx.fillStyle = vg; ctx.fillRect(0, 0, w, h);
    if (tagEl && lastTag !== 'Vision KT · rendu réaliste') { tagEl.textContent = lastTag = 'Vision KT · rendu réaliste'; }
    return true;
  }

  /* ---------- Textes ----------
     Chaque carte porte data-at = numéro de l'arrêt où elle s'affiche. Les textes suivent
     l'image réellement affichée (la vidéo peut être un peu en retard sur le scroll). */
  let shownPos = 0;
  const steps = [...section.querySelectorAll('[data-step]')].map(el => ({ el, at: +el.dataset.at }));
  const intro = section.querySelector('[data-build-intro]');
  const rail = [...section.querySelectorAll('[data-rail]')];
  const bar = section.querySelector('[data-build-bar]');
  const day = section.querySelector('[data-build-day]');
  const phaseLabel = section.querySelector('[data-build-phase]');
  const last = stops.length - 1;
  const spots = [...section.querySelectorAll('[data-spot]')].map((el, i) => ({ el, at: +el.dataset.at, k: i % 3 }));

  function ui(p) {
    const st = stagePos(shownPos);
    if (intro) {
      const o = 1 - clamp((st - .08) / .25);
      intro.style.opacity = o; intro.style.transform = `translate3d(0, ${-60 * (1 - o)}px, 0)`;
      intro.style.visibility = o < .01 ? 'hidden' : 'visible';
    }
    steps.forEach(s => {
      const d = st - s.at;
      const o = s.at >= last ? clamp((d + .45) / .2) : Math.min(clamp((d + .45) / .2), clamp((.5 - d) / .2));
      s.el.style.opacity = o;
      s.el.style.transform = `translate3d(0, ${(1 - o) * 40}px, 0)`;
      s.el.style.visibility = o < .01 ? 'hidden' : 'visible';
      s.el.classList.toggle('is-on', o > .5);
    });
    // annotations : visibles pendant la pause sur leur arrêt, apparition décalée
    spots.forEach(s => {
      const o = clamp((.32 - Math.abs(st - s.at + s.k * .03)) / .14);
      if (o === +s.el.dataset.o) return;
      s.el.dataset.o = o;
      s.el.style.opacity = o;
      s.el.style.setProperty('--draw', o);
      s.el.style.visibility = o < .01 ? 'hidden' : 'visible';
    });
    const idx = clamp(Math.round(st - .1) - 1, 0, rail.length - 1);
    rail.forEach((r, i) => { r.classList.toggle('is-active', i === idx); r.classList.toggle('is-done', i < idx); });
    if (bar) bar.style.transform = `scaleY(${p})`;
    // compteur : jour 0 au hangar vide (arrêt 1), jour 120 à l'ouverture (avant-dernier arrêt)
    if (day) day.textContent = String(Math.round(clamp((st - 1) / Math.max(1, last - 2)) * 120)).padStart(3, '0');
    if (phaseLabel && rail[idx]) phaseLabel.textContent = rail[idx].dataset.label || '';
  }

  /* ---------- Boucle ---------- */
  let target = 0, cur = 0, running = false, visible = true;
  const draw = () => {
    if (!((seqReady || videoReady) && renderSeq(cur))) { renderMix(cur); shownPos = cur; }
    ui(cur);
  };
  function loop(t) {
    time = t / 1000;
    cur += (target - cur) * .14;
    if (Math.abs(target - cur) < .0004) cur = target;
    smx += (mx - smx) * .05; smy += (my - smy) * .05;
    draw();
    if (visible || cur !== target) requestAnimationFrame(loop); else running = false;
  }
  const play = () => { if (!running) { running = true; requestAnimationFrame(loop); } };

  if (reduce || !hasGsap) {
    section.classList.add('is-static');
    cur = target = 1;
    draw();
    addEventListener('resize', draw);
    return;
  }

  addEventListener('pointermove', e => {
    mx = (e.clientX / innerWidth - .5) * 2;
    my = (e.clientY / innerHeight - .5) * -2;
  }, { passive: true });

  gsap.registerPlugin(ScrollTrigger);
  const mobile = matchMedia('(max-width: 900px)').matches;
  ScrollTrigger.create({
    trigger: section,
    start: 'top top',
    end: () => '+=' + innerHeight * units * (mobile ? .85 : 1),
    pin: section.querySelector('.build__stage'),
    pinSpacing: true,
    onUpdate: st => { target = st.progress; play(); }
  });
  // la scène reste animée (poussière, caméra) tant qu'elle est à l'écran
  new IntersectionObserver(([en]) => { visible = en.isIntersecting; if (visible) play(); }).observe(section);
  play();

  window.KTHangar = { units, render: p => { target = p; play(); }, get mode() { return videoReady ? 'video' : seqReady ? 'images' : 'dessin'; } };
})();
