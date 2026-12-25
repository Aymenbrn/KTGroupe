"""Sportifs de la salle finie : corps MakeHuman (CC0, assets/3d/sportifs/corps.npz) habillés, coiffés,
chaussés et animés ici. Utilisé par hangar_film.py ; chaque mouvement boucle en 5 secondes.
Repère d'une personne : regard vers -Y, gauche vers +X, sol à z = 0."""
import math, os, random
import bpy, numpy as np
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = np.load(os.path.join(HERE, '..', 'sportifs', 'corps.npz'))
CAPT = {k: v for k, v in np.load(os.path.join(HERE, '..', 'sportifs', 'mouvements.npz')).items()}   # mouvements captés
PERIODE, IPS = 5., 30                                             # durée d'une boucle (s), images par seconde
BONES = [str(b) for b in DATA['bones']]; PAR = {b: str(p) for b, p in zip(BONES, DATA['parents'])}; BI = {b: i for i, b in enumerate(BONES)}
ORDER = []
def _o(p):
    for b in BONES:
        if PAR[b] == p: ORDER.append(b); _o(b)
_o('')
WI, WW = DATA['WI'].astype(int), DATA['WW'].astype(float); WW /= WW.sum(1, keepdims=True)
TISSUS = os.environ.get('KT_TISSUS', os.path.join(HERE, '..', 'sportifs'))   # plis calculés par tissus.py
SOLE = .024                                                        # épaisseur de semelle sous le pied
v3 = lambda *a: np.array(a, float)
nz = lambda v: v / (np.linalg.norm(v) + 1e-12)
clamp = lambda x, a=0., b=1.: min(b, max(a, x))


def rot(axis, a):
    x, y, z = nz(np.asarray(axis, float)); c, s = math.cos(a), math.sin(a); t = 1 - c
    return np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y], [t * x * y + s * z, t * y * y + c, t * y * z - s * x], [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])
RX, RY, RZ = (lambda a: rot((1, 0, 0), math.radians(a))), (lambda a: rot((0, 1, 0), math.radians(a))), (lambda a: rot((0, 0, 1), math.radians(a)))
def frame(d, h): d = nz(d); h = nz(h - d * (h @ d)); return np.stack([d, h, np.cross(d, h)], 1)
def twist(R, ax):
    """part de la rotation R autour de l'axe ax, en radians"""
    q = Matrix(R.tolist()).to_quaternion(); a = 2 * math.atan2(float(np.dot([q.x, q.y, q.z], ax)), q.w); return (a + math.pi) % (2 * math.pi) - math.pi


# ---------------------------------------------------------------- matières
class Nodes:
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear()
    def n(s, k, i=None, **a):
        q = s.t.nodes.new('ShaderNode' + k)
        for x, v in a.items(): setattr(q, x, v)
        for x, v in (i or {}).items():
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, q.inputs[x])
            else: q.inputs[x].default_value = v
        return q
    def end(s, shader): s.t.links.new(shader, s.n('OutputMaterial').inputs[0]); fadeable(s.m); return s.m
def fadeable(m):
    """opacité pilotée par l'alpha de l'objet : la personne et son matériel apparaissent en fondu"""
    t = m.node_tree; out = next(q for q in t.nodes if q.type == 'OUTPUT_MATERIAL'); src = out.inputs[0].links[0].from_socket
    mix = t.nodes.new('ShaderNodeMixShader'); inf = t.nodes.new('ShaderNodeObjectInfo'); tr = t.nodes.new('ShaderNodeBsdfTransparent')
    t.links.new(inf.outputs['Alpha'], mix.inputs[0]); t.links.new(tr.outputs[0], mix.inputs[1]); t.links.new(src, mix.inputs[2]); t.links.new(mix.outputs[0], out.inputs[0]); return m
def rgb(c): return (*c, 1.)
def skin(tone, hair):
    """peau : marbrures, rougeurs, lèvres, ongles, ombre de barbe, pores et zones plus grasses"""
    M = Nodes('peau'); at = M.n('Attribute', attribute_name='rest').outputs['Vector']; split = lambda k: M.n('SeparateColor', i={0: M.n('Attribute', attribute_name=k).outputs['Color']}).outputs
    scalp, lips, red = split('masque')[:3]; stub, nail, lid = split('masque2')[:3]; lum = sum(tone) / 3; deep = lum < .2
    noise = lambda sc, d=3., r=.5: M.n('TexNoise', i={'Vector': at, 'Scale': sc, 'Detail': d, 'Roughness': r}).outputs[0]
    rng = lambda x, a, b, lo=0., hi=1.: M.n('MapRange', {0: x, 1: a, 2: b, 3: lo, 4: hi}).outputs[0]
    mul = lambda a, b: M.n('Math', {0: a, 1: b}, operation='MULTIPLY').outputs[0]
    mix = lambda f, a, b: M.n('Mix', {0: f, 6: a, 7: rgb(b) if isinstance(b, tuple) else b}, data_type='RGBA').outputs[2]
    t = lambda r, g, b: tuple(min(1., x * k) for x, k in zip(tone, (r, g, b)))
    c = mix(rng(noise(7., 4.), .35, .68), rgb(tone), t(.86, .76, .72)); c = mix(rng(noise(38., 5., .65), .45, .72, 0, .45), c, t(.92, .70, .66)); c = mix(rng(noise(160., 2.), .60, .74, 0, .35), c, t(.66, .52, .46))
    c = mix(mul(red, .55 if not deep else .35), c, t(.98, .55, .50) if not deep else t(.72, .55, .52)); c = mix(mul(lid, .30), c, t(.70, .52, .52))
    c = mix(mul(lips, .75), c, t(.74, .40, .42) if not deep else t(.62, .42, .44)); c = mix(mul(nail, .6), c, t(1.15, .98, .95) if not deep else t(1.7, 1.6, 1.7))
    dots = M.n('TexVoronoi', i={'Vector': at, 'Scale': 620.}).outputs[0]; c = mix(mul(stub, rng(dots, .15, .55, .75, .25)), c, tuple(.5 * h + .22 * q for h, q in zip(hair, tone)))
    c = mix(scalp, c, tuple(.55 * h + .18 * q for h, q in zip(hair, tone)))
    ro = M.n('Math', {0: rng(noise(22., 3.), .3, .7, .40, .56), 1: mul(lips, .12)}, operation='SUBTRACT').outputs[0]
    pores = M.n('TexVoronoi', i={'Vector': at, 'Scale': 900.}).outputs[0]
    b = M.n('Bump', {'Strength': .35, 'Distance': .0012, 'Height': noise(75., 4., .6)}).outputs[0]; b = M.n('Bump', {'Strength': .22, 'Distance': .0004, 'Height': pores, 'Normal': b}).outputs[0]
    return M.end(M.n('BsdfPrincipled', {'Base Color': c, 'Roughness': ro, 'Subsurface Weight': 1., 'Subsurface Radius': (1., .36, .18), 'Subsurface Scale': .0055 if not deep else .003, 'Specular IOR Level': .40, 'Normal': b}).outputs[0])
def eye(iris):
    """œil : pupille, iris strié, limbe sombre, blanc légèrement veiné ; angle depuis l'axe du regard dans « masque »"""
    M = Nodes('oeil'); a = M.n('SeparateColor', i={0: M.n('Attribute', attribute_name='masque').outputs['Color']}).outputs[0]; at = M.n('Attribute', attribute_name='rest').outputs['Vector']
    k = M.n('ValToRGB', {0: a}); e = k.color_ramp.elements; li = tuple(min(1, x * 1.7 + .01) for x in iris); dk = tuple(x * .30 for x in iris)
    stops = [(0, (.002,) * 3), (.060, (.002,) * 3), (.068, li), (.120, iris), (.150, dk), (.172, (.50, .44, .41)), (.30, (.60, .52, .48)), (1, (.50, .30, .26))]
    while len(e) < len(stops): e.new(.5)
    for q, (x, c) in zip(e, stops): q.position = x; q.color = rgb(c)
    n = M.n('TexNoise', i={'Vector': at, 'Scale': 1500., 'Detail': 2.}).outputs[0]; c = M.n('Mix', {0: M.n('MapRange', {0: n, 1: .4, 2: .7, 4: .35}).outputs[0], 6: k.outputs[0], 7: rgb((.20, .10, .08))}, data_type='RGBA').outputs[2]
    return M.end(M.n('BsdfPrincipled', {'Base Color': c, 'Roughness': .06, 'Coat Weight': 1., 'Coat Roughness': .02, 'Subsurface Weight': .2, 'Subsurface Scale': .002}).outputs[0])
def cloth(c, rough=.85, sheen=.25, fold=.5, scale=7., second=None, seam=.018):
    """tissu : trame, bord-côte et double couture ; les plis viennent de la simulation (tissus.py)"""
    M = Nodes('tissu'); at = M.n('Attribute', attribute_name='rest').outputs['Vector']; ms = M.n('SeparateColor', i={0: M.n('Attribute', attribute_name='masque').outputs['Color']}).outputs
    st = M.n('Mapping', {'Vector': at, 'Scale': (1.5, 1.5, .8)}).outputs[0]; a = M.n('TexNoise', {'Vector': st, 'Scale': scale * 2, 'Detail': 2., 'Roughness': .4, 'Distortion': .5}).outputs[0]
    w = M.n('TexVoronoi', {'Vector': at, 'Scale': 700.}).outputs[0]; h = M.n('TexNoise', {'Vector': at, 'Scale': 55., 'Detail': 4.}).outputs[0]
    d = M.n('Math', {0: ms[0], 1: .1}, operation='MULTIPLY').outputs[0]   # distance au bord, en mètres
    near = lambda x, e: M.n('MapRange', {0: M.n('Math', {0: M.n('Math', {0: d, 1: x}, operation='SUBTRACT').outputs[0]}, operation='ABSOLUTE').outputs[0], 1: 0., 2: e, 3: 1., 4: 0.}).outputs[0]
    line = M.n('Math', {0: near(seam, .0016), 1: near(seam + .005, .0016)}, operation='MAXIMUM').outputs[0]
    b = M.n('Bump', {'Strength': fold * .30, 'Distance': .010, 'Height': a}).outputs[0]; b = M.n('Bump', {'Strength': .5, 'Distance': -.0015, 'Height': line, 'Normal': b}).outputs[0]; b = M.n('Bump', {'Strength': .3, 'Distance': .0005, 'Height': w, 'Normal': b}).outputs[0]
    col = M.n('Mix', {0: M.n('MapRange', {0: h, 1: .3, 2: .7}).outputs[0], 6: rgb(tuple(x * .90 for x in c)), 7: rgb(c)}, data_type='RGBA').outputs[2]
    if second: col = M.n('Mix', {0: ms[2], 6: col, 7: rgb(second)}, data_type='RGBA').outputs[2]
    col = M.n('Mix', {0: M.n('Math', {0: line, 1: .30}, operation='MULTIPLY').outputs[0], 6: col, 7: rgb(tuple(x * .45 for x in c))}, data_type='RGBA').outputs[2]
    return M.end(M.n('BsdfPrincipled', {'Base Color': col, 'Roughness': rough, 'Sheen Weight': sheen, 'Sheen Roughness': .4, 'Specular IOR Level': .25, 'Normal': b}).outputs[0])
def plain(name, c, rough=.5, coat=0.): M = Nodes(name); return M.end(M.n('BsdfPrincipled', {'Base Color': rgb(c), 'Roughness': rough, 'Coat Weight': coat}).outputs[0])
def shoemat(c, accent):
    """tige de chaussure : maille, renfort de talon et de pointe, une bande inclinée ; masque = (longueur, hauteur)"""
    M = Nodes('chaussure'); k = M.n('SeparateColor', i={0: M.n('Attribute', attribute_name='masque').outputs['Color']}).outputs; at = M.n('Attribute', attribute_name='rest').outputs['Vector']
    op = lambda o, a, b: M.n('Math', {0: a, 1: b}, operation=o).outputs[0]; st = lambda x, a, b: M.n('MapRange', {0: x, 1: a, 2: b}).outputs[0]
    cap = op('MAXIMUM', op('MAXIMUM', st(k[0], .22, .19), st(k[0], .88, .90)), st(k[1], .20, .17)); u = op('ADD', k[0], op('MULTIPLY', k[1], .16)); band = op('MULTIPLY', st(u, .40, .41), st(u, .52, .51)); band = op('MULTIPLY', band, st(k[1], .82, .78))
    col = M.n('Mix', {0: op('MULTIPLY', cap, .8), 6: rgb(c), 7: rgb(tuple(x * .62 for x in c))}, data_type='RGBA').outputs[2]; col = M.n('Mix', {0: band, 6: col, 7: rgb(accent)}, data_type='RGBA').outputs[2]
    w = M.n('TexVoronoi', {'Vector': at, 'Scale': 420.}).outputs[0]; b = M.n('Bump', {'Strength': .4, 'Distance': .0008, 'Height': w}).outputs[0]; b = M.n('Bump', {'Strength': .6, 'Distance': .0015, 'Height': op('MAXIMUM', cap, band), 'Normal': b}).outputs[0]
    return M.end(M.n('BsdfPrincipled', {'Base Color': col, 'Roughness': .7, 'Sheen Weight': .15, 'Normal': b}).outputs[0])
def hairmat(c):                                                     # teinte légèrement différente d'une mèche à l'autre
    M = Nodes('cheveux'); r = M.n('HairInfo').outputs['Random']; col = M.n('Mix', {0: r, 6: rgb(tuple(x * .65 for x in c)), 7: rgb(tuple(min(1, x * 1.5 + .003) for x in c))}, data_type='RGBA').outputs[2]
    return M.end(M.n('BsdfPrincipled', {'Base Color': col, 'Roughness': .45, 'Specular IOR Level': .22}).outputs[0])


IMPL = {'a': [0, .40, .66, .84, .98, 1.12, 1.24, 1.33, 1.42, 1.60, 1.78, 2.0, 2.4, math.pi],     # ligne d'implantation : azimut depuis le front
        'h': [.270, .262, .285, .370, .490, .650, .900, .880, .690, .660, .800, 1.02, 1.12, 1.16], 'f': [.262, .258, .275, .345, .450, .570, .780, .720, .690, .660, .790, .98, 1.08, 1.12]}

def refine(V, F, extra, ix, w):
    """une subdivision de Catmull-Clark simplifiée : positions, attributs et poids"""
    ed = {}; fc = []; n = len(V); E = []
    F = [tuple(dict.fromkeys(int(i) for i in f)) for f in F]
    def e(i, j):
        k = (min(i, j), max(i, j))
        if k not in ed: ed[k] = n + len(E); E.append(k)
        return ed[k]
    Fe = [[e(f[i], f[(i + 1) % len(f)]) for i in range(len(f))] for f in F]; m = n + len(E); E = np.array(E)
    cen = lambda A: np.array([A[list(f)].mean(0) for f in F]); up = lambda A: np.vstack([A, A[E].mean(1), cen(A)])
    D = np.zeros((n, len(BONES))); np.put_along_axis(D, ix, w, 1); D = up(D); i4 = np.argsort(-D, 1)[:, :4]; w4 = np.take_along_axis(D, i4, 1); w4 /= w4.sum(1, keepdims=True)
    for q, (f, g) in enumerate(zip(F, Fe)):
        for i in range(len(f)): fc.append((f[i], g[i], m + q, g[i - 1]))
    P = up(V); cnt = np.zeros(len(P)); A = np.zeros_like(P); G = np.array(fc); c = P[G].mean(1)
    for i in range(4): np.add.at(A, G[:, i], c); np.add.at(cnt, G[:, i], 1)
    inner = cnt >= 3; P[inner] = P[inner] * .5 + A[inner] / cnt[inner, None] * .5
    return P, fc, [up(x) for x in extra], (i4, w4)


# ---------------------------------------------------------------- une personne
class Person:
    def __init__(s, name, look, scene, tissu=True):
        s.name, s.look, s.S = name, look, scene; s.sim = {}; f = os.path.join(TISSUS, f'tissu_{name}.npz')
        if tissu and os.path.exists(f): z = np.load(f); s.sim = {k: z[k] for k in z.files}
        s.V = DATA['V_' + name] / 1e4; J = DATA['J_' + name].astype(float); s.objs = []
        s.H = {b: J[BI[b], 0] for b in BONES}; s.T = {b: J[BI[b], 1] for b in BONES}; s.seed = random.Random(name); s.rng = np.random.default_rng(len(name) * 7 + ord(name[0]))
        s.root = bpy.data.objects.new('sportif_' + name, None); scene.collection.objects.link(s.root)
        ad = bpy.data.armatures.new(name); s.arm = bpy.data.objects.new('os_' + name, ad); scene.collection.objects.link(s.arm); s.arm.parent = s.root; s.arm.hide_render = True
        bpy.context.view_layer.objects.active = s.arm; bpy.ops.object.mode_set(mode='EDIT')
        for b in ORDER:
            e = ad.edit_bones.new(b); e.head, e.tail, e.roll = s.H[b].tolist(), s.T[b].tolist(), float(DATA['rolls'][BI[b]])
            if (e.tail - e.head).length < .004: e.tail = e.head + Vector((0, 0, .02))
        for b in ORDER:
            if PAR[b]: ad.edit_bones[b].parent = ad.edit_bones[PAR[b]]
        bpy.ops.object.mode_set(mode='OBJECT')
        s.rest = {b: np.array(ad.bones[b].matrix_local) for b in BONES}
        for p in s.arm.pose.bones: p.rotation_mode = 'QUATERNION'
        # axes de référence des membres
        s.hinge = {}
        for a in 'lr':
            u, l = s.H['lowerarm_' + a] - s.H['upperarm_' + a], s.H['hand_' + a] - s.H['lowerarm_' + a]; s.hinge['arm' + a] = nz(np.cross(u, l)); s.hinge['leg' + a] = v3(1, 0, 0)
            f = nz(s.H['middle_01_' + a] - s.H['hand_' + a]); q = nz(np.cross(f, s.H['index_01_' + a] - s.H['pinky_01_' + a])); q = q if q[2] < 0 else -q; s.hinge['hand' + a] = (f, q)
        s.leg = np.linalg.norm(s.H['calf_l'] - s.H['thigh_l']) + np.linalg.norm(s.H['foot_l'] - s.H['calf_l']); s.ankle = s.H['foot_l'][2] + SOLE
        s.hip = s.H['thigh_l'][2] + SOLE; s.dress()

    # -------- maillages déformés
    def add(s, nm, V, F, mats, W, mi=None, mask=None, sub=1, solid=0., rest=None, mask2=None):
        me = bpy.data.meshes.new(nm); me.from_pydata([tuple(p) for p in V], [], [tuple(dict.fromkeys(int(i) for i in f)) for f in F])
        for m in mats: me.materials.append(m)
        if mi is not None: me.polygons.foreach_set('material_index', np.asarray(mi, np.int32))
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); R = np.asarray(V if rest is None else rest, float)
        me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', R.astype(np.float32).ravel())
        for q, m in (('masque', mask), ('masque2', mask2)):
            if q == 'masque' or m is not None: k = np.ones((len(V), 4), np.float32); k[:, :3] = 0 if m is None else m; me.attributes.new(q, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', k.ravel())
        me.update()
        o = bpy.data.objects.new(nm + '_' + s.name, me); s.S.collection.objects.link(o); o.parent = s.root; vg = {}
        ix, w = W
        for c in range(ix.shape[1]):
            for b in np.unique(ix[:, c]):
                g = vg.get(b) or vg.setdefault(b, o.vertex_groups.new(name=BONES[b]))
                sel = np.nonzero((ix[:, c] == b) & (w[:, c] > .003))[0]
                for q in np.unique(np.round(w[sel, c], 2)): g.add([int(i) for i in sel[np.round(w[sel, c], 2) == q]], float(q), 'ADD')
        a = o.modifiers.new('os', 'ARMATURE'); a.object = s.arm; a.use_deform_preserve_volume = True
        if solid: q = o.modifiers.new('ourlet', 'SOLIDIFY'); q.thickness = solid; q.offset = 1
        if sub: q = o.modifiers.new('lissage', 'SUBSURF'); q.levels = q.render_levels = sub
        s.objs.append(o); return o

    def piece(s, src, thr, off, mats, nm, mask=None, sub=1, solid=.003, hang=None, tend=0, free=None):
        """vêtement : faces de `src` où thr > 0 partout, bord ramené sur la limite, puis écartées du corps"""
        F = DATA['F_' + src]; V = s.V.copy(); d = thr(V); inside = d > 0; some = inside[F].any(1); allin = inside[F].all(1)
        near = np.zeros(len(V), bool); near[np.unique(F[some])] = True; near &= ~inside; nb = {}
        for f in F[some]:
            for i, j in zip(f, np.roll(f, -1)):
                for a, b in ((i, j), (j, i)):
                    if near[a] and inside[b]: nb.setdefault(a, []).append(b)
        ok = inside.copy()
        for a, bs in nb.items():
            b = max(bs, key=lambda q: d[q]); t = d[b] / (d[b] - d[a] + 1e-9)
            V[a] = V[b] + (V[a] - V[b]) * t; ok[a] = True
        f = F[ok[F].all(1) & some]; ed = {}
        for q in f:
            for i, j in zip(q, np.roll(q, -1)):
                if i != j: e = (min(i, j), max(i, j)); ed[e] = ed.get(e, 0) + 1
        be = np.array([e for e, c in ed.items() if c == 1])        # bord adouci : pas de dents de scie
        if len(be):
            skin_ = BVHTree.FromPolygons([tuple(p) for p in s.V], [tuple(map(int, q)) for q in DATA['F_body']]); ids = np.unique(be)
            for it in range(30):
                A = np.zeros_like(V); c = np.zeros(len(V))
                for i, j in ((0, 1), (1, 0)): np.add.at(A, be[:, i], V[be[:, j]]); np.add.at(c, be[:, i], 1)
                m = c >= 2; q = V[m] * .5 + A[m] / c[m, None] * .5
                if src == 'helper-tights': V[m, 2] = q[:, 2]           # l'ourlet s'égalise en hauteur, sans se resserrer sur la jambe
                else: V[m] = q
                if it % 5 == 4 and src == 'body':                  # l'ourlet reste posé sur la peau
                    for i in ids: V[i] = np.array(skin_.find_nearest(Vector(V[i]))[0])
        N = s.normals(src); V = V + N * off(s.V)[:, None]; u = np.unique(f)
        if tend:                                                   # tissu tendu sur les creux, jamais sous la peau
            al = np.array(list(ed)); B0 = V.copy(); fix = np.zeros(len(V), bool); fix[be.ravel()] = True
            for _ in range(tend):
                A = np.zeros_like(V); c = np.zeros(len(V))
                for i, j in ((0, 1), (1, 0)): np.add.at(A, al[:, i], V[al[:, j]]); np.add.at(c, al[:, i], 1)
                m = (c > 0) & ~fix; V[m] = V[m] * .5 + A[m] / c[m, None] * .5; dd = ((V - B0) * N).sum(1); V += N * np.maximum(0, -dd - .003)[:, None] * (~fix)[:, None]
        if hang is not None: V = hang(V)
        re = np.full(len(V), -1); re[u] = np.arange(len(u)); k = np.zeros((len(u), 3)) if mask is None else mask(s.V[u]); E_ = V[np.unique(be)]
        k[:, 0] = np.clip(np.sqrt(((V[u][:, None] - E_[None]) ** 2).sum(2)).min(1) / .1, 0, 1)
        if free is None: return s.add(nm, V[u], re[f], mats, (WI[u], WW[u]), mask=k, sub=sub, solid=solid, rest=s.V[u])
        # vêtement libre : maillage deux fois plus fin ; `free` dit où il reste attaché au corps
        P, Fc, ex, W = refine(V[u], re[f], [s.V[u], k], WI[u], WW[u]); o = s.add(nm, P, Fc, mats, W, mask=ex[1], sub=1, solid=solid, rest=ex[0]); o['libre'] = 1; pin = free(ex[0]); g = o.vertex_groups.new(name='tenue')
        for q in np.unique(np.round(pin, 1)):
            if q > 0: g.add([int(i) for i in np.nonzero(np.round(pin, 1) == q)[0]], float(q), 'REPLACE')
        if nm in s.sim:                                            # positions simulées : le squelette ne le déforme plus
            assert s.sim[nm].shape[1] == len(P), (nm, s.name); o.modifiers.remove(o.modifiers['os']); s.cloths = getattr(s, 'cloths', []) + [(o, s.sim[nm])]
        return o
    def normals(s, src):
        F = DATA['F_' + src]; V = s.V; n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]]); N = np.zeros_like(V)
        for k in range(4): np.add.at(N, F[:, k], n)
        return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)

    def dress(s):
        L, H, V = s.look, s.H, s.V; hair = L['cheveux']; dom = np.take_along_axis(WI, WW.argmax(1)[:, None], 1)[:, 0]; nm = np.array(BONES)[dom]
        isarm = np.array([b[:5] in ('upper', 'lower', 'hand_', 'index', 'middl', 'ring_', 'pinky', 'thumb') for b in nm]); W = np.zeros((len(V), len(BONES))); np.put_along_axis(W, WI, WW, 1)
        warm = W[:, [i for i, b in enumerate(BONES) if b[:5] in ('upper', 'lower', 'hand_', 'index', 'middl', 'ring_', 'pinky', 'thumb')]].sum(1)
        crotch = H['thigh_l'][2] - .085 * s.leg / .9; knee = H['calf_l'][2]; neck = H['neck_01'][2]; sho = H['upperarm_l']; elb = H['lowerarm_l']; ua = elb - sho; la = np.linalg.norm(ua); ua = ua / la
        Q = lambda P: np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
        along = lambda P: (Q(P) - sho) @ ua                        # distance depuis l'épaule le long du bras
        leg = lambda z0: (lambda P: P[:, 2] - z0)
        # tour de cou : cercle autour de la base du cou
        def collar(P, r=.082, dz=.0): c = (H['neck_01'] + H['spine_03'] * 0) + v3(0, .0, dz); q = P - c; return np.sqrt((q[:, 0] / 1.05) ** 2 + (q[:, 1] * .95) ** 2 + (np.minimum(q[:, 2], 0) * 1.0) ** 2) - r + np.maximum(-q[:, 2] - .03, 0) * 2 - np.where((W[:, BI['head']] > .3) | (P[:, 2] > neck + .03), 9., 0.)
        # ---- masques de la peau : cuir chevelu, lèvres
        head = W[:, BI['head']] > .5; hv = V[head]; crown = hv[:, 2].max(); chin = H['head'][2] - .01; hh = crown - chin; c = v3(0, (hv[:, 1].min() + hv[:, 1].max()) / 2 + .012, crown - .45 * hh); s.hc, s.crown, s.hh = c, crown, hh
        def scalp(P):
            q = P - c; a = np.abs(np.arctan2(q[:, 0], -q[:, 1])); rel = (crown - P[:, 2]) / hh
            return np.interp(a, IMPL['a'], IMPL[L['genre'] if L['coupe'] in ('court', 'afro') else 'f']) - rel
        s.scalp = scalp; k = np.zeros((len(V), 3)); k[:, 0] = np.where(head, np.clip(scalp(V) / .03, 0, 1), 0)
        k[:, 0] *= 1. if not L.get('rase') else .75
        M_ = lambda q: DATA['M_' + q] / 255.; near = lambda P, r: np.clip(1 - np.linalg.norm(V - P, axis=1) / r, 0, 1); hb = head & (np.arange(len(V)) < 13380)
        ey = [V[np.unique(DATA['F_helper-%s-eye' % q])].mean(0) for q in 'lr']; nose = V[hb][V[hb][:, 1].argmin()]
        k[:, 1] = M_('lips'); red = .8 * near(nose, .030) + .7 * M_('ears')
        for q, e in zip('lr', ey):
            red += .9 * near(e + v3(.012 if q == 'l' else -.012, -.005, -.040), .038) + .5 * near(H['lowerarm_' + q] + v3(0, .03, 0), .06) + .5 * near(H['calf_' + q] - v3(0, .05, 0), .07)
            for fi in ('index', 'middle', 'ring', 'pinky'): red += .18 * near(H[f'{fi}_01_{q}'], .022) + .12 * near(H[f'{fi}_02_{q}'], .014)
        k[:, 2] = np.clip(red, 0, 1); k2 = np.zeros((len(V), 3)); k2[:, 1] = M_('fingernails'); k2[:, 2] = np.maximum(M_('eyelids') * .6, sum(near(e + v3(0, -.01, -.016), .018) for e in ey))
        ez = (ey[0][2] + ey[1][2]) / 2; s.ez = ez; q = V - c; a = np.abs(np.arctan2(q[:, 0], -q[:, 1])); s.jawz = lambda a: ez - .050 - .012 * np.cos(np.clip(a, 0, 1.2) * 2.4)
        if L['genre'] == 'h': k2[:, 0] = np.where(hb, np.clip((s.jawz(a) - V[:, 2]) / .012, 0, 1) * np.clip((1.55 - a) / .15, 0, 1) * np.clip((V[:, 2] - ez + .150) / .025, 0, 1), 0) * (1 - k[:, 1]) * L.get('ombre', .5)
        # ---- corps : on retire ce que les vêtements et les chaussures couvrent
        F = DATA['F_body']; z = V[:, 2]; hide = z < H['foot_l'][2] - .012
        top, low = L['haut'], L['bas']; lowz = {'short': knee + .10 * s.leg, 'cycliste': knee + .07 * s.leg, 'legging': H['foot_l'][2] + .055, 'jogging': H['foot_l'][2] + .04}[low]
        waist = H['spine_01'][2] + .01; bra = H['spine_02'][2] + .035
        hide |= (~isarm) & (z < waist - .03) & (z > lowz + (.12 if low in ('short', 'jogging') else .05))
        if top != 'brassiere': hide |= (warm < .26) & (z > waist - .05) & (collar(V, .125) > 0) & (z < sho[2] - .02 if top == 'debardeur' else z < 9)
        if top == 'debardeur': hide &= ~((np.abs(V[:, 0]) > sho[0] - .085) & (z > sho[2] - .24) & (z > waist))
        if top == 'tshirt': hide |= (warm > .24) & (along(V) < la * .42) & (z > waist)
        f = F[~hide[F].all(1)]; sock = (z < H['foot_l'][2] + .075) & ~isarm; u = np.unique(f); re = np.full(len(V), -1); re[u] = np.arange(len(u))
        s.add('corps', V[u], re[f], [skin(L['peau'], hair), cloth(L.get('chaussettes', (.75, .75, .74)), .9, .3, .1)], (WI[u], WW[u]), mi=sock[f].all(1).astype(int), mask=k[u], sub=2, mask2=k2[u])
        # ---- bas
        cb = L['cbas']; mb = cloth(cb, .85 if low in ('short', 'jogging') else .62, .3, .55 if low in ('short', 'jogging') else .18, 6., L.get('bande'))
        side = lambda P: np.stack([0 * P[:, 0], 0 * P[:, 0], np.clip((np.abs(P[:, 1] - np.interp(P[:, 2], [knee, H['thigh_l'][2]], [H['calf_l'][1], H['thigh_l'][1]])) < .016) * (np.abs(P[:, 0]) > np.interp(P[:, 2], [.1, crotch, waist], [.20, .16, .1])), 0, 1)], 1)
        inlow = lambda z0, zt: (lambda P: np.minimum(np.where(warm > .25, -1., P[:, 2] - z0), zt - P[:, 2]))
        if low in ('short', 'jogging'):
            def hang(P):                                           # le tissu tombe droit et s'évase
                P = P.copy(); m = np.abs(P[:, 0]) + 0; sg = np.sign(P[:, 0]); t = np.clip((crotch + .02 - P[:, 2]) / (crotch - lowz + .02), 0, 1); ax = np.stack([sg * np.interp(P[:, 2], [knee, H['thigh_l'][2]], [H['calf_l'][0], H['thigh_l'][0]]), np.interp(P[:, 2], [knee, H['thigh_l'][2]], [H['calf_l'][1], H['thigh_l'][1]])], 1)
                k_ = 1 + (.20 if low == 'short' else .10) * t; P[:, :2] = ax + (P[:, :2] - ax) * k_[:, None]; return P
            s.piece('helper-tights', inlow(lowz, waist), lambda P: np.full(len(P), .007), [mb], 'bas', side, 2, .003, hang, 0, lambda P: np.clip((P[:, 2] - waist + .05) / .03, 0, 1))
        else: s.piece('body', inlow(lowz, waist + .015), lambda P: np.full(len(P), .0035), [mb], 'bas', side, 2, .0015, None, 6)
        # ---- haut
        ct = L['chaut']; mt = cloth(ct, .86 if top != 'brassiere' else .6, .3, .6 if top == 'tshirt' else .3, 5., L.get('bande_haut'), .018 if top == 'tshirt' else .008)
        if top == 'tshirt':
            src = 'body'; hem = H['pelvis'][2] - .075; chest = H['spine_03'][2] + .06
            def thr(P): return np.minimum.reduce([np.where(warm > .5, la * .62 - along(P), 1.), collar(P), P[:, 2] - hem, np.where((warm < .25) | (along(P) < la), 1., -1.)])
            tor = warm < .3; ref = V[(warm < .15) & (np.arange(len(V)) < 13380) & (np.abs(V[:, 2] - chest) < .05)]; yc = ref[:, 1].mean(); aa = np.arctan2(ref[:, 0], ref[:, 1] - yc); rr = np.hypot(ref[:, 0], ref[:, 1] - yc)
            ab = np.linspace(-math.pi, math.pi, 25); rb = np.array([rr[np.abs((aa - q + math.pi) % (2 * math.pi) - math.pi) < .3].max(initial=.12) for q in ab])
            def hang(P):
                P = P.copy(); q = P[:, :2] - [0, yc]; a = np.arctan2(q[:, 0], q[:, 1]); r = np.hypot(*q.T); t = np.clip((chest - P[:, 2]) / .16, 0, 1) * tor; r2 = np.maximum(r, np.interp(a, ab, rb) * (.93 if L['genre'] == 'h' else .86)); r2 = r + (r2 - r) * t
                P[:, 0], P[:, 1] = np.sin(a) * r2, yc + np.cos(a) * r2
                m = (warm > .5); ax = np.outer(np.clip(along(P), 0, la), ua) + sho; ax[:, 0] *= np.sign(P[:, 0]); e = np.clip(along(P) / (la * .62), 0, 1) * m; return P + (P - ax) * (.10 * e)[:, None]
            s.piece(src, thr, lambda P: .006 + .020 * np.clip((waist + .04 - P[:, 2]) / .06, 0, 1) * (warm < .3), [mt], 'haut', None, 2, .0025, hang, 25, lambda P: np.maximum(np.clip(1 - (np.linalg.norm((P - H['neck_01']) * [1, 1, .8], axis=1) - .085) / .03, 0, 1), np.where((np.abs(P[:, 0]) > sho[0] - .02) & (P[:, 2] > sho[2] - .30), .1, 0.)))   # les manches restent guidées par le bras
        elif top == 'debardeur':
            hem = H['pelvis'][2] - .035
            def thr(P): return np.minimum.reduce([(sho[0] - .035 - np.abs(P[:, 0])) * 1. + np.maximum(0, sho[2] - .16 - P[:, 2]) * 3, collar(P, .105), P[:, 2] - hem, np.where(warm < .45, 1., -1.)])
            def hang(P): P = P.copy(); t = np.clip((H['spine_03'][2] - P[:, 2]) / .15, 0, 1); P[:, 0] *= 1 + .05 * t; P[:, 1] = (P[:, 1] - .02) * (1 + .05 * t) + .02; return P
            s.piece('body', thr, lambda P: np.full(len(P), .006), [mt], 'haut', None, 2, .002, hang, 40, lambda P: np.clip((P[:, 2] - sho[2] + .02) / .03, 0, 1))
        else:
            def thr(P):
                strap = .030 - np.abs(np.abs(P[:, 0]) - sho[0] * .56); body_ = sho[2] - .095 - P[:, 2]
                return np.minimum.reduce([np.maximum(strap, body_), P[:, 2] - bra, np.where(warm < .4, 1., -1.), collar(P, .075)])
            s.piece('body', thr, lambda P: np.full(len(P), .004) , [mt], 'haut', None, 2, .0025, None, 40)
        # ---- yeux
        for q in 'lr':
            F = DATA['F_helper-%s-eye' % q]; u = np.unique(F); re = np.full(len(V), -1); re[u] = np.arange(len(u)); e = V[u]; ce = (e.max(0) + e.min(0)) / 2; R = (e[:, 2].max() - e[:, 2].min()) / 2
            fc = V[F].mean(1) - ce; a = np.arctan2(np.hypot(fc[:, 0], fc[:, 2]), -fc[:, 1]); q_ = e - ce; an = np.arctan2(np.hypot(q_[:, 0], q_[:, 2]), -q_[:, 1]) / math.pi; s.add('oeil', e, re[F], [eye(L.get('yeux', (.075, .032, .012)))], (WI[u], WW[u]), mask=np.stack([an] * 3, 1), sub=2)
        s.shoes(L['chaussures']); s.hairdo()

    def shoes(s, col):
        up, so, la_ = shoemat(col, s.look.get('bandes', (.03, .03, .035) if sum(col) > 1.2 else (.75, .75, .73))), plain('semelle', s.look.get('semelle', (.82, .82, .80)), .5), plain('lacets', (.85, .85, .83), .8)
        for a in 'lr':
            sg = 1 if a == 'l' else -1; V = s.V; m = (V[:, 2] < s.H['foot_l'][2]) & (V[:, 0] * sg > 0); ft = V[np.unique(DATA['F_body'])]; ft = ft[(ft[:, 2] < .06) & (ft[:, 0] * sg > 0)]
            d = nz((s.T['ball_' + a] - s.H['foot_' + a]) * [1, 1, 0]); w = np.cross([0, 0, 1], d); o = s.H['foot_' + a] * [1, 1, 0]; x = (ft - o) @ d; y = (ft - o) @ w; x0, x1 = x.min() - .010, x.max() + .014; Ls = x1 - x0
            ss = np.array([0, .03, .10, .20, .30, .40, .52, .64, .76, .87, .95, 1.]); K = 22
            def wid(q): sel = np.abs(x - (x0 + q * Ls)) < .022; yy = y[sel] if sel.any() else y[np.abs(x - (x0 + q * Ls)).argsort()[:6]]; return yy.min(), yy.max()
            top = np.interp(ss, [0, .06, .14, .30, .42, .55, .70, .85, .95, 1], [.052, .078, .094, .098, .088, .068, .052, .044, .036, .020]) * Ls / .29; ws = [wid(q) for q in np.clip(ss, .04, .95)]; ends = np.interp(ss, [0, .03, .10, .87, .95, 1], [.45, .78, 1, 1, .80, .38])
            for nm, z0, extra, mat in (('chaussure', .004, .004, up), ('semelle', -SOLE, .005, so)):
                P, Fc = [], []
                for q, h, (l, r), e in zip(ss, top, ws, ends):
                    c = (l + r) / 2; hw = ((r - l) / 2 + extra) * e; rk = .020 * clamp((q - .78) / .22) ** 2 + .007 * clamp((.08 - q) / .08)
                    for k in range(K):
                        t = 2 * math.pi * k / K; cx, sz = math.cos(t), math.sin(t); f = lambda v, p: math.copysign(abs(v) ** p, v)
                        if nm == 'semelle': hh = (.026 + .008 * (1 - q)) / 2; yy, zz = c + hw * f(cx, .35), z0 + rk + hh + hh * f(sz, .4)
                        else: hh = (h - z0) / 2; tap = 1 - .52 * clamp((sz + .1) / 1.1) ** 1.5; yy, zz = c + hw * f(cx, .75) * tap, z0 + rk * .8 + hh + hh * f(sz, .8)
                        P.append(o + d * (x0 + q * Ls) + w * yy + v3(0, 0, zz))
                n = len(ss)
                for i in range(n - 1):
                    for k in range(K): Fc.append((i * K + k, i * K + (k + 1) % K, (i + 1) * K + (k + 1) % K, (i + 1) * K + k))
                P = np.array(P); b = len(P); P = np.vstack([P, P[:K].mean(0) - d * .004, P[-K:].mean(0) + d * .004])
                for k in range(K): Fc.append((b, (k + 1) % K, k, k)); Fc.append((b + 1, (n - 1) * K + k, (n - 1) * K + (k + 1) % K, (n - 1) * K + k))
                xb = (s.H['ball_' + a] - o) @ d; g = np.clip(((P - o) @ d - xb + .02) / .05, 0, 1); q = ((P - o) @ d - x0) / Ls; hq = np.clip(P[:, 2] / np.maximum(np.interp(q, ss, top), .02), 0, 1); s.add(nm, P, Fc, [mat], (np.tile([BI['foot_' + a], BI['ball_' + a]], (len(P), 1)), np.stack([1 - g, g], 1)), sub=2, mask=np.stack([np.clip(q, 0, 1), hq, 0 * q], 1))
            P, Fc = [], []                                         # lacets
            for q in np.linspace(.40, .60, 5):
                h = np.interp(q, ss, top) + .002; l, r = wid(q); c = (l + r) / 2; hw = (r - l) * .20
                for (u, e) in ((-hw, -.004), (-hw * .4, .002), (hw * .4, .002), (hw, -.004)):
                    for dx in (-.0035, .0035): P.append(o + d * (x0 + q * Ls + dx) + w * (c + u) + v3(0, 0, h + e))
                b = len(P) - 8; Fc += [(b + 2 * i, b + 2 * i + 2, b + 2 * i + 3, b + 2 * i + 1) for i in range(3)]
            P = np.array(P); s.add('lacets', P, Fc, [la_], (np.full((len(P), 1), BI['foot_' + a]), np.ones((len(P), 1))), sub=1, solid=.002)

    # -------- cheveux, sourcils, barbe : vraies mèches suivant la tête
    def strands(s, nm, C, rad, mat):
        C = np.asarray(C, np.float32); n, k = C.shape[:2]; cu = bpy.data.hair_curves.new(nm); cu.add_curves([k] * n); cu.attributes['position'].data.foreach_set('vector', C.ravel())
        r = np.tile(np.linspace(1, .45, k) * rad, n).astype(np.float32); at = cu.attributes.get('radius') or cu.attributes.new('radius', 'FLOAT', 'POINT'); at.data.foreach_set('value', r); cu.materials.append(mat)
        o = bpy.data.objects.new(nm + '_' + s.name, cu); s.S.collection.objects.link(o); o.parent = s.root; s.objs.append(o); return o
    def roots(s, F, keep, n):
        V = s.V; T_ = np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); ce = V[T_].mean(1); T_ = T_[keep(ce)]; N = np.cross(V[T_[:, 1]] - V[T_[:, 0]], V[T_[:, 2]] - V[T_[:, 0]]); ar = np.linalg.norm(N, axis=1); i = s.rng.choice(len(T_), n, p=ar / ar.sum()); u = s.rng.random((n, 2)); m = u.sum(1) > 1; u[m] = 1 - u[m]
        A, B, C = (V[T_[i, q]] for q in range(3)); return A + (B - A) * u[:, :1] + (C - A) * u[:, 1:], N[i] / ar[i, None]
    def hairdo(s):
        L, c = s.look, s.hc; F = DATA['F_body']; W = (WI == BI['head']) * WW; hd = W.sum(1) > .5; F = F[hd[F].all(1)]; mat = hairmat(L['cheveux']); s.hairs = []; r = s.rng; st = L['coupe']
        bvh = BVHTree.FromPolygons([tuple(p) for p in s.V], [tuple(map(int, f)) for f in F])
        def radius(u):                                             # surface du crâne dans la direction u
            h = bvh.ray_cast(Vector(c + u * .4), Vector(-u)); return .4 - h[3] if h[0] else .1
        keep = lambda P: s.scalp(P) > r.uniform(-.006, .040, len(P)) ** 1 * r.random(len(P))
        if not L.get('rase'):
            P, N = s.roots(F, keep, 20000 if st != 'court' else 17000); q = (P - c); a = np.arctan2(q[:, 0], -q[:, 1]); k = 6; t = np.linspace(0, 1, k)[None, :, None]
            if st == 'court':
                topw = np.clip((P[:, 2] - (s.crown - .36 * s.hh)) / .075, 0, 1); ln = (.0035 + .006 * np.clip(s.scalp(P) / .25, 0, 1) + (L.get('longueur', .03) - .006) * topw ** 1.3)[:, None, None] * r.uniform(.8, 1.15, (len(P), 1, 1))
                comb = np.stack([np.sign(q[:, 0]) * .25 + .2, -.55 + 0 * a, -.35 + 0 * a], 1); comb[topw < .3] = (0, .15, -1); g_ = np.floor(P / .011); comb += r.normal(0, .13, comb.shape) + .30 * np.sin(g_ @ v3(12.9, 78.2, 37.7)[:, None] * v3(1, 1.7, 2.3)); comb -= N * (comb * N).sum(1, keepdims=True)
                C = P[:, None] + N[:, None] * ln * (t * (1.15 - .6 * t)) + comb[:, None] * ln * t ** 1.4
            elif st == 'afro':
                ln = L.get('longueur', .03) * r.uniform(.6, 1.1, (len(P), 1, 1)); w_ = r.uniform(0, 6.28, (len(P), 1, 1)); e1 = np.cross(N, [0, 0, 1.]); e2 = np.cross(N, e1); C = P[:, None] + N[:, None] * ln * t + (np.cos(w_ + t * 9) * e1[:, None] + np.sin(w_ + t * 9) * e2[:, None]) * .0045 * np.minimum(t * 3, 1)
            else:                                                  # tiré vers l'arrière jusqu'à l'attache
                kd = nz(v3(0, 1, L.get('attache', .25))); K0 = c + kd * (radius(kd) + .012); C = np.empty((len(P), k, 3)); lift = r.uniform(.002, .011, len(P))
                for i, p in enumerate(P):
                    u0 = nz(p - c); ang = math.acos(clamp(u0 @ kd, -1, 1)); th = math.sin(ang) + 1e-6
                    for j in range(k):
                        x = j / (k - 1); u = nz((math.sin((1 - x) * ang) * u0 + math.sin(x * ang) * kd) / th); C[i, j] = c + u * (radius(u) + .0005 + lift[i] * math.sin(math.pi * min(1, x * .9 + .1)) + .008 * x ** 3)
                s.knot = K0
            s.hairs.append(s.strands('cheveux', C, .00026, mat))
            if st in ('queue', 'chignon'):
                n = 5000; a = r.uniform(0, 6.28, n); q = np.sqrt(r.random(n))
                if st == 'queue':
                    x = np.linspace(0, 1, 9); ln = L.get('longueur', .26); C = np.empty((n, 9, 3)); e = ln * r.uniform(.8, 1.05, n)
                    for j, t_ in enumerate(x):
                        w = (.010 + .022 * math.sin(math.pi * min(1, .15 + t_ * .75))) * q; C[:, j] = np.stack([np.cos(a) * w, .012 + .055 * math.sin(min(1.6, t_ * 3)) + np.sin(a) * w * .8 - .01 * t_, .004 - e * t_ ** 1.25], 1)
                else:
                    b_ = r.uniform(0, 6.28, n); x = np.linspace(0, 1.4, 9); C = np.stack([np.stack([(.026 + .013 * q * np.cos(b_ + 2 * t_)) * np.cos(a + 2 * t_), .020 + .013 * q * np.sin(b_ + 2 * t_), (.026 + .013 * q * np.cos(b_ + 2 * t_)) * np.sin(a + 2 * t_)], 1) for t_ in x], 1)
                s.tail = s.strands('queue', C, .0003, mat)
        # sourcils : au-dessus de chaque œil
        E = [DATA['F_helper-%s-eye' % q] for q in 'lr']; P = []; N = []
        for f in E:
            e = s.V[np.unique(f)]; ce = (e.min(0) + e.max(0)) / 2; R = (e[:, 2].max() - e[:, 2].min()) / 2; sg = np.sign(ce[0]); x = r.uniform(-1.05, 1.35, 460); z = R * (1.25 + .22 * np.sin((x + 1.1) * 1.3)) + r.normal(0, .0016, 460) * (1.25 - .75 * np.clip(x, 0, 1.2))
            for xi, zi in zip(x, z):
                h = bvh.ray_cast(Vector((ce[0] + sg * xi * R * 1.15, ce[1] - .15, ce[2] + zi)), Vector((0, 1, 0)))
                if h[0]: p = np.array(h[0]); P.append([p + v3(0, -.0006, 0), p + v3(sg * .003, -.0009, .0012 - .0010 * (xi > .4)), p + v3(sg * .006, -.0004, .0010 - .0022 * (xi > .4))])
        s.hairs.append(s.strands('sourcils', P, .00013, hairmat(tuple(x * .7 for x in L['cheveux']))))
        P = []                                                     # cils, au bord de la paupière supérieure
        for f in E:
            e = s.V[np.unique(f)]; ce = (e.min(0) + e.max(0)) / 2; R = (e[:, 2].max() - e[:, 2].min()) / 2; ob = BVHTree.FromPolygons([tuple(p) for p in s.V], [tuple(map(int, g)) for g in f]); f_ = v3(0, -1, 0)
            for x in r.uniform(-1, 1, 110) * R * 1.05:
                prev = False
                for z in np.linspace(R * .75, -R * .75, 40):
                    o_ = Vector((ce[0] + x, ce[1] - .10, ce[2] + z)); h1, h2 = bvh.ray_cast(o_, Vector((0, 1, 0))), ob.ray_cast(o_, Vector((0, 1, 0)))
                    if h2[0] and (not h1[0] or h2[3] < h1[3]):
                        if prev is not False: q_ = v3(x / R * .003, 0, 0); ln = .0085 if L['genre'] == 'f' else .006; P.append([prev, prev + q_ * .5 + v3(0, -ln * .6, -ln * .05), prev + q_ + v3(0, -ln, ln * .40)])
                        break
                    prev = np.array(h1[0]) if h1[0] else False
        if P: s.hairs.append(s.strands('cils', P, .00012, hairmat(NOIR)))
        if L.get('barbe'):
            ez = np.mean([s.V[np.unique(f)][:, 2].mean() for f in E])
            def jaw(P): q = P - c; a = np.abs(np.arctan2(q[:, 0], -q[:, 1])); return (P[:, 2] < s.jawz(a) - r.random(len(P)) * .007) & (a < 1.5) & (P[:, 2] > ez - .128 - r.random(len(P)) * .010) & ~((np.abs(P[:, 0]) < .022) & (np.abs(P[:, 2] - (ez - .0735)) < .0065))
            P, N = s.roots(F, jaw, 9000); ln = L['barbe'] * r.uniform(.6, 1.1, (len(P), 1, 1)); t = np.linspace(0, 1, 4)[None, :, None]; s.hairs.append(s.strands('barbe', P[:, None] + N[:, None] * ln * t * .7 + v3(0, 0, -1) * ln * t ** 1.5 * .7, .00022, mat))

    # -------- pose : p = dictionnaire produit par un mouvement
    def pose(s, p):
        H = s.H; D = {'Root': np.eye(3)}; X = {'Root': H['Root']}; at = lambda b, q: X[b] + D[b] @ (H[q] - H[b])
        D['pelvis'] = p.get('bassin_r', np.eye(3)); hip0 = (H['thigh_l'] + H['thigh_r']) / 2; X['pelvis'] = p['bassin'] + D['pelvis'] @ (H['pelvis'] - hip0)
        sp = p.get('dos', (np.eye(3),) * 3); q = 'pelvis'
        for b, r in zip(('spine_01', 'spine_02', 'spine_03'), sp): D[b] = D['pelvis'] @ r; X[b] = at(q, b); q = b
        ch = D['spine_03']; D['neck_01'] = ch @ p.get('cou', np.eye(3)); X['neck_01'] = at('spine_03', 'neck_01'); D['head'] = D['neck_01'] @ p.get('tete', np.eye(3)); X['head'] = at('neck_01', 'head')
        if p.get('barre'):                                         # barre posée sur les trapèzes
            s.bar = at('spine_03', 'neck_01') + ch @ v3(0, .095, -.045)
            for a in 'lr': sg = 1 if a == 'l' else -1; p['prise_' + a] = (s.bar + v3(sg * .43, 0, 0), nz(v3(-sg * .1, .35, 1)), nz(v3(0, -1, .3))); p['coude_' + a] = v3(sg * .25, .55, -1)
        if 'balance' in p:                                         # kettlebell : bras tendus, pendule autour des épaules
            th = p['balance']; d = v3(0, -math.sin(th), -math.cos(th)); m = (at('spine_03', 'upperarm_l') + at('spine_03', 'upperarm_r')) / 2; ln = np.linalg.norm(H['lowerarm_l'] - H['upperarm_l']) + np.linalg.norm(H['hand_l'] - H['lowerarm_l']) + .075; s.bar = m + d * ln; s.dir = th; p['epaule_av'] = 10
            for a in 'lr': sg = 1 if a == 'l' else -1; p['prise_' + a] = (s.bar + v3(sg * .04, 0, 0), d, v3(0, math.cos(th), -math.sin(th))); p['coude_' + a] = v3(sg * .45, math.cos(th), -math.sin(th))
        for a in 'lr':
            sg = 1 if a == 'l' else -1; C, U, E, W = 'clavicle_' + a, 'upperarm_' + a, 'lowerarm_' + a, 'hand_' + a
            D[C] = ch @ (p['clav_' + a] if 'clav_' + a in p else np.eye(3)) @ rot((0, 1, 0), -sg * math.radians(p.get('epaule_' + a, p.get('epaule', 0)))) @ rot((0, 0, 1), -sg * math.radians(p.get('epaule_av', 0))); X[C] = at('spine_03', C); X[U] = at(C, U)
            f0, n0 = s.hinge['hand' + a]; grip = p.get('prise_' + a); l1, l2 = np.linalg.norm(H[E] - H[U]), np.linalg.norm(H[W] - H[E]); Rh = None
            if grip is not None:                                   # prise : centre, direction des doigts, sens de la paume
                g, f1, n1 = grip[:3]; Rh = frame(f1, n1) @ frame(f0, n0).T; w = g - Rh @ (H['middle_01_' + a] - H[W] + n0 * .026 + f0 * -.004)
            else: w = X[U] + p['bras_' + a][0] * l1 + p['bras_' + a][1] * l2
            pole = nz(p['coude_' + a]) if ('coude_' + a) in p else nz(p['bras_' + a][0] - p['bras_' + a][1] * .999)
            s.limb(D, X, U, E, W, w, pole, s.hinge['arm' + a], l1, l2)
            if Rh is None: Rh = frame(*p['paume_' + a]) @ frame(f0, n0).T if 'paume_' + a in p else D[E] @ p.get('main_' + a, np.eye(3))
            ax = nz(X[W] - X[E]); tw = twist(Rh @ D[E].T, ax); D[E] = rot(ax, tw * .5) @ D[E]; D[W] = Rh
            cu = p.get('doigts', .5)
            for fi in ('index', 'middle', 'ring', 'pinky', 'thumb'):
                q = W; ang = 0.
                for k in (1, 2, 3):
                    b = f'{fi}_0{k}_{a}'; fd = nz(s.T[b] - H[b]) if fi != 'thumb' else f0; axi = np.cross(f0, n0) if fi != 'thumb' else nz(np.cross(nz(s.T['thumb_02_' + a] - H['thumb_01_' + a]), nz(H['pinky_01_' + a] + n0 * .035 - H['thumb_01_' + a])))
                    ang += (1.25, 1.35, .9)[k - 1] * cu if fi != 'thumb' else (.40, .45, .55)[k - 1] * cu; X[b] = at(q, b); D[b] = Rh @ rot(axi, ang * (1 if fi != 'thumb' or a == 'l' else 1)); q = b
            U, E, W, B_ = 'thigh_' + a, 'calf_' + a, 'foot_' + a, 'ball_' + a; X[U] = at('pelvis', U); l1, l2 = np.linalg.norm(H[E] - H[U]), np.linalg.norm(H[W] - H[E])
            s.limb(D, X, U, E, W, np.asarray(p['cheville_' + a], float), nz(p.get('genou_' + a, v3(sg * .12, -1, 0))), s.hinge['leg' + a], l1, l2)
            D[W] = p.get('pied_' + a, np.eye(3)); X[B_] = at(W, B_); D[B_] = p.get('orteils_' + a, D[W])
        pb = s.arm.pose.bones; MW = {}
        for b in ORDER:
            M = np.eye(4); M[:3, :3] = D[b] @ s.rest[b][:3, :3]; M[:3, 3] = X[b]; MW[b] = M; par = PAR[b]
            loc = np.linalg.inv(s.rest[b]) @ M if not par else np.linalg.inv(np.linalg.inv(s.rest[par]) @ s.rest[b]) @ np.linalg.inv(MW[par]) @ M
            q = Matrix(loc[:3, :3].tolist()).to_quaternion(); 
            if pb[b].rotation_quaternion.dot(q) < 0: q.negate()
            pb[b].rotation_quaternion = q; pb[b].location = loc[:3, 3].tolist()
        Rh = D['head']; o = X['head'] - Rh @ H['head']; e = Matrix(Rh.tolist())
        for h in s.hairs: h.location = o.tolist(); h.rotation_euler = e.to_euler()
        if hasattr(s, 'tail'): s.tail.location = (o + Rh @ s.knot).tolist(); s.tail.rotation_euler = Matrix((Rh @ p.get('queue', np.eye(3))).tolist()).to_euler()
        s.X, s.D = X, D
    def folds(s, t):
        """plis simulés à la phase t (en tours de boucle)"""
        n = round(PERIODE * IPS); x = (t % 1) * n; i = int(x); f = x - i
        return [(o, ((A[i % n] * (1 - f) + A[(i + 1) % n] * f) / 1e4).astype(np.float32)) for o, A in getattr(s, 'cloths', [])]
    def drape(s, t):
        for o, V in s.folds(t): o.data.vertices.foreach_set('co', V.ravel()); o.data.update()
    def limb(s, D, X, U, E, W, w, pole, h0, l1, l2):
        H = s.H; a = X[U]; d = w - a; L = np.linalg.norm(d); d = d / L; L2 = min(L, (l1 + l2) * .9985); pole = pole - d * (pole @ d); pole = nz(pole); x = (l1 * l1 - l2 * l2 + L2 * L2) / (2 * L2); y = math.sqrt(max(0, l1 * l1 - x * x))
        X[E] = a + d * x + pole * y; X[W] = a + d * L2; h = nz(np.cross(pole, d))
        for b, p0, p1, q0, q1 in ((U, H[U], H[E], X[U], X[E]), (E, H[E], H[W], X[E], X[W])): D[b] = frame(q1 - q0, h) @ frame(p1 - p0, h0).T
    def place(s, loc, rz): s.root.location = loc; s.root.rotation_euler = (0, 0, rz)
    def world(s, p): return Vector(s.root.location) + Matrix.Rotation(s.root.rotation_euler.z, 3, 'Z') @ Vector(p)
    def alpha(s, a):
        for o in s.objs: o.color = (1, 1, 1, a); o.hide_render = a <= .003


# ---------------------------------------------------------------- allures
NOIR = (.012, .011, .010)
LOOKS = {
    'halteres': dict(genre='h', peau=(.17, .075, .038), cheveux=NOIR, coupe='afro', longueur=.012, barbe=.010, haut='debardeur', chaut=(.62, .60, .56), bas='short', cbas=(.02, .021, .024), chaussures=(.75, .75, .73)),
    'kettlebell': dict(genre='f', peau=(.62, .36, .25), cheveux=(.10, .045, .018), coupe='queue', longueur=.30, haut='brassiere', chaut=(.70, .34, .05), bas='legging', cbas=(.018, .018, .021), chaussures=(.70, .34, .05), yeux=(.05, .09, .10)),
    'course1': dict(genre='h', peau=(.58, .33, .23), cheveux=(.06, .032, .016), coupe='court', longueur=.035, haut='tshirt', chaut=(.045, .075, .14), bas='short', cbas=(.02, .02, .022), chaussures=(.7, .12, .03)),
    'course2': dict(genre='f', peau=(.24, .11, .058), cheveux=NOIR, coupe='chignon', haut='debardeur', chaut=(.60, .59, .56), bas='legging', cbas=(.10, .055, .13), chaussures=(.8, .8, .78)),
    'course3': dict(genre='h', peau=(.56, .34, .21), cheveux=NOIR, coupe='court', longueur=.04, haut='tshirt', chaut=(.55, .55, .53), bas='jogging', cbas=(.045, .047, .052), chaussures=(.03, .03, .03)),
    'squat': dict(genre='h', peau=(.60, .35, .25), cheveux=(.05, .028, .014), coupe='court', longueur=.018, barbe=.014, haut='tshirt', chaut=(.17, .025, .022), bas='short', cbas=(.03, .03, .032), chaussures=(.7, .7, .68)),
    'couche': dict(genre='h', peau=(.42, .22, .13), cheveux=NOIR, coupe='court', longueur=.02, haut='tshirt', chaut=(.62, .30, .045), bas='short', cbas=(.02, .02, .022), chaussures=(.8, .8, .78)),
    'velo1': dict(genre='f', peau=(.60, .38, .25), cheveux=NOIR, coupe='queue', longueur=.24, haut='debardeur', chaut=(.45, .13, .16), bas='legging', cbas=(.02, .02, .023), chaussures=(.8, .8, .78)),
    'velo2': dict(genre='h', peau=(.56, .32, .22), cheveux=(.16, .08, .03), coupe='court', longueur=.04, haut='tshirt', chaut=(.10, .16, .12), bas='cycliste', cbas=(.018, .018, .02), chaussures=(.8, .8, .78)),
    'traction': dict(genre='h', peau=(.22, .10, .052), cheveux=NOIR, coupe='afro', longueur=.008, haut='debardeur', chaut=(.50, .50, .48), bas='jogging', cbas=(.10, .10, .105), chaussures=(.8, .8, .78)),
}


# ---------------------------------------------------------------- mouvements : t en part de boucle (0 à 1)
def closed(keys):
    """courbe fermée et lisse passant par des clés (instant, valeurs…)"""
    ts = np.array([k[0] for k in keys]); ys = np.array([k[1:] for k in keys], float); n = len(ts); tt = np.concatenate([ts - 1, ts, ts + 1]); yy = np.vstack([ys] * 3)
    def f(t):
        t = t % 1; i = np.searchsorted(tt, t, 'right') - 1; h = tt[i + 1] - tt[i]; u = (t - tt[i]) / h; m = lambda j: (yy[j + 1] - yy[j - 1]) / (tt[j + 1] - tt[j - 1])
        return (2 * u ** 3 - 3 * u * u + 1) * yy[i] + (u ** 3 - 2 * u * u + u) * h * m(i) + (3 * u * u - 2 * u ** 3) * yy[i + 1] + (u ** 3 - u * u) * h * m(i + 1)
    return f
C = lambda x: math.cos(2 * math.pi * x)
Sn = lambda x: math.sin(2 * math.pi * x)
RUN = closed([(0, .27, .015, -8), (.09, .13, .0, 0), (.20, -.10, .0, 4), (.30, -.31, .045, 32), (.40, -.47, .20, 72), (.54, -.38, .40, 100), (.68, .02, .40, 78), (.80, .30, .24, 25), (.92, .37, .085, -8)])   # avant, hauteur, pointe de pied
WALK = closed([(0, .33, .02, -18), (.10, .23, .0, 0), (.30, -.03, .0, 0), (.48, -.26, .035, 22), (.60, -.38, .10, 50), (.74, -.10, .115, 40), (.88, .26, .07, 0)])
def stride(p, t, n, walk=False, tilt=0.):
    k = s_ = p.leg / .915; ph = t * n; P = {}; f = WALK if walk else RUN; lean = 3 if walk else 8
    z = p.hip - (.022 + .018 * C(2 * ph - .04) if walk else .055 + .034 * C(2 * ph - .22)) * k; P['bassin'] = v3(.012 * Sn(ph + .1), -.02, z); y = (6 if walk else 9) * C(ph); P['bassin_r'] = RX(lean * .6) @ RZ(-y) @ RY((2.5 if walk else 3.5) * Sn(ph + .05))
    P['dos'] = tuple(RX(lean * .4 * q) @ RZ(y * r_) for q, r_ in ((.3, .6), (.6, 1.2), (1, 1.9))); P['cou'] = RZ(-y * .5) @ RX(-lean * .4); P['tete'] = RZ(-y * .4) @ RX(-lean * .3)
    for a, o in (('l', 0), ('r', .5)):
        sg = 1 if a == 'l' else -1; fw, h, pi = f(ph + o); fw *= k; h *= k; pit = math.radians(pi); hy = 0.
        lift = p.H['foot_l'][1] - p.H['ball_l'][1]
        P['cheville_' + a] = v3(sg * (.075 if walk else .05), -fw + .0, p.ankle + h); P['pied_' + a] = RX(pi) @ RZ(sg * 6 * 0); P['orteils_' + a] = RX(pi * (.35 if 0 < pi < 55 and h < .09 * k else 1)); P['genou_' + a] = v3(sg * .06, -1, 0)
        w = C(ph + o + (.5 if walk else .47)); up = (22 if walk else 38) * w + (0 if walk else -12); el = (18 + 10 * max(0, w)) if walk else 92 + 14 * w; R = RX(-up) ; ud = R @ v3(sg * (.16 if walk else .20), 0, -1); ld = R @ RX(-el) @ v3(sg * (.05 if walk else -.22 - .10 * w), 0, -1)
        P['bras_' + a] = (nz(ud), nz(ld)); P['coude_' + a] = nz(R @ v3(sg * .15, 1, 0)); P['main_' + a] = np.eye(3)
    P['doigts'] = .35 if walk else .62; P['queue'] = RX(-8 + 16 * C(2 * ph + .2)) @ RY(10 * Sn(ph)); return P
def cycling(p, t, n, crank, seat, bar):
    ph = t * n; P = {'bassin': v3(.008 * Sn(ph), seat[1] + .01, seat[2] + .085), 'bassin_r': RX(24) @ RY(2.5 * Sn(ph))}; P['dos'] = (RX(8), RX(15), RX(21)); P['cou'] = RX(-18); P['tete'] = RX(-10 + 1.5 * Sn(2 * ph)); P['epaule_av'] = 8
    for a, o in (('l', 0), ('r', .5)):
        sg = 1 if a == 'l' else -1; an = 2 * math.pi * (ph + o); pd = crank + v3(sg * .13, -.17 * math.sin(an), .17 * math.cos(an)); pit = 14 - 12 * math.sin(an + .4)
        R = RX(pit); ball = p.H['ball_' + a] - p.H['foot_' + a]; ball = ball * [0, 1, 1] - v3(0, 0, SOLE); P['cheville_' + a] = pd + v3(0, 0, .012) - R @ ball; P['pied_' + a] = R; P['genou_' + a] = v3(sg * .04, -1, .3)
        P['prise_' + a] = (bar * [sg, 1, 1], nz(v3(-sg * .1, -.75, -.65)), nz(v3(-sg * .75, .25, -.6))); P['coude_' + a] = v3(sg * .5, .35, -1)
    P['doigts'] = .85; P['queue'] = RX(-22 + 4 * Sn(2 * ph)); return P
ease = lambda x: x * x * (3 - 2 * x)
def rep(t, down=.42, hold=.06, up=.36):
    """0 en haut, 1 en bas : descente contrôlée, courte pause, remontée"""
    t = t % 1
    if t < down: return ease(t / down)
    if t < down + hold: return 1.
    if t < down + hold + up: return 1 - ease((t - down - hold) / up)
    return 0.
def squat(p, t):
    k = rep(t); L = p.leg; dep = L * .50 * k; P = {'bassin': v3(0, .02 + .235 * k, p.hip - .008 - dep), 'bassin_r': RX(3 + 31 * k)}; P['dos'] = (RX(1), RX(3 + 3 * k), RX(5 + 5 * k)); P['cou'] = RX(-6 - 14 * k); P['tete'] = RX(-3 - 12 * k); P['epaule'] = 7; P['epaule_av'] = -12
    for a in 'lr':
        sg = 1 if a == 'l' else -1; P['cheville_' + a] = v3(sg * .215, .02, p.ankle); P['pied_' + a] = RZ(sg * 20) ; P['genou_' + a] = v3(sg * .42, -1, 0)
    P['barre'] = True; P['doigts'] = .9; return P
def press(p, t, bench=.51):
    k = rep(t, .40, .05, .35); R = rot((1, 0, 0), -math.pi / 2 + .05); P = {'bassin': v3(0, -.30, bench + .115), 'bassin_r': R, 'dos': (RX(-3), RX(-6), RX(-5)), 'cou': RX(8), 'tete': RX(4), 'epaule_av': -8}
    for a in 'lr':
        sg = 1 if a == 'l' else -1; P['cheville_' + a] = v3(sg * .33, -.76, p.ankle); P['pied_' + a] = RZ(sg * 14); P['genou_' + a] = v3(sg * .5, -.6, 1); g = v3(sg * (.21 + .17 * k), .20 - .07 * k, bench + .87 * (p.H['upperarm_l'][2] / 1.47) - .36 * k)
        P['prise_' + a] = (g, nz(v3(0, .25, 1) if k > 2 else v3(-sg * .02, .55, .83)), nz(v3(0, -.83, .55))); P['coude_' + a] = v3(sg * 1, -.55, -.35)
    P['doigts'] = .95; return P
def curls(p, t):
    P = {'dos': (RX(-1), RX(-2), RX(-3)), 'cou': RX(4), 'doigts': .95}; ks = {}
    for a, o in (('l', 0), ('r', .5)):
        q = (t + o) % 1; ks[a] = ease(clamp(q / .20)) * (1 - ease(clamp((q - .24) / .24)))
    sw = ks['l'] - ks['r']; P['bassin'] = v3(.008 * sw, .012, p.hip - .012); P['bassin_r'] = RY(-1.2 * sw); P['tete'] = RX(5) @ RZ(9 * sw)
    for a in 'lr':
        sg = 1 if a == 'l' else -1; k = ks[a]; P['cheville_' + a] = v3(sg * .15, .0 + .03 * sg, p.ankle); P['pied_' + a] = RZ(sg * 13); S0 = p.H['upperarm_' + a] + v3(0, 0, SOLE - .012); an = math.radians(12 + 122 * k); u = nz(v3(sg * .13, .05 - .20 * k, -1)); l1, l2 = .27 * p.V[:, 2].max() / 1.8, .255 * p.V[:, 2].max() / 1.8
        ld = v3(sg * (.10 - .16 * k), -math.sin(an), -math.cos(an)); ld = nz(ld); g = S0 + u * l1 + ld * (l2 + .085); pn = nz(v3(-sg * (1 - k), -.2 * (1 - k), 0) + k * np.cross(ld, v3(1, 0, 0)) * -1.)
        P['prise_' + a] = (g, ld, pn); P['coude_' + a] = v3(sg * .35, 1, -.2)
    return P
def swing(p, t, n=3):
    q = (t * n) % 1; k = .5 + .5 * C(q)                            # 1 : kettlebell en haut, 0 : entre les jambes
    k = ease(k) * .5 + k * .5; h = 1 - k; P = {'bassin': v3(0, .02 + .20 * h, p.hip - .010 - .115 * h * p.leg / .9), 'bassin_r': RX(-2 + 58 * h)}; P['dos'] = (RX(1 + 2 * h), RX(2 + 3 * h), RX(3 + 4 * h)); P['cou'] = RX(-2 - 22 * h); P['tete'] = RX(-2 - 16 * h); P['doigts'] = .95; P['queue'] = RX(-26 * Sn(q + .12) - 10 * h)
    for a in 'lr': sg = 1 if a == 'l' else -1; P['cheville_' + a] = v3(sg * .235, 0, p.ankle); P['pied_' + a] = RZ(sg * 16); P['genou_' + a] = v3(sg * .30, -1, 0)
    P['balance'] = math.radians(-24 + 106 * k); return P
def pullup(p, t, bar):
    k = 1 - rep(t + .5, .42, .05, .36); k = clamp(k); P = {}; arm = np.linalg.norm(p.H['lowerarm_l'] - p.H['upperarm_l']) + np.linalg.norm(p.H['hand_l'] - p.H['lowerarm_l']) + .085; sh = p.H['upperarm_l'][2] - (p.H['thigh_l'][2]); half = .36 - p.H['upperarm_l'][0] * .95
    zlow = bar[2] - math.sqrt(arm ** 2 - half ** 2) * .965 - .035; z = zlow + (bar[2] - .16 - zlow) * k - sh; P['bassin'] = v3(0, bar[1] + .06 + .11 * k, z); P['bassin_r'] = RX(-3 - 9 * k); P['dos'] = (RX(-2 - 2 * k), RX(-3 - 5 * k), RX(-4 - 7 * k)); P['cou'] = RX(-4 - 8 * k); P['tete'] = RX(-6); P['epaule'] = 24 - 20 * k; P['doigts'] = 1.
    for a in 'lr':
        sg = 1 if a == 'l' else -1; hy = P['bassin'][1]; P['prise_' + a] = (v3(sg * .36, bar[1], bar[2]), nz(v3(0, -.25, 1)), v3(0, -1, -.2)); P['coude_' + a] = v3(sg * 1, .15 + .3 * k, -.5)
        P['cheville_' + a] = v3(sg * .06 - .03 * (a == 'l'), hy + .30 + .03 * Sn(t), z - p.leg * (.86 if a == 'l' else .80)); P['pied_' + a] = RX(42); P['genou_' + a] = v3(sg * .1, -1, 0)
    return P


def mocap(p, t, clip, tours, miroir=False, bras=True):
    """mouvement capté, adapté aux proportions de la personne ; `tours` : nombre de passages du clip par boucle"""
    n = len(CAPT[clip + '/R/bassin']); x = (t * tours % 1) * n; i = int(x) % n; u = x - int(x); M = np.diag([-1., 1, 1]); K = lambda k: k[:-1] + ('r' if k[-1] == 'l' else 'l') if miroir and k[-2:-1] == '_' else k
    def Ro(k): A = CAPT[f'{clip}/R/{K(k)}']; q = A[i] * (1 - u) + A[(i + 1) % n] * u; a, _, b = np.linalg.svd(q); q = a @ b; return M @ q @ M if miroir else q
    def Po(k, g='P'): A = CAPT[f'{clip}/{g}/{K(k)}'].astype(float); q = A if g == '0' else A[i] * (1 - u) + A[(i + 1) % n] * u; return q * [-1, 1, 1] if miroir else q
    ln = lambda a, b: np.linalg.norm(Po(a, '0') - Po(b, '0')); k = p.leg / (ln('hanche_l', 'genou_l') + ln('genou_l', 'cheville_l')); z0 = Po('cheville_l', '0')[2]
    sol = lambda q: v3(q[0] * k, q[1] * k, p.ankle + (q[2] - z0) * k)
    B, d1, d2, d3, c, h = (Ro(q) for q in ('bassin', 'dos1', 'dos2', 'dos3', 'cou', 'tete')); P = {'bassin': sol((Po('hanche_l') + Po('hanche_r')) / 2), 'bassin_r': B, 'dos': (B.T @ d1, d1.T @ d2, d2.T @ d3), 'cou': d3.T @ c, 'tete': c.T @ h}
    for a in 'lr':
        sg = 1 if a == 'l' else -1; H_, G, F_ = Po('hanche_' + a), Po('genou_' + a), Po('cheville_' + a); fd = Ro('pied_' + a); P['cheville_' + a] = sol(F_); P['pied_' + a] = fd; P['orteils_' + a] = Ro('orteils_' + a); P['genou_' + a] = nz(G - (H_ + F_) / 2 + .03 * (fd @ v3(0, -1, 0)))
        if bras:
            S_, E_, W_ = Po('epaule_' + a), Po('coude_' + a), Po('poignet_' + a); hr = Ro('main_' + a); P['clav_' + a] = d3.T @ Ro('clav_' + a); P['bras_' + a] = (nz(E_ - S_), nz(W_ - E_)); P['coude_' + a] = nz(E_ - (S_ + W_) / 2 + v3(0, .02, 0)); P['paume_' + a] = (hr @ v3(sg, 0, 0), hr @ v3(0, 0, -1))
    P['doigts'] = .55; return P
def course(p, t, miroir=False):
    P = mocap(p, t, 'course', 2, miroir); w = Sn(t * 12); P['queue'] = RX(-10 + 14 * w) @ RY(9 * Sn(t * 6)); return P
def marche(p, t, n=4):
    """jambes et bassin captés, bras balancés en opposition"""
    P = mocap(p, t, 'marche', n, bras=False); fw = [P['cheville_' + a][1] - P['bassin'][1] for a in 'lr']; P['doigts'] = .35; ty = P['bassin_r']; P['dos'] = (RX(1), RX(1) @ ty.T @ RX(1), RX(1)); P['cou'] = RX(3); P['tete'] = RX(2)
    for a, y in zip('lr', fw[::-1]): sg = 1 if a == 'l' else -1; up = clamp(-y / .42, -1.2, 1.2) * 24; R = RX(-up); P['bras_' + a] = (nz(R @ v3(sg * .15, 0, -1)), nz(R @ RX(-16 - 9 * max(0, up / 24)) @ v3(sg * .04, 0, -1))); P['coude_' + a] = nz(R @ v3(sg * .15, 1, 0))
    return P
def squat_capte(p, t):
    P = mocap(p, t, 'squat', 2, bras=False); P['barre'] = True; P['doigts'] = .9; P['epaule'] = 7; P['epaule_av'] = -12; return P
def vie(f, souffle=2, regard=1.):
    """respiration, regard et petits transferts de poids, différents pour chacun"""
    def g(p, t):
        P = f(p, t); r = random.Random(p.name + 'vie'); a = [r.random() for _ in range(8)]; W = lambda k, i: Sn(k * t + a[i]) + .5 * Sn((k + 1) * t + a[i + 1])
        b = Sn(souffle * t + a[7]); d = P.get('dos', (np.eye(3),) * 3); P['dos'] = (d[0], d[1] @ RX(-.5 * b), d[2] @ RX(-.9 * b) @ RZ(.8 * W(1, 0))); P['epaule'] = P.get('epaule', 0) + .9 * b
        P['cou'] = P.get('cou', np.eye(3)) @ RZ(1.6 * regard * W(1, 2)) @ RX(.8 * W(2, 3)); P['tete'] = P.get('tete', np.eye(3)) @ RZ(2.2 * regard * W(1, 3)) @ RY(1.1 * W(1, 4)) @ RX(1.2 * W(2, 5)); return P
    return g


CRANK, SEAT, BARS, PULL = v3(0, 0, .30), v3(0, .28, .99), v3(.22, -.47, 1.05), v3(0, 0, 2.37)
MOVES = {
    'halteres': vie(lambda p, t: curls(p, t * 2)), 'kettlebell': vie(lambda p, t: swing(p, t, 4), 4, .4), 'squat': vie(lambda p, t: squat_capte(p, t + .15), 2, .4), 'couche': vie(lambda p, t: press(p, t * 2 + .5), 2, .3), 'traction': vie(lambda p, t: pullup(p, t * 2 + .3, PULL), 2, .4),
    'course2': vie(lambda p, t: course(p, t, True), 3, .8), 'course1': vie(lambda p, t: course(p, t + .16), 3, .8), 'course3': vie(lambda p, t: marche(p, t), 2),
    'velo1': vie(lambda p, t: cycling(p, t, 6, CRANK, SEAT, BARS), 3, .7), 'velo2': vie(lambda p, t: cycling(p, t + .03, 7, CRANK, SEAT, BARS), 3, .7),
}
