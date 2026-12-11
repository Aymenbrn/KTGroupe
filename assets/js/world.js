/* KT Groupe — Homepage 3D : du hangar abandonné à la salle de sport (storyboard docs/storyboard-homepage.html)
   Une seule scène Three.js, une seule caméra, pilotée par le scroll.
   u = position dans l'histoire, en « unités » (0 → TOTAL). Chaque plan du storyboard occupe une plage de u :
   arrivée 0–2.4 · ruine 2.4–3.2 · diagnostic 3.2–4.4 · curage 4.4–5.6 · structure 5.6–7 · réseaux 7–8.2
   lumière 8.2–9.6 · équipement 9.6–10.6 · vue d'ensemble 10.6–11.4 · 7 univers 11.4–16 · sortie 16–16.8 */
import * as THREE from 'three';
import { EffectComposer } from '../vendor/three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from '../vendor/three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from '../vendor/three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from '../vendor/three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from '../vendor/three/addons/postprocessing/ShaderPass.js';
import { GTAOPass } from '../vendor/three/addons/postprocessing/GTAOPass.js';
import { Sky } from '../vendor/three/addons/objects/Sky.js';
import { RoomEnvironment } from '../vendor/three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from '../vendor/three/addons/geometries/RoundedBoxGeometry.js';
import { RGBELoader } from '../vendor/three/addons/loaders/RGBELoader.js';
import { GLTFLoader } from '../vendor/three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from '../vendor/three/addons/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from '../vendor/three/addons/utils/SkeletonUtils.js';

const section = document.querySelector('[data-world]');
const stage = section.querySelector('.world__stage');
const canvas = section.querySelector('.world__canvas');
const TOTAL = 16.8, SCREENS_PER_UNIT = .7;

/* ---------- Outils ---------- */
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ramp = (u, a, b) => clamp((u - a) / (b - a));
const sm = t => t * t * (3 - 2 * t);
const win = (u, a, b, f = .25) => Math.min(ramp(u, a - f, a), 1 - ramp(u, b, b + f));
const lerp = (a, b, t) => a + (b - a) * t;
const backOut = t => { const c = 1.6; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
let seed = 7;
const rnd = () => ((seed = seed * 16807 % 2147483647) - 1) / 2147483646;
const V = (x, y, z) => new THREE.Vector3(x, y, z);

/* ---------- Dimensions (mètres) ---------- */
const HW = 12, WALL = 5, RISE = 6, LEN = 72, BAY = 6, NB = LEN / BAY;
const TW = .16; // part du profil occupée par chaque mur
function prof(t) { // profil de la nef : pied gauche (0) → faîtage → pied droit (1)
  if (t < TW) return [-HW, WALL * (t / TW)];
  if (t > 1 - TW) return [HW, WALL * ((1 - t) / TW)];
  const a = Math.PI * (1 - (t - TW) / (1 - 2 * TW));
  return [HW * Math.cos(a), WALL + RISE * Math.sin(a)];
}
class Prof extends THREE.Curve {
  constructor(z, inset = 0, t0 = 0, t1 = 1) { super(); Object.assign(this, { z, inset, t0, t1 }); }
  getPoint(t, v = new THREE.Vector3()) {
    const [x, y] = prof(this.t0 + (this.t1 - this.t0) * t);
    const dx = x, dy = Math.max(0, y - WALL), l = Math.hypot(dx, dy) || 1, k = this.inset / l;
    return v.set(x - dx * k, y - dy * k, this.z);
  }
}

/* ---------- Rendu ---------- */
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, innerWidth > 1600 ? 1.25 : 1.5));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, .1, 600);
const FOG_DUSK = new THREE.Color('#c9b8a2'), FOG_LIT = new THREE.Color('#d8dde3');
scene.fog = new THREE.Fog(FOG_DUSK.clone(), 90, 420);

// rendu en HDR avec anticrénelage 4× (sinon les arêtes crénèlent derrière les passes)
const rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const gtao = new GTAOPass(scene, camera, 1, 1);
gtao.updateGtaoMaterial({ radius: .9, distanceExponent: 1.4, thickness: 1.2, scale: 1, samples: 12 });
gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, rings: 2, samples: 12 });
gtao.blendIntensity = .9;
{ const ov = gtao.overrideVisibility.bind(gtao); gtao.overrideVisibility = function () { ov(); this.scene.traverse(o => { if (o.userData.noAO) o.visible = false; }); }; }
composer.addPass(gtao);
// garde-fou : un pixel invalide (NaN / infini) en HDR noircirait tout l'écran une fois flouté par le halo
composer.addPass(new ShaderPass({ uniforms: { tDiffuse: { value: null } }, vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'uniform sampler2D tDiffuse; varying vec2 vUv; void main(){ vec4 c = texture2D(tDiffuse, vUv); if (any(isnan(c)) || any(isinf(c))) c = vec4(0., 0., 0., 1.); gl_FragColor = vec4(min(c.rgb, vec3(32.)), c.a); }' }));
const bloom = new UnrealBloomPass(new THREE.Vector2(512, 512), .4, .6, .9);
composer.addPass(bloom);
composer.addPass(new OutputPass());
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, t: { value: 0 }, v: { value: .32 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: 'uniform sampler2D tDiffuse; uniform float t; uniform float v; varying vec2 vUv; float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); } void main(){ vec4 c = texture2D(tDiffuse, vUv); float d = distance(vUv, vec2(.5)); c.rgb *= 1. - v * smoothstep(.3, .9, d); c.rgb += (h(vUv * 917. + t) - .5) * .022; gl_FragColor = c; }'
});
composer.addPass(grade);

/* ---------- Textures dessinées ---------- */
function tex(w, h, draw, rep) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  if (rep) t.repeat.set(rep[0], rep[1]);
  return t;
}
const speckle = (g, w, h, n, cols, s = 2) => { for (let i = 0; i < n; i++) { g.fillStyle = cols[i % cols.length]; g.globalAlpha = rnd() * .5; g.fillRect(rnd() * w, rnd() * h, rnd() * s + .5, rnd() * s + .5); } g.globalAlpha = 1; };
const blob = (g, x, y, r, col, a) => { const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, col); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.globalAlpha = a; g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); g.globalAlpha = 1; };

const floorRuinTex = tex(512, 1536, (g, w, h) => {
  g.fillStyle = '#6d6a64'; g.fillRect(0, 0, w, h);
  speckle(g, w, h, 30000, ['#4f4c47', '#85817a', '#3d3a36']);
  for (let i = 0; i < 70; i++) blob(g, rnd() * w, rnd() * h, 20 + rnd() * 90, i % 3 ? '#2f2b26' : '#5a4630', .55);
  g.strokeStyle = '#2a2723'; g.lineCap = 'round';
  for (let i = 0; i < 46; i++) { let x = rnd() * w, y = rnd() * h; g.lineWidth = .8 + rnd() * 2.2; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 9; k++) { x += (rnd() - .5) * 40; y += (rnd() - .3) * 36; g.lineTo(x, y); } g.stroke(); }
});
const floorCleanTex = tex(512, 512, (g, w, h) => {
  g.fillStyle = '#e4e7ea'; g.fillRect(0, 0, w, h);
  speckle(g, w, h, 9000, ['#d3d7db', '#f4f6f8', '#c9cdd2'], 1.5);
  g.strokeStyle = 'rgba(120,130,140,.35)'; g.lineWidth = 2; g.strokeRect(0, 0, w, h);
}, [4, 12]);
const corrugRust = tex(256, 256, (g, w, h) => {
  for (let x = 0; x < w; x++) { const s = Math.sin(x / w * Math.PI * 16); const l = 92 + s * 26; g.fillStyle = `rgb(${l + 18},${l - 4},${l - 22})`; g.fillRect(x, 0, 1, h); }
  for (let i = 0; i < 26; i++) blob(g, rnd() * w, rnd() * h, 12 + rnd() * 50, i % 2 ? '#7a3a16' : '#4a2a18', .7);
  speckle(g, w, h, 4000, ['#3a2416', '#a0582a', '#2a2420']);
});
const corrugClean = tex(256, 256, (g, w, h) => {
  for (let x = 0; x < w; x++) { const s = Math.sin(x / w * Math.PI * 16); const l = 222 + s * 14; g.fillStyle = `rgb(${l},${l + 2},${l + 5})`; g.fillRect(x, 0, 1, h); }
});
// relief des tôles ondulées et du béton (cartes de normales calculées)
function normalTex(w, h, height, rep) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'), img = g.createImageData(w, h), H = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) H[y * w + x] = height(x / w, y / h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const dx = H[y * w + (x + 1) % w] - H[y * w + (x - 1 + w) % w], dy = H[((y + 1) % h) * w + x] - H[((y - 1 + h) % h) * w + x];
    const nx = -dx, ny = -dy, nz = 1, l = Math.hypot(nx, ny, nz), i = (y * w + x) * 4;
    img.data[i] = (nx / l * .5 + .5) * 255; img.data[i + 1] = (ny / l * .5 + .5) * 255; img.data[i + 2] = (nz / l * .5 + .5) * 255; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; if (rep) t.repeat.set(rep[0], rep[1]); return t;
}
const corrugN = normalTex(256, 4, x => Math.sin(x * Math.PI * 16) * 2.4);
const noise2 = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
const concreteN = normalTex(256, 256, (x, y) => { let v = 0, a = 1; for (let o = 1; o <= 32; o *= 2) { const X = x * o * 8, Y = y * o * 8, xi = Math.floor(X), yi = Math.floor(Y), fx = X - xi, fy = Y - yi; const n = (i, j) => noise2((xi + i) % (o * 8), (yi + j) % (o * 8)); v += a * ((n(0, 0) * (1 - fx) + n(1, 0) * fx) * (1 - fy) + (n(0, 1) * (1 - fx) + n(1, 1) * fx) * fy); a *= .5; } return v * 1.6; }, [6, 18]);
const roofTex = src => { const c = src.clone(); c.repeat.set(4, 1); c.needsUpdate = true; return c; };
const A3D = new URL('../3d/', import.meta.url).href;
const texLoader = new THREE.TextureLoader();
const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
const HD = new Set(['rubber_tiles', 'hangar_concrete_floor', 'dark_brick_wall', 'whitewashed_brick', 'large_red_bricks', 'walnut_veneer', 'fabric_leather_02', 'plywood', 'ceiling_interior', 'painted_concrete']);
function pbr(name, rx, ry, extra = {}) {
  const ld = (suf, srgb) => { const x = texLoader.load(A3D + (HD.has(name) ? 'textures/hd/' + name + '_' + suf + '.webp' : 'textures/' + name + '_' + suf + '.jpg')); x.wrapS = x.wrapT = THREE.RepeatWrapping; x.repeat.set(rx, ry); x.anisotropy = aniso; if (srgb) x.colorSpace = THREE.SRGBColorSpace; return x; };
  const arm = ld('arm');
  return { map: ld('diff', true), normalMap: ld('nor'), aoMap: arm, roughnessMap: arm, metalnessMap: arm, roughness: 1, metalness: 1, ...extra };
}
const turfTex = tex(256, 1024, (g, w, h) => {
  g.fillStyle = '#5aa82c'; g.fillRect(0, 0, w, h); speckle(g, w, h, 60000, ['#6cc23a', '#4c9423', '#78cf45'], 1.4);
  g.fillStyle = 'rgba(245,248,244,.92)'; g.fillRect(w * .05, 0, 5, h); g.fillRect(w * .95 - 5, 0, 5, h);
  g.font = 'bold 34px Arial'; g.textAlign = 'center';
  for (let k = 0; k < 9; k++) { const y = k * h / 9; g.fillRect(w * .05, y, w * .9, 4); g.save(); g.translate(w * .2, y + 52); g.fillText(String(k + 1), 0, 0); g.restore(); }
}, [1, 6]);
const woodTex = tex(256, 256, (g, w, h) => {
  g.fillStyle = '#b8875a'; g.fillRect(0, 0, w, h);
  for (let y = 0; y < h; y += 16) { g.fillStyle = `rgba(80,45,20,${.08 + rnd() * .12})`; g.fillRect(0, y, w, 15); g.fillStyle = 'rgba(60,30,10,.4)'; g.fillRect(0, y + 15, w, 1); }
}, [3, 3]);
const skyTex = tex(16, 256, (g, w, h) => {
  const gr = g.createLinearGradient(0, 0, 0, h);
  gr.addColorStop(0, '#16233d'); gr.addColorStop(.45, '#3c3f5c'); gr.addColorStop(.62, '#a2604a'); gr.addColorStop(.7, '#e39a52'); gr.addColorStop(1, '#2a2522');
  g.fillStyle = gr; g.fillRect(0, 0, w, h);
});


/* ---------- Matériaux ---------- */
const M = {
  ground: new THREE.MeshStandardMaterial(pbr('damaged_concrete_floor', 120, 120, { metalness: 0, color: '#8a8478' })),
  apron: new THREE.MeshStandardMaterial(pbr('damaged_concrete_floor', 10, 10, { metalness: 0, color: '#b3aea4' })),
  floorRuin: new THREE.MeshStandardMaterial(pbr('damaged_concrete_floor', 7, 21, { metalness: 0, normalScale: new THREE.Vector2(1.4, 1.4) })),
  floorClean: new THREE.MeshPhysicalMaterial(pbr('hangar_concrete_floor', 8, 24, { metalness: 0, roughness: .55, color: '#c4c7cc', clearcoat: .7, clearcoatRoughness: .12, transparent: true, opacity: 0 })),
  panelRuin: new THREE.MeshStandardMaterial(pbr('rusty_corrugated_iron', 3, 1, { side: THREE.DoubleSide, normalScale: new THREE.Vector2(1.5, 1.5) })),
  panelClean: new THREE.MeshStandardMaterial(pbr('corrugated_iron_03', 3, 1, { color: '#f4f6f8', side: THREE.DoubleSide, transparent: true })),
  glassRuin: new THREE.MeshStandardMaterial({ color: '#6e7a80', roughness: .3, transparent: true, opacity: .45, side: THREE.DoubleSide }),
  glassClean: new THREE.MeshStandardMaterial({ color: '#cfe6ff', emissive: '#dff0ff', emissiveIntensity: 0, roughness: .1, transparent: true, opacity: .35, side: THREE.DoubleSide, depthWrite: false }),
  rib: new THREE.MeshStandardMaterial(pbr('rusty_metal_02', 1, 6)),
  facade: new THREE.MeshStandardMaterial(pbr('rusty_corrugated_iron', .5, .5, { side: THREE.DoubleSide, transparent: true, normalScale: new THREE.Vector2(1.5, 1.5) })),
  door: new THREE.MeshStandardMaterial(pbr('rusty_corrugated_iron', .5, .5, { color: '#b9aa98' })),
  debris: new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: .9 }),
  machine: new THREE.MeshStandardMaterial({ color: '#1c2027', roughness: .38, metalness: .55 }),
  chrome: new THREE.MeshStandardMaterial({ color: '#b9c1ca', roughness: .25, metalness: .95 }),
  wood: new THREE.MeshStandardMaterial(pbr('plank_flooring_04', 1, 1, { metalness: 0 })),
  person: new THREE.MeshStandardMaterial({ color: '#d9dde3', roughness: .55, metalness: .05 }),
  scaffold: new THREE.LineBasicMaterial({ color: '#d0a456', transparent: true }),
  scanLine: new THREE.LineBasicMaterial({ color: '#7fb6ff', transparent: true, opacity: 0, toneMapped: false }),
};
const glow = (hex, k = 1) => new THREE.MeshBasicMaterial({ color: new THREE.Color(hex).multiplyScalar(k), toneMapped: false, transparent: true });

const facadeNew = pbr('corrugated_iron_03', .5, .5);
const facadeOld = { map: M.facade.map, normalMap: M.facade.normalMap, aoMap: M.facade.aoMap, roughnessMap: M.facade.roughnessMap, metalnessMap: M.facade.metalnessMap };
const ribOld = { map: M.rib.map, normalMap: M.rib.normalMap, roughnessMap: M.rib.roughnessMap, metalnessMap: M.rib.metalnessMap, aoMap: M.rib.aoMap };

/* ---------- Lumières ---------- */
const SUN_DIR = V(.5, -.62, -.6).normalize(); // sens des rayons : de l'avant-gauche vers le fond
const hemi = new THREE.HemisphereLight('#c9d6ea', '#5a4632', .7); scene.add(hemi);
const sun = new THREE.DirectionalLight('#ffd2a1', 4.2);
sun.position.set(0, 0, -30).addScaledVector(SUN_DIR, -120); sun.target.position.set(0, 0, -30);
sun.castShadow = true;
const SHADOW_HI = innerWidth > 1100 && renderer.capabilities.maxTextureSize >= 8192;
sun.shadow.mapSize.set(SHADOW_HI ? 4096 : 2048, SHADOW_HI ? 4096 : 2048);
sun.shadow.camera.up.set(0, 0, -1); // axe haut/bas du cadrage = longueur du hangar (marche aussi en lumière zénithale)
Object.assign(sun.shadow.camera, { left: -48, right: 48, top: 60, bottom: -60, near: 10, far: 280 });
sun.shadow.bias = -.0004; sun.shadow.normalBias = .05; sun.shadow.radius = 3;
scene.add(sun, sun.target);
const amb = new THREE.AmbientLight('#ffffff', 0); scene.add(amb);
const fills = [-8, -20, -32, -44, -56, -66].map(z => { const p = new THREE.PointLight('#fff1de', 0, 30, 1.4); p.position.set(0, 9, z); scene.add(p); return p; });
// ciel physique (fin d'après-midi) → fond et reflets extérieurs ; pièce neutre → reflets de la salle finie
const pmrem = new THREE.PMREMGenerator(renderer);
const sky = new Sky(); sky.scale.setScalar(1000);
Object.assign(sky.material.uniforms, {});
sky.material.uniforms.turbidity.value = 7; sky.material.uniforms.rayleigh.value = 1.6;
sky.material.uniforms.mieCoefficient.value = .006; sky.material.uniforms.mieDirectionalG.value = .82;
sky.material.uniforms.sunPosition.value.copy(SUN_DIR).negate();
const skyScene = new THREE.Scene(); skyScene.add(sky);
let envSky = pmrem.fromScene(skyScene, 0, .1, 1000).texture;
const envRoom = pmrem.fromScene(new RoomEnvironment(), .04).texture;
scene.background = envSky; scene.backgroundIntensity = .55;
scene.environment = envSky; scene.environmentIntensity = .6;
let envRuin = envRoom, envGym = envRoom, skyHDR = null;
const hdr = new RGBELoader();
const loadHDR = (n, cb) => hdr.load(A3D + 'hdr/' + n + '_1k.hdr', t => { t.mapping = THREE.EquirectangularReflectionMapping; cb(t, pmrem.fromEquirectangular(t).texture); });
loadHDR('industrial_sunset_02_puresky', (t, env) => { skyHDR = t; envSky = env; scene.background = t; scene.backgroundIntensity = .3; scene.backgroundRotation.y = 2.2; scene.environmentRotation.y = 2.2; update.force = true; });
loadHDR('abandoned_hall_01', (t, env) => { envRuin = env; t.dispose(); update.force = true; });
loadHDR('gym_01', (t, env) => { envGym = env; t.dispose(); update.force = true; });

/* ---------- Extérieur ---------- */
const ground = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), M.ground); ground.rotation.x = -Math.PI / 2; ground.position.y = -.03; scene.add(ground);
const apron = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), M.apron); apron.rotation.x = -Math.PI / 2; apron.position.set(0, -.02, 20); scene.add(apron);
seed = 21;
for (let i = 0; i < 24; i++) { // silhouettes de la zone industrielle
  const w = 10 + rnd() * 30, h = 4 + rnd() * 14, d = 10 + rnd() * 20, side = i % 2 ? 1 : -1;
  const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color: '#2a2b30', roughness: 1 }));
  b.position.set(side * (40 + rnd() * 120), h / 2, 40 - rnd() * 220); scene.add(b);
}

/* ---------- Sols intérieurs ---------- */
const floorRuin = new THREE.Mesh(new THREE.PlaneGeometry(HW * 2, LEN), M.floorRuin); floorRuin.rotation.x = -Math.PI / 2; floorRuin.position.set(0, 0, -LEN / 2); scene.add(floorRuin);
const floorClean = new THREE.Mesh(new THREE.PlaneGeometry(HW * 2, LEN), M.floorClean); floorClean.rotation.x = -Math.PI / 2; floorClean.position.set(0, .006, -LEN / 2); scene.add(floorClean);

/* ---------- Charpente ---------- */
// section en I (âme 38 cm, ailes 26 cm), extrudée le long du profil de la nef
const IBEAM = (() => { const s = new THREE.Shape(), a = .19, b = .13, tf = .035, tw = .018;
  s.moveTo(-a, -b); s.lineTo(-a + tf, -b); s.lineTo(-a + tf, -tw); s.lineTo(a - tf, -tw); s.lineTo(a - tf, -b); s.lineTo(a, -b);
  s.lineTo(a, b); s.lineTo(a - tf, b); s.lineTo(a - tf, tw); s.lineTo(-a + tf, tw); s.lineTo(-a + tf, b); s.lineTo(-a, b); s.lineTo(-a, -b); return s; })();
const ribs = [];
for (let i = 0; i <= NB; i++) {
  const m = new THREE.Mesh(new THREE.ExtrudeGeometry(IBEAM, { steps: 90, extrudePath: new Prof(-i * BAY, .2), bevelEnabled: false }), M.rib); scene.add(m); ribs.push(m);
}
for (const t of [.2, .3, .4, .5, .6, .7, .8]) { // pannes longitudinales
  const [x, y] = prof(t); const p = new THREE.Mesh(new THREE.BoxGeometry(.14, .14, LEN), M.rib); p.position.set(x, y - .05, -LEN / 2); scene.add(p);
}

/* ---------- Couverture et vitrages (panneau par panneau) ---------- */
function panelGeo(ta, tb, z0, z1, inset = .02) {
  const N = 6, pos = [], uv = [], idx = [];
  for (let k = 0; k <= N; k++) {
    const p = new Prof(0, inset).getPoint(ta + (tb - ta) * k / N);
    pos.push(p.x, p.y, z0, p.x, p.y, z1); uv.push(0, k / N, 1, k / N);
    if (k < N) { const a = k * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx); g.computeVertexNormals(); return g;
}
// découpage du profil : murs (plein bas, vitrage haut), voûte en 10 bandes dont 2 verrières au faîtage
const SEGS = [[0, .085, 'solid'], [.085, TW, 'glass']];
for (let s = 0; s < 10; s++) SEGS.push([TW + s * (1 - 2 * TW) / 10, TW + (s + 1) * (1 - 2 * TW) / 10, s === 4 || s === 5 ? 'glass' : 'solid']);
SEGS.push([1 - TW, 1 - .085, 'glass'], [1 - .085, 1, 'solid']);
const ruinPanels = [], cleanPanels = [], holes = [], liners = [];
const ceilMat = new THREE.MeshStandardMaterial(pbr('ceiling_interior', 3, 3, { color: '#1d1e22', metalness: 0, roughness: 1, side: THREE.DoubleSide, transparent: true, opacity: 0 }));
seed = 5;
for (let j = 0; j < NB; j++) {
  const z0 = -j * BAY, z1 = z0 - BAY;
  SEGS.forEach(([ta, tb, kind], si) => {
    const roof = si > 1 && si < SEGS.length - 2;
    const missing = kind === 'glass' ? rnd() < .55 : roof && rnd() < .2;
    if (!missing) {
      const m = new THREE.Mesh(panelGeo(ta, tb, z0, z1), kind === 'glass' ? M.glassRuin : M.panelRuin);
      m.userData = { d: rnd() * .5 + j / NB * .4 }; scene.add(m); ruinPanels.push(m);
    } else if (roof && kind === 'solid') holes.push(new Prof(0, 0).getPoint((ta + tb) / 2).setZ((z0 + z1) / 2));
    const c = new THREE.Mesh(panelGeo(ta, tb, z0, z1, .06), kind === 'glass' ? M.glassClean : M.panelClean);
    c.userData = { d: j / NB * .55 + Math.abs(si - 6.5) * .015 }; c.visible = false; scene.add(c); cleanPanels.push(c);
    if (roof && kind === 'solid') { const l = new THREE.Mesh(panelGeo(ta, tb, z0, z1, .2), ceilMat); l.visible = false; scene.add(l); liners.push(l); }
  });
}

/* ---------- Façades et portes ---------- */
function facadeShape(door) {
  const s = new THREE.Shape(); s.moveTo(-HW, 0);
  if (door) { s.lineTo(-4, 0); s.lineTo(-4, 5.6); s.lineTo(4, 5.6); s.lineTo(4, 0); }
  s.lineTo(HW, 0); s.lineTo(HW, WALL);
  for (let k = 1; k <= 40; k++) { const a = Math.PI * k / 40; s.lineTo(HW * Math.cos(a), WALL + RISE * Math.sin(a)); }
  s.lineTo(-HW, 0);
  for (let i = -3; i <= 3; i++) { const h = new THREE.Path(); const x = i * 2.6; h.moveTo(x - .9, 7.6); h.lineTo(x + .9, 7.6); h.lineTo(x + .9, 8.8); h.lineTo(x - .9, 8.8); h.lineTo(x - .9, 7.6); s.holes.push(h); }
  if (!door) { const h = new THREE.Path(); h.moveTo(-8, 1); h.lineTo(8, 1); h.lineTo(8, 6.4); h.lineTo(-8, 6.4); h.lineTo(-8, 1); s.holes.push(h); }
  return s;
}
const uvScale = g => { const p = g.attributes.position, uv = g.attributes.uv; for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / 4, p.getY(i) / 4); return g; };
const front = new THREE.Mesh(uvScale(new THREE.ShapeGeometry(facadeShape(true))), M.facade); front.position.z = .05; scene.add(front);
const back = new THREE.Mesh(uvScale(new THREE.ShapeGeometry(facadeShape(false))), M.facade); back.position.z = -LEN - .05; scene.add(back);
const backGlass = new THREE.Mesh(new THREE.PlaneGeometry(16, 5.4), M.glassClean); backGlass.position.set(0, 3.7, -LEN - .02); scene.add(backGlass);
const doors = [-1, 1].map(s => { const d = new THREE.Mesh(new THREE.BoxGeometry(4.1, 5.6, .18), M.door); d.position.set(s * 2.05, 2.8, .25); scene.add(d); return d; });

/* ---------- Gravats (curage) ---------- */
seed = 9;
const rubbleGeo = new THREE.IcosahedronGeometry(.5, 1);
{ const p = rubbleGeo.attributes.position; for (let i = 0; i < p.count; i++) { const k = .75 + noise2(p.getX(i) * 3.1, p.getY(i) * 2.7 + p.getZ(i)) * .5; p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * .7, p.getZ(i) * k); } rubbleGeo.computeVertexNormals(); }
const DEB = [
  { geo: rubbleGeo, mat: new THREE.MeshStandardMaterial({ color: '#8c8780', roughness: .95, normalMap: concreteN }), n: 170, size: () => { const s = .18 + rnd() * rnd() * 1.2; return V(s * (1 + rnd() * .6), s * .8, s * (1 + rnd() * .6)); }, y: s => s.y * .3, col: ['#8c8780', '#6f6a63', '#9a948b', '#5d574f'] },
  { geo: new THREE.BoxGeometry(1.2, .14, 1), mat: new THREE.MeshStandardMaterial({ map: woodTex, roughness: .85 }), n: 26, size: () => V(1, 1, 1), y: () => .07, col: ['#ffffff', '#c9b9a5', '#a89880'] },
  { geo: new THREE.CylinderGeometry(.3, .3, .9, 18), mat: new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: .5, metalness: .6 }), n: 18, size: () => V(1, 1, 1), y: () => .45, col: ['#8a3a1e', '#2f4f7a', '#5a5a52'] },
  { geo: new THREE.BoxGeometry(1, 1, 1), mat: new THREE.MeshStandardMaterial({ map: corrugRust, roughness: .8, metalness: .4 }), n: 22, size: () => V(1.6 + rnd() * 2, .03, .9), y: () => .03, col: ['#ffffff'] },
];
const debMeshes = [], debData = [], dm = new THREE.Object3D(), dcol = new THREE.Color();
DEB.forEach((D, di) => {
  const im = new THREE.InstancedMesh(D.geo, D.mat, D.n); im.castShadow = im.receiveShadow = true;
  for (let i = 0; i < D.n; i++) {
    const s = D.size(), tip = di === 2 && rnd() < .4;
    debData.push({ m: im, i, p: V(-11 + rnd() * 22, tip ? .3 : D.y(s), -2 - rnd() * 68), s, r: V(tip ? Math.PI / 2 : (rnd() - .5) * (di ? .2 : 1), rnd() * 6, (rnd() - .5) * (di === 1 ? .3 : .2)), d: rnd() });
    im.setColorAt(i, dcol.set(D.col[i % D.col.length]));
  }
  scene.add(im); debMeshes.push(im);
});
function placeDebris(q0) {
  debData.forEach(o => {
    const q = clamp(q0 * 1.7 - o.d * .7), e = sm(q);
    dm.position.set(o.p.x * (1 - e * .6), o.p.y + Math.sin(q * Math.PI) * 5 + e * 3, o.p.z + e * (12 - o.p.z) * .9);
    dm.rotation.set(o.r.x + q * 3, o.r.y + q * 4, o.r.z);
    dm.scale.copy(o.s).multiplyScalar(Math.max(.0001, 1 - e));
    dm.updateMatrix(); o.m.setMatrixAt(o.i, dm.matrix);
  });
  debMeshes.forEach(m => (m.instanceMatrix.needsUpdate = true));
}
placeDebris(0);

/* ---------- Poussière et rayons de soleil ---------- */
const NDUST = 1800, dustPos = new Float32Array(NDUST * 3);
for (let i = 0; i < NDUST; i++) { dustPos[i * 3] = -11 + rnd() * 22; dustPos[i * 3 + 1] = rnd() * 10; dustPos[i * 3 + 2] = -rnd() * LEN; }
const dustGeo = new THREE.BufferGeometry(); dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({ color: '#ffd8a0', size: .05, transparent: true, opacity: .7, blending: THREE.AdditiveBlending, depthWrite: false }));
scene.add(dust);
// rayons de soleil : deux plans croisés par trou, dégradé doux (bords et pied qui s'effacent)
const shaftTex = (() => { const c = document.createElement('canvas'); c.width = 64; c.height = 128; const g = c.getContext('2d'), img = g.createImageData(64, 128);
  for (let y = 0; y < 128; y++) for (let x = 0; x < 64; x++) { const ex = Math.sin(x / 63 * Math.PI) ** 2.2, ey = (1 - y / 127) ** .8 * Math.min(1, y / 127 * 6 + .05), v = ex * ey, i = (y * 64 + x) * 4; img.data[i] = img.data[i + 1] = img.data[i + 2] = 255; img.data[i + 3] = v * 255; }
  g.putImageData(img, 0, 0); const t = new THREE.CanvasTexture(c); return t; })();
const shaftMat = new THREE.MeshBasicMaterial({ color: '#ffc58a', alphaMap: shaftTex, transparent: true, opacity: .3, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false });
const sunDir = SUN_DIR;
holes.slice(0, 12).forEach(h => {
  const len = h.y / -sunDir.y;
  for (const r of [0, Math.PI / 2]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1.6, len), shaftMat);
    m.position.copy(h).addScaledVector(sunDir, len / 2);
    m.quaternion.setFromUnitVectors(V(0, 1, 0), sunDir.clone().negate()); m.rotateY(r + .4);
    m.userData.noAO = true; scene.add(m);
  }
});
const shafts = scene.children.filter(o => o.material === shaftMat);

/* ---------- Diagnostic : balayage laser ---------- */
const scanPlane = new THREE.Mesh(new THREE.PlaneGeometry(HW * 2.02, 11.2), new THREE.MeshBasicMaterial({ color: '#3d8bff', transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
scanPlane.position.y = 5.6; scanPlane.userData.noAO = true; scene.add(scanPlane);
const profPts = z => new Prof(z, -.05).getPoints(60);
const scanEdge = new THREE.Line(new THREE.BufferGeometry().setFromPoints(profPts(0)), new THREE.LineBasicMaterial({ color: '#bfe0ff', toneMapped: false, transparent: true }));
scene.add(scanEdge);
const scanRibs = ribs.map((r, i) => { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(profPts(-i * BAY)), M.scanLine.clone()); scene.add(l); return l; });
const gridPts = [];
for (let x = -HW; x <= HW; x += 2) gridPts.push(V(x, .03, 0), V(x, .03, -LEN));
for (let z = 0; z >= -LEN; z -= 2) gridPts.push(V(-HW, .03, z), V(HW, .03, z));
const scanGrid = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(gridPts), M.scanLine); scene.add(scanGrid);

/* ---------- Structure : échafaudages et étincelles ---------- */
const scafPts = [];
for (const z of [-10, -28, -46, -62]) for (const s of [-1, 1]) {
  const x0 = s * (HW - 1.4), w = 1.6, d = 1.4;
  for (let y = 0; y <= 9; y += 1.8) for (const [ax, az, bx, bz] of [[0, 0, w, 0], [w, 0, w, d], [w, d, 0, d], [0, d, 0, 0]]) scafPts.push(V(x0 + ax - w / 2, y, z + az), V(x0 + bx - w / 2, y, z + bz));
  for (const [ax, az] of [[0, 0], [w, 0], [w, d], [0, d]]) scafPts.push(V(x0 + ax - w / 2, 0, z + az), V(x0 + ax - w / 2, 9, z + az));
  for (let y = 0; y < 9; y += 1.8) scafPts.push(V(x0 - w / 2, y, z), V(x0 + w / 2, y + 1.8, z));
}
const scaffold = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(scafPts), M.scaffold); scene.add(scaffold);
const NSP = 260, spPos = new Float32Array(NSP * 3), spData = [];
const welds = [V(-9, 8.6, -12), V(6, 10.4, -24), V(-4, 10.8, -36), V(9.5, 7.8, -48)];
for (let i = 0; i < NSP; i++) spData.push({ w: i % welds.length, v: V((rnd() - .5) * 3, rnd() * 2, (rnd() - .5) * 3), o: rnd() });
const spGeo = new THREE.BufferGeometry(); spGeo.setAttribute('position', new THREE.BufferAttribute(spPos, 3));
const sparks = new THREE.Points(spGeo, new THREE.PointsMaterial({ color: new THREE.Color('#ffcf7a').multiplyScalar(4), size: .09, toneMapped: false, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
scene.add(sparks);

/* ---------- Réseaux (vue rayons X) ---------- */
const netTube = (pts, r, mat) => { const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 160, r, 10); const m = new THREE.Mesh(g, mat); m.userData.n = g.index.count; m.userData.glow = mat; g.setDrawRange(0, 0); scene.add(m); return m; };
const nets = [
  netTube([V(-11.6, 4.6, 0), V(-11.6, 4.6, -LEN)], .15, glow('#ffb347', 2.6)),
  netTube([V(11.6, 4.6, 0), V(11.6, 4.6, -LEN)], .15, glow('#ffb347', 2.6)),
  netTube([V(-5, 9.5, 0), V(-5, 9.5, -LEN + 2)], .38, glow('#4f9dff', 1.6)),
  netTube([V(5, 9.5, 0), V(5, 9.5, -LEN + 2)], .38, glow('#4f9dff', 1.6)),
  netTube([V(10.8, .15, -2), V(10.8, .15, -50), V(9, .15, -56), V(7, .15, -64)], .18, glow('#22d3c5', 2.4)),
];
// relief en hélice des gaines spiralées (normal map dessinée), répété le long du tube
const spiralN = tex(64, 64, (g, w, h) => { g.fillStyle = 'rgb(128,128,255)'; g.fillRect(0, 0, w, h); for (let x = -h; x < w; x += 16) { g.strokeStyle = 'rgb(90,128,230)'; g.lineWidth = 3; g.beginPath(); g.moveTo(x, h); g.lineTo(x + h, 0); g.stroke(); g.strokeStyle = 'rgb(166,128,230)'; g.beginPath(); g.moveTo(x + 3, h); g.lineTo(x + h + 3, 0); g.stroke(); } }, [230, 2]);
spiralN.colorSpace = THREE.NoColorSpace;
const ductMat = new THREE.MeshStandardMaterial({ color: '#c3c8ce', metalness: .85, roughness: .3, normalMap: spiralN, normalScale: new THREE.Vector2(.8, .8) });

/* ---------- Lumière : arches LED et bandeaux ---------- */
const LED_ON = new THREE.Color('#fff1dc').multiplyScalar(3.2), LED_OFF = new THREE.Color('#2a2d33');
const leds = ribs.map((r, i) => { const m = new THREE.Mesh(new THREE.TubeGeometry(new Prof(-i * BAY, .34, TW, 1 - TW), 70, .06, 6), new THREE.MeshBasicMaterial({ color: LED_OFF.clone(), toneMapped: false })); scene.add(m); return m; });
const stripMat = new THREE.MeshBasicMaterial({ color: new THREE.Color('#e8a83b').multiplyScalar(2.4), toneMapped: false, transparent: true, opacity: 0 });
[-1, 1].forEach(s => { const m = new THREE.Mesh(new THREE.BoxGeometry(.06, .08, LEN), stripMat); m.position.set(s * (HW - .1), 2.6, -LEN / 2); scene.add(m); });

/* ---------- Les 7 univers ---------- */
const ZONES = [
  { k: 'force', c: '#e8a83b', x: [4, 11], z: [-6, -26], cam: [V(-1.5, 3.4, -5), V(7.5, 1, -17)] },
  { k: 'cardio', c: '#2f8fe0', x: [-11, -4], z: [-6, -34], cam: [V(1.5, 3, -12), V(-8.5, 1.2, -22)] },
  { k: 'fonc', c: '#2fb565', x: [-2.6, 2.6], z: [-4, -58], cam: [V(0, 1.7, -8), V(0, 1, -40)] },
  { k: 'cyc', c: '#b84fd6', x: [-11, -4], z: [-40, -54], cam: [V(.5, 3.6, -37), V(-8, 1.2, -48)] },
  { k: 'comb', c: '#d53c34', x: [4, 11], z: [-30, -48], cam: [V(-.5, 3.8, -29), V(7.5, 1.2, -38)] },
  { k: 'yoga', c: '#6f63e8', x: [-11, -4], z: [-58, -70], cam: [V(.5, 3.2, -54), V(-8, .4, -65)] },
  { k: 'recup', c: '#16aaa2', x: [4, 11], z: [-52, -70], cam: [V(-.5, 3.4, -50), V(8, 1, -62)] },
];
const zoneFloors = [], zoneBorders = [];
ZONES.forEach(Z => {
  const w = Z.x[1] - Z.x[0], d = Z.z[0] - Z.z[1], cx = (Z.x[0] + Z.x[1]) / 2, cz = (Z.z[0] + Z.z[1]) / 2;
  Z.center = V(cx, 0, cz);
  const fm = Z.k === 'fonc' ? new THREE.MeshStandardMaterial({ map: turfTex, roughness: .9, transparent: true, opacity: 0 })
    : Z.k === 'yoga' ? new THREE.MeshStandardMaterial(pbr('plank_flooring_04', w / 2.5, d / 2.5, { metalness: 0, transparent: true, opacity: 0 }))
    : new THREE.MeshStandardMaterial(pbr('rubber_tiles', w / 4, d / 4, { metalness: 0, color: new THREE.Color('#8a8d93').lerp(new THREE.Color(Z.c), .04), roughness: 1, transparent: true, opacity: 0 }));
  const f = new THREE.Mesh(new THREE.PlaneGeometry(w, d), fm); f.rotation.x = -Math.PI / 2; f.position.set(cx, .012, cz); scene.add(f); zoneFloors.push(f);
  const bm = glow(Z.c, 1.8); bm.opacity = 0; zoneBorders.push(bm);
  [[w, .1, cx, Z.z[0]], [w, .1, cx, Z.z[1]], [.1, d, Z.x[0], cz], [.1, d, Z.x[1], cz]].forEach(([bw, bd, x, z]) => { const b = new THREE.Mesh(new THREE.BoxGeometry(bw, .03, bd), bm); b.position.set(x, .03, z); scene.add(b); });
});

/* ---------- Équipement (tombe en place) ---------- */
const items = [];
let KIND = '';
const anchors = {}; // type → [{x, z, ry, zone}]
const anchor = (x, z, ry, zone) => (anchors[KIND] = anchors[KIND] || []).push({ x, z, ry, zone });
const add = (geo, mat, x, y, z, zone, ry = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.y = ry; m.userData = { y, zone, d: rnd(), kind: KIND }; m.visible = false; scene.add(m); items.push(m); return m; };
const box = (w, h, d) => Math.min(w, h, d) > .12 ? new RoundedBoxGeometry(w, h, d, 3, Math.min(w, h, d) * .16) : new THREE.BoxGeometry(w, h, d);
const cyl = (r, h, n = 16) => new THREE.CylinderGeometry(r, r, h, n);
const acc = ZONES.map(Z => glow(Z.c, 1.6));
seed = 33;
// cardio : tapis face aux verrières, elliptiques derrière
for (let z = -8; z >= -32; z -= 2.4) {
  KIND = 'treadmill'; anchor(-9.3, z, -Math.PI / 2, 1);
  add(box(2, .22, .85), M.machine, -9.3, .11, z, 1); add(box(.08, 1.25, .08), M.chrome, -10.2, .7, z - .32, 1); add(box(.08, 1.25, .08), M.chrome, -10.2, .7, z + .32, 1);
  add(box(.06, .42, .7), acc[1], -10.3, 1.35, z, 1);
  KIND = 'elliptical'; anchor(-6, z - 1.2, -Math.PI / 2, 1); add(box(1.2, 1.5, .55), M.machine, -6, .75, z - 1.2, 1);
}
KIND = '';
// force : racks, barres, plateformes
for (let z = -9; z >= -19; z -= 5) for (const x of [6.3, 9.4]) {
  KIND = ''; add(box(2.6, .06, 2.6), M.wood, x, .03, z, 0);
  KIND = 'rack'; anchor(x, z, Math.PI / 2, 0);
  for (const [dx, dz] of [[-.6, -.6], [.6, -.6], [-.6, .6], [.6, .6]]) add(box(.09, 2.4, .09), M.machine, x + dx, 1.2, z + dz, 0);
  add(box(1.3, .09, .09), M.machine, x, 2.4, z - .6, 0); add(box(1.3, .09, .09), M.machine, x, 2.4, z + .6, 0);
  const bar = add(cyl(.03, 2.3, 8), M.chrome, x, 1.4, z, 0); bar.rotation.z = Math.PI / 2;
  for (const s of [-1, 1]) { const p = add(cyl(.23, .09, 20), M.machine, x + s * .95, 1.4, z, 0); p.rotation.z = Math.PI / 2; }
  KIND = ''; add(box(.06, .06, 2.4), acc[0], x + 1.32, .06, z, 0);
}
KIND = 'cable'; anchor(7.85, -24.2, -Math.PI / 2, 0); KIND = 'platetree'; anchor(10.9, -23, 0, 0); anchor(3.3, -28, 0, 2); KIND = 'medball'; anchor(-3.4, -37, Math.PI / 2, 2);
KIND = 'dumbbells'; anchor(10.9, -14, -Math.PI / 2, 0); anchor(10.9, -19, -Math.PI / 2, 0); KIND = 'bench'; anchor(4.6, -12, 0, 0); anchor(4.6, -17, 0, 0); anchor(4.6, -22, 0, 0); KIND = '';
// fonctionnel : rig et sleds sur la piste
for (let z = -42; z >= -54; z -= 3) { add(box(.12, 3.2, .12), M.machine, -2.2, 1.6, z, 2); add(box(.12, 3.2, .12), M.machine, 2.2, 1.6, z, 2); }
add(box(4.5, .12, .12), M.machine, 0, 3.2, -42, 2); add(box(4.5, .12, .12), M.machine, 0, 3.2, -54, 2); add(box(.12, .12, 12), M.machine, -2.2, 3.2, -48, 2); add(box(.12, .12, 12), M.machine, 2.2, 3.2, -48, 2);
for (const z of [-10, -16, -22]) { KIND = 'sled'; anchor(-1, z, 0, 2); add(box(.9, .35, .7), M.machine, -1, .18, z, 2); KIND = 'box'; anchor(1.2, z - 2, .3, 2); add(box(.6, .5, .6), M.wood, 1.2, .25, z - 2, 2); }
KIND = 'rower'; for (const z of [-28, -31, -34]) anchor(-1.2, z, 0, 2); KIND = 'kettlebell'; for (const z of [-28, -30, -32, -34]) anchor(1.4, z, rnd() * 6, 2); KIND = '';
// cycling : studio vitré, vélos, écran
const cycGlass = new THREE.MeshStandardMaterial({ color: '#d9b6ff', transparent: true, opacity: .18, roughness: .1, side: THREE.DoubleSide, depthWrite: false });
add(box(7, 3, .05), cycGlass, -7.5, 1.5, -40, 3); add(box(7, 3, .05), cycGlass, -7.5, 1.5, -54, 3); add(box(.05, 3, 14), cycGlass, -4, 1.5, -47, 3);
add(box(.06, 2, 5), acc[3], -10.9, 2, -47, 3);
for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) { const x = -9 + c * 1.4, z = -42.5 - r * 2.6; KIND = 'bike'; anchor(x, z, Math.PI, 3); add(box(.1, .8, .9), M.machine, x, .5, z, 3, Math.PI / 2); add(box(.3, .06, .2), acc[3], x, .95, z, 3); }
KIND = '';
// combat : ring et sacs
add(box(5, .6, 5), M.machine, 7.5, .3, -36, 4);
for (const [dx, dz] of [[-2.4, -2.4], [2.4, -2.4], [-2.4, 2.4], [2.4, 2.4]]) add(cyl(.08, 1.6), acc[4], 7.5 + dx, 1.4, -36 + dz, 4);
for (const h of [1.1, 1.5, 1.9]) { add(box(4.8, .04, .04), acc[4], 7.5, h, -38.4, 4); add(box(4.8, .04, .04), acc[4], 7.5, h, -33.6, 4); add(box(.04, .04, 4.8), acc[4], 5.1, h, -36, 4); add(box(.04, .04, 4.8), acc[4], 9.9, h, -36, 4); }
add(box(6, .14, .14), M.machine, 7.5, 3.6, -44, 4);
KIND = 'bag'; const bags = [5.4, 6.8, 8.2, 9.6].map(x => { anchor(x, -44, 0, 4); return add(cyl(.24, 1.2), M.machine, x, 2.2, -44, 4); }); KIND = '';
// yoga : tapis
for (let r = 0; r < 4; r++) for (let c = 0; c < 3; c++) add(box(.7, .02, 1.9), acc[5], -9.6 + c * 2.1, .03, -60 - r * 2.5, 5);
// récupération : sauna, bain froid
add(box(4, 2.6, 3.4), M.wood, 8.6, 1.3, -56, 6); add(box(.05, 2, .9), M.glassClean, 6.58, 1.1, -56, 6);
add(cyl(1.1, .7, 32), M.machine, 7.2, .35, -64, 6); add(cyl(1, .05, 32), glow('#22d3c5', 1.4), 7.2, .7, -64, 6);
// adhérents : mannequins articulés (course, effort, attente)
const people = [];
const limb = (r, l) => new THREE.CapsuleGeometry(r, l, 4, 10);
[[0, 7.2, -12, 'lift'], [0, 9, -20, 'stand'], [1, -9.3, -13, 'run'], [1, -9.3, -20.2, 'run'], [1, -6, -26, 'run'], [2, -1, -12, 'push'], [2, .6, -30, 'run'], [2, 0, -47, 'stand'], [3, -8.2, -45, 'bike'], [3, -6.8, -48, 'bike'], [4, 7.5, -36, 'fight'], [4, 8.6, -35.2, 'fight'], [5, -8.5, -62, 'yoga'], [6, 7.6, -60, 'stand']].forEach(([z, x, zz, pose], i) => {
  const g = new THREE.Group(), lift = z === 4 ? .6 : 0, P = M.person;
  const torso = new THREE.Mesh(limb(.17, .42), P); torso.position.y = 1.18 + lift; g.add(torso);
  const head = new THREE.Mesh(new THREE.SphereGeometry(.12, 18, 14), P); head.position.y = 1.62 + lift; g.add(head);
  const parts = {};
  for (const s of [-1, 1]) {
    const leg = new THREE.Group(); leg.position.set(s * .1, .86 + lift, 0); const lm = new THREE.Mesh(limb(.075, .68), P); lm.position.y = -.42; leg.add(lm); g.add(leg); parts['leg' + s] = leg;
    const arm = new THREE.Group(); arm.position.set(s * .23, 1.42 + lift, 0); const am = new THREE.Mesh(limb(.055, .5), P); am.position.y = -.3; arm.add(am); g.add(arm); parts['arm' + s] = arm;
  }
  if (pose === 'yoga') { g.rotation.z = 0; parts['arm-1'].rotation.z = -2.6; parts.arm1.rotation.z = 2.6; }
  if (pose === 'lift') { parts['arm-1'].rotation.z = -2.9; parts.arm1.rotation.z = 2.9; }
  if (pose === 'bike') { g.position.y = .25; }
  g.position.set(x, 0, zz); g.rotation.y = z === 1 ? -Math.PI / 2 : rnd() * 6; g.userData = { i, zone: z, pose, parts };
  g.traverse(o => { if (o.isMesh) o.castShadow = true; });
  g.visible = false; scene.add(g); people.push(g);
});

/* ---------- Vrais modèles 3D (GLB), chargés après la scène ---------- */
// taille : la plus grande dimension horizontale (m), ou la hauteur (h) ; y : hauteur du point bas
const MODELS = [
  { kind: 'treadmill', file: 'treadmill.glb', len: 2.05 },
  { kind: 'elliptical', file: 'elliptical.glb', len: 1.9 },
  { kind: 'rack', file: 'power_rack.glb', h: 2.35 },
  { kind: 'bench', file: 'bench.glb', len: 1.3 },
  { kind: 'dumbbells', file: 'dumbbell_rack.glb', len: 2.2 },
  { kind: 'bike', file: 'spin_bike.glb', len: 1.2 },
  { kind: 'rower', file: 'rower.glb', len: 2.4 },
  { kind: 'kettlebell', file: 'kettlebell.glb', h: .32 },
  { kind: 'bag', file: 'punching_bag.glb', h: 2.25, y: 1.35, hang: true }, // chaînes comprises, pivot en haut pour le balancement
  { kind: 'box', file: 'plyo_box.glb', h: .6 },
  { kind: 'sled', file: 'sled.glb', len: 1.11 },
  { kind: 'cable', file: 'cable_cross.glb', len: 3.3 },
  { kind: 'medball', file: 'medball_rack.glb', len: 1.56 },
  { kind: 'platetree', file: 'plate_tree.glb', h: 1.4 },
];
const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const modelReady = {};
// grain « peau d'orange » de la peinture poudrée et grain fin du caoutchouc : normales dessinées
const noiseN = (n, amp, rep) => { const x = tex(256, 256, (g, w, h) => { const img = g.createImageData(w, h); for (let i = 0; i < w * h; i++) { const a = (rnd() - .5) * amp, b = (rnd() - .5) * amp; img.data[i * 4] = 128 + a; img.data[i * 4 + 1] = 128 + b; img.data[i * 4 + 2] = 255; img.data[i * 4 + 3] = 255; } g.putImageData(img, 0, 0); g.filter = 'blur(' + n + 'px)'; g.drawImage(g.canvas, 0, 0); }, [rep, rep]); x.colorSpace = THREE.NoColorSpace; return x; };
const peelN = noiseN(1.2, 90, 6), grainN = noiseN(.6, 70, 10);
// écrans des machines : interface allumée (vitesse, temps, courbe)
const screenTex = tex(256, 160, (g, w, h) => {
  const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#0d2a4a'); gr.addColorStop(1, '#06121f'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  g.fillStyle = '#7fd0ff'; g.font = 'bold 44px Arial'; g.fillText('12.5', 18, 62); g.font = '16px Arial'; g.fillStyle = '#9fb7cc'; g.fillText('km/h', 120, 60); g.fillText('24:18', 190, 30);
  g.strokeStyle = '#ff8a3a'; g.lineWidth = 3; g.beginPath(); for (let x = 0; x <= w - 30; x += 12) g.lineTo(15 + x, 130 - Math.abs(Math.sin(x * .05)) * 34 - x * .08); g.stroke();
  g.fillStyle = 'rgba(127,208,255,.18)'; for (let x = 15; x < w - 15; x += 14) g.fillRect(x, 140, 10, 8);
});
const leatherT = pbr('fabric_leather_02', 2, 2); delete leatherT.map; delete leatherT.metalnessMap;
const plyT = pbr('plywood', 1, 1);
const MACH = {
  noir_poudre: () => new THREE.MeshPhysicalMaterial({ color: '#161719', metalness: .25, roughness: .52, clearcoat: .35, clearcoatRoughness: .4, normalMap: peelN, normalScale: new THREE.Vector2(.25, .25) }),
  chrome: () => new THREE.MeshPhysicalMaterial({ color: '#eef0f2', metalness: 1, roughness: .06, envMapIntensity: 1.5 }),
  alu: () => new THREE.MeshPhysicalMaterial({ color: '#b9bdc2', metalness: 1, roughness: .26, anisotropy: .7 }),
  caoutchouc: () => new THREE.MeshStandardMaterial({ color: '#19191a', metalness: 0, roughness: .86, normalMap: grainN, normalScale: new THREE.Vector2(.35, .35) }),
  sellerie: () => new THREE.MeshPhysicalMaterial({ ...leatherT, color: '#232427', metalness: 0, roughness: 1, sheen: .4, sheenColor: new THREE.Color('#55575c'), sheenRoughness: .6 }),
  vinyle_rouge: () => new THREE.MeshPhysicalMaterial({ ...leatherT, color: '#9c141b', metalness: 0, roughness: .9, clearcoat: .45, clearcoatRoughness: .3 }),
  orange: () => new THREE.MeshPhysicalMaterial({ color: '#e0581a', metalness: 0, roughness: .4, clearcoat: .6, clearcoatRoughness: .2 }),
  plastique: () => new THREE.MeshPhysicalMaterial({ color: '#25272b', metalness: 0, roughness: .42, clearcoat: .2, clearcoatRoughness: .5, normalMap: grainN, normalScale: new THREE.Vector2(.1, .1) }),
  ecran: () => new THREE.MeshBasicMaterial({ map: screenTex, color: new THREE.Color(1.6, 1.6, 1.6), toneMapped: false }),
  contreplaque: () => new THREE.MeshStandardMaterial({ ...plyT, metalness: 0 }),
  blanc: () => new THREE.MeshPhysicalMaterial({ color: '#e4e4e0', metalness: 0, roughness: .6, clearcoat: .3 }),
  trou: () => new THREE.MeshBasicMaterial({ color: '#040404' }),
};
const machCache = {};
const prepModel = (root) => { root.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; const m = o.material; const mk = m && MACH[m.name]; if (mk) o.material = machCache[m.name] ||= mk(); else if (m && m.map) m.map.anisotropy = aniso; } }); return root; };
const fitModel = (root, spec) => {
  const bb = new THREE.Box3().setFromObject(root), sz = bb.getSize(V(0, 0, 0));
  const s = spec.h ? spec.h / sz.y : spec.len / Math.max(sz.x, sz.z);
  root.scale.setScalar(s); root.position.y -= bb.min.y * s; // pose au sol
  root.position.x -= (bb.min.x + bb.max.x) / 2 * s; root.position.z -= (bb.min.z + bb.max.z) / 2 * s;
  if (spec.hang) root.position.y -= spec.h; // le haut du modèle sur l'origine : il pend et se balance depuis son attache
  const g = new THREE.Group(); g.add(root); return g;
};
MODELS.forEach(spec => {
  if (!anchors[spec.kind]) return;
  gltf.load(A3D + 'models/' + spec.file, res => {
    const base = fitModel(prepModel(res.scene), spec);
    // le dessin en code de ce type disparaît
    items.forEach(m => { if (m.userData.kind === spec.kind) { m.userData.replaced = true; m.visible = false; } });
    anchors[spec.kind].forEach((a, i) => {
      const g = base.clone(); g.position.set(a.x, 0, a.z); g.rotation.y = a.ry;
      g.userData = { y: (spec.y || 0) + (spec.hang ? spec.h : 0), zone: a.zone, d: rnd(), kind: spec.kind + ':model' }; g.position.y = g.userData.y; g.visible = false;
      scene.add(g); items.push(g);
      if (spec.kind === 'bag') bags[i] = g;
    });
    modelReady[spec.kind] = true; update.force = true; update.grace = performance.now() + 3000;
  }, undefined, () => {}); // fichier absent : le dessin en code reste
});

/* ---------- Salle finie : murs habillés, halos de couleur, luminaires ---------- */
// habillage bas des murs (sous les vitrages, 2,6 m) : une matière par univers, comme dans une vraie salle
const WALL_H = 2.62, finish = [], washes = [], fixtures = [], ambLights = [];
const wallMat = (name, len, extra = {}) => new THREE.MeshStandardMaterial(pbr(name, len / 2.4, 1.1, { metalness: 0, transparent: true, opacity: 0, ...extra }));
const lining = (s, z0, z1, name, extra) => {
  const len = z0 - z1, m = new THREE.Mesh(new THREE.PlaneGeometry(len, WALL_H), wallMat(name, len, extra));
  m.position.set(s * (HW - .1), WALL_H / 2, (z0 + z1) / 2); m.rotation.y = -s * Math.PI / 2; scene.add(m); finish.push(m); return m;
};
[[1, -1, -6, 'painted_concrete', { color: '#8d9096' }], [1, -6, -26, 'dark_brick_wall'], [1, -26, -30, 'painted_concrete', { color: '#8d9096' }], [1, -30, -48, 'large_red_bricks', { color: '#c9b4ab' }],
 [1, -48, -52, 'painted_concrete', { color: '#8d9096' }], [1, -52, -71, 'walnut_veneer'],
 [-1, -1, -6, 'painted_concrete', { color: '#8d9096' }], [-1, -6, -34, 'whitewashed_brick', { color: '#d9d6e2' }], [-1, -34, -40, 'painted_concrete', { color: '#8d9096' }],
 [-1, -40, -54, 'painted_concrete', { color: '#4a4558' }], [-1, -54, -58, 'painted_concrete', { color: '#8d9096' }], [-1, -58, -71, 'walnut_veneer']].forEach(a => lining(...a));
// miroirs de la zone force (panneaux de 1,2 m, joints noirs)
const mirrorMat = new THREE.MeshStandardMaterial({ color: '#dfe5ec', metalness: 1, roughness: .04, transparent: true, opacity: 0 });
for (let z = -7; z > -25; z -= 1.25) { const m = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.9), mirrorMat); m.position.set(HW - .13, 1.3, z - .6); m.rotation.y = -Math.PI / 2; scene.add(m); finish.push(m); }
// halos sur les murs : lumière rasante colorée (violet côté cardio, ambre et violet côté boxe)
const washTex = tex(128, 256, (g, w, h) => { const gr = g.createRadialGradient(w / 2, h * .98, 4, w / 2, h * .98, h * .95); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(.35, 'rgba(255,255,255,.45)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, w, h); });
const wash = (s, z, hex, k = 1.1, wdt = 3.4) => { const mt = new THREE.MeshBasicMaterial({ map: washTex, color: new THREE.Color(hex).multiplyScalar(k), transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }); const m = new THREE.Mesh(new THREE.PlaneGeometry(wdt, WALL_H + .4), mt); m.position.set(s * (HW - .16), (WALL_H + .4) / 2, z); m.rotation.y = -s * Math.PI / 2; m.rotation.z = Math.PI; scene.add(m); washes.push(m); };
for (let z = -8; z >= -32; z -= 4) wash(-1, z, '#8f4dff', 1.15);            // cardio : pierre blanche baignée de violet
for (let z = -32; z >= -46; z -= 3.5) wash(1, z, z % 7 ? '#ff9a3c' : '#9b5cff', 1); // boxe : ambre et violet sur la brique
for (let z = -42; z >= -52; z -= 5) wash(-1, z, '#b84fd6', 1.3);           // biking
for (let z = -8; z >= -24; z -= 4) wash(1, z, '#ffd9a8', .55);              // force : blanc chaud sur la brique sombre
for (let z = -60; z >= -68; z -= 4) { wash(-1, z, '#ffc98a', .5); wash(1, z - 2, '#ffc98a', .5); } // bois : lumière douce
// lumières colorées sans ombre (débordent sur le sol et les machines)
[[-10.4, 2.4, -12, '#8f4dff', 9], [-10.4, 2.4, -26, '#8f4dff', 9], [10.4, 2.4, -35, '#ff9a3c', 8], [10.4, 2.4, -44, '#9b5cff', 8], [-10, 2.6, -47, '#b84fd6', 9], [-8, 3, -64, '#ffc98a', 6], [8, 3, -60, '#ffc98a', 6]]
  .forEach(([x, y, z, c, k]) => { const p = new THREE.PointLight(c, 0, 11, 2); p.position.set(x, y, z); p.userData.k = k; scene.add(p); ambLights.push(p); });
// luminaires : réglettes suspendues (cardio, force), suspensions (boxe), disques (yoga, récup), néons verticaux
const housing = new THREE.MeshStandardMaterial({ color: '#16171a', metalness: .5, roughness: .45 });
const tubeOn = new THREE.MeshBasicMaterial({ color: new THREE.Color('#fff6ea').multiplyScalar(2.6), toneMapped: false });
const warmOn = new THREE.MeshBasicMaterial({ color: new THREE.Color('#ffd7a0').multiplyScalar(2.4), toneMapped: false });
const amberOn = new THREE.MeshBasicMaterial({ color: new THREE.Color('#ffb02e').multiplyScalar(2.8), toneMapped: false });
const fx = (geo, mt, x, y, z, ry = 0) => { const m = new THREE.Mesh(geo, mt); m.position.set(x, y, z); m.rotation.y = ry; m.visible = false; scene.add(m); fixtures.push(m); return m; };
const cord = new THREE.CylinderGeometry(.006, .006, 1, 4);
for (const x of [-9.3, -6, 6.3, 9.4]) for (let z = -7.5; z > (x < 0 ? -33 : -20); z -= 2.2) {
  fx(new THREE.BoxGeometry(.12, .06, 1.6), housing, x, 4.8, z); fx(new THREE.BoxGeometry(.06, .02, 1.5), tubeOn, x, 4.765, z);
  for (const d of [-.6, .6]) { const c = fx(cord, housing, x, 5.6, z + d); c.scale.y = 1.6; }
}
for (const [x, z] of [[5.6, -40], [7.5, -40], [9.4, -40], [6, -36], [9, -36], [6.8, -45], [8.6, -45]]) {
  fx(new THREE.CylinderGeometry(.14, .34, .3, 24, 1, true), housing, x, 4.3, z); fx(new THREE.SphereGeometry(.09, 12, 8), warmOn, x, 4.2, z);
  const c = fx(cord, housing, x, 5.2, z); c.scale.y = 1.8;
}
for (const [x, z] of [[-9, -61], [-6, -61], [-9, -67], [-6, -67], [6.4, -58], [9.4, -58], [6.4, -66], [9.4, -66]]) {
  fx(new THREE.CylinderGeometry(.52, .52, .05, 32), housing, x, 4.6, z); fx(new THREE.CylinderGeometry(.47, .47, .02, 32), warmOn, x, 4.57, z);
  const c = fx(cord, housing, x, 5.3, z); c.scale.y = 1.4;
}
for (const z of [-31, -37.5, -43, -47.5]) fx(new THREE.BoxGeometry(.05, 2.2, .05), amberOn, HW - .2, 1.45, z);   // néons verticaux (boxe)
for (const z of [-6, -20, -34, -48]) { fx(new THREE.BoxGeometry(.05, 2.2, .05), amberOn, -2.75, 1.25, z); fx(new THREE.BoxGeometry(.05, 2.2, .05), amberOn, 2.75, 1.25, z); } // jalons de piste
fx(new THREE.BoxGeometry(5.4, .16, .16), housing, 7.5, 3.68, -44); // poutre des sacs
// plinthes noires sous les habillages
for (const m of finish) if (m.geometry.type === 'PlaneGeometry' && m.geometry.parameters.height === WALL_H) { const p = new THREE.Mesh(new THREE.BoxGeometry(m.geometry.parameters.width, .12, .02), housing); p.position.copy(m.position).setY(.06); p.rotation.y = m.rotation.y; p.position.x -= Math.sign(m.position.x) * .01; scene.add(p); fixtures.push(p); }
// écrans TV face aux tapis (cardio) et au-dessus du ring
const tvMat = new THREE.MeshBasicMaterial({ map: screenTex, color: new THREE.Color(1.3, 1.3, 1.3), toneMapped: false });
for (let z = -10; z > -32; z -= 7) { fx(new THREE.BoxGeometry(.06, .72, 1.25), housing, -HW + .18, 3.15, z); fx(new THREE.PlaneGeometry(1.18, .66), tvMat, -HW + .215, 3.15, z, Math.PI / 2); }
// chemins de câbles en fil d'acier (galvanisé), au-dessus des allées
const trayTex = tex(64, 64, (g, w, h) => { g.clearRect(0, 0, w, h); g.fillStyle = '#fff'; for (let i = 0; i < w; i += 16) { g.fillRect(i, 0, 3, h); g.fillRect(0, i, w, 3); } }, [1, 140]);
const trayMat = new THREE.MeshStandardMaterial({ color: '#b8bec5', metalness: .9, roughness: .35, alphaMap: trayTex, alphaTest: .5, side: THREE.DoubleSide });
for (const x of [-3.2, 3.2]) { const tr = fx(new THREE.BoxGeometry(.3, .06, LEN - 4), trayMat, x, 8.4, -LEN / 2); tr.userData.duct = true; tr.material.alphaMap.repeat.set(1, 140); for (let z = -4; z > -LEN + 2; z -= 3) { const c = fx(new THREE.CylinderGeometry(.008, .008, 1.4, 4), housing, x, 9.1, z); c.userData.duct = true; } }
// extincteurs (rouge) près des issues, réglementaires
const extMat = new THREE.MeshPhysicalMaterial({ color: '#b3121a', roughness: .35, clearcoat: .8 });
for (const [x, z] of [[-HW + .25, -3], [HW - .25, -3], [-HW + .25, -36], [HW - .25, -50]]) { fx(new THREE.CylinderGeometry(.08, .08, .5, 16), extMat, x, 1.05, z); fx(new THREE.BoxGeometry(.04, .3, .2), new THREE.MeshBasicMaterial({ color: '#d9f5e0' }), x - Math.sign(x) * .0, 1.75, z); }
// suspentes des gaines (tous les 3 m)
for (const x of [-5, 5]) for (let z = -2; z > -LEN + 2; z -= 3) { const c = fx(new THREE.CylinderGeometry(.012, .012, .7, 5), housing, x, 10.2, z); c.userData.duct = true; }

/* ---------- Chantier : vrais objets, posés selon les phases ---------- */
// fichier → parties gardées (les kits Poly Haven rangent plusieurs variantes côte à côte)
const PROPS = {
  grillage: ['modular_chainlink_fence', /^modular_chainlink_fence_double$/], poteau: ['modular_chainlink_fence', /^modular_chainlink_fence_post$/],
  barriere: ['concrete_road_barrier'], pneu: ['old_tyre'], fut: ['barrel_03'], carton: ['cardboard_box_01'], caisse: ['wooden_crate_01'],
  sacs: ['compost_bags'], poubelle_rouille: ['metal_trash_can', /^metal_trash_can_rust/], poubelle: ['metal_trash_can', /^metal_trash_can(_handle_left|_handle_right|_lid)?$/],
  diable: ['hand_truck'], bac: ['plastic_crate_01'], masse: ['sledgehammer_01'], groupe: ['portable_generator'],
  soudure: ['portable_welding_cart'], propane: ['propane_tank'], echelle: ['ladder_sectioned_01'], escabeau: ['wooden_ladder'],
  projecteur: ['flood_lights', /^flood_lights_standing_double_a_/], projecteur1: ['flood_lights', /^flood_lights_standing_single_/],
  servante: ['tool_cart'], coffre: ['metal_tool_chest'], armoire: ['power_box_01'], ciment: ['cement_bag'],
  // modélisés dans Blender (scratchpad engins.py) : échafaudage, nacelle ciseaux, chariot élévateur, benne, brouette
  echafaudage: ['echafaudage'], nacelle: ['nacelle'], chariot: ['chariot'], benne: ['benne'], brouette: ['brouette'],
};
// [objet, x, y, z, orientation, apparaît, disparaît, bascule x]
const RUIN = 4.75; // le curage emporte la ruine entre 4,75 et 5,4
const SITE = [
  // dehors : le site laissé à l'abandon
  ['barriere', -4.6, 0, 8, .12, 0, 99], ['barriere', 4.9, 0, 9.4, -.2, 0, 99], ['barriere', 6.4, 0, 9.1, -.1, 0, 99],
  ['pneu', 7.2, 0, 4.2, .3, 0, 99, Math.PI / 2], ['pneu', 7.4, .17, 4.4, 1.1, 0, 99, Math.PI / 2], ['pneu', 8.1, .3, 3.1, 0, 0, 99, .25],
  ['fut', -7.2, 0, 3.2, .4, 0, 99], ['fut', -7.9, 0, 3.9, 2, 0, 99], ['poubelle_rouille', -6.1, 0, 1.6, .5, 0, 99],
  // dedans : ce que les années ont laissé
  ['carton', -3.4, 0, -15.5, .4, 0, RUIN], ['carton', -3.1, .34, -15.6, 1, 0, RUIN], ['carton', -2.6, 0, -16.2, 2.2, 0, RUIN + .1],
  ['caisse', 4.2, 0, -19, -.5, 0, RUIN + .15], ['caisse', 4.4, .35, -19.1, -.3, 0, RUIN + .15],
  ['sacs', -6.5, 0, -24, .8, 0, RUIN + .25], ['fut', 6.8, 0, -27, 0, 0, RUIN + .3], ['fut', 7.4, 0, -26.3, 1.4, 0, RUIN + .3],
  ['pneu', -1.8, 0, -29, 0, 0, RUIN + .35, Math.PI / 2], ['poubelle_rouille', 5.6, 0, -33, 2.5, 0, RUIN + .45],
  ['caisse', -5.2, 0, -36, .9, 0, RUIN + .5], ['carton', 2.2, 0, -38, .2, 0, RUIN + .55], ['sacs', 8.5, 0, -40, -1, 0, RUIN + .6],
  // curage : on vide et on trie
  ['bac', 4.6, 0, -23.6, .2, 4.5, 5.75], ['bac', 4.9, .26, -23.7, .5, 4.5, 5.75], ['bac', 5.4, 0, -23.4, -.1, 4.5, 5.75],
  ['diable', 5.6, 0, -25.6, .6, 4.5, 5.75], ['poubelle', 6.6, 0, -28, 0, 4.5, 5.75], ['masse', 5.8, .05, -30.4, 1.2, 4.5, 5.75, Math.PI / 2],
  ['groupe', -4.2, 0, -26.5, .5, 4.5, 8.3],
  // structure : soudure, projecteurs, échelles
  ['soudure', -3.6, 0, -33.4, .5, 5.6, 7.3], ['propane', -2.7, 0, -33.8, 0, 5.6, 7.3], ['propane', -2.35, 0, -33.3, 1, 5.6, 7.3],
  ['projecteur', 3.2, 0, -29.6, -.6, 5.6, 8.3], ['projecteur1', -5.6, 0, -23.5, .7, 5.6, 8.3],
  ['echelle', -9.2, 0, -26.2, Math.PI / 2, 5.6, 7.3], ['servante', 5.2, 0, -33, -.3, 5.6, 8.3],
  // réseaux : armoire électrique, outillage
  ['armoire', -11.6, 1.1, -30, Math.PI / 2, 6.9, 99], ['escabeau', -10.4, 0, -33.6, .4, 6.9, 8.3], ['coffre', -9.9, 0, -31.6, .9, 6.9, 8.3],
  // sols : sacs de ragréage
  ['ciment', 3, 0, -17.6, .1, 8, 9.4], ['ciment', 3.05, .18, -17.7, .3, 8, 9.4], ['ciment', 3.6, 0, -18.3, 1.6, 8, 9.4], ['ciment', 3.3, .36, -17.9, -.2, 8, 9.4],
  // engins : bennes, chariots, nacelle ; échafaudages le long des murs (ils montent du sol)
  ['benne', 7.6, 0, 13, -.3, 0, 99], ['benne', -6.4, 0, -6.5, .15, 4.4, 5.9],
  ['chariot', 6.6, 0, -36.5, -.6, 4.5, 8.3], ['chariot', 7.2, 0, -12.5, 2.6, 9.5, 10.8],
  ['nacelle', -6.6, 0, -38, .1, 5.6, 8.3],
  ...[-10, -28, -46, -62].flatMap(z => [['echafaudage', -10.35, 0, z, Math.PI / 2, 5.2, 7.3], ['echafaudage', 10.35, 0, z, -Math.PI / 2, 5.2, 7.3]]),
  // équipement : livraison des machines
  ['carton', 2.2, 0, -9.5, 0, 9.5, 10.8], ['carton', 2.3, .34, -9.6, .3, 9.5, 10.8], ['carton', 2.8, 0, -10.3, 1.5, 9.5, 10.8], ['diable', 3.6, 0, -9.2, -.8, 9.5, 10.8],
];
// clôture de chantier : deux côtés et une façade ouverte sur l'allée
const fenceRun = (x0, z0, x1, z1) => {
  const len = Math.hypot(x1 - x0, z1 - z0), n = Math.round(len / 1.95), ry = Math.atan2(-(z1 - z0), x1 - x0);
  for (let k = 0; k <= n; k++) {
    const e = k / n, x = x0 + (x1 - x0) * e, z = z0 + (z1 - z0) * e; SITE.push(['poteau', x, 0, z, ry, 0, 99]);
    if (k < n) { const m = (k + .5) / n; SITE.push(['grillage', x0 + (x1 - x0) * m, 0, z0 + (z1 - z0) * m, ry, 0, 99]); }
  }
};
fenceRun(-11, 2, -11, 22); fenceRun(11, 2, 11, 22); fenceRun(-11, 22, -3.5, 22); fenceRun(3.5, 22, 11, 22);
const siteItems = [], SITE_ATTACH = []; let siteBase = null; // objets portés par un ouvrier : posés quand les deux sont prêts
{
  const files = new Set(Object.values(PROPS).map(p => p[0])), loaded = {};
  let pending = files.size;
  files.forEach(fl => gltf.load(A3D + 'models/chantier/' + fl + '.glb', g => { loaded[fl] = g.scene; if (!--pending) build(); }, undefined, () => { pending = -1; }));
  function build() {
    const base = {};
    Object.entries(PROPS).forEach(([k, [fl, keep]]) => {
      const src = loaded[fl].clone(); if (keep) src.children.slice().forEach(c => { if (!keep.test(c.name)) src.remove(c); });
      src.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(src), c = bb.getCenter(V(0, 0, 0));
      src.position.set(-c.x, -bb.min.y, -c.z); // posé au sol, centré
      src.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; const m = o.material; if (m && m.map) m.map.anisotropy = aniso; } });
      const g = new THREE.Group(); g.add(src); base[k] = g;
    });
    SITE.forEach(([k, x, y, z, ry, a, b, rx]) => {
      const g = base[k].clone(); const inner = new THREE.Group(); inner.add(g);
      if (rx) { g.rotation.x = rx; g.position.y = k === 'pneu' ? .3 : 0; if (k === 'masse') g.position.y = .05; }
      inner.position.set(x, y, z); inner.rotation.y = ry; inner.userData = { a, b, k }; inner.visible = false; scene.add(inner); siteItems.push(inner);
    });
    siteBase = base; SITE_ATTACH.forEach(fn => fn(base)); update.force = true;
  }
}

/* ---------- Personnages animés : ouvriers du chantier, puis adhérents ---------- */
// [personnage, animation, x, y, z, orientation, apparaît, disparaît, trajet {to:[x,z], v, objet}] ; y = sol sous ses pieds
const GYM = 10.3;
const CAST = [
  // diagnostic : le chef de chantier au téléphone, un technicien ausculte la dalle
  ['perso_pete', 'telephoner', 1.7, 0, -15.2, .35, 3.1, 4.5],
  ['perso_pete', 'inspecter', -2.4, 0, -19.5, .7, 3.1, 4.5],
  // curage : on pellette, on évacue à la brouette et à bras
  ['perso_pete', 'pelleter', 3.4, 0, -27.4, -2.3, 4.5, 5.75],
  ['perso_pete', 'porter', -1.4, 0, -23.5, 0, 4.5, 5.75, { to: [-1.4, -33], v: 1.1 }],
  ['perso_pete', 'pousser', 1.8, 0, -34, 0, 4.5, 5.75, { to: [1.8, -22.5], v: .8, objet: 'servante' }],
  ['perso_pete', 'brouette', -3.4, 0, -21, 0, 4.5, 5.75, { to: [-3.4, -8.5], v: .9, objet: 'brouette' }],
  // structure : soudure, contrôle, coordination
  ['perso_pete', 'travailler', -3.5, 0, -32.5, Math.PI + .5, 5.6, 7.3],
  ['perso_pete', 'inspecter', 2.4, 0, -31.4, -.6, 5.6, 7.3],
  ['perso_pete', 'telephoner', -.8, 0, -25.6, .5, 5.6, 8.3],
  // réseaux : branchement de l'armoire
  ['perso_pete', 'travailler', -10.9, 0, -30, -Math.PI / 2, 6.9, 8.3],
  ['perso_pete', 'travailler', -6.6, 4.48, -38.6, Math.PI, 5.6, 8.3], // sur la plateforme de la nacelle
  ['perso_pete', 'porter', 4.6, 0, -24, 0, 6.9, 8.3, { to: [4.6, -36], v: 1 }],
  // sols puis livraison du matériel
  ['perso_pete', 'porter', 1.4, 0, -11, 0, 8, 9.4, { to: [1.4, -21], v: 1.05 }],
  ['perso_pete', 'inspecter', -3, 0, -21, .4, 8, 9.4],
  ['perso_pete', 'porter', 4.4, 0, -9, 0, 9.5, 10.8, { to: [4.4, -17], v: 1.1 }],
  ['perso_pete', 'pousser', 6, 0, -18, 0, 9.5, 10.8, { to: [6, -9.5], v: .8, objet: 'bac' }],
  ['perso_pete', 'telephoner', .8, 0, -8.6, -.5, 9.5, 10.8],
  // la salle ouverte : les adhérents
  ['perso_david', 'courir', -9.3, .22, -8, -Math.PI / 2, GYM, 99],
  ['perso_suzie', 'courir', -9.3, .22, -12.8, -Math.PI / 2, GYM, 99],
  ['perso_shannon', 'courir', -9.3, .22, -20, -Math.PI / 2, GYM, 99],
  ['perso_david', 'squat', 7.2, 0, -12, -Math.PI / 2, GYM, 99],
  ['perso_suzie', 'squat', 9, 0, -20, -Math.PI / 2, GYM, 99],
  ['perso_shannon', 'attente', 7.8, 0, -16.5, -2.4, GYM, 99],
  ['perso_suzie', 'jumping_jacks', .4, 0, -30, 0, GYM, 99],
  ['perso_david', 'pompes', 2.6, 0, -25, Math.PI / 2, GYM, 99],
  ['perso_shannon', 'boxe', 6.6, .6, -36.4, Math.PI / 2, GYM, 99],
  ['perso_david', 'boxe', 8.4, .6, -35.6, -Math.PI / 2, GYM, 99],
  ['perso_suzie', 'sac_frappe', 5.4, 0, -43.3, Math.PI, GYM, 99],
  ['perso_david', 'sac_frappe', 8.2, 0, -43.3, Math.PI, GYM, 99],
  ['perso_suzie', 'abdos', -8.5, .03, -60, 0, GYM, 99],
  ['perso_shannon', 'abdos', -6.5, .03, -63, 0, GYM, 99],
  ['perso_suzie', 'attente', 7.4, 0, -60.5, -Math.PI / 2, GYM, 99],
];
const HEIGHT = { perso_pete: 1.8 }; // casque compris
const crowd = [], mixers = [];
{
  const chars = {}, clips = {}, need = new Set(CAST.map(c => c[0])), anims = new Set(CAST.map(c => c[1]));
  let pending = need.size + anims.size;
  const done = () => { if (--pending) return; build(); };
  need.forEach(n => gltf.load(A3D + 'models/' + n + '.glb', g => { chars[n] = g.scene; done(); }, undefined, () => { pending = -1; }));
  anims.forEach(n => gltf.load(A3D + 'models/anim/' + n + '.glb', g => { clips[n] = g.animations[0]; done(); }, undefined, () => { pending = -1; }));
  function build() {
    // hauteur réelle de chaque personnage → 1,72 m (1,80 m casqué)
    const scaleOf = {};
    Object.entries(chars).forEach(([n, s]) => {
      s.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(s); scaleOf[n] = (HEIGHT[n] || 1.72) / (bb.max.y - bb.min.y);
      s.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false; const m = o.material; if (m) { m.roughness = Math.max(.55, m.roughness ?? 1); m.metalness = 0; if (m.map) m.map.anisotropy = aniso; } } });
    });
    // chaque export Mixamo préfixe ses os différemment (mixamorig, mixamorig4…) : on renomme les pistes
    const BONE = /^mixamorig\d*:?/, prefixOf = {}, cache = {};
    Object.entries(chars).forEach(([n, s]) => s.traverse(o => { if (!prefixOf[n] && o.isBone && /Hips$/.test(o.name)) prefixOf[n] = o.name.replace(/Hips$/, ''); }));
    const clipFor = (a, n) => cache[a + n] || (cache[a + n] = (() => {
      const c = clips[a].clone();
      c.tracks.forEach(tr => { const dot = tr.name.indexOf('.'); tr.name = prefixOf[n] + tr.name.slice(0, dot).replace(BONE, '') + tr.name.slice(dot); });
      // sur place : la racine garde sa hauteur mais ne se déplace pas au sol (les marcheurs avancent par le code)
      c.tracks = c.tracks.filter(tr => !/Hips\.position$/.test(tr.name) || (tr.values = tr.values.map((v, k) => (k % 3 === 1 ? v : tr.values[k % 3])), true));
      return c;
    })());
    CAST.forEach(([n, a, x, y, z, ry, from, to, path], i) => {
      const body = SkeletonUtils.clone(chars[n]); body.scale.setScalar(scaleOf[n]);
      const g = new THREE.Group(); g.add(body); g.position.set(x, y, z); g.rotation.y = ry; g.visible = false; scene.add(g);
      const mx = new THREE.AnimationMixer(body), act = mx.clipAction(clipFor(a, n));
      act.play(); act.time = (i * .37) % clips[a].duration; act.timeScale = .92 + (i % 5) * .04; // pas de clones synchronisés
      g.userData = { from, to, mx, i };
      if (path) {
        const A = V(x, y, z), B = V(path.to[0], y, path.to[1]);
        g.userData.walk = { A, B, len: A.distanceTo(B), v: path.v, ph: (i * .29) % 1 };
        if (path.objet) (fn => (siteBase ? fn(siteBase) : SITE_ATTACH.push(fn)))(base => {
          const o = base[path.objet].clone(), H = { servante: [.85, Math.PI / 2, 0], bac: [.75, 0, 0], brouette: [1.12, 0, .12] }[path.objet];
          o.position.z = H[0]; o.rotation.y = H[1]; o.rotation.x = H[2]; g.add(o); // brancards relevés à hauteur des mains
        });
      }
      crowd.push(g); mixers.push(mx);
    });
    people.forEach(p => scene.remove(p)); people.length = 0; // les mannequins laissent la place
    update.force = true;
  }
}

/* ---------- Ombres ---------- */
scene.traverse(o => {
  if (!o.isMesh || o.isInstancedMesh) return;
  const m = o.material, glassy = m && (m.transparent && (m.opacity < .6 || m === M.glassClean || m === M.glassRuin)) || m && m.isMeshBasicMaterial || m === shaftMat;
  if (glassy) { o.userData.noAO = true; return; }
  o.castShadow = true; o.receiveShadow = true;
});
[floorRuin, floorClean, ground, apron, ...zoneFloors].forEach(m => { m.castShadow = false; m.receiveShadow = true; });
// habillages et plafond : apparaissent en fondu mais reçoivent ombres et occlusion comme des surfaces opaques
[...finish, ...liners].forEach(m => { m.castShadow = false; m.receiveShadow = true; m.userData.noAO = false; });
fixtures.forEach(m => { m.castShadow = m.material === housing && !m.userData.duct; m.receiveShadow = false; m.userData.noAO = m.material !== housing; });
// ce qui fait écran à la lumière zénithale de la salle finie (toit, arches, gaines) : coupé de la carte d'ombre une fois la salle allumée
const roofCasters = [...cleanPanels, ...liners, ...ribs, ...leds];
const zoneSpots = [[7.8, -15, 6], [7.5, -40, 5.5], [-7.6, -20, 5.5]].map(([x, z, h]) => {
  const s = new THREE.SpotLight('#fff3e6', 0, 20, Math.PI / 3.2, 1, 1.6); s.position.set(x, h + 3, z); s.target.position.set(x, 0, z);
  s.castShadow = true; s.shadow.mapSize.set(1024, 1024); s.shadow.bias = -.0003; s.shadow.normalBias = .03; s.shadow.radius = 6; s.shadow.intensity = .8; s.shadow.autoUpdate = false;
  scene.add(s, s.target); return s;
});
M.panelClean.shadowSide = M.panelRuin.shadowSide = THREE.DoubleSide;

/* ---------- Caméra : images clés du storyboard ---------- */
const K = [
  [0, V(0, 4.2, 42), V(0, 5, 0)],
  [.8, V(0, 3.2, 27), V(0, 4.6, 0)],
  [1.6, V(0, 2.5, 11), V(0, 4.2, -10)],
  [2.4, V(0, 2.2, -6), V(0, 4.6, -36)],
  [3.2, V(.6, 2.3, -9), V(0, 4.6, -38)],
  [4.3, V(0, 3.4, -11), V(0, 4.2, -40)],
  [5.0, V(-6, 2, -15), V(5, 1, -30)],
  [5.6, V(-2.5, 1.8, -20), V(3, 1.2, -34)],
  [6.3, V(0, 1.8, -22), V(0, 8.6, -36)],
  [7.0, V(0, 4.6, -5), V(0, 6, -44)],
  [7.6, V(-1.5, 6.2, -7), V(0, 4.5, -40)],
  [8.2, V(1.5, 5.6, -13), V(0, 4.2, -46)],
  [8.8, V(0, 3, -1), V(0, 4.6, -44)],
  [9.6, V(0, 3.4, -4), V(0, 4.4, -44)],
  [10.1, V(9, 4, -7), V(-2, 1, -30)],
  [10.6, V(6, 5.2, -13), V(-3, 1, -34)],
  [11.4, V(14, 30, -10), V(-7, 0, -38)],
];
const ZS = 11.4, ZE = 16, ZL = (ZE - ZS) / ZONES.length;
ZONES.forEach((Z, k) => {
  const [p, l] = Z.cam, drift = V(Z.x[0] < 0 ? .6 : -.6, .15, -1.2);
  K.push([ZS + ZL * k + ZL * .45, p, l], [ZS + ZL * (k + 1), p.clone().add(drift), l.clone().add(V(0, 0, -.6))]);
});
K.push([TOTAL, V(0, 9.5, -1), V(0, 2, -44)]);
const camPath = new THREE.CatmullRomCurve3(K.map(k => k[1]), false, 'centripetal');
const lookPath = new THREE.CatmullRomCurve3(K.map(k => k[2]), false, 'centripetal');
// courbe monotone (Fritsch-Carlson) qui associe u → position sur le trajet : la vitesse varie sans à-coups
const KU = K.map(k => k[0]), KN = K.length;
const KM = (() => { const d = [], m = []; for (let i = 0; i < KN - 1; i++) d.push(1 / (KU[i + 1] - KU[i]));
  m[0] = d[0]; m[KN - 1] = d[KN - 2]; for (let i = 1; i < KN - 1; i++) m[i] = 2 / (1 / d[i - 1] + 1 / d[i]); return m; })();
function camAt(u, pos, look) {
  u = clamp(u, 0, TOTAL); let i = 0; while (i < KN - 2 && u > KU[i + 1]) i++;
  const h = KU[i + 1] - KU[i], s = (u - KU[i]) / h, s2 = s * s, s3 = s2 * s;
  const idx = i * (2 * s3 - 3 * s2 + 1) + (i + 1) * (-2 * s3 + 3 * s2) + h * KM[i] * (s3 - 2 * s2 + s) + h * KM[i + 1] * (s3 - s2);
  const f = clamp(idx / (KN - 1)); camPath.getPoint(f, pos); lookPath.getPoint(f, look);
}

/* ---------- Textes, étiquettes, repères ---------- */
const cards = [...section.querySelectorAll('[data-from]')].map(el => ({ el, a: +el.dataset.from, b: +el.dataset.to }));
const spots = [...section.querySelectorAll('[data-spot3]')].map(el => { const [x, y, z] = el.dataset.spot3.split(',').map(Number); return { el, p: V(x, y, z), a: +el.dataset.from, b: +el.dataset.to }; });
const intro = section.querySelector('.build__intro');
const rail = [...section.querySelectorAll('[data-rail]')];
const railEl = section.querySelector('.build__rail');
const RAIL = [0, 3.2, 4.4, 5.6, 7, 8.2, 9.6, 11.4];
const bar = section.querySelector('[data-build-bar]'), day = section.querySelector('[data-build-day]'), phase = section.querySelector('[data-build-phase]');
const zonePanel = section.querySelector('.world__zone');
const skip = section.querySelector('[data-skip]');
const srcInfos = [...document.querySelectorAll('.zones [data-zinfo]')].filter(el => +el.dataset.zinfo >= 0);
srcInfos.forEach(el => zonePanel.appendChild(el.cloneNode(true)));
const zInfos = [...zonePanel.querySelectorAll('[data-zinfo]')];
const zDots = section.querySelector('.world__dots');
zDots.innerHTML = ZONES.map((Z, k) => `<button type="button" style="--c:${Z.c}" data-zgo="${k}" aria-label="${srcInfos[k] ? srcInfos[k].querySelector('h3').textContent : Z.k}"></button>`).join('');
const dots = [...zDots.children];

/* ---------- Mise à jour de la scène pour une position u ---------- */
const pos = V(0, 0, 0), look = V(0, 0, 0), tmp = V(0, 0, 0);
let mx = 0, my = 0, smx = 0, smy = 0, lastZone = -2, lastU = -1, W = 1, H = 1;
// écrit un style seulement s'il change (évite de recalculer la page à chaque image)
const setO = (el, o, ty) => { const k = Math.round(o * 100); if (el._k === k) return; el._k = k; el.style.opacity = o; el.style.visibility = o < .01 ? 'hidden' : 'visible'; if (ty !== undefined) el.style.transform = 'translate3d(0,' + ((1 - o) * ty).toFixed(1) + 'px,0)'; };
const sunCur = new THREE.Vector3(), GYM_DIR = V(.16, -1, .1).normalize(), GYM_KEY = new THREE.Color('#fff2e2');
const cPanel = new THREE.Color(), RUST = new THREE.Color('#7a4a2e'), STEEL = new THREE.Color('#2c3139');

function update(u, time) {
  const changed = Math.abs(u - lastU) > 1e-4 || update.force; lastU = u; update.force = false;
  // caméra
  camAt(u, pos, look);
  smx += (mx - smx) * .05; smy += (my - smy) * .05;
  camera.position.copy(pos).add(tmp.set(smx * .4, smy * .25, 0));
  camera.lookAt(look);
  // cadrage : après l'intro, le sujet glisse à gauche pour laisser la droite aux informations
  const off = .2 * sm(ramp(u, .7, 2));
  if (Math.abs(off - (update.off ?? -1)) > 1e-4) { update.off = off; camera.aspect = W * (1 + off) / H; camera.setViewOffset(W * (1 + off), H, W * off, 0, W, H); camera.updateProjectionMatrix(); }

  const L = sm(ramp(u, 8.8, 9.6)); // la salle s'allume
  if (changed) {
    // portes
    const door = sm(ramp(u, .9, 1.8)); doors.forEach((d, i) => { d.position.x = (i ? 1 : -1) * (2.05 + door * 4.3); });
    // ruine → chantier : les vieux panneaux partent, les neufs descendent
    const out = ramp(u, 5.6, 6.3), inn = ramp(u, 5.9, 6.9);
    ruinPanels.forEach(p => { const q = clamp(out * 1.6 - p.userData.d); p.visible = q < 1; p.position.y = sm(q) * 18; });
    cleanPanels.forEach(p => { const q = clamp(inn * 1.6 - p.userData.d); p.visible = q > 0; p.position.y = (1 - sm(q)) * 16; });
    const rr = sm(ramp(u, 5.8, 6.6)), painted = rr > .5;
    if (M.rib.userData.painted !== painted) { M.rib.userData.painted = painted; Object.assign(M.rib, painted ? { map: null, roughnessMap: null, metalnessMap: null, aoMap: null } : ribOld); M.rib.roughness = painted ? .42 : 1; M.rib.metalness = painted ? .6 : 1; M.rib.needsUpdate = true; }
    M.rib.color.set(painted ? '#2c3139' : '#8a5a40');
    const fac = sm(ramp(u, 6.2, 7)); const fresh = fac > .5;
    if (M.facade.userData.fresh !== fresh) { M.facade.userData.fresh = fresh; Object.assign(M.facade, fresh ? { map: facadeNew.map, normalMap: facadeNew.normalMap, aoMap: facadeNew.aoMap, roughnessMap: facadeNew.roughnessMap, metalnessMap: facadeNew.metalnessMap } : facadeOld); M.facade.color.set(fresh ? '#eef1f4' : '#ffffff'); M.facade.needsUpdate = true; M.door.map = M.facade.map; M.door.normalMap = M.facade.normalMap; M.door.needsUpdate = true; } backGlass.material = fac > .5 ? M.glassClean : M.glassRuin;
    // curage
    placeDebris(ramp(u, 4.5, 5.5)); debMeshes.forEach(m => (m.visible = u < 5.6));
    // diagnostic
    const scan = win(u, 3.4, 4.4, .2), sz = -lerp(1, LEN - 1, ramp(u, 3.4, 4.3));
    scanPlane.position.z = sz; scanPlane.material.opacity = .14 * scan; scanEdge.position.z = sz; scanEdge.material.opacity = scan; scanPlane.visible = scanEdge.visible = scan > 0;
    scanRibs.forEach((l, i) => { l.material.opacity = scan * (-i * BAY > sz ? .9 : 0); l.visible = scan > 0; });
    M.scanLine.opacity = scan * .45; scanGrid.visible = scan > 0;
    // échafaudages
    const sc = Math.min(sm(ramp(u, 5.2, 5.8)), 1 - sm(ramp(u, 6.9, 7.3))); scaffold.scale.y = Math.max(.001, sc); scaffold.visible = sc > 0 && !siteBase; // l'ancien fil de fer reste tant que les vrais tubes ne sont pas chargés
    // réseaux et rayons X
    const xr = win(u, 7.1, 8.0, .3);
    nets.forEach((n, i) => {
      const g = sm(ramp(u, 7.05 + i * .08, 7.75 + i * .06)); n.geometry.setDrawRange(0, Math.floor(n.userData.n * g / 3) * 3);
      const isDuct = i === 2 || i === 3; n.visible = g > 0 && (xr > .02 || isDuct);
      if (isDuct) n.material = xr > .02 ? n.userData.glow : ductMat;
    });
    const cut = Math.max(xr, win(u, 10.95, 11.75, .4) * .95); // rayons X, puis vue maquette
    M.panelClean.opacity = 1 - .85 * cut; M.facade.opacity = 1 - .7 * cut; M.panelClean.depthWrite = cut < .05; M.glassClean.opacity = .35 * (1 - .7 * cut);
    // sols et zones
    M.floorClean.opacity = sm(ramp(u, 8.2, 8.9)); floorRuin.visible = M.floorClean.opacity < 1;
    const zf = sm(ramp(u, 8.3, 9));
    zoneFloors.forEach(f => (f.material.opacity = zf));
    finish.forEach(m => { m.material.opacity = zf; m.visible = zf > 0; });
    washes.forEach(m => { m.material.opacity = L; m.visible = L > .01; });
    fixtures.forEach(m => (m.visible = m.userData.duct ? u > 7.9 && xr < .02 : zf > .5));
    ambLights.forEach(p => (p.intensity = p.userData.k * L));
    ceilMat.opacity = zf * (1 - cut); ceilMat.depthWrite = cut < .05; liners.forEach(l => (l.visible = zf > 0 && cut < .98));
    // ombres : soleil rasant pendant le chantier, lumière zénithale douce et cadrage serré dans la salle finie
    const inside0 = sm(ramp(u, 1.3, 2.4)), gym = L > .5;
    sunCur.copy(SUN_DIR).lerp(GYM_DIR, L).normalize();
    sun.target.position.set(0, 0, lerp(-30, -36, inside0)); sun.position.copy(sun.target.position).addScaledVector(sunCur, -90);
    const shc = sun.shadow.camera, hw = lerp(48, 22, inside0), hh = lerp(60, 44, inside0);
    if (shc.right !== hw) { shc.left = -hw; shc.right = hw; shc.top = hh; shc.bottom = -hh; shc.updateProjectionMatrix(); }
    sun.color.set('#ffd2a1').lerp(GYM_KEY, L);
    if (gym !== update.gymShadow) { update.gymShadow = gym; roofCasters.forEach(o => (o.castShadow = !gym)); zoneSpots.forEach(s => (s.shadow.autoUpdate = gym)); update.grace = performance.now() + 4000; } // compilation des matières : pas de bascule en mode dégradé pendant ce pic
    zoneSpots.forEach(s => (s.intensity = 60 * L));
    sun.shadow.intensity = lerp(1, .62, L); sun.shadow.radius = lerp(3, 5, L); // lumière diffuse de salle : ombres plus claires et plus douces
    gtao.blendIntensity = lerp(.9, 1.15, L); gtao.updateGtaoMaterial({ radius: lerp(.9, 1.3, L) });
    // LED : du fond vers la caméra, avec un petit vacillement à l'allumage
    leds.forEach((m, i) => { const on = ramp(u, 8.8 + (NB - i) / NB * .5, 8.86 + (NB - i) / NB * .5); m.userData.on = on; });
    stripMat.opacity = sm(ramp(u, 9.2, 9.5));
    // ambiance
    const inside = sm(ramp(u, 1.3, 2.4));
    hemi.intensity = lerp(lerp(.7, .85, inside), 1.05, L); hemi.color.set('#c9d6ea').lerp(new THREE.Color('#ffffff'), L); hemi.groundColor.set('#5a4632').lerp(new THREE.Color('#c4c9cf'), L);
    amb.intensity = .15 * inside * (1 - L) + .12 * L; fills.forEach(f => (f.intensity = 14 * L));
    sun.intensity = lerp(lerp(4.2, 2.2, inside) * (1 - .6 * L), 1.7, L);
    scene.environment = L > .5 ? envGym : inside > .5 ? envRuin : envSky;
    scene.environmentIntensity = L > .5 ? lerp(.3, .22, (L - .5) * 2) : lerp(lerp(.6, .45, inside), .3, L * 2);
    scene.fog.color.copy(FOG_DUSK).lerp(FOG_LIT, L);
    renderer.toneMappingExposure = lerp(1.08, .92, L);
    M.glassClean.emissiveIntensity = .25 * L;
    bloom.strength = lerp(lerp(.12, .3, inside), .6, L) + .35 * xr; bloom.threshold = 1.05; // seules les sources (LED, néons) dépassent 1 en HDR
    shaftMat.opacity = .3 * (1 - sm(ramp(u, 5.6, 6.6)));
    shafts.forEach(s => (s.visible = u < 6.6));
    dust.material.opacity = .7 * (1 - L);
    // équipement
    const eq = ramp(u, 9.6, 10.5);
    items.forEach(m => { const q = clamp(eq * 1.8 - m.userData.zone * .08 - m.userData.d * .3); m.visible = q > 0 && !m.userData.replaced; m.position.y = m.userData.y + (1 - backOut(q)) * 7; });
    const pv = u > 10.3; people.forEach(p => (p.visible = pv)); crowd.forEach(g => (g.visible = u >= g.userData.from && u < g.userData.to));
    siteItems.forEach(g => { const { a, b } = g.userData, s = Math.min(a > 0 ? sm(ramp(u, a, a + .15)) : 1, b < 99 ? 1 - sm(ramp(u, b - .15, b)) : 1); g.visible = s > .01; if (g.userData.k === 'echafaudage') g.scale.set(1, Math.max(.01, s), 1); else g.scale.setScalar(Math.max(.01, s)); });
  }
  // animé en continu
  leds.forEach(m => { const on = m.userData.on || 0; const f = on > 0 && on < 1 ? (Math.sin(time * 60 + m.id) > 0 ? 1 : .15) : 1; m.material.color.copy(LED_OFF).lerp(LED_ON, on * f); });
  dust.position.y = Math.sin(time * .1) * .4; dust.rotation.y = Math.sin(time * .05) * .02;
  const sp = win(u, 5.9, 6.7, .1);
  sparks.visible = sp > 0;
  if (sp > 0) { spData.forEach((s, i) => { const t = (time * .9 + s.o) % 1, w = welds[s.w]; spPos[i * 3] = w.x + s.v.x * t; spPos[i * 3 + 1] = w.y + s.v.y * t - 4.9 * t * t; spPos[i * 3 + 2] = w.z + s.v.z * t; }); spGeo.attributes.position.needsUpdate = true; }
  bags.forEach((b, i) => (b.rotation.z = Math.sin(time * 1.6 + i) * .08));
  people.forEach(p => {
    if (!p.visible) return; const { pose, parts, i } = p.userData, w = time * 7 + i;
    if (pose === 'run' || pose === 'push') { const a = Math.sin(w) * (pose === 'run' ? .7 : .45); parts.leg1.rotation.x = a; parts['leg-1'].rotation.x = -a; parts.arm1.rotation.x = -a; parts['arm-1'].rotation.x = a; p.position.y = Math.abs(Math.sin(w)) * .05; }
    else if (pose === 'bike') { const a = Math.sin(w * .8) * .5; parts.leg1.rotation.x = -.9 + a; parts['leg-1'].rotation.x = -.9 - a; parts.arm1.rotation.x = parts['arm-1'].rotation.x = -1; }
    else if (pose === 'fight') { parts.arm1.rotation.x = -1.4 + Math.max(0, Math.sin(w * .9)) * -.4; parts['arm-1'].rotation.x = -1.5; }
    else if (pose === 'lift') { const a = (Math.sin(time * 1.6 + i) * .5 + .5) * .5; parts.arm1.rotation.z = 2.9 - a; parts['arm-1'].rotation.z = -2.9 + a; }
  });
  grade.uniforms.t.value = time % 10;
  const dtA = Math.min(.1, time - (update.lastT ?? time)); update.lastT = time;
  crowd.forEach(g => {
    if (!g.visible) return; g.userData.mx.update(dtA);
    const w = g.userData.walk; if (!w) return;
    // aller-retour à vitesse de marche, toujours tourné dans le sens du pas
    const p = (time * w.v / w.len + w.ph) % 2, e = p < 1 ? p : 2 - p;
    g.position.lerpVectors(w.A, w.B, e); const d = p < 1 ? 1 : -1;
    g.rotation.y = Math.atan2((w.B.x - w.A.x) * d, (w.B.z - w.A.z) * d);
  });

  // univers : zone active
  const zk = u >= ZS && u < ZE ? clamp(Math.floor((u - ZS) / ZL), 0, ZONES.length - 1) : -1;
  const zOn = sm(ramp(u, 8.5, 9.1));
  zoneBorders.forEach((m, k) => (m.opacity = zOn * (zk < 0 ? .85 : k === zk ? 1 : .18)));
  if (zk !== lastZone) {
    lastZone = zk;
    zInfos.forEach((el, k) => el.classList.toggle('is-on', k === zk));
    dots.forEach((el, k) => el.classList.toggle('is-on', k === zk));
    section.classList.toggle('is-zones', zk >= 0);
  }

  // textes
  if (intro) setO(intro, 1 - ramp(u, .35, .95), -50);
  if (railEl) setO(railEl, ramp(u, .7, 1.4) * (1 - ramp(u, ZS - .2, ZS + .1)) + ramp(u, ZE, ZE + .3));
  // fondu enchaîné : la carte suivante n'apparaît qu'une fois la précédente presque partie
  cards.forEach(c => setO(c.el, sm(Math.min(ramp(u, c.a - .06, c.a + .14), 1 - ramp(u, c.b - .14, c.b + .06))), 18));
  spots.forEach(s => {
    let o = win(u, s.a, s.b, .18);
    if (o > 0) { tmp.copy(s.p).project(camera); const sx = (tmp.x * .5 + .5) * W, sy = (-tmp.y * .5 + .5) * H;
      // la colonne de droite est réservée aux textes : étiquette retournée vers la gauche, puis masquée
      if (tmp.z > 1 || sx < 0 || sy < H * .1 || sy > H * .95 || sx > W * .6) o = 0; else { s.el.style.transform = `translate3d(${sx}px,${sy}px,0)`; const left = sx > W * .38; if (s.left !== left) { s.left = left; s.el.classList.toggle('spot--l', left); } } }
    const k = Math.round(o * 100); if (s.el._k !== k) { s.el._k = k; s.el.style.opacity = o; s.el.style.setProperty('--draw', o); s.el.style.visibility = o < .01 ? 'hidden' : 'visible'; }
  });
  let ri = 0; RAIL.forEach((r, i) => { if (u >= r - .05) ri = i; });
  if (ri !== update.ri) { update.ri = ri; rail.forEach((r, i) => { r.classList.toggle('is-active', i === ri); r.classList.toggle('is-done', i < ri); }); if (phase && rail[ri]) phase.textContent = rail[ri].dataset.label; }
  if (changed) {
    if (bar) bar.style.transform = `scaleY(${(u / TOTAL).toFixed(3)})`;
    if (skip) setO(skip, ramp(u, .6, 1));
    const dv = String(Math.round(ramp(u, 2.4, 11.4) * 120)).padStart(3, '0'); if (day && day.textContent !== dv) day.textContent = dv;
  }
}

/* ---------- Taille, boucle, scroll ---------- */
function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  W = w; H = h;
  renderer.setSize(w, h, false); composer.setSize(w, h);
  bloom.resolution.set(w / 2, h / 2);
  camera.fov = w / h < 1.2 ? 60 : 50; update.off = -1; camera.aspect = w / h; camera.updateProjectionMatrix();
}
resize();
addEventListener('resize', resize);
addEventListener('pointermove', e => { mx = (e.clientX / innerWidth - .5) * 2; my = (e.clientY / innerHeight - .5) * -2; }, { passive: true });

let target = 0, cur = 0, visible = true, first = true;
const clock = new THREE.Clock();
let lastT = 0, slow = 0, useBloom = true;
function loop(now) {
  requestAnimationFrame(loop);
  if (!visible || document.hidden) { lastT = 0; return; }
  const dt = lastT ? Math.min(.1, (now - lastT) / 1000) : 1 / 60; lastT = now;
  // lissage du scroll indépendant de la cadence (même ressenti à 30 ou 120 images/s)
  cur += (target - cur) * (1 - Math.pow(1 - .085, dt * 60));
  if (Math.abs(target - cur) < 1e-4) cur = target;
  update(cur, clock.getElapsedTime());
  // machine lente (plus de 45 ms par image pendant ~2 s) : on coupe le halo lumineux
  // machine lente : on retire d'abord l'occlusion ambiante, puis le halo et les ombres douces
  if (dt > .045 && now > (update.grace || 8000)) { if (++slow > 50) { slow = 0; if (gtao.enabled) gtao.enabled = false; else if (useBloom) { useBloom = false; renderer.setPixelRatio(1); renderer.shadowMap.type = THREE.PCFShadowMap; resize(); } } } else slow = Math.max(0, slow - 1);
  if (useBloom) composer.render(); else renderer.render(scene, camera);
  if (first) { first = false; section.classList.add('is-ready'); }
}

const { gsap, ScrollTrigger } = window;
gsap.registerPlugin(ScrollTrigger);
const st = ScrollTrigger.create({
  trigger: section, start: 'top top',
  end: () => '+=' + innerHeight * TOTAL * SCREENS_PER_UNIT,
  pin: stage, pinSpacing: true, refreshPriority: 10,
  onUpdate: s => { target = s.progress * TOTAL; }
});
// créé après les autres déclencheurs (module chargé plus tard) mais placé avant eux dans la page
ScrollTrigger.sort();
ScrollTrigger.refresh();
new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(section);
const goTo = u => { const y = st.start + (u / TOTAL) * (st.end - st.start); window.KTLenis ? window.KTLenis.scrollTo(y, { duration: 1.6 }) : scrollTo({ top: y, behavior: 'smooth' }); };
dots.forEach(d => d.addEventListener('click', () => goTo(ZS + ZL * (+d.dataset.zgo + .7))));
// le lien « Univers » du menu mène à la visite des zones
document.addEventListener('click', e => { const a = e.target.closest('a[href="#univers"]'); if (!a) return; e.preventDefault(); e.stopImmediatePropagation(); goTo(10.8); }, true);
if (skip) skip.addEventListener('click', () => { const y = st.end + 2; window.KTLenis ? window.KTLenis.scrollTo(y, { duration: 1.2 }) : scrollTo({ top: y }); });
update(0, 0);
requestAnimationFrame(loop);
window.KTWorld = { TOTAL, goTo, get u() { return cur; } };
if (/[?&]debug/.test(location.search)) window.KTWorld.dbg = { scene, camera, renderer, composer, bloom, gtao, M };
