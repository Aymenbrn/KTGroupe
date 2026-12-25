"""Calcule les corps des sportifs à partir des données MakeHuman/MPFB2 (licence CC0) :
sportifs-corps.py <dossier mpfb2> assets/3d/sportifs/corps.npz
Les données viennent du paquet Python « anny » (dossier anny/data/mpfb2)."""
import gzip, itertools, json, os, sys
import numpy as np

SRC, OUT = sys.argv[1:3]
# nom : genre, muscle, poids (0 à 1), origines (africaine, asiatique, caucasienne), taille en mètres, proportions, poitrine
PEOPLE = {
    'halteres': ('male', .82, .50, (.9, 0, .1), 1.84, .8, 0), 'kettlebell': ('female', .74, .42, (0, .1, .9), 1.71, .8, .45),
    'course1': ('male', .56, .42, (0, 0, 1), 1.81, .7, 0), 'course2': ('female', .66, .38, (.7, 0, .3), 1.69, .8, .4),
    'course3': ('male', .55, .52, (0, 1, 0), 1.75, .6, 0), 'squat': ('male', .88, .58, (0, 0, 1), 1.82, .7, 0),
    'couche': ('male', .85, .52, (.35, .25, .4), 1.78, .7, 0), 'velo1': ('female', .60, .45, (0, .9, .1), 1.66, .7, .4),
    'velo2': ('male', .60, .50, (.2, 0, .8), 1.79, .6, 0), 'traction': ('male', .84, .42, (.6, 0, .4), 1.79, .8, 0),
}
# visages : âge (0 = jeune, 1 = âgé) puis réglages fins, pour dix têtes différentes
FACES = {
    'halteres': (.22, {'head/head-square': .4, 'nose/nose-scale-horiz-incr': .3, 'chin/chin-width-incr': .4, 'mouth/mouth-scale-horiz-incr': .3, 'cheek/*-cheek-bones-incr': .4}),
    'kettlebell': (.10, {'head/head-oval': .5, 'nose/nose-point-up': .3, 'nose/nose-hump-incr': .15, 'mouth/mouth-lowerlip-volume-incr': .4, 'cheek/*-cheek-bones-incr': .5, 'eyes/*-eye-scale-incr': .2}),
    'course1': (.28, {'head/head-rectangular': .5, 'nose/nose-hump-incr': .5, 'nose/nose-scale-vert-incr': .3, 'chin/chin-prominent-incr': .3, 'cheek/*-cheek-volume-decr': .5, 'mouth/mouth-upperlip-height-decr': .3}),
    'course2': (.10, {'head/head-diamond': .4, 'chin/chin-height-decr': .2, 'cheek/*-cheek-bones-incr': .5, 'mouth/mouth-lowerlip-volume-incr': .3, 'eyes/*-eye-scale-incr': .2}),
    'course3': (.18, {'head/head-round': .3, 'chin/chin-width-incr': .2, 'nose/nose-scale-depth-incr': .3, 'cheek/*-cheek-volume-decr': .3}),
    'squat': (.32, {'head/head-square': .6, 'nose/nose-scale-horiz-incr': .3, 'nose/nose-curve-convex': .3, 'chin/chin-width-incr': .4, 'chin/chin-cleft-incr': .3}),
    'couche': (.20, {'head/head-oval': .3, 'nose/nose-hump-incr': .3, 'chin/chin-prominent-incr': .3, 'cheek/*-cheek-volume-decr': .3}),
    'velo1': (.12, {'head/head-oval': .6, 'chin/chin-triangle': .3, 'nose/nose-point-width-decr': .3, 'mouth/mouth-scale-horiz-incr': .2}),
    'velo2': (.36, {'head/head-rectangular': .3, 'nose/nose-scale-vert-incr': .3, 'nose/nose-point-down': .3, 'cheek/*-cheek-inner-decr': .4, 'chin/chin-jaw-drop-incr': .2}),
    'traction': (.16, {'head/head-triangular': .4, 'nose/nose-scale-horiz-incr': .2, 'chin/chin-prominent-incr': .3, 'cheek/*-cheek-bones-incr': .4}),
}
TETE = .92
T = os.path.join(SRC, 'targets')
V, VT, F, FT, grp = [], [], [], [], ''
keep = ('body', 'helper-tights', 'helper-l-eye', 'helper-r-eye', 'helper-hair')
groups = {k: [] for k in keep}
for l in open(os.path.join(SRC, '3dobjs', 'base.obj')):
    p = l.split()
    if not p: continue
    if p[0] == 'v': V.append([float(x) for x in p[1:4]])
    elif p[0] == 'vt': VT.append([float(x) for x in p[1:3]])
    elif p[0] == 'g': grp = p[1]
    elif p[0] == 'f' and grp in groups: groups[grp].append([[int(a) for a in q.split('/')] for q in p[1:]])
V = np.array(V); n = len(V)


def target(path):
    d = np.zeros((n, 3)); f = os.path.join(T, path + '.target.gz')
    if not os.path.exists(f): print('absent', path); return d
    a = np.array([[float(x) for x in l.split()] for l in gzip.open(f, 'rt') if l.strip() and l[0] != '#'])
    if len(a): d[a[:, 0].astype(int)] = a[:, 1:4]
    return d


def two(v, lo, mid, hi): return {mid: 1 - abs(v - .5) * 2, (hi if v > .5 else lo): abs(v - .5) * 2}


weights = json.load(open(os.path.join(SRC, 'rigs/standard/weights.game_engine.json')))['weights']
HEAD = np.array([int(a[0]) for a in weights['head'] if a[1] > .5])
from PIL import Image
im = np.asarray(Image.open(os.path.join(SRC, 'textures', 'mpfb_aureolae.jpg')).convert('L')); nb = {}; AREO = set()
for f in groups['body']:
    ids = [q[0] - 1 for q in f]
    if any(im[min(2047, int((1 - VT[q[1] - 1][1]) * 2048)), min(2047, int(VT[q[1] - 1][0] * 2048))] > 60 for q in f): AREO |= set(ids)
    for i in range(len(ids)): nb.setdefault(ids[i], set()).update((ids[i - 1], ids[(i + 1) % len(ids)]))
AREO = np.array(sorted(AREO)); RING = np.array([(sorted(nb[i]) * 6)[:12] for i in AREO])
pts = {}
rig = json.load(open(os.path.join(SRC, 'rigs/standard/rig.game_engine.json')))
cubes = {k: v for k, v in json.load(open(os.path.join(SRC, 'mesh_metadata/basemesh_vertex_groups.json'))).items() if k.startswith('joint')}
def joint(P, h):
    if h['strategy'] == 'CUBE': ix = [i for a, b in cubes[h['cube_name']] for i in range(a, b + 1)]
    elif h['strategy'] == 'VERTEX': ix = [h['vertex_index']]
    else: ix = h['vertex_indices']
    return P[ix].mean(0)


bones = list(rig); out = {}
for name, (g, mu, we, race, height, prop, cup) in PEOPLE.items():
    P = V.copy()
    for r, w in zip(('african', 'asian', 'caucasian'), race):
        if w: P += w * target(f'macrodetails/{r}-{g}-young')
    for (m, wm), (q, wq) in itertools.product(two(mu, 'minmuscle', 'averagemuscle', 'maxmuscle').items(), two(we, 'minweight', 'averageweight', 'maxweight').items()):
        w = wm * wq
        if w < 1e-6: continue
        P += w * target(f'macrodetails/universal-{g}-young-{m}-{q}')
        P += w * abs(prop - .5) * 2 * target(f'macrodetails/proportions/{g}-young-{m}-{q}-idealproportions')
        if g == 'female': P += w * abs(cup - .5) * 2 * target(f'breast/female-young-{m}-{q}-{"mincup" if cup < .5 else "maxcup"}-averagefirmness')
    age, fine = FACES[name]; rmain = ('african', 'asian', 'caucasian')[int(np.argmax(race))]
    for r, w in zip(('african', 'asian', 'caucasian'), race):      # traits plus mûrs, tête seulement
        if w: P[HEAD] += age * w * (target(f'macrodetails/{r}-{g}-old') - target(f'macrodetails/{r}-{g}-young'))[HEAD]
    for k, w in fine.items():
        for q in ('l', 'r') if '*' in k else ('',): P += w * (.88 if q == 'r' else 1.) * target(k.replace('*', q))   # légère asymétrie
    if g == 'female': P += target('breast/nipple-size-decr') + target('breast/nipple-point-decr')
    for q in ('left', 'right'): P += .13 * target(f'expression/units/{rmain}/eye-{q}-closure')                    # regard posé, paupières détendues
    P += .25 * target(f'expression/units/{rmain}/eyebrows-left-down') + .20 * target(f'expression/units/{rmain}/eyebrows-right-down')
    dess = max(0., (mu - .5) * 2) * (.45 if g == 'female' else 1.)                                                # muscles dessinés selon l'entraînement
    for q in 'lr':
        for k, w in (('arms/{}-upperarm-shoulder-muscle-incr', .55), ('arms/{}-upperarm-muscle-incr', .50), ('arms/{}-lowerarm-muscle-incr', .45), ('legs/{}-upperleg-muscle-incr', .35), ('legs/{}-lowerleg-muscle-incr', .50)): P += dess * w * target(k.format(q))
    P += dess * .45 * target('torso/torso-muscle-dorsi-incr') + (dess * .40 * target('torso/torso-muscle-pectoral-incr') if g == 'male' else 0)
    P = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)                  # repère Blender, visage vers -Y
    b = P[:13380]; P[:, 2] -= b[:, 2].min(); P *= height / (b[:, 2].max() - b[:, 2].min())
    c = joint(P, rig['head']['head']); y0 = joint(P, rig['neck_01']['head'])[2]; u = np.clip((P[:, 2] - y0) / (c[2] - y0), 0, 1)     # tête au 1/7,5 de la taille, comme un adulte
    u = np.where(np.hypot(P[:, 0], P[:, 1] - c[1]) < .19, u * u * (3 - 2 * u), 0)[:, None]; P += (c + (P - c) * TETE - P) * u
    for _ in range(30): P[AREO] = P[RING].mean(1) * .5 + P[AREO] * .5     # poitrine lisse : elle est toujours couverte
    pts[name] = P
    out['J_' + name] = np.array([[joint(P, rig[k]['head']), joint(P, rig[k]['tail'])] for k in bones], np.float32)

used = sorted({q[0] - 1 for k in keep for f in groups[k] for q in f}); re = {v: i for i, v in enumerate(used)}
for name, P in pts.items(): out['V_' + name] = np.round(P[used] * 1e4).astype(np.int16)      # au dixième de millimètre
VT = np.array(VT)
for k in keep:
    f = groups[k]; out['F_' + k] = np.array([[re[q[0] - 1] for q in (p + p[:1])[:4]] for p in f], np.int32)
    out['T_' + k] = np.round(VT[[[q[1] - 1 for q in (p + p[:1])[:4]] for p in f]] * 65535).astype(np.uint16)
W = np.zeros((n, len(bones)), np.float32)
for k, v in json.load(open(os.path.join(SRC, 'rigs/standard/weights.game_engine.json')))['weights'].items():
    a = np.array(v)
    if len(a): W[a[:, 0].astype(int), bones.index(k)] = a[:, 1]
W = W[used]; print('sans poids', [(k, int((W[np.unique(out['F_' + k])].sum(1) == 0).sum())) for k in keep])
ix = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, ix, 1); w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
out.update(WI=ix.astype(np.uint8), WW=np.round(w * 255).astype(np.uint8), bones=np.array(bones), parents=np.array([rig[k]['parent'] for k in bones]), rolls=np.array([rig[k]['roll'] for k in bones], np.float32))
# zones de peau (lèvres, paupières, ongles, oreilles) : masques MPFB2 lus aux sommets
body = np.array([[re[q[0] - 1] for q in (p + p[:1])[:4]] for p in groups['body']]); uv = VT[[[q[1] - 1 for q in (p + p[:1])[:4]] for p in groups['body']]]
for k in ('lips', 'eyelids', 'fingernails', 'ears', 'inside-mouth'):
    im = np.asarray(Image.open(os.path.join(SRC, 'textures', f'mpfb_{k}.jpg')).convert('L')); m = np.zeros(len(used)); h, w_ = im.shape
    np.maximum.at(m, body.ravel(), im[np.clip(((1 - uv[..., 1]) * h).astype(int), 0, h - 1), np.clip((uv[..., 0] * w_).astype(int), 0, w_ - 1)].ravel()); out['M_' + k] = m.astype(np.uint8)
np.savez_compressed(OUT, **out); print(len(used), 'sommets', round(os.path.getsize(OUT) / 1e6, 2), 'Mo', {k: len(groups[k]) for k in keep})
