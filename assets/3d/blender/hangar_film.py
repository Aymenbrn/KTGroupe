"""KT Groupe — film du hero : un hangar abandonné devient une salle de sport, en un seul plan continu.

Tout est construit en code dans Blender (Cycles), habillé des matières Poly Haven de assets/3d/textures.
Le temps T va de 0 à 239 ; chaque image est calculée par `apply(T)`, donc on peut rendre par morceaux.

    python hangar_film.py --glb DOSSIER --out DOSSIER --n 300 --from 0 --to 299 --step 1 --w 1600 --h 900 --spp 48

--glb : modèles de assets/3d/models décompressés (gltf-transform copy), voir README.
--blend FICHIER : enregistre la scène à l'instant --at au lieu de rendre.
"""
import argparse, math, os, random, sys, tempfile
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler

ap = argparse.ArgumentParser()
ap.add_argument('--glb', required=True)
ap.add_argument('--out', default=os.path.join(tempfile.gettempdir(), 'film'))
ap.add_argument('--from', dest='a', type=int, default=0)
ap.add_argument('--to', dest='b', type=int, default=-1)
ap.add_argument('--step', type=int, default=1)
ap.add_argument('--list', default='', help='instants T séparés par des virgules (essais)')
ap.add_argument('--w', type=int, default=1600)
ap.add_argument('--h', type=int, default=900)
ap.add_argument('--spp', type=int, default=48); ap.add_argument('--flou', type=int, default=1, help='poses moyennées par image de la boucle : flou de mouvement des sportifs')
ap.add_argument('--blend', default='')
ap.add_argument('--at', type=float, default=239)
ap.add_argument('--boucle', type=int, default=0, help='calcule la boucle finale : N images, caméra fixe, sportifs en mouvement')
ap.add_argument('--bande', default='', help='haut,bas (0 à 1) : hors de cette bande, la boucle reprend sa première image')
ap.add_argument('--gpu', action='store_true')
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, '..', 'textures')
random.seed(7); rng = np.random.default_rng(7)

# ---------------------------------------------------------------- dimensions (mètres)
W, EAVE, RIDGE, BAY, NB = 10.0, 5.2, 8.2, 6.0, 9
L = BAY * NB
SL = math.hypot(W, RIDGE - EAVE); PITCH = math.atan2(RIDGE - EAVE, W)
DOOR = 1               # travée de la porte latérale (mur gauche)
LANE = 1.55            # demi-largeur de la piste

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
anims = []             # fonctions f(T) appelées à chaque image
clamp = lambda v, a=0., b=1.: min(b, max(a, v))
ramp = lambda t, a, b: clamp((t - a) / (b - a))
sm = lambda x: x * x * (3 - 2 * x)
out3 = lambda x: 1 - (1 - x) ** 3
in2 = lambda x: x * x

# ---------------------------------------------------------------- bruit
def vnoise(x, y, s=0):
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda i, j: np.modf(np.abs(np.sin((xi + i) * 127.1 + (yi + j) * 311.7 + s * 74.7) * 43758.5453))[0]
    return (h(0, 0) * (1 - fx) + h(1, 0) * fx) * (1 - fy) + (h(0, 1) * (1 - fx) + h(1, 1) * fx) * fy
def fbm(x, y, s=0, o=4):
    v = 0; a = .5
    for k in range(o): v = v + a * vnoise(x * 2 ** k, y * 2 ** k, s + k); a *= .5
    return v

# ---------------------------------------------------------------- maillages
def mesh(name, V, F, uv=None, mat=None, smooth=False, col=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F])
    if uv is not None:
        l = me.uv_layers.new(name='UV'); idx = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', idx)
        l.data.foreach_set('uv', np.asarray(uv, float)[idx].ravel())
    for m in ([mat] if mat and not isinstance(mat, list) else mat or []): me.materials.append(m)
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update(); return me
def obj(me, loc=(0, 0, 0), rot=(0, 0, 0), scale=None, name=None, parent=None):
    o = bpy.data.objects.new(name or me.name, me); S.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    if scale is not None: o.scale = scale if hasattr(scale, '__len__') else (scale,) * 3
    if parent: o.parent = parent
    return o
class B:
    """Assemble des pièces simples dans un seul maillage, avec UV en mètres et une matière par pièce."""
    def __init__(s): s.V = []; s.F = []; s.UV = []; s.M = []; s.mats = []; s.sm = []
    def mi(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def face(s, pts, uvs, m, smooth=False):
        n = len(s.V); s.V += [tuple(p) for p in pts]; s.F.append(tuple(range(n, n + len(pts)))); s.UV += [tuple(u) for u in uvs]; s.M.append(s.mi(m)); s.sm.append(smooth)
    def box(s, c, d, m, R=None, uvo=None):
        """boîte centrée c, dimensions d, rotation R (Matrix 3x3) ; UV décalées au hasard"""
        c = Vector(c); hx, hy, hz = [a / 2 for a in d]; o = uvo if uvo is not None else (random.random() * 7, random.random() * 7)
        for ax in range(3):
            for sg in (-1, 1):
                u, v = [(1, 2), (0, 2), (0, 1)][ax]; H = (hx, hy, hz); q = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = [0, 0, 0]; p[ax] = sg * H[ax]; p[u] = a * H[u]; p[v] = b * H[v]; q.append(p)
                if (sg > 0) == (ax == 1): q.reverse()
                uv = [(p[u] + o[0], p[v] + o[1]) for p in q]
                s.face([c + (R @ Vector(p) if R else Vector(p)) for p in q], uv, m)
        return s
    def beam(s, a, b, w, h, m, roll=0):
        a, b = Vector(a), Vector(b); d = b - a
        R = d.to_track_quat('Y', 'Z').to_matrix() @ Matrix.Rotation(roll, 3, 'Y')
        return s.box((a + b) / 2, (w, d.length, h), m, R)
    def ibeam(s, a, b, w, h, m, t=.016, up=None):
        a, b = Vector(a), Vector(b); d = b - a
        R = d.to_track_quat('Y', 'Z').to_matrix()
        if up is not None:
            y = d.normalized(); x = y.cross(Vector(up)).normalized(); z = x.cross(y); R = Matrix((x, y, z)).transposed()
        c = (a + b) / 2; l = d.length
        s.box(c, (t, l, h - 2 * t), m, R)
        for sg in (-1, 1): s.box(c + R @ Vector((0, 0, sg * (h - t) / 2)), (w, l, t), m, R)
        return s
    def tube(s, pts, r, m, n=12, cap=True):
        pts = [Vector(p) for p in pts]; rings = []; ln = 0
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            x = d.orthogonal().normalized() if i == 0 else (x - d * x.dot(d)).normalized(); y = d.cross(x)
            if i: ln += (p - pts[i - 1]).length
            rr = r[i] if hasattr(r, '__len__') else r
            rings.append(([p + (x * math.cos(a) + y * math.sin(a)) * rr for a in [2 * math.pi * k / n for k in range(n + 1)]], ln, rr))
        for (A0, l0, r0), (A1, l1, r1) in zip(rings, rings[1:]):
            for k in range(n):
                u = lambda j, rr: 2 * math.pi * j / n * max(rr, .02)
                s.face([A0[k], A0[k + 1], A1[k + 1], A1[k]], [(u(k, r0), l0), (u(k + 1, r0), l0), (u(k + 1, r1), l1), (u(k, r1), l1)], m, True)
        if cap:
            s.face([p for p in reversed(rings[0][0][:-1])], [(p.x, p.y) for p in reversed(rings[0][0][:-1])], m)
            s.face(rings[-1][0][:-1], [(p.x, p.y) for p in rings[-1][0][:-1]], m)
        return s
    def cyl(s, a, b, r, m, n=20): return s.tube([a, b], r, m, n)
    def lathe(s, prof, m, axis='Z', at=(0, 0, 0), n=28):
        at = Vector(at)
        def P(r, h, k):
            a = 2 * math.pi * k / n; c, d = r * math.cos(a), r * math.sin(a)
            return at + Vector({'Z': (c, d, h), 'X': (h, c, d), 'Y': (d, h, c)}[axis])
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            sharp = abs(h1 - h0) < 1e-5 or abs(r1 - r0) < 1e-5
            for k in range(n):
                q = [P(r0, h0, k), P(r0, h0, k + 1), P(r1, h1, k + 1), P(r1, h1, k)]
                if r0 < 1e-6: q = q[1:]
                elif r1 < 1e-6: q = q[:3]
                s.face(q, [(p.x + p.y * .3, p.z + p.y * .5) for p in q], m, True)
        return s
    def done(s, name, bevel=0, weld=True):
        me = bpy.data.meshes.new(name); me.from_pydata(s.V, [], s.F)
        l = me.uv_layers.new(name='UV'); l.data.foreach_set('uv', np.asarray(s.UV, float).ravel())
        for m in s.mats: me.materials.append(m)
        me.polygons.foreach_set('material_index', s.M); me.polygons.foreach_set('use_smooth', s.sm)
        me.update()
        if weld or bevel:
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            if bevel:
                es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .6]
                bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=2, affect='EDGES', profile=.6, clamp_overlap=True)
                for f in bm.faces: f.smooth = True
            for e in bm.edges:
                if len(e.link_faces) == 2 and e.calc_face_angle(0) > .7: e.smooth = False
            bm.to_mesh(me); bm.free()
        if bevel:                                                  # normales pondérées par l'aire : les grands plats restent plats
            o = bpy.data.objects.new('_', me); S.collection.objects.link(o); md = o.modifiers.new('n', 'WEIGHTED_NORMAL'); md.keep_sharp = True; md.weight = 90
            m2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); m2.name = name; bpy.data.objects.remove(o); bpy.data.meshes.remove(me); me = m2
        return me

# ---------------------------------------------------------------- matières
FOGK = []   # nœuds « densité de brume » à piloter
WAVE = {}   # fronts de chantier : nom -> [nœuds valeur]
imgs = {}
def img(f, data=False):
    k = (f, data)
    if k not in imgs:
        i = bpy.data.images.load(os.path.abspath(os.path.join(TEX, f)), check_existing=False)
        if data: i.colorspace_settings.name = 'Non-Color'
        imgs[k] = i
    return imgs[k]
class M:
    """Petit assistant de nœuds."""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear()
        s.out = s.t.nodes.new('ShaderNodeOutputMaterial')
    def n(s, ty, **k):
        nd = s.t.nodes.new('ShaderNode' + ty); ins = k.pop('i', {})
        for a, v in k.items(): setattr(nd, a, v)
        for a, v in ins.items(): s.set(nd, a, v)
        return nd
    def set(s, nd, a, v):
        sk = nd.inputs[a]
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sk)
        elif isinstance(v, (tuple, list)) and sk.type == 'RGBA' and len(v) == 3: sk.default_value = (*v, 1)
        else: sk.default_value = v
    def math(s, op, a, b=0., c=0., cl=False): return s.n('Math', operation=op, use_clamp=cl, i={0: a, 1: b, 2: c}).outputs[0]
    def mix(s, f, a, b, mode='MIX'):
        nd = s.n('Mix', data_type='RGBA', blend_type=mode); nd.inputs[0].default_value = 0
        for i, v in ((0, f), (6, a), (7, b)): s.set(nd, i, v)
        return nd.outputs[2]
    def mixf(s, f, a, b): return s.n('Mix', data_type='FLOAT', i={0: f, 2: a, 3: b}).outputs[0]
    def step(s, x, a, b): return s.n('MapRange', interpolation_type='SMOOTHSTEP', i={0: x, 1: a, 2: b, 3: 0., 4: 1.}).outputs[0]
    def uv(s, sc=1., rot=0, src='UV'):
        c = s.n('TexCoord').outputs['UV'] if src == 'UV' else s.n('NewGeometry').outputs['Position'] if src == 'P' else s.n('TexCoord').outputs['Object']
        return s.n('Mapping', i={'Vector': c, 'Scale': (sc, sc, sc) if not hasattr(sc, '__len__') else sc, 'Rotation': (0, 0, rot)}).outputs[0]
    def noise(s, v, sc, det=4., rough=.55, dist=0.):
        return s.n('TexNoise', i={'Vector': v, 'Scale': sc, 'Detail': det, 'Roughness': rough, 'Distortion': dist}).outputs[0]
    def tex(s, f, v, data=False, box=0):
        nd = s.n('TexImage', image=img(f, data), i={0: v})
        if box: nd.projection = 'BOX'; nd.projection_blend = box
        return nd.outputs[0]
    def pbr(s, base, v, ext='jpg', box=0, nstr=1.):
        """(couleur, rugosité, métal, normale)"""
        base = ('hd/' if ext == 'webp' else '') + base; c = s.tex(f'{base}_diff.{ext}', v, box=box); arm = s.n('SeparateColor', i={0: s.tex(f'{base}_arm.{ext}', v, True, box)})
        nr = s.n('NormalMap', i={'Color': s.tex(f'{base}_nor.{ext}', v, True, box), 'Strength': nstr}).outputs[0]
        return s.mix(1., c, s.n('CombineColor', i={0: arm.outputs[0], 1: arm.outputs[0], 2: arm.outputs[0]}).outputs[0], 'MULTIPLY'), arm.outputs[1], arm.outputs[2], nr
    def sat(s, c, v, val=1.): return s.n('HueSaturation', i={'Saturation': v, 'Value': val, 'Color': c}).outputs[0]
    def bump(s, h, st=.3, d=.01, n=None):
        nd = s.n('Bump', i={'Strength': st, 'Distance': d, 'Height': h})
        if n: s.set(nd, 'Normal', n)
        return nd.outputs[0]
    def bsdf(s, col, rough=.5, metal=0., normal=None, **k):
        nd = s.n('BsdfPrincipled', i={'Base Color': col, 'Roughness': rough, 'Metallic': metal, **k})
        if normal: s.set(nd, 'Normal', normal)
        return nd.outputs[0]
    def mixs(s, f, a, b): return s.n('MixShader', i={0: f, 1: a, 2: b}).outputs[0]
    def wave(s, name, soft=.6, wob=.8, axis=1, inv=False):
        """1 derrière le front `name` (déjà fait), 0 devant ; bord irrégulier"""
        p = s.n('NewGeometry').outputs['Position']; x = s.n('SeparateXYZ', i={0: p}).outputs[axis]
        v = s.n('Value'); WAVE.setdefault(name, []).append(v)
        d = s.math('ADD', s.math('SUBTRACT', v.outputs[0], x), s.math('MULTIPLY', s.math('SUBTRACT', s.noise(p, 1.3), .5), wob * 2))
        return s.step(d, 0., soft)
    def end(s, sh, disp=None):
        lp = s.n('LightPath'); d = s.n('CameraData').outputs['View Distance']
        k = s.n('Value'); FOGK.append(k)
        f = s.math('MULTIPLY', s.math('SUBTRACT', 1., s.math('EXPONENT', s.math('MULTIPLY', s.math('MULTIPLY', d, k.outputs[0]), -1.))), lp.outputs['Is Camera Ray'])
        e = s.n('Emission', i={0: (.60, .64, .68), 1: .8}); FOGE.append(e)
        s.t.links.new(s.mixs(f, sh, e.outputs[0]), s.out.inputs[0]); return s.m
FOGE = []

def simple(name, col, rough=.5, metal=0., grain=0., **k):
    m = M(name); c = m.uv(); n = None; r = rough
    if grain: n = m.bump(m.noise(c, 260., 2.), grain, .002)
    sm_ = m.noise(m.n('NewGeometry').outputs['Position'], 5., 5.)          # traces, usure très légères
    r = m.mixf(m.step(sm_, .3, .75), rough * .82, min(1, rough * 1.2))
    return m.end(m.bsdf(col, r, metal, n, **k))

def m_rust(name, pale=.5, scale=.42, paint=(.52, .54, .52), trans=0.):
    """bac acier rouillé : peinture passée, coulures de rouille, nervures en vraie géométrie"""
    m = M(name); v = m.uv(scale); c, r, me, nr = m.pbr('rusty_corrugated_iron', v, nstr=.35)
    c2, r2, me2, n2 = m.pbr('rusty_metal_02', m.uv(.35, 1.2), nstr=.7)
    uv = m.uv(1.); info = m.n('ObjectInfo').outputs['Random']
    streak = m.noise(m.n('Mapping', i={'Vector': uv, 'Scale': (3.2, .35, 1)}).outputs[0], 1.6, 8., .7)
    big = m.noise(uv, .55, 5., .6)
    f = m.step(m.math('ADD', m.math('MULTIPLY', streak, .65), m.math('MULTIPLY', big, .45)), pale - .07, pale + .06)
    pc = m.mix(m.step(m.noise(uv, 2.4, 8., .65), .35, .75), paint, tuple(a * .6 for a in paint))
    rc = m.mix(.72, m.sat(c2, .78, .62), m.mix(m.noise(uv, 5., 8., .7), (.17, .050, .022), (.050, .022, .014)))
    col = m.mix(f, pc, rc); col = m.mix(m.math('MULTIPLY', m.step(m.noise(uv, 1.1, 6.), .45, .8), .55), col, (.045, .04, .034))
    b = m.bump(m.noise(uv, 40., 5.), .35, .004, n2)
    return m.end(m.bsdf(col, m.mixf(f, .5, .86), m.mixf(f, .25, .05), b))

def m_frost(name, col=(.50, .54, .42), dirt=.55):
    m = M(name); uv = m.uv(); d = m.step(m.noise(m.n('Mapping', i={'Vector': uv, 'Scale': (2., .5, 1)}).outputs[0], 1.8, 8., .7), .35, .75)
    c = m.mix(m.math('MULTIPLY', d, dirt), col, (.09, .085, .05))
    a = m.bsdf(c, .35); t = m.n('BsdfTranslucent', i={0: c}).outputs[0]
    return m.end(m.mixs(.62, a, t))

def m_glass(name, tint=(.86, .92, .93), refl=1.):
    m = M(name); g = m.n('NewGeometry'); co = m.math('ABSOLUTE', m.n('VectorMath', operation='DOT_PRODUCT', i={0: g.outputs['Normal'], 1: g.outputs['Incoming']}).outputs[1])
    fr = m.math('ADD', .04, m.math('MULTIPLY', .96, m.math('POWER', m.math('SUBTRACT', 1., co), 5.)))
    return m.end(m.mixs(m.math('MULTIPLY', fr, refl), m.n('BsdfTransparent', i={0: tint}).outputs[0], m.n('BsdfGlossy', i={0: (1, 1, 1), 1: .02}).outputs[0]))

def m_emit(name, col, st, cam=1.):
    m = M(name); v = m.n('Value'); e = m.n('Emission', i={0: col, 1: m.math('MULTIPLY', v.outputs[0], m.mixf(m.n('LightPath').outputs['Is Camera Ray'], 1., cam))}); e = [m.t.links.new(e.outputs[0], m.out.inputs[0]), v][1]; return m.m, e
    m.out.id_data.links.new(e.outputs[0], m.out.inputs[0]); m.m['e'] = 1; return m.m, e

def m_steel():
    """charpente : acier gris rouillé puis thermolaquage noir au passage du front"""
    m = M('charpente'); p = m.uv(1., src='P'); c, r, me, n = m.pbr('rusty_metal_02', m.uv(.5))
    g = m.mix(m.step(m.noise(p, 1.6, 8., .65), .42, .62), (.23, .235, .225), m.mix(.5, c, (.12, .05, .025)))
    w = m.wave('struct', .25, .5); fine = m.bump(m.noise(m.uv(), 300., 2.), .06, .002)
    old = m.bsdf(g, .8, .1, n); new = m.bsdf((.016, .017, .019), .42, 0., fine)
    return m.end(m.mixs(w, old, new))

def m_floor():
    """sol : dalle ruinée -> dalle reprise -> chape liquide"""
    m = M('dalle'); p = m.uv(1., src='P')
    c, r, me, n = m.pbr('damaged_concrete_floor', m.uv(.22, .3, 'P'), nstr=1.2)
    big = m.noise(p, .22, 6., .6)
    c = m.mix(1., m.sat(c, .35), m.mix(m.step(big, .35, .7), (2.5, 2.42, 2.28), (1.35, 1.28, 1.18)), 'MULTIPLY')
    # fissures : cellules de Voronoï déformées
    wp = m.n('VectorMath', operation='ADD', i={0: p, 1: m.n('VectorMath', operation='SCALE', i={0: m.n('TexNoise', i={'Vector': p, 'Scale': 1.1, 'Detail': 6.}).outputs[1], 3: 1.1}).outputs[0]}).outputs[0]
    cr = m.n('TexVoronoi', feature='DISTANCE_TO_EDGE', voronoi_dimensions='2D', i={'Vector': wp, 'Scale': .33}).outputs[0]
    cr2 = m.n('TexVoronoi', feature='DISTANCE_TO_EDGE', voronoi_dimensions='2D', i={'Vector': wp, 'Scale': .95}).outputs[0]
    k = m.math('SUBTRACT', 1., m.math('MULTIPLY', m.step(cr, .002, .014), m.math('MAXIMUM', m.step(cr2, .001, .016), m.step(big, .55, .4))))
    c = m.mix(m.math('MULTIPLY', k, .88), c, (.02, .018, .015))
    moss = m.math('MULTIPLY', m.step(m.noise(p, .35, 7., .7), .60, .70), m.step(m.noise(p, 9., 5.), .3, .6))
    c = m.mix(m.math('MULTIPLY', moss, .8), c, (.045, .06, .018))
    wet = m.step(m.noise(p, .28, 3., .5), .60, .66)
    old = m.bsdf(m.mix(m.math('MULTIPLY', wet, .55), c, (.02, .02, .02)), m.mixf(wet, .88, .16), 0., m.bump(k, .7, -.02, n))
    c1, r1, _, n1 = m.pbr('hangar_concrete_floor', m.uv(.16, .1, 'P'), 'webp', nstr=.5)
    c1 = m.mix(m.step(m.noise(p, .5, 7., .62), .3, .75), m.mix(.35, c1, (.20, .197, .19)), m.mix(.35, c1, (.33, .325, .31)))
    new = m.bsdf(c1, m.mixf(m.noise(p, 1.2, 6.), .30, .62), 0., n1)
    scr = m.bsdf(m.mix(m.noise(p, .8, 4.), (.23, .215, .20), (.27, .255, .235)), m.mixf(m.wave('dry', 9., .5), .035, .34), 0., m.bump(m.noise(p, .9, 2.), .05, .02), **{'Coat Weight': .4, 'Coat Roughness': .03})
    s = m.mixs(m.wave('clean', .35, .9), old, new); s = m.mixs(m.wave('screed', .10, .45), s, scr)
    return m.end(s)

def m_yard():
    m = M('cour'); p = m.uv(1., src='P'); c, r, me, n = m.pbr('damaged_concrete_floor', m.uv(.2, .8, 'P'), nstr=1.3)
    big = m.noise(p, .11, 7., .62); c = m.mix(1., m.sat(c, .30), m.mix(m.step(big, .32, .68), (1.75, 1.74, 1.70), (.80, .79, .77)), 'MULTIPLY')
    wp = m.n('VectorMath', operation='ADD', i={0: p, 1: m.n('VectorMath', operation='SCALE', i={0: m.n('TexNoise', i={'Vector': p, 'Scale': .7, 'Detail': 7.}).outputs[1], 3: 1.8}).outputs[0]}).outputs[0]
    cr = m.n('TexVoronoi', feature='DISTANCE_TO_EDGE', voronoi_dimensions='2D', i={'Vector': wp, 'Scale': .2}).outputs[0]
    k = m.math('SUBTRACT', 1., m.step(cr, .002, .016)); c = m.mix(m.math('MULTIPLY', k, .9), c, (.018, .017, .012))
    x = m.n('SeparateXYZ', i={0: p}); dist = m.math('SUBTRACT', m.math('ABSOLUTE', m.math('SUBTRACT', x.outputs[0], -4.)), 30.)
    earth = m.math('MAXIMUM', m.step(m.noise(p, .16, 8., .66), .57, .66), m.step(m.math('ADD', dist, m.math('MULTIPLY', big, 20.)), 12., 24.))
    g = m.mix(m.step(m.noise(p, 2.2, 6., .7), .35, .7), (.052, .056, .021), (.125, .105, .055))
    c = m.mix(earth, c, g)
    wet = m.math('MULTIPLY', m.step(m.noise(p, .19, 3., .45), .56, .61), m.math('SUBTRACT', 1., earth))
    c = m.mix(m.math('MULTIPLY', wet, .6), c, (.02, .02, .02))
    b = m.bump(m.math('MULTIPLY', m.noise(p, 14., 6.), earth), .9, .06, m.bump(k, .7, -.03, n))
    return m.end(m.bsdf(c, m.mixf(wet, .9, .06), 0., m.mix(wet, b, m.n('NewGeometry').outputs['Normal'])))

def m_plaster():
    m = M('mur'); c, r, me, n = m.pbr('painted_plaster_wall', m.uv(.33), nstr=.35); p = m.uv(1., src='P')
    raw = m.bsdf(m.mix(.8, c, m.mix(m.step(m.noise(p, .7, 7., .65), .3, .7), (.26, .255, .24), (.33, .325, .305))), .82, 0., n)
    fin = m.bsdf(m.mix(m.noise(p, .5, 6.), (.56, .525, .47), (.62, .585, .53)), .78, 0., m.bump(m.noise(m.uv(), 90., 4.), .12, .003))
    return m.end(m.mixs(m.wave('paint', .3, .5), raw, fin))

def m_brick():
    """soubassement en briques sombres, monté rang par rang (transparent au-dessus du front)"""
    m = M('briques'); uv = m.uv(); x = m.n('SeparateXYZ', i={0: uv}); g = m.n('NewGeometry'); wp = m.n('SeparateXYZ', i={0: g.outputs['Position']})
    H = .075; LB = .25
    row = m.math('FLOOR', m.math('DIVIDE', wp.outputs[2], H)); sh = m.math('ADD', m.math('DIVIDE', wp.outputs[1], LB), m.math('MULTIPLY', m.math('MODULO', row, 2.), .5))
    colb = m.math('FLOOR', sh); fx = m.math('MULTIPLY', m.math('PINGPONG', m.math('SUBTRACT', sh, colb), .5), LB); fz = m.math('MULTIPLY', m.math('PINGPONG', m.math('SUBTRACT', m.math('DIVIDE', wp.outputs[2], H), row), .5), H)
    j = m.step(m.math('MINIMUM', fx, fz), .003, .007)
    rnd = m.n('TexWhiteNoise', noise_dimensions='2D', i={'Vector': m.n('CombineXYZ', i={0: colb, 1: row}).outputs[0]}).outputs[0]
    c = m.mix(rnd, (.028, .027, .027), (.075, .068, .064)); c = m.mix(m.noise(m.uv(1., src='P'), 30., 5.), c, m.mix(.5, c, (.10, .09, .085)))
    c = m.mix(j, (.055, .052, .05), c)
    b = m.bump(m.math('ADD', j, m.math('MULTIPLY', m.noise(m.uv(1., src='P'), 60., 5.), .35)), .7, .008)
    s = m.bsdf(c, .72, 0., b)
    v = m.n('Value'); WAVE.setdefault('brick', []).append(v)     # altitude + avance le long du mur
    order = m.math('ADD', m.math('ADD', row, rnd), m.math('MULTIPLY', wp.outputs[1], .55))
    return m.end(m.mixs(m.math('GREATER_THAN', v.outputs[0], order), m.n('BsdfTransparent').outputs[0], s))

def m_rubber(name='caoutchouc_sol'):
    m = M(name); p = m.uv(1., src='P'); uv = m.uv(); sp = m.n('TexVoronoi', i={'Vector': p, 'Scale': 95.})
    f = m.math('MULTIPLY', m.math('LESS_THAN', m.n('SeparateColor', i={0: sp.outputs[1]}).outputs[0], .09), m.math('LESS_THAN', sp.outputs[0], .42))
    c = m.mix(m.noise(p, .6, 5.), (.020, .0205, .022), (.030, .030, .032)); c = m.mix(f, c, (.20, .20, .205))
    return m.end(m.bsdf(c, m.mixf(m.noise(p, 1.5, 5.), .50, .70), 0., m.bump(m.noise(p, 170., 3.), .35, .003)))

def m_turf(blade=False):
    m = M('gazon_brin' if blade else 'gazon'); p = m.uv(1., src='P')
    x = m.n('SeparateXYZ', i={0: m.n('ObjectInfo').outputs['Location']}) if False else m.n('SeparateXYZ', i={0: p})
    u = m.math('DIVIDE', m.math('ADD', x.outputs[0], LANE), 2 * LANE); v = m.math('DIVIDE', x.outputs[1], L)
    mk = m.n('TexImage', image=MARK, i={0: m.n('CombineXYZ', i={0: u, 1: v}).outputs[0]}, extension='EXTEND').outputs[0]
    k = m.n('SeparateColor', i={0: mk}).outputs[0]
    g = m.mix(m.noise(p, 70., 3.), (.046, .090, .022), (.108, .180, .046)); g = m.mix(m.math('MULTIPLY', m.step(m.noise(p, .9, 4.), .35, .7), .35), g, (.05, .11, .015))
    c = m.mix(k, g, (.72, .72, .68))
    s = m.bsdf(c, .62, 0., None if blade else m.bump(m.noise(p, 130., 4.), 1., .012))
    if blade: s = m.mixs(.28, s, m.n('BsdfTranslucent', i={0: c}).outputs[0])
    vv = m.n('Value'); WAVE.setdefault('turf', []).append(vv)
    return m.end(m.mixs(m.math('GREATER_THAN', x.outputs[1], vv.outputs[0]), m.n('BsdfTransparent').outputs[0], s))

def mark_image():
    """lignes blanches et chiffres de la piste, 1 px ≈ 6 mm"""
    f = os.path.join(TEX, 'film', 'piste.png')
    if os.path.exists(f): i = bpy.data.images.load(f); i.colorspace_settings.name = 'Non-Color'; return i
    from PIL import Image, ImageDraw, ImageFont
    w, h = 512, 8192; im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im); px = w / (2 * LANE); py = h / L
    lw = int(.075 * px); d.rectangle((0, 0, lw, h), fill=255); d.rectangle((w - lw, 0, w, h), fill=255)
    font = None
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
        if os.path.exists(f): font = ImageFont.truetype(f, 180); break
    for i in range(12):
        y = 7.0 + i * 4; Y = h - y * py; t = max(3, .055 * py)
        for a, b in ((.32, 1.12), (2 * LANE - 1.12, 2 * LANE - .32)): d.rectangle((a * px, Y - t / 2, b * px, Y + t / 2), fill=255)
        s = Image.new('L', (400, 300), 0); ImageDraw.Draw(s).text((200, 150), str(i * 4), fill=255, font=font, anchor='mm'); bb = s.getbbox(); s = s.crop(bb)
        ww, hh = int(s.width / 180 * .62 * px), int(.62 * py); s = s.resize((ww, hh)); im.paste(s, (int(w / 2 - ww / 2), int(Y - hh / 2)))
    f = os.path.join(TEX, 'film', 'piste.png'); im.save(f); i = bpy.data.images.load(f); i.colorspace_settings.name = 'Non-Color'; return i
MARK = mark_image()

STEEL = m_steel(); FLOOR = m_floor(); YARD = m_yard(); PLASTER = m_plaster(); BRICK = m_brick(); RUBBER = m_rubber(); TURF = m_turf(); BLADE = m_turf(True)
RUSTS = [m_rust('tole_a', .54), m_rust('tole_b', .50, paint=(.60, .60, .55)), m_rust('tole_c', .43), m_rust('tole_d', .60, paint=(.47, .50, .49))]
ROOFR = [m_rust('toit_a', .50, paint=(.36, .35, .32)), m_rust('toit_b', .53, paint=(.42, .41, .38)), m_rust('toit_c', .465)]
RUSTY = m_rust('ferraille', .30); FROST = m_frost('vitrage_sale'); FROST2 = m_frost('eclairant', (.62, .64, .58), .4)
BLACK = simple('thermolaque', (.014, .0145, .016), .40, 0., .06); BLACK2 = simple('plastique_noir', (.02, .02, .022), .55, 0., .1)
DECK = simple('sous_face', (.017, .018, .020), .6); CHROME = simple('chrome', (.72, .73, .75), .14, 1.); ALU = simple('alu', (.55, .56, .57), .32, 1.)
IRON = simple('fonte', (.022, .022, .024), .48, .3, .2); RUBB = simple('gomme', (.012, .012, .013), .72, 0., .3)
KNURL = simple('moletage', (.60, .61, .63), .28, 1., .7); LEATHER = simple('sellerie', (.014, .014, .015), .46, 0., .5)
AMBER = simple('ambre_kt', (.80, .36, .05), .4); GLASS = m_glass('verre'); MIRROR = simple('miroir', (.86, .88, .88), .008, 1.)
def m_duct():
    m = M('gaine_spiro'); uv = m.n('SeparateXYZ', i={0: m.uv()}); a = m.math('FRACT', m.math('ADD', m.math('DIVIDE', uv.outputs[1], .14), m.math('DIVIDE', uv.outputs[0], 2 * math.pi * .42)))
    seam = m.step(m.math('ABSOLUTE', m.math('SUBTRACT', a, .5)), .07, .02); p = m.uv(1., src='P')
    return m.end(m.bsdf(m.mix(m.noise(p, 7., 5.), (.50, .51, .52), (.64, .65, .66)), m.mixf(m.noise(p, 3., 6.), .20, .38), 1., m.bump(seam, .8, .012)))
DUCT = m_duct()
def m_wood(name, base, sc, ext, tint=None, rough=None, sat=1.):
    m = M(name); c, r, me, n = m.pbr(base, m.uv(sc), ext); c = m.sat(c, sat)
    if tint: c = m.mix(1., c, tint, 'MULTIPLY')
    return m.end(m.bsdf(c, rough or r, 0., n))
OLDWOOD = m_wood('palette', 'plank_flooring_04', .7, 'jpg', (1.8, 1.74, 1.62), .85, .38); WALNUT = m_wood('noyer', 'walnut_veneer', .5, 'webp', (.80, .74, .66), .42, .85)
URETH = simple('urethane', (.20, .20, .21), .34, .55)
LINER = simple('dessous_gazon', (.52, .50, .46), .6, 0., .3); MAT_R = simple('tatami', (.36, .025, .022), .6, 0., .2)
CONC = m_wood('beton', 'painted_concrete', .3, 'webp', (.55, .54, .52)); YEL = m_rust('benne', .52, paint=(.50, .28, .03)); ORR = m_rust('chariot', .47, paint=(.42, .125, .03))

# ---------------------------------------------------------------- tôle ondulée (vraies nervures), trouée au besoin
def sheet(w, h, mat, hole=None, pitch=.152, amp=.019, nv=26, bend=None, name='tole'):
    nu = int(w / min(pitch / 6, .026)); nv = max(nv, int(h / .032)) if hole is not None else nv; u = np.linspace(0, w, nu + 1); v = np.linspace(0, h, nv + 1); U, Vv = np.meshgrid(u, v)
    ph = (U / pitch) % 1; Z = amp * np.clip(np.sin(ph * 2 * np.pi) * 1.7, -1, 1)
    Y = Vv.copy(); X = U.copy(); 
    if bend is not None: Z = Z + bend(U, Vv)
    k = lambda i, j: j * (nu + 1) + i
    I, J = np.meshgrid(np.arange(nu), np.arange(nv)); I, J = I.ravel(), J.ravel()
    if hole is not None:
        cu, cv = (u[I] + u[I + 1]) / 2, (v[J] + v[J + 1]) / 2; keep = ~hole(cu, cv); I, J = I[keep], J[keep]
    F = np.stack([k(I, J), k(I + 1, J), k(I + 1, J + 1), k(I, J + 1)], 1)
    if not len(F): return None
    return mesh(name, np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1), F, np.stack([X.ravel(), Y.ravel()], 1), mat, True)
def torn(seed, amount, sc=.8, box=None):
    def f(u, v):
        j = (fbm(u * 11., v * .7 + seed, seed + 9, 3) - .4) * .5      # déchirure en dents, le long des nervures
        n = fbm(u * sc, v * sc + j, seed, 6) + (fbm(u * 9, v * 5, seed + 2, 2) - .37) * .10; h = n < amount
        if box is not None:
            x0, x1, y0, y1 = box; r = (fbm(u * 3, v * 3, seed + 3) - .5) * .5
            h |= (u > x0 + r) & (u < x1 + r) & (v > y0 + r + j - .25) & (v < y1 + r)
        return h
    return f

# repère d'un mur : local (x le long, y vers le haut, z = normale sortante)
def wall_mat(side, y0):
    if side > 0: return Matrix(((0, 0, 1, W + .16), (1, 0, 0, y0), (0, 1, 0, 0), (0, 0, 0, 1)))
    return Matrix(((0, 0, -1, -W - .16), (-1, 0, 0, y0 + BAY), (0, 1, 0, 0), (0, 0, 0, 1)))
def roof_mat(side, y0):
    c, s_ = math.cos(PITCH), math.sin(PITCH)
    ex = Vector((0, 1 if side > 0 else -1, 0)); ey = Vector((-side * c, 0, s_)); ez = ex.cross(ey)
    if ez.z < 0: ez = -ez
    o = Vector((side * (W + .35), y0 if side > 0 else y0 + BAY, EAVE + .30 - .35 * math.tan(PITCH)))
    return Matrix((( ex.x, ey.x, ez.x, o.x), (ex.y, ey.y, ez.y, o.y), (ex.z, ey.z, ez.z, o.z), (0, 0, 0, 1)))
def place(me, Mx, parent=None):
    if me is None: return None
    o = obj(me); o.matrix_world = Mx; 
    if parent: o.parent = parent
    return o
def empty(loc=(0, 0, 0)):
    e = bpy.data.objects.new('groupe', None); S.collection.objects.link(e); e.location = loc; return e

front = lambda T: -4 + 62 * (.4 * sm(ramp(T, 57, 103)) + .6 * ramp(T, 57, 103))   # front principal du chantier (y)
def tfront(y):                                                    # instant où le front atteint y
    lo, hi = 57., 103.
    for _ in range(24):
        mid = (lo + hi) / 2
        if front(mid) < y: lo = mid
        else: hi = mid
    return lo
def leave(o, t0, d, vec, rot=(0, 0, 0)):
    b = o.location.copy(); r = o.rotation_euler.copy()
    def f(T):
        k = in2(ramp(T, t0, t0 + d)); o.location = b + Vector(vec) * k; o.rotation_euler = (r.x + rot[0] * k, r.y + rot[1] * k, r.z + rot[2] * k); o.hide_render = T >= t0 + d
    anims.append(f)
def arrive(o, t0, d, vec, rot=(0, 0, 0), scale=False):
    b = o.location.copy(); r = o.rotation_euler.copy(); s0 = o.scale.copy()
    def f(T):
        k = 1 - out3(ramp(T, t0, t0 + d)); o.location = b + Vector(vec) * k; o.rotation_euler = (r.x + rot[0] * k, r.y + rot[1] * k, r.z + rot[2] * k); o.hide_render = T <= t0
        if scale: o.scale = s0 * max(.001, out3(ramp(T, t0, t0 + d * .55)))
    anims.append(f)
def kids(e, f):                                                   # masque aussi les enfants
    anims.append(lambda T: [setattr(c, 'hide_render', f(T)) for c in e.children])

# ---------------------------------------------------------------- charpente
def frames():
    b = B()
    for i in range(NB + 1):
        y = i * BAY
        for s in (-1, 1):
            x = s * (W - .20)
            b.ibeam((x, y, 0), (x, y, EAVE), .22, .40, STEEL, .018, up=(1, 0, 0))
            b.box((x, y, .015), (.55, .42, .03), STEEL)
            for a in (-.21, .21):
                for c in (-.15, .15): b.cyl((x + a, y + c, .03), (x + a, y + c, .085), .014, CHROME, 6)
            b.ibeam((s * (W - .02), y, EAVE - .06), (0, y, RIDGE - .06), .20, .34, STEEL, .016)
            # jarret triangulé
            p = [Vector((s * (W - .38), y, EAVE - .95)), Vector((s * (W - .38), y, EAVE - .05)), Vector((s * (W - 1.9), y, EAVE + .36))]
            for dy in (-.008, .008): b.face([q + Vector((0, dy, 0)) for q in (p if dy > 0 else p[::-1])], [(q.x, q.z) for q in p], STEEL)
            b.beam(p[0], p[2], .20, .016, STEEL)
        b.box((0, y, RIDGE - .25), (.7, .24, .30), STEEL)
    for s in (-1, 1):
        for k in range(7):                                        # pannes
            t = (k + .35) / 7; x = s * W * (1 - t); z = EAVE + (RIDGE - EAVE) * t + .17
            b.beam((x, 0, z), (x, L, z), .07, .17, STEEL)
        for z in (1.12, 2.72, 4.05, 5.1):                        # lisses
            if s < 0:
                for a, c in ((0, DOOR * BAY + .4), (DOOR * BAY + 5.6, L)) if z < 4 else ((0, L),): b.beam((s * (W + .06), a, z), (s * (W + .06), c, z), .10, .12, STEEL)
            else: b.beam((s * (W + .06), 0, z), (s * (W + .06), L, z), .10, .12, STEEL)
    for i in (0, 3, 6, 8):                                        # contreventements
        for s in (-1, 1):
            for (t0, t1) in ((.05, .5), (.5, .05)):
                q = lambda t, y: (s * W * (1 - t), y, EAVE + (RIDGE - EAVE) * t + .02)
                b.cyl(q(t0, i * BAY + .1), q(t1, (i + 1) * BAY - .1), .012, STEEL, 6)
    obj(b.done('charpente', weld=False))
frames()

# ---------------------------------------------------------------- existant : bardages, toiture, pignons
SKY = {(1, i) for i in range(0, NB, 1)}                           # lanterneaux neufs, versant droit
def ruin_walls():
    rnd = random.Random(3)
    for side in (-1, 1):
        for i in range(NB):
            y0 = i * BAY; Mx = wall_mat(side, y0); t0 = tfront(y0 + 1) - 5
            e = empty((0, y0, 0)); sd = i * 7 + (50 if side > 0 else 0)
            door = side < 0 and i == DOOR
            vis = side > 0                                         # le mur droit, vu de l'intérieur, est le plus abîmé
            parts = []
            if door:
                parts.append((sheet(BAY, .95, RUSTS[1], nv=8), (0, 4.25)))
            else:
                n = 4; w = BAY / n
                for k in range(n):                                 # bardage haut, lé par lé
                    q = rnd.random(); miss = vis and i >= 1 and q < (.45 if i < 4 else .22)
                    if miss and q < .2: continue
                    hh = EAVE + .1 - 2.72
                    hl = torn(sd + k, .30 if vis else .17, .9, (-.2, w * rnd.uniform(.5, 1.1), -.3, rnd.uniform(.5, 1.7)) if miss else None)
                    bend = (lambda a: lambda U, V: a * (1 - V / hh) ** 2)(rnd.uniform(.0, .5 if miss else .06))
                    parts.append((sheet(w + .05, hh, RUSTS[rnd.randrange(4)], hl, bend=bend), (k * w, 2.72)))
                for k in range(6):                                 # vitrages dormants encrassés
                    if vis and i in (1, 2) and rnd.random() < .75: continue
                    if rnd.random() < .10: continue
                    broken = rnd.random() < .22
                    parts.append((sheet(.96, 1.52, FROST, torn(sd + k + 5, .36, 1.6) if broken else None, pitch=.32, amp=.004, nv=14, name='vitre'), (k + .02, 1.16)))
                for k in range(n):
                    if vis and i in (1, 2) and k in (1, 2): continue
                    parts.append((sheet(w + .05, 1.12, RUSTS[rnd.randrange(4)], torn(sd + k + 11, .20, 1.2), nv=12), (k * w, 0)))
            for me, (x, y) in parts:
                if me is None: continue
                o = obj(me); w0 = Mx @ Matrix.Translation((x, y, rnd.uniform(0, .012))); o.parent = e; o.matrix_parent_inverse = Matrix.Translation((0, -y0, 0)); o.matrix_basis = w0
            # le panneau bascule vers l'extérieur et disparaît
            def f(T, e=e, t0=t0, s=side):
                k = in2(ramp(T, t0, t0 + 6)); e.location.x = s * 7 * k; e.location.z = 1.5 * math.sin(k * 3.14) ; e.rotation_euler.y = s * .5 * k
            anims.append(f); kids(e, lambda T, t0=t0: T >= t0 + 6)
    # lés décrochés, vus en entrant (mur droit)
    for (y, z, r, ln, m) in ((13.2, 4.9, (.10, .0, .62), 3.3, 1), (15.6, 2.5, (.25, 0, -.45), 2.6, 2), (19.5, 5.0, (.05, 0, .25), 2.2, 0), (9.4, 5.1, (.08, 0, -.12), 2.7, 2)):
        me = sheet(1.0, ln, RUSTS[m], torn(int(y), .24, 1.1), bend=lambda U, V: .18 * np.sin(V * 1.3))
        o = obj(me); o.matrix_world = Matrix.Translation((W - .18, y, z)) @ Euler((0, 0, 0)).to_matrix().to_4x4() @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))) @ Euler((r[0], r[1], r[2])).to_matrix().to_4x4() @ Matrix.Translation((-.5, -ln, 0))
        leave(o, tfront(y) - 6, 6, (6, 0, -1), (0, .6, 0))
    # rideau métallique à demi coincé, qui se relève à l'approche
    sh = obj(sheet(3.3, 5.2, simple('rideau', (.40, .41, .41), .45, .6), torn(77, .16, 1.), pitch=.10, amp=.012, nv=60, bend=lambda U, V: .16 * np.sin(V * .9) * np.exp(-U)))
    base = Matrix(((0, 0, -1, -W - .10), (0, -1, 0, DOOR * BAY + 5.6), (1, 0, 0, 0), (0, 0, 0, 1)))
    def fs(T):
        k = sm(ramp(T, 9, 27)); sh.matrix_world = Matrix.Translation((0, 0, 1.75 + 2.3 * k)) @ Matrix.Diagonal((1, 1, (2.55 - 2.3 * k) / 3.3, 1)) @ base @ Matrix.Rotation(-.055 * (1 - k), 4, 'Z'); sh.hide_render = T > 57
    anims.append(fs)
    b = B(); y = DOOR * BAY
    for a in (.32, 5.68): b.box((-W - .12, y + a, 2.15), (.22, .16, 4.3), RUSTY)
    b.box((-W - .02, y + 3, 4.45), (.52, 5.5, .5), RUSTY); o = obj(b.done('coffre')); leave(o, 60, 6, (-6, 0, 0))
ruin_walls()

def ruin_roof():
    rnd = random.Random(11)
    for side in (-1, 1):
        for i in range(NB):
            y0 = i * BAY; Mx = roof_mat(side, y0); e = empty((0, y0, 0)); t0 = tfront(y0) - 4; h = SL + .38
            sk = (side > 0) or i in (2, 5, 7)
            hb = (1.1, 3.0, 4.2, 6.0) if (side, i) in ((-1, 0), (-1, 4), (1, 3)) else None
            for k in range(4):
                w = BAY / 4; cl = sk and k in (1, 2)
                bx = (hb[0] - k * w, hb[1] - k * w, hb[2], hb[3]) if hb else None
                spans = [(0, h, False)] if not cl else [(0, 3.3, False), (3.3, 7.0, True), (7.0, h, False)]
                for a, c, tr in spans:
                    b2 = (bx[0], bx[1], bx[2] - a, bx[3] - a) if bx else None
                    am = .30 if tr and side > 0 else .19
                    me = sheet(w + .05, c - a + .06, FROST2 if tr else ROOFR[rnd.randrange(3)], torn(i * 9 + k + int(a) + (40 if side > 0 else 0), am, .8, b2), nv=int((c - a) * 6) + 2)
                    if me is None: continue
                    o = obj(me); o.parent = e; o.matrix_parent_inverse = Matrix.Translation((0, -y0, 0)); o.matrix_basis = Mx @ Matrix.Translation((k * w, a, rnd.uniform(0, .012)))
            def f(T, e=e, t0=t0, s=side):
                k = in2(ramp(T, t0, t0 + 7)); e.location.z = 11 * k; e.location.x = s * 3 * k; e.rotation_euler.y = s * .12 * k
            anims.append(f); kids(e, lambda T, t0=t0: T >= t0 + 7)
    b = B()
    for s in (-1, 1): b.beam((s * .16, -.3, RIDGE + .42), (s * .16, L + .3, RIDGE + .42), .42, .012, ROOFR[1], s * .28)
    o = obj(b.done('faitiere')); anims.append(lambda T: setattr(o, 'hide_render', T > 61))
ruin_roof()

def ruin_gables():
    for y, sg in ((0, -1), (L, 1)):
        parts = []
        def hol(u, v, op=(y > 0)):
            x = u - W - .2; top = EAVE + .15 + (RIDGE - EAVE) * (1 - np.abs(x) / W); h = v > top
            if op: h |= (np.abs(x) < 2.4) & (v < 3.7)
            return h | (fbm(u * .9, v * .9, 5 + int(y)) < .17)
        for k in range(5):
            w = (2 * W + .4) / 5
            me = sheet(w + .03, RIDGE + .3, RUSTS[k % 4], (lambda k, w: lambda u, v: hol(u + k * w, v))(k, w), nv=70)
            o = obj(me); o.matrix_world = Matrix(((1, 0, 0, -W - .2 + k * w), (0, 0, 1, y + sg * .22), (0, 1, 0, 0), (0, 0, 0, 1)))
            t0 = (97 if y else 56) + k * .8; leave(o, t0, 6, (0, sg * 5, 3), (sg * -.4, 0, 0))
ruin_gables()

# ---------------------------------------------------------------- neuf : panneaux de façade, toiture, verrière
def new_shell():
    rnd = random.Random(5)
    for side in (-1, 1):
        for i in range(NB):
            for k in range(4):                                     # 4 lés de panneaux par travée, posés depuis l'extérieur
                w = BAY / 4; y = i * BAY + (k + .5) * w; b = B(); b.box((0, 0, 0), (.14, w - .006, EAVE + .15), PLASTER)
                o = obj(b.done('panneau', .003), (side * (W - .02), y, (EAVE + .15) / 2)); arrive(o, tfront(y) + 1 + rnd.random() * .8, 6, (side * 3.5, 0, 2.2), (0, side * -.25, 0))
            b = B(); b.box((side * (W - .10), (i + .5) * BAY, 4.12), (.05, BAY - .25, .12), BLACK); arrive(obj(b.done('lisse')), tfront(i * BAY + 5) + 5, 4, (0, 0, 1.2))
            # toiture : sous-face noire, avec lanterneau vitré à droite
            Mx = roof_mat(side, i * BAY); b = B(); h = SL + .30; z = -.055; sky = side > 0
            if sky:
                u0, u1, v0, v1 = 1.1, 4.9, 3.5, 7.1
                for (a, c, d, e_) in ((0, BAY, 0, v0), (0, BAY, v1, h), (0, u0, v0, v1), (u1, BAY, v0, v1)): b.box(((a + c) / 2, (d + e_) / 2, z), (c - a, e_ - d, .05), DECK)
                for u in np.linspace(u0, u1, 4): b.box((u, (v0 + v1) / 2, z + .03), (.04, v1 - v0, .13), BLACK)
                for v in np.linspace(v0, v1, 3): b.box(((u0 + u1) / 2, v, z + .03), (u1 - u0, .04, .13), BLACK)
                b.face([(u0, v0, z + .05), (u1, v0, z + .05), (u1, v1, z + .05), (u0, v1, z + .05)], [(0, 0), (1, 0), (1, 1), (0, 1)], GLASS)
            else: b.box((BAY / 2, h / 2, z), (BAY, h, .05), DECK)
            for v in np.arange(.3, h, .3):                          # nervures du bac
                if not (sky and 3.4 < v < 7.2): b.box((BAY / 2, v, z - .03), (BAY, .10, .03), DECK)
            o = obj(b.done('toiture')); o.matrix_world = Mx; arrive(o, tfront(i * BAY) + 1.5, 7, (side * 1.5, 0, 9), (0, side * .1, 0))
    b = B(); b.box((0, L / 2, RIDGE + .16), (1.3, L + .4, .06), DECK); o = obj(b.done('faitage')); anims.append(lambda T: setattr(o, 'hide_render', T < 100))
    # pignon avant, derrière la caméra
    b = B(); b.box((0, -.1, 4.3), (2 * W + .4, .15, 8.8), PLASTER); pg = obj(b.done('pignon')); anims.append(lambda T: setattr(pg, 'hide_render', T < 62))
    # verrière du fond
    top = lambda x: EAVE + (RIDGE - EAVE) * (1 - abs(x) / W)
    b = B(); n = 12
    for k in range(n + 1): x = -W + 2 * W * k / n; b.box((x, L + .05, top(x) / 2), (.07, .16, top(x)), BLACK)
    for z in (.06, 1.35, 2.7, 4.05, 5.35): 
        hw = W if z <= EAVE else W * (1 - (z - EAVE) / (RIDGE - EAVE)); b.box((0, L + .05, z), (2 * hw, .14, .07), BLACK)
    b.face([(-W, L + .06, 0), (W, L + .06, 0), (W, L + .06, EAVE), (0, L + .06, RIDGE), (-W, L + .06, EAVE)], [(0, 0)] * 5, GLASS)
    o2 = obj(b.done('verriere')); arrive(o2, 101, 8, (0, 5, 0))
    # soubassement briques
    for s in (-1, 1): 
        x = s * (W - .115); q = [(x, 0, 0), (x, L, 0), (x, L, 2.1), (x, 0, 2.1)]; b = B(); b.face(q if s < 0 else q[::-1], [(p[1], p[2]) for p in (q if s < 0 else q[::-1])], BRICK)
        obj(b.done('briques', weld=False))
new_shell()

# ---------------------------------------------------------------- réseaux et lumière
LEDS = []
def services():
    X, Z, R = 6.3, 5.05, .42; n = 14; ln = (L - 1) / n
    b = B(); b.tube([(0, 0, 0), (0, ln * .5, 0), (0, ln - .02, 0)], R, DUCT, 40, False)
    for y in (0.02, ln - .04): b.lathe([(R + .0, y - .03), (R + .022, y - .03), (R + .022, y + .03), (R, y + .03)], ALU, 'Y', (0, 0, 0), 40)
    for sx in (-1, 1): b.cyl((sx * R * .98, ln / 2, 0), (sx * R * .98, ln / 2, 1.7), .006, BLACK, 6)
    b.lathe([(R + .004, ln / 2 - .02), (R + .008, ln / 2 - .02), (R + .008, ln / 2 + .02), (R + .004, ln / 2 + .02)], BLACK, 'Y', (0, 0, 0), 40)
    me = b.done('gaine')
    for k in range(n): arrive(obj(me, (X, .5 + k * ln, Z)), 104 + (n - k) * .6, 7, (0, 0, 3.2))
    b = B()                                                        # chemin de câbles
    for sx in (-.15, .15): b.box((sx, 0, 0), (.02, 3.0, .07), BLACK)
    for k in range(12): b.box((0, -1.4 + k * .25, -.02), (.3, .03, .012), BLACK)
    for k, c in enumerate((RUBB, BLACK2, RUBB, ALU)): b.cyl((-.09 + k * .055, -1.5, .012), (-.09 + k * .055, 1.5, .012), .013, c, 6)
    for y in (-1, 1):
        for sx in (-.16, .16): b.cyl((sx, y, 0), (sx, y, 1.2), .005, BLACK, 6)
    me = b.done('chemin')
    for k in range(18): arrive(obj(me, (7.55, 1.5 + k * 3, 4.75)), 106 + (18 - k) * .45, 6, (0, 0, 2.))
    def bar(ln, across):
        b = B(); d = (ln, .07, .06) if across else (.07, ln, .06); b.box((0, 0, .035), d, BLACK)
        for s in (-1, 1):
            p = (s * ln * .42, 0) if across else (0, s * ln * .42); b.cyl((p[0], p[1], .06), (p[0], p[1], 2.6 if across else 1.3), .004, BLACK, 5)
        return b.done('luminaire')
    ba, bb = bar(1.9, True), bar(2.4, False)
    def lamp(loc, across, ln, ton):
        o = obj(ba if across else bb, loc); arrive(o, 107 + ton * .3, 6, (0, 0, 2.2))
        m, e = m_emit('led', (1., .60, .28), 0., .16); b = B(); d = (ln - .04, .05, .012) if across else (.05, ln - .04, .012); b.box((0, 0, 0), d, m)
        q = obj(b.done('led'), (loc[0], loc[1], loc[2] - .003)); q.parent = None
        def f(T, e=e, q=q, t=116 + ton * .95):
            q.hide_render = T < 116
            k = ramp(T, t, t + 1.2); k = k if k in (0, 1) else k * (.55 + .45 * math.sin(k * 21))
            e.outputs[0].default_value = .05 + 34 * k * (1 + .45 * ramp(T, 205, 232))
        anims.append(f)
    for i in range(NB):
        y = i * BAY + 3
        lamp((-1.0, y, 5.35), True, 1.9, i); lamp((2.6, y + 2.6, 5.0), True, 1.9, i + .5) if i < NB - 1 else None
        lamp((8.7, y, 4.35), False, 2.4, i + .3); lamp((-8.7, y, 4.55), False, 2.4, i + .6)
services()

# ---------------------------------------------------------------- sols
def floors():
    b = B(); b.face([(-W - .3, -.3, 0), (W + .3, -.3, 0), (W + .3, L + .3, 0), (-W - .3, L + .3, 0)], [(0, 0), (20, 0), (20, 54), (0, 54)], FLOOR); obj(b.done('dalle', weld=False))
    # dalles de caoutchouc posées une à une
    nx = 4; wx = (W - .12 - LANE) / nx; wy = 2.; b = B(); b.box((0, 0, 0), (wx - .004, wy - .004, .02), RUBBER); me = b.done('dalle_caoutchouc', .003)
    for j in range(int(L / wy)):
        for s in (-1, 1):
            for i in range(nx):
                t = 150 + 16 * math.log(j + 1) / math.log(27) + abs(i - 1.5) * .5 + random.random() * .8
                arrive(obj(me, (s * (LANE + (i + .5) * wx), (j + .5) * wy, .011)), t, 4.5, (0, .25, 1.15), (random.uniform(-.25, .25), random.uniform(-.2, .2), 0))
    b = B(); b.face([(-LANE, 0, .022), (LANE, 0, .022), (LANE, L, .022), (-LANE, L, .022)], [(0, 0), (1, 0), (1, 1), (0, 1)], TURF); tf = obj(b.done('gazon', weld=False)); anims.append(lambda T: setattr(tf, 'hide_render', T < 163))
    # brins : une dalle d'un mètre instanciée
    def patch(n, seed):
        r = np.random.default_rng(seed); x = r.uniform(-LANE, LANE, n); y = r.uniform(0, 1, n); h = r.uniform(.014, .026, n); a = r.uniform(0, 6.28, n); lx, ly = r.normal(0, .009, n), r.normal(0, .009, n); w = .0016
        c, s_ = np.cos(a) * w, np.sin(a) * w; V = np.zeros((n, 5, 3))
        V[:, 0] = np.stack([x - c, y - s_, 0 * x], 1); V[:, 1] = np.stack([x + c, y + s_, 0 * x], 1); V[:, 2] = np.stack([x + c * .8 + lx * .4, y + s_ * .8 + ly * .4, h * .6], 1); V[:, 3] = np.stack([x - c * .8 + lx * .4, y - s_ * .8 + ly * .4, h * .6], 1); V[:, 4] = np.stack([x + lx, y + ly, h], 1)
        i = np.arange(n)[:, None] * 5; F = [tuple(f) for f in (i + [0, 1, 2, 3])] + [tuple(f) for f in (i + [3, 2, 4])]
        return mesh('brins', V.reshape(-1, 3), F, None, BLADE)
    P = [patch(42000, 1), patch(42000, 2)]
    for j in range(int(L)):
        o = obj(P[j % 2] if j < 12 else P[j % 2], (0, j, .022)); anims.append(lambda T, o=o: setattr(o, 'hide_render', T < 163))
    # rouleau : diamètre qui diminue en se déroulant vers la caméra
    b = B(); n = 48; w = LANE
    b.lathe([(0, -w), (1, -w), (1, w), (0, w)], LINER, 'X', (0, 0, 0), 64); roll = obj(b.done('rouleau'))
    # spirale visible sur la tranche
    b = B()
    for s in (-1, 1): b.tube([(s * (w + .003), math.cos(a) * (.12 + a * .0142), math.sin(a) * (.12 + a * .0142)) for a in np.linspace(0, 60, 400)], .012, simple('tranche', (.05, .12, .02), .8), 5, False)
    sp = obj(b.done('spirale')); sp.parent = roll
    def f(T):
        k = ramp(T, 163, 184); y = 53.6 * .035 ** k - 3 * k; r = .10 + .46 * math.sqrt(1 - k * .98); roll.location = (0, y, .022 + r); roll.scale = (1, r, r); roll.rotation_euler.x = y / max(r, .2)
        h = T < 163 or k >= 1; roll.hide_render = sp.hide_render = h
        for v in WAVE['turf']: v.outputs[0].default_value = y
    anims.append(f)
floors()

# ---------------------------------------------------------------- miroirs
def mirrors():
    for i in range(0, NB - 2):
        b = B(); 
        for k in range(3):
            c = (0, (k - 1) * 1.86, 0); b.box(c, (.012, 1.852, 2.75), MIRROR)
        for z in (-1.40, 1.40): b.box((-.004, 0, z), (.03, 5.62, .035), BLACK)
        arrive(obj(b.done('miroir', weld=False), (W - .135, (i + .5) * BAY, 1.78)), 181 + i * .8, 6, (0, 0, -3.3))
mirrors()

# ---------------------------------------------------------------- machines (modélisées ici, cotes réelles)
def plate(b, at, r, t, m=IRON, axis='X'):
    h = t / 2; b.lathe([(.026, -h), (.05, -h), (.055, -h * .6), (r * .45, -h * .5), (r * .5, -h * .35), (r * .80, -h * .35), (r * .84, -h), (r * .985, -h), (r, -h * .8), (r, h * .8), (r * .985, h), (r * .84, h), (r * .80, h * .35), (r * .5, h * .35), (r * .45, h * .5), (.055, h * .6), (.05, h), (.026, h)], m, axis, at, 36)
def barbell(b, z, y, load=2):
    b.cyl((-.655, y, z), (.655, y, z), .014, KNURL, 12)
    for s in (-1, 1):
        b.cyl((s * .655, y, z), (s * .685, y, z), .036, CHROME, 18); b.cyl((s * .685, y, z), (s * 1.10, y, z), .025, CHROME, 18)
        for k in range(load): plate(b, (s * (.715 + k * .052), y, z), .225 if k < 2 else .16, .048, RUBB)
        b.cyl((s * (.715 + load * .052), y, z), (s * (.745 + load * .052), y, z), .036, ALU, 14)
def rack(bar=True):
    b = B(); T_ = .075; X = .56; Y = .62; H = 2.42
    for sx in (-1, 1):
        for y in (-Y, Y):
            b.box((sx * X, y, H / 2), (T_, T_, H), BLACK); b.box((sx * X, y, .006), (.16, .16, .012), BLACK)
            for k in range(30):                                    # perçages de réglage
                z = .35 + k * .065; b.cyl((sx * X - .0385, y, z), (sx * X + .0385, y, z), .010, CHROME if k % 10 == 0 else BLACK2, 8)
        b.box((sx * X, 0, .045), (T_, 2 * Y, T_), BLACK); b.box((sx * X, 0, H - .04), (T_, 2 * Y, T_), BLACK)
        # broches de rangement des disques
        for z, r in ((.42, .225), (.95, .225), (1.42, .16)):
            b.cyl((sx * (X + .03), Y, z), (sx * (X + .30), Y, z), .025, CHROME, 14)
            for k in range(3): plate(b, (sx * (X + .075 + k * .052), Y, z), r, .048, RUBB if r > .2 else IRON)
        b.box((sx * X, -Y - .06, .72), (.05, .55, .06), BLACK); b.box((sx * X, -Y - .06, .755), (.052, .55, .012), RUBB)   # sécurités
        b.box((sx * X, -Y - .065, 1.36), (.06, .06, .13), BLACK); b.box((sx * X, -Y - .115, 1.31), (.045, .10, .02), BLACK); b.box((sx * X, -Y - .160, 1.345), (.045, .015, .07), BLACK)
    for y, z in ((Y, .12), (Y, H - .04)): b.box((0, y, z), (2 * X, T_, T_), BLACK)
    b.cyl((-X, -Y, H - .05), (X, -Y, H - .05), .017, KNURL, 14); b.cyl((-X, -Y + .3, H - .05), (X, -Y + .3, H - .05), .022, BLACK, 14)
    b.box((0, Y + .04, H - .04), (.42, .006, .11), AMBER)
    if bar: barbell(b, 1.355, -Y - .115, 2)
    return b.done('rack', .004)
def bench():
    b = B(); R = lambda a: Matrix.Rotation(a, 3, 'X')
    b.box((0, -.08, .10), (.07, 1.20, .06), BLACK); b.box((0, .52, .035), (.58, .07, .05), BLACK); b.box((0, -.66, .035), (.40, .07, .05), BLACK)
    b.beam((0, .40, .10), (0, .22, .38), .06, .06, BLACK); b.beam((0, -.45, .10), (0, -.30, .38), .06, .06, BLACK)
    for s in (-1, 1): b.cyl((s * .20, .56, .05), (s * .25, .56, .05), .045, RUBB, 16); b.box((s * .11, -.05, .375), (.035, .95, .035), BLACK)
    b.box((0, -.46, .445), (.29, .36, .085), LEATHER, R(-.10)); b.box((0, .20, .47), (.29, .88, .085), LEATHER, R(.06))
    b.beam((0, .15, .14), (0, .42, .42), .03, .05, CHROME); return b.done('banc', .012)
def dumbbell(b, at, r, R=None):
    x, y, z = at; w = .055 + r * .55; g = .066
    b.cyl((x, y - g, z), (x, y + g, z), .016, KNURL, 12)
    for s in (-1, 1):
        h0 = s * g; h1 = s * (g + w); pr = [(0, h0), (r * .80, h0), (r, h0 + s * .012), (r, h1 - s * .012), (r * .80, h1), (r * .72, h1), (r * .70, h1 - s * .003), (0, h1 - s * .003)]
        b.lathe(pr[:5], URETH, 'Y', (x, y, z), 24); b.lathe(pr[4:], CHROME, 'Y', (x, y, z), 24)
def dbrack():
    b = B(); Lx = 2.5
    for s in (-1, 1):
        b.beam((s * 1.22, -.34, .03), (s * 1.22, .20, 1.10), .07, .09, BLACK); b.box((s * 1.22, -.02, .03), (.09, .80, .05), BLACK); b.beam((s * 1.22, .28, .05), (s * 1.22, .12, .92), .05, .06, BLACK)
    for k, (y, z) in enumerate(((-.26, .28), (-.08, .64), (.10, 1.00))):
        c = math.radians(20); R = Matrix.Rotation(c, 3, 'X')
        for d in (-.105, .105): b.box(Vector((0, y, z)) + R @ Vector((0, d, 0)), (Lx, .045, .025), BLACK, R)
        b.box(Vector((0, y, z)) + R @ Vector((0, -.17, .0)), (Lx, .008, .07), BLACK, R); 
        n = 10
        for i in range(n):
            x = -Lx / 2 + .16 + i * (Lx - .32) / (n - 1); r = (.072, .064, .055)[k] + .012 * i / n; p = Vector((0, y, z)) + R @ Vector((0, 0, r + .014))
            b2 = B(); dumbbell(b2, (0, 0, 0), r)
            n0 = len(b.V); b.V += [tuple(Vector((x, 0, 0)) + p + R @ Vector(q)) for q in b2.V]; b.F += [tuple(q + n0 for q in f) for f in b2.F]; b.UV += b2.UV; b.M += [b.mi(b2.mats[q]) for q in b2.M]; b.sm += b2.sm
    return b.done('haltères')
def draw_screen(f, kind):
    from PIL import Image, ImageDraw
    w, h = 640, 360; im = Image.new('RGB', (w, h), (6, 8, 12)); d = ImageDraw.Draw(im)
    if kind == 'tapis':
        for i in range(24): a = 30 + int(130 * abs(math.sin(i * .5)) ); d.rectangle((40 + i * 23, 300 - a, 56 + i * 23, 300), fill=(232, 168, 59) if i < 15 else (60, 66, 78))
        for i in range(3): d.rounded_rectangle((40 + i * 190, 40, 210 + i * 190, 110), 10, fill=(24, 30, 42)); d.rectangle((60 + i * 190, 66, 150 + i * 190, 84), fill=(225, 228, 233))
    else:
        for y in range(h): d.line((0, y, w, y), fill=(int(18 + 60 * y / h), int(24 + 26 * y / h), int(40 + 10 * y / h)))
        d.polygon([(0, 360), (200, 150), (330, 360)], fill=(30, 26, 34)); d.polygon([(200, 360), (430, 90), (640, 330), (640, 360)], fill=(44, 34, 40)); d.ellipse((420, 60, 500, 140), fill=(240, 170, 80))
    im.save(f)
def m_screen(name, kind):
    f = os.path.join(TEX, 'film', name + '.png')
    if not os.path.exists(f): draw_screen(f, kind)
    m = M(name); t = m.n('TexImage', image=bpy.data.images.load(f), i={0: m.n('TexCoord').outputs['UV']}).outputs[0]
    e = m.n('Emission', i={0: t, 1: 0.}); g = m.n('BsdfGlossy', i={0: (1, 1, 1), 1: .06}).outputs[0]; SCR.append(e)
    m.end(m.n('AddShader', i={0: m.mixs(.05, m.bsdf((.01, .01, .012), .12), g), 1: e.outputs[0]}).outputs[0]); return m.m
SCR = []; SC_T = m_screen('ecran_tapis', 'tapis'); SC_TV = m_screen('ecran_tv', 'tv')
def quad(b, c, w, h, m, R=Matrix.Identity(3)):
    c = Vector(c); b.face([c + R @ Vector(p) for p in ((-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2))], [(0, 0), (1, 0), (1, 1), (0, 1)], m)
def treadmill():
    """avant vers +y : châssis, bande, capot, montants, main courante, console"""
    b = B(); hw = .44
    b.box((0, -.10, .165), (.56, 1.75, .02), RUBB)                                # bande
    for s in (-1, 1):
        b.box((s * .36, -.10, .15), (.16, 1.86, .10), BLACK); b.box((s * .36, -.10, .204), (.12, 1.74, .008), RUBB); b.box((s * .432, -.10, .155), (.012, 1.80, .03), ALU)
        b.box((s * .36, -.92, .05), (.08, .12, .10), RUBB); b.box((s * .36, .72, .05), (.08, .12, .10), RUBB)
        b.beam((s * .43, .62, .12), (s * .43, .90, 1.28), .06, .13, BLACK)        # montants inclinés
        b.tube([(s * .43, .90, 1.10), (s * .43, .70, 1.12), (s * .42, .40, 1.05), (s * .42, .22, 1.02)], .024, RUBB, 14)
    b.cyl((-.28, -.975, .155), (.28, -.975, .155), .032, ALU, 20)
    prof = [(.62, .20), (.66, .30), (.78, .36), (.98, .34), (1.08, .24), (1.10, .08), (.62, .08)]   # capot moteur
    for (y0, z0), (y1, z1) in zip(prof, prof[1:] + prof[:1]): b.face([(-hw, y0, z0), (hw, y0, z0), (hw, y1, z1), (-hw, y1, z1)], [(0, 0), (1, 0), (1, 1), (0, 1)], BLACK2)
    for s in (-1, 1): q = [(s * hw, y, z) for y, z in prof]; b.face(q if s < 0 else q[::-1], prof, BLACK2)
    b.tube([(-.43, .74, 1.14), (.43, .74, 1.14)], .022, RUBB, 14)
    R = Matrix.Rotation(-.42, 3, 'X'); c = Vector((0, .90, 1.36))
    b.box(c, (.92, .05, .30), BLACK2, R); b.box(c + R @ Vector((0, .0, .36)), (.62, .045, .40), BLACK2, R); quad(b, c + R @ Vector((0, -.0245, .36)), .57, .33, SC_T, R)
    b.box(c + R @ Vector((0, -.028, -.02)), (.30, .008, .14), RUBB, R); b.box(c + R @ Vector((0, -.034, -.02)), (.05, .008, .05), simple('arret', (.6, .02, .02), .4), R)
    for s in (-1, 1): b.lathe([(.055, 0), (.055, .03), (.045, .03), (.045, 0)], BLACK, 'Z', (s * .30, .84, 1.33), 18)
    return b.done('tapis', .007)
def crank():
    b = B(); b.lathe([(0, -.035), (.10, -.035), (.10, -.02), (0, -.02)], BLACK2, 'X', (0, 0, 0), 28)
    for s in (-1, 1): b.beam((s * .07, 0, 0), (s * .07, 0, s * .17), .02, .03, ALU)
    return b.done('manivelle', .003)
def pedal(): b = B(); b.box((0, 0, 0), (.10, .09, .025), BLACK2); b.cyl((-.06, 0, 0), (.06, 0, 0), .008, CHROME, 8); return b.done('pedale', .004)
def bike(static=True):
    b = B(); b.box((0, -.52, .035), (.52, .07, .05), BLACK); b.box((0, .52, .035), (.52, .07, .05), BLACK); b.beam((0, -.52, .06), (0, .52, .06), .07, .06, BLACK)
    b.lathe([(.02, -.02), (.17, -.012), (.21, -.022), (.235, -.022), (.235, .022), (.21, .022), (.17, .012), (.02, .02)], CHROME, 'X', (0, .33, .33), 44)
    b.beam((0, -.30, .08), (0, .36, .72), .05, .09, BLACK); b.beam((0, -.34, .08), (0, -.22, .62), .055, .08, BLACK); b.beam((0, .33, .33), (0, .36, .72), .11, .03, BLACK)
    b.cyl((0, -.22, .60), (0, -.27, .92), .02, CHROME, 14); b.box((0, -.28, .96), (.15, .26, .06), LEATHER); b.box((0, -.13, .955), (.06, .14, .045), LEATHER)
    b.cyl((0, .36, .70), (0, .40, .98), .02, CHROME, 14); b.tube([(-.22, .55, 1.06), (-.22, .38, 1.02), (0, .36, 1.0), (.22, .38, 1.02), (.22, .55, 1.06)], .017, RUBB, 12); b.box((0, .44, 1.12), (.17, .025, .11), BLACK2)
    if static: b.lathe([(0, -.035), (.10, -.035), (.10, -.02), (0, -.02)], BLACK2, 'X', (0, .0, .30), 28)
    for s in (-1, 1) if static else (): b.beam((s * .07, 0, .30), (s * .07, s * .12, .30 - s * .12), .02, .03, ALU); b.box((s * .13, s * .12, .30 - s * .12), (.10, .09, .025), BLACK2)
    return b.done('velo', .005)
def bag():
    b = B(); r = .18; b.lathe([(0, .55), (r * .8, .55), (r, .60), (r, 1.86), (r * .85, 1.92), (0, 1.92)], LEATHER, 'Z', (0, 0, 0), 36)
    for z in (.85, 1.2, 1.55): b.lathe([(r + .002, z), (r + .006, z + .005), (r + .006, z + .035), (r + .002, z + .04)], BLACK2, 'Z', (0, 0, 0), 36)
    for k in range(4): a = k * math.pi / 2; b.cyl((r * .8 * math.cos(a), r * .8 * math.sin(a), 1.92), (0, 0, 2.35), .006, CHROME, 6)
    b.cyl((0, 0, 2.35), (0, 0, 2.75), .008, CHROME, 8); return b.done('sac')
def kettle(r):
    b = B(); b.lathe([(0, 0), (r * .62, 0), (r * .75, .01)] + [(r * math.sin(a), r * .95 - r * math.cos(a)) for a in np.linspace(.85, 2.7, 12)] + [(0, r * 1.93)], IRON, 'Z', (0, 0, 0), 26)
    b.tube([(r * .62 * math.cos(a), 0, r * 1.62 + r * .95 * math.sin(a)) for a in np.linspace(-.1, math.pi + .1, 14)], .017, IRON, 12); return b.done('kettlebell')

_b = B(); barbell(_b, 0, 0, 2); BAR = _b.done('barre')

def equip():
    R, BN, DB, TM, BK, BG = rack(), bench(), dbrack(), treadmill(), bike(), bag()
    def drop(me, loc, rz, t): o = obj(me, loc, (0, 0, rz)); arrive(o, t, 6.5, (0, 0, 1.3), (0, 0, .35), True); return o
    R0 = rack(False); BK0 = bike(False)
    z = .022
    for k in range(4):                                             # cages et bancs, le long des miroirs
        y = 15.6 + k * 3.7; o = drop(R if k else R0, (6.5, y, z), math.pi / 2, 186 + k * 1.5)
        if not k: q = obj(BAR, (0, -.735, 1.355), parent=o); q.name = 'barre_rangee'
        drop(BN, (4.0, y, z), math.pi / 2, 190 + k * 1.5)
    for k in range(2): drop(DB, (5.7 + 1.0 * k, 8.9 + k * 2.75, z), -math.pi / 2 + .36, 193 + k * 2.2)
    b = B()                                                        # rack kettlebells + ballons, plus loin
    for sx in (-.9, .9): b.box((sx, 0, .5), (.06, .4, 1.), BLACK)
    for zz in (.12, .5, .9): b.box((0, 0, zz), (1.8, .4, .03), BLACK)
    KR = b.done('etagere', .004); drop(KR, (8.6, 29.6, z), -math.pi / 2, 198)
    K = [kettle(r) for r in (.085, .10, .115)]
    for q in range(3):
        for k in range(6): drop(K[q], (8.6 + .02, 28.9 + k * .28, z + (.92, .52, .14)[q]), .3, 199.5 + k * .3)
    b = B(); yb = 35.2                                             # portique et sacs de frappe, tatami rouge
    for y in (yb - 3.2, yb + 3.2):
        b.box((8.9, y, 1.42), (.1, .1, 2.84), BLACK); b.box((7.9, y, 2.8), (2.1, .1, .1), BLACK)
    for x in (7.0, 8.4): b.box((x, yb, 2.8), (.1, 6.5, .1), BLACK)
    drop(b.done('portique', .005), (0, 0, z), 0, 199)
    for k in range(5): drop(BG, (7.0, yb - 2.5 + k * 1.25, z), 0, 201 + k * .8)
    b = B(); b.box((4.2, yb, .02), (3.6, 6, .04), MAT_R); b.box((4.2, yb, .024), (2.5, 4.9, .042), simple('tatami_n', (.03, .03, .032), .6, 0., .2)); arrive(obj(b.done('tatami', .004)), 200, 6, (0, 0, .6))
    for k in range(9): drop(TM, (-6.2 , 7.6 + k * 1.30, z), math.pi / 2, 206 + k * 1.15)          # tapis de course face aux écrans
    for k in range(6): drop(BK, (-7.6, 24.6 + k * 1.15, z), math.pi / 2, 214 + k * .8); drop(BK0 if k in (0, 2) else BK, (-5.9, 24.6 + k * 1.15, z), math.pi / 2, 215 + k * .8)
    b = B(); b.box((0, 0, 0), (.05, 1.62, .94), BLACK2); b.box((-.06, 0, 0), (.08, .5, .3), BLACK); quad(b, (.0265, 0, 0), 1.56, .88, SC_TV, Matrix.Rotation(math.pi / 2, 3, 'Z')); TV = b.done('tele', .004)
    for k in range(4): arrive(obj(TV, (-W + .22, (13.9, 16.1, 19.9, 22.1)[k], 2.95), (0, .06, 0)), 209 + k * 1.2, 5, (0, 0, .7), (0, 0, 0), True)
    def scr(T):
        for k, e in enumerate(SCR): e.inputs[1].default_value = (1.7 if k == 0 else 1.5) * ramp(T, 219, 224)
    anims.append(scr)
equip()

# ---------------------------------------------------------------- sportifs : ils apparaissent en fondu quand la salle est prête
sys.path.insert(0, HERE); import sportifs as sp
BOUCLE = round(sp.PERIODE * sp.IPS)                                # images d'une boucle
PHASE = [0.]                                                       # avance propre à la boucle finale (caméra arrêtée)
PEOPLE = []
def people():
    v = sp.v3; q90 = math.pi / 2; z = .022
    def fcopy(me):                                                 # copie dont l'opacité suit celle de la personne
        me = me.copy()
        for i, m in enumerate(me.materials): me.materials[i] = sp.fadeable(m.copy())
        return me
    def prop(me, p): o = obj(fcopy(me), parent=p.root); o.rotation_mode = 'XYZ'; p.objs.append(o); return o
    def put(o, loc, R): o.location = [float(x) for x in loc]; o.rotation_euler = Matrix(np.asarray(R).tolist()).to_euler()
    b = B(); dumbbell(b, (0, 0, 0), .064); DBL = b.done('haltere_main'); b = B(); dumbbell(b, (0, 0, 0), .072); DBH = b.done('haltere_couche')
    crk, ped = sp.CRANK, pedal(); CR = crank()
    who = {  # position, orientation, apparition (les mouvements sont dans sportifs.MOVES)
        'halteres': ((3.95, 10.4, z), math.radians(58), 221), 'kettlebell': ((2.45, 12.6, z), math.radians(-24), 223), 'squat': ((7.80, 15.6, z), -q90, 218), 'couche': ((4.0, 15.6, z), q90, 219), 'traction': ((7.12, 23.0, z), -q90, 224),
        'course2': ((-6.02, 10.2, z + .175), -q90, 225), 'course1': ((-6.02, 14.1, z + .175), -q90, 227), 'course3': ((-6.02, 16.7, z + .175), -q90, 228), 'velo1': ((-5.9, 24.6, z), -q90, 230), 'velo2': ((-5.9, 26.9, z), -q90, 231)}
    rest = next((o for o in S.objects if o.name.startswith('barre_rangee')), None); rest.data = fcopy(rest.data)
    for name, (loc, rz, t0) in who.items():
        move = sp.MOVES[name]
        p = sp.Person(name, sp.LOOKS[name], S); p.place(loc, rz); PEOPLE.append(p); H = {}
        if name == 'squat': H['b'] = prop(BAR, p)
        if name == 'kettlebell': H['k'] = prop(kettle(.115), p)
        if name in ('halteres', 'couche'): H['l'], H['r'] = (prop(DBL if name == 'halteres' else DBH, p) for _ in 'lr')
        if name[:4] == 'velo': H['c'] = obj(CR, parent=p.root); H['pl'], H['pr'] = obj(ped, parent=p.root), obj(ped, parent=p.root); 
        n, o0, ta = (6, 0., 221.5) if name == 'velo1' else (7, .03, 223.1)
        def f(T, p=p, name=name, t0=t0, move=move, H=H, n=n, o0=o0, ta=ta):
            a = sm(ramp(T, t0, t0 + 7)); p.alpha(a); t = (T - 239) * 299 / 239 / BOUCLE + PHASE[0]
            if name == 'squat': rest.color = (1, 1, 1, 1 - a); rest.hide_render = T <= 186 or a >= .997
            if name[:4] == 'velo':
                an = 2 * math.pi * (t + o0) * n
                put(H['c'], crk, sp.rot((1, 0, 0), an))
                for q, sg in (('pl', 1), ('pr', -1)): put(H[q], crk + v(sg * .13, -.17 * math.sin(an) * sg, .17 * math.cos(an) * sg), np.eye(3))
                for o in H.values(): o.hide_render = T < ta
            if a <= .003: return
            P = move(p, t); p.pose(P); p.drape(t)
            if 'b' in H: put(H['b'], p.bar, np.eye(3))
            if 'k' in H: R_ = sp.rot((1, 0, 0), -p.dir); put(H['k'], p.bar - R_ @ v(0, 0, .295), R_)
            if 'l' in H:
                for q in 'lr': g, d, m = P['prise_' + q]; d = sp.nz(d); ax = sp.nz(np.cross(m, d)); put(H[q], g, np.stack([d, ax, np.cross(d, ax)], 1))
        anims.append(f)
people()

# ---------------------------------------------------------------- au fond : espace bien-être en noyer, mezzanine
def lounge():
    g = B(); y0, y1 = 47.6, L - .15; H = 3.05
    g.box((0, (y0 + y1) / 2, H + .10), (2 * W - .3, y1 - y0, .20), WALNUT)
    for x0, x1 in ((-9.8, -6.4), (-.9, .9), (6.4, 9.8)): g.box(((x0 + x1) / 2, y0 + .1, H / 2), (x1 - x0, .16, H), WALNUT)
    for x in np.linspace(-6.4, -.9, 5): g.box((x, y0 + .1, H / 2), (.05, .10, H), BLACK)
    for x in np.linspace(.9, 6.4, 5): g.box((x, y0 + .1, H / 2), (.05, .10, H), BLACK)
    for a, c in ((-6.4, -.9), (.9, 6.4)): g.box(((a + c) / 2, y0 + .1, H - .05), (c - a, .1, .1), BLACK); g.face([(a, y0 + .1, 0), (c, y0 + .1, 0), (c, y0 + .1, H), (a, y0 + .1, H)], [(0, 0)] * 4, GLASS)
    g.box((0, y1 - .1, H / 2), (2 * W - .4, .1, H), WALNUT); g.box((0, (y0 + y1) / 2, .02), (2 * W - .4, y1 - y0, .04), WALNUT)
    for x in np.arange(-9.6, 9.7, .3): 
        if abs(x) < .85 or 6.45 < abs(x): g.box((x, y0 + .005, H / 2), (.05, .05, H - .02), WALNUT)       # tasseaux
    for x in np.linspace(-9.7, 9.7, 14): g.box((x, y0 + .08, H + .72), (.03, .03, 1.05), BLACK)
    g.box((0, y0 + .08, H + 1.24), (19.4, .05, .05), BLACK)
    for z in (H + .5, H + .75, H + 1.0): g.box((0, y0 + .08, z), (19.4, .012, .012), BLACK)
    CLOTH = simple('assise', (.52, .45, .36), .9, 0., .4)
    for x in (2.3, 4.6):                                            # transats
        g.box((x, y0 + 2.4, .34), (.66, 1.25, .10), CLOTH); g.box((x, y0 + 3.25, .56), (.66, .75, .10), CLOTH, Matrix.Rotation(.75, 3, 'X')); 
        for sx in (-.28, .28): g.box((x + sx, y0 + 2.0, .15), (.04, .04, .30), WALNUT); g.box((x + sx, y0 + 3.0, .15), (.04, .04, .30), WALNUT)
    for x in (-5, -3.7, -2.4): g.box((x, y0 + 2.6, .055), (.65, 1.8, .015), MAT_R if x == -3.7 else CLOTH)
    o = obj(g.done('bien_etre')); arrive(o, 214, 11, (0, 0, -4.6))
    m, e = m_emit('ruban', (1., .55, .22), 0., .2); b = B(); b.box((0, y0 + .5, H - .03), (18.6, .06, .02), m); b.box((0, y1 - .5, H - .03), (18.6, .06, .02), m); q = obj(b.done('ruban'))
    ld = bpy.data.lights.new('bien_etre', 'AREA'); ld.shape = 'RECTANGLE'; ld.size, ld.size_y = 17, 4.5; ld.color = (1., .72, .47); lo = bpy.data.objects.new('bien_etre', ld); S.collection.objects.link(lo); lo.location = (0, (y0 + y1) / 2, H - .08)
    def f(T): k = ramp(T, 222, 230); e.outputs[0].default_value = 30 * k; q.hide_render = T < 224; ld.energy = 330 * k
    anims.append(f)
    # plantes
    LEAF = simple('feuille', (.030, .085, .018), .45); POT = simple('pot', (.06, .06, .06), .6)
    for x, y in ((-8.9, 46.6), (8.9, 46.6), (-1.95, 46.9), (1.95, 46.9)):
        b = B(); b.lathe([(0, 0), (.20, 0), (.26, .5), (.23, .5), (.22, .44), (0, .44)], POT, 'Z', (0, 0, 0), 24); r = random.Random(int(x * 10))
        for k in range(46):
            a = r.uniform(0, 6.28); ln = r.uniform(.6, 1.25); lean = r.uniform(.12, .75); w = r.uniform(.035, .06); d = Vector((math.cos(a), math.sin(a), 0)); s_ = Vector((-d.y, d.x, 0)); P = [Vector((0, 0, .44)) + d * (lean * t * t * ln) + Vector((0, 0, ln * (t - .35 * t * t * lean))) for t in np.linspace(0, 1, 7)]; ww = [w * math.sin(min(3.1, .25 + 2.9 * t)) for t in np.linspace(0, 1, 7)]
            for p, q_, u, v in zip(P, P[1:], ww, ww[1:]): b.face([p - s_ * u, p + s_ * u, q_ + s_ * v, q_ - s_ * v], [(0, 0), (1, 0), (1, 1), (0, 1)], LEAF, True)
        arrive(obj(b.done('plante'), (x, y, .022)), 222, 5, (0, 0, .6), (0, 0, .5), True)
lounge()
# halo violet sur le mur, côté vélos
def purple():
    for y in (25.5, 28.5, 31.5, 34.5):
        ld = bpy.data.lights.new('violet', 'AREA'); ld.shape = 'RECTANGLE'; ld.size, ld.size_y = .1, 2.2; ld.color = (.42, .12, 1.); o = bpy.data.objects.new('violet', ld); S.collection.objects.link(o); o.location = (-W + .75, y, .25); o.rotation_euler = (0, math.radians(180 - 20), 0); o.visible_camera = False; o.visible_glossy = False
        anims.append(lambda T, ld=ld: setattr(ld, 'energy', 75 * ramp(T, 222, 230)))
purple()

# ---------------------------------------------------------------- gravats, palettes, benne, chariot
def pallet():
    b = B(); r = random.Random(1)
    for y in (-.36, 0, .36): b.box((0, y, .05), (1.2, .10, .02), OLDWOOD); [b.box((x, y, .10), (.12, .10, .08), OLDWOOD) for x in (-.54, 0, .54)]
    for x in (-.54, 0, .54): b.box((x, 0, .15), (.10, .80, .02), OLDWOOD)
    for k in range(7):
        if k != 4: b.box((-0.0, -.36 + k * .12, .17), (1.2, .095 * r.uniform(.8, 1), .02), OLDWOOD, Matrix.Rotation(r.uniform(-.02, .02), 3, 'Z'))
    return b.done('palette')
def junk():
    P = pallet(); r = random.Random(4)
    BLU = m_rust('acier_bleu', .52, paint=(.05, .09, .16)); REDS = m_rust('acier_minium', .55, paint=(.30, .065, .03)); mats = [OLDWOOD, OLDWOOD, REDS, BLU, RUSTY, RUSTS[0]]
    def go(o, y):                                                   # curage : tout part vers la sortie, du fond vers l'avant
        t0 = 54 + 7 * (1 - y / L) + r.random() * 1.5; b = o.location.copy(); ro = o.rotation_euler.copy(); x1 = r.uniform(-1.9, 1.9); dr = r.uniform(-1.5, 1.5)
        def f(T):
            k = sm(ramp(T, t0, t0 + 12)); yy = b.y + (L + 9 - b.y) * k; o.location = (b.x + (x1 - b.x) * sm(min(1, k * 1.6)), yy, b.z + .12 * math.sin(k * 3.14)); o.rotation_euler = (ro.x, ro.y, ro.z + dr * k); o.hide_render = k >= 1
        anims.append(f)
    heaps = [(8.1, 15.5, 22), (7.3, 20.5, 40), (8.0, 26, 34), (7.9, 33, 26), (8.2, 41, 22), (-7.9, 24, 22), (-8.1, 36, 26)]
    for hx, hy, n in heaps:
        for g_ in range(max(3, n // 5)):                            # poutrelles et planches enchevêtrées, par paquets
            b = B()
            for k in range(5):
                ln = r.uniform(.8, 3.6); a = r.gauss(math.pi / 2, .75); cx, cy = r.gauss(0, .7), r.gauss(0, 1.3); el = r.uniform(-.05, .42); m = r.choice(mats)
                d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), abs(math.sin(el)))); p = Vector((cx, cy, .05 + r.random() * .15))
                if m in (OLDWOOD,): b.beam(p, p + d * ln * .7, .14, .028, m, r.uniform(-.4, .4))
                elif r.random() < .6: b.ibeam(p, p + d * ln, .08, .12, m, .009)
                else: b.cyl(p, p + d * ln, .03, m, 10)
            go(obj(b.done('gravats'), (hx, hy, 0), (0, 0, r.uniform(-.3, .3))), hy)
        for k in range(n):                                          # éclats au sol
            b = B(); s_ = r.uniform(.05, .22); b.box((0, 0, 0), (s_ * r.uniform(.8, 2), s_, s_ * r.uniform(.2, .6)), r.choice((CONC, CONC, OLDWOOD, RUSTY)), Euler((r.random() * .6, r.random() * .6, 0)).to_matrix())
            go(obj(b.done('eclat', .006), (hx + r.gauss(-.6, .9), hy + r.gauss(0, 2.0), s_ * .18), (0, 0, r.random() * 6)), hy)
    for (x, y, rz) in ((6.7, 13.0, .3), (6.4, 13.3, .75)): go(obj(P, (x, y, .0 if rz < .5 else .19), (0, 0, rz)), 13)
    me = sheet(1.0, 2.2, RUSTS[0], torn(3, .2)); go(obj(me, (8.9, 16.6, .1), (.95, 0, 1.4)), 16)
    # cour
    for (x, y, n) in ((-13.2, 16.6, 9), (-14.6, 17.2, 5), (-13.0, 18.2, 7), (-15.6, 15.9, 3), (-14.0, 27, 6)):
        for k in range(n): obj(P, (x + r.uniform(-.05, .05), y + r.uniform(-.05, .05), k * .182), (0, 0, r.uniform(-.09, .09) + (1.57 if n == 7 else 0)))
    obj(P, (-14.9, 15.1, .28), (.75, 0, 1.2))
    b = B(); Lb, Wb, Hb = 5.6, 2.3, 1.35                             # benne à gravats
    prof = [(-Lb / 2, Hb), (-Lb / 2 + .75, 0), (Lb / 2 - .75, 0), (Lb / 2, Hb)]
    for off, fl in ((0, 0), (.04, 1)):
        q = [(y * (1 - off / 2), z + off * (z < .1)) for y, z in prof]
        for (y0, z0), (y1, z1) in zip(q, q[1:]): p = [(-Wb / 2, y0, z0), (Wb / 2, y0, z0), (Wb / 2, y1, z1), (-Wb / 2, y1, z1)]; b.face(p if fl else p[::-1], [(a[0], a[1] + a[2]) for a in (p if fl else p[::-1])], YEL)
        for s in (-1, 1): b.face([(s * (Wb / 2 - off), y, z) for y, z in q], q, YEL)
    for s in (-1, 1):
        b.box((s * Wb / 2, 0, Hb), (.10, Lb, .10), YEL)
        for y in (-1.8, -1.1, -.4, .4, 1.1, 1.8): b.box((s * (Wb / 2 + .04), y, Hb / 2), (.07, .09, Hb), YEL)
    for y in (-Lb / 2, Lb / 2): b.box((0, y, Hb), (Wb, .10, .10), YEL)
    for k in range(70):
        a = r.random() * 6; ln = r.uniform(.3, 1.6); p = Vector((r.uniform(-.8, .8), r.uniform(-2.0, 2.0), .75 + r.random() * .75)); d = Vector((math.cos(a), math.sin(a), r.uniform(-.2, .45)))
        b.beam(p, p + d * ln, r.uniform(.06, .3), .03, r.choice((OLDWOOD, OLDWOOD, CONC, RUSTS[1], RUSTY, LINER)), r.random())
    obj(b.done('benne'), (-14.8, 21.8, 0), (0, 0, .12))
    # chariot élévateur : modèle du dépôt, repeint en épave
    bpy.ops.object.select_all(action='DESELECT') if bpy.context.object else None
    bpy.ops.import_scene.gltf(filepath=os.path.join(A.glb, 'chariot.glb')); o = [q for q in bpy.context.selected_objects if q.type == 'MESH'][0]
    rm = {'jaune': ORR, 'orange': ORR, 'acier': RUSTY, 'noir': simple('epave_noir', (.03, .026, .022), .85, 0., .5), 'jante': RUSTY, 'pneu': simple('pneu', (.022, .021, .02), .9, 0., .5)}
    for sl in o.material_slots: sl.material = rm.get(sl.material.name.split('.')[0], RUSTY)
    # UV en mètres
    me = o.data; bpy.context.view_layer.update(); mw = o.matrix_world.copy(); o.parent = None; me.transform(mw); o.matrix_world = Matrix(); uvl = me.uv_layers.active or me.uv_layers.new(name='UV')
    for p in me.polygons:
        ax = max(range(3), key=lambda k: abs(p.normal[k])); u, v = [(1, 2), (0, 2), (0, 1)][ax]
        for li in p.loop_indices: c = me.vertices[me.loops[li].vertex_index].co; uvl.data[li].uv = (c[u], c[v])
    o.rotation_mode = 'XYZ'; o.location = (-20.6, 11.6, .02); o.rotation_euler = (0, 0, math.radians(218))
junk()

# ---------------------------------------------------------------- cour, végétation, horizon
def outside():
    n = 90; r = 420.; xs = np.concatenate([[-r], np.linspace(-60, 60, n), [r]]); 
    b = B(); b.face([(-r, -r, -.02), (r, -r, -.02), (r, r, -.02), (-r, r, -.02)], [(0, 0)] * 4, YARD); obj(b.done('cour', weld=False))
    rd = random.Random(8)
    def tuft(k, seed, hmin, hmax, spread, mat, w=.007):
        r_ = random.Random(seed); b = B()
        for _ in range(k):
            a = r_.uniform(0, 6.28); d = Vector((math.cos(a), math.sin(a), 0)); s_ = Vector((-d.y, d.x, 0)); o_ = Vector((r_.gauss(0, spread), r_.gauss(0, spread), 0)); ln = r_.uniform(hmin, hmax); le = r_.uniform(.1, .8); P = [o_ + d * (le * t * t * ln) + Vector((0, 0, ln * (t - .4 * le * t * t))) for t in (0, .4, .75, 1)]
            for p, q, u, v in zip(P, P[1:], (w, w * .9, w * .5), (w * .9, w * .5, .0005)): b.face([p - s_ * u, p + s_ * u, q + s_ * v, q - s_ * v], [(0, 0)] * 4, mat, True)
        return b.done('herbe', weld=False)
    DRY = simple('herbe_seche', (.21, .165, .080), .8); GRN = simple('herbe_verte', (.060, .080, .022), .75); BR = simple('ronce', (.075, .058, .030), .9)
    T_ = [tuft(150, s, .12, .5, .16, DRY if s % 2 else GRN) for s in range(6)] + [tuft(110, 20 + s, .5, 1.25, .28, (BR, DRY, GRN)[s], .010) for s in range(3)]
    for k in range(560):                                            # touffes : au pied du mur, puis par plaques
        if k < 250: s = rd.random(); x, y = (-W - .35 - abs(rd.gauss(0, .5)), rd.uniform(-1, L + 1)) if s < .6 else (W + .5 + abs(rd.gauss(0, .9)), rd.uniform(-1, L)) if s < .85 else (rd.uniform(-W, W), -.5 - abs(rd.gauss(0, .8)))
        else: c = rd.choice(((-17, 13), (-24, 9), (-16, 1.5), (-28, 20), (-22, 27), (-12.6, 2), (-31, 3), (-15, 33), (-24, 38), (-20, -4))); x, y = rd.gauss(c[0], 1.5), rd.gauss(c[1], 1.7)
        if -W - 2.5 < x < -W + 1 and DOOR * BAY < y < DOOR * BAY + 6: continue
        big = k < 250 and rd.random() < .42; q = obj(T_[rd.randrange(6, 9) if big else rd.randrange(6)], (x, y, -.02), (0, 0, rd.random() * 6), rd.uniform(.6, 1.3))
        if abs(x) < W + 2.5 and -1 < y < L + 1: anims.append(lambda T, q=q, t=tfront(y) - 2: setattr(q, 'hide_render', T > t))
    for y in (10.8, 14.4, 17.7, 20):
        for q in (obj(T_[6], (W + .1, y, 0), (0, -.3, y), rd.uniform(1., 1.6)), obj(T_[8], (W - .3, y + .8, 0), (0, 0, y), .7)): anims.append(lambda T, q=q, t=tfront(y) - 2: setattr(q, 'hide_render', T > t))
    # entrepôts voisins
    BAR = simple('bardage_gris', (.20, .22, .24), .6); BAR2 = simple('bardage_blanc', (.36, .37, .37), .6); DK = simple('bardage_fonce', (.10, .115, .14), .5); VIT = simple('vitres', (.05, .06, .07), .08)
    def shed(x, y, w, l, h, m, m2, rz=0):
        b = B(); b.box((0, 0, h / 2), (w, l, h), m); b.box((0, 0, h + .15), (w + .2, l + .2, .5), m2)
        for s in (-1, 1):
            for k in range(int(l / 1.2)): b.box((s * (w / 2 + .02), -l / 2 + (k + .5) * 1.2, h / 2), (.05, .12, h), m)
            for k in range(int(l / 9)): b.box((s * (w / 2 + .05), -l / 2 + 5 + k * 9, 1.9), (.08, 3.4, 3.8), m2); b.box((s * (w / 2 + .05), -l / 2 + 8.8 + k * 9, 2.6), (.08, 1.6, 1.1), VIT)
        for k in range(int(w / 1.2)): b.box((-w / 2 + (k + .5) * 1.2, -l / 2 - .02, h / 2), (.12, .05, h), m)
        obj(b.done('entrepot'), (x, y, 0), (0, 0, rz))
    shed(52, 8, 26, 46, 7.5, BAR, DK, -.12); shed(58, 70, 30, 56, 7, BAR2, BAR, .1); shed(96, 118, 40, 60, 8, BAR, BAR2); shed(20, 150, 60, 26, 7, BAR2, BAR, .2); shed(-40, 160, 50, 28, 7, BAR, BAR2, -.1); shed(110, 30, 34, 50, 8, BAR2, DK); shed(34, 118, 24, 16, 5.5, BAR, DK)
    # arbres : épicéas et feuillus d'hiver
    NEED = simple('aiguilles', (.018, .032, .016), .9); BARK = simple('ecorce', (.055, .045, .036), .95)
    def spruce(seed):
        r_ = random.Random(seed); b = B(); H = 11; b.cyl((0, 0, 0), (0, 0, H * .95), .14, BARK, 6)
        for k in range(1100):
            t = r_.random() ** .8; z = .8 + t * (H - .8); R = (1 - t) * 2.7 * r_.uniform(.55, 1.05) + .08; a = r_.uniform(0, 6.28); d = Vector((math.cos(a), math.sin(a), 0)); s_ = Vector((-d.y, d.x, 0)); p = Vector((0, 0, z)); q = p + d * R + Vector((0, 0, -.38 * R)); w = .16 + R * .16
            b.face([p, p + d * R * .55 + s_ * w + Vector((0, 0, -.28 * R)), q, p + d * R * .55 - s_ * w + Vector((0, 0, -.28 * R))], [(0, 0)] * 4, NEED)
        return b.done('epicea', weld=False)
    def bare(seed):
        r_ = random.Random(seed); b = B()
        def br(p, d, ln, r0, n):
            q = p + d * ln; b.tube([p, q], [r0, r0 * .65], BARK, 5, False)
            if n: 
                for _ in range(3 if n > 1 else 4): br(q, (d + Vector((r_.gauss(0, .5), r_.gauss(0, .5), r_.uniform(0, .35)))).normalized(), ln * r_.uniform(.6, .82), r0 * .6, n - 1)
        br(Vector((0, 0, 0)), Vector((0, 0, 1)), 2.4, .16, 4); return b.done('feuillu', weld=False)
    def round_(seed):
        r_ = random.Random(seed); b = B(); b.cyl((0, 0, 0), (0, 0, 4), .2, BARK, 6); cs = [(Vector((r_.gauss(0, 1.3), r_.gauss(0, 1.3), r_.uniform(3.2, 7.2))), r_.uniform(1.1, 2.1)) for _ in range(11)]
        for k in range(1900):
            c, R = cs[k % 11]; d = Vector((r_.gauss(0, 1), r_.gauss(0, 1), r_.gauss(0, .8))).normalized(); p = c + d * R * r_.uniform(.7, 1.05); u = Vector((r_.gauss(0, 1), r_.gauss(0, 1), r_.gauss(0, 1))).normalized() * .24; v = d.cross(u).normalized() * .2
            b.face([p - u, p + v, p + u, p - v], [(0, 0)] * 4, LEAFS[k % 2])
        return b.done('arbre', weld=False)
    LEAFS = [simple('feuillage', (.050, .055, .024), .9), simple('feuillage_sec', (.085, .062, .030), .9)]; RD = [round_(s) for s in range(3)]
    SP = [spruce(s) for s in range(3)]; BA = [bare(s) for s in range(3)]
    for k in range(520):
        a = rd.random()
        if a < .60: x, y = rd.uniform(-170, 230), rd.gauss(190, 16) + 8 * math.sin(k)
        elif a < .85: x, y = rd.gauss(165, 14), rd.uniform(-90, 190)
        else: x, y = rd.gauss(rd.choice((-34, 4, 38)), 12), rd.gauss(138, 10)
        obj(rd.choice((SP, RD, RD, BA))[rd.randrange(3)], (x, y, -.1), (0, 0, rd.random() * 6), rd.uniform(.65, 1.15))
    b = B(); HILL = simple('colline', (.045, .058, .048), 1.)
    for (R_, h, s) in ((390, 7, 1), (400, 11, 5)):
        a = np.linspace(-1.2, 3.0, 160); z = h * (.45 + .75 * fbm(a * 5, a * 0 + s, s))
        for i in range(159): p = lambda j, zz: (R_ * math.cos(a[j]), R_ * math.sin(a[j]), zz); b.face([p(i, -2), p(i + 1, -2), p(i + 1, z[i + 1]), p(i, z[i])], [(0, 0)] * 4, HILL, True)
    obj(b.done('collines', weld=False))
outside()

# ---------------------------------------------------------------- ciel : couvert -> éclaircie -> heure bleue
def sky():
    w = bpy.data.worlds.new('ciel'); S.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear(); m = M('_'); bpy.data.materials.remove(m.m); m.t = t; m.out = t.nodes.new('ShaderNodeOutputWorld')
    g = m.n('TexCoord').outputs['Generated']; s_ = m.n('SeparateXYZ', i={0: g}); z = m.math('MAXIMUM', s_.outputs[2], .001)
    pr = m.n('CombineXYZ', i={0: m.math('DIVIDE', s_.outputs[0], m.math('ADD', z, .16)), 1: m.math('DIVIDE', s_.outputs[1], m.math('ADD', z, .16)), 2: 0.}).outputs[0]
    n1 = m.noise(pr, .55, 9., .58, .4); n2 = m.noise(pr, 1.7, 6., .6)
    day = m.mix(m.step(n1, .32, .68), (.30, .36, .44), (.88, .89, .90)); day = m.mix(m.step(z, .0, .22), (.80, .82, .84), day)
    # soir : orange à l'horizon du fond, bleu profond au zénith
    el = m.step(z, .0, .42); dirf = m.step(s_.outputs[1], -.4, 1.)
    low = m.mix(dirf, (.13, .14, .24), (1.0, .36, .10)); ev = m.mix(el, low, (.020, .055, .17)); ev = m.mix(m.math('MULTIPLY', m.step(n1, .48, .70), m.math('SUBTRACT', 1., m.math('MULTIPLY', el, .92))), ev, m.mix(dirf, (.05, .055, .10), (.42, .13, .09)))
    gold = m.mix(m.step(z, .0, .35), m.mix(dirf, (.55, .52, .55), (1.25, .74, .36)), m.mix(m.step(n2, .4, .7), (.22, .33, .50), (.72, .60, .54)))
    v1, v2 = m.n('Value'), m.n('Value'); c = m.mix(v1.outputs[0], day, gold); c = m.mix(v2.outputs[0], c, ev)
    bg = m.n('Background', i={0: c, 1: 1.}); t.links.new(bg.outputs[0], m.out.inputs[0])
    sun = bpy.data.lights.new('soleil', 'SUN'); so = bpy.data.objects.new('soleil', sun); S.collection.objects.link(so)
    ports = []
    for i in range(NB):                                             # la lumière du ciel par les lanterneaux
        ld = bpy.data.lights.new('lanterneau', 'AREA'); ld.shape = 'RECTANGLE'; ld.size, ld.size_y = 3.6, 3.4; o = bpy.data.objects.new('lanterneau', ld); S.collection.objects.link(o); Mx = roof_mat(1, i * BAY) @ Matrix.Translation((3, 5.3, -.25)); o.matrix_world = Mx; o.visible_camera = False; o.visible_glossy = False; ports.append(ld)
    ap_ = bpy.data.lights.new('appoint', 'AREA'); ap_.shape = 'RECTANGLE'; ap_.size, ap_.size_y = 14, 40; ao = bpy.data.objects.new('appoint', ap_); S.collection.objects.link(ao); ao.location = (0, 26, 5.0); ao.visible_camera = False; ao.visible_glossy = False; ap_.color = (1., .80, .60)
    keys = []                                                       # lumière rasante sur les machines, depuis la piste
    for sx in (-1, 1):
        ld = bpy.data.lights.new('rasante', 'AREA'); ld.shape = 'RECTANGLE'; ld.size, ld.size_y = 1.2, 16; ld.color = (1., .82, .64); o = bpy.data.objects.new('rasante', ld); S.collection.objects.link(o)
        o.location = (sx * 1.6, 15, 4.7); o.rotation_euler = (0, sx * math.radians(52), 0); o.visible_camera = False; o.visible_glossy = False; keys.append((ld, sx))
    def f(T):
        for ld, sx in keys: ld.energy = 330 * ramp(T, 182, 200) * (.8 if sx < 0 else 1.15)
        g_, e_ = sm(ramp(T, 176, 200)), sm(ramp(T, 204, 232)); v1.outputs[0].default_value = g_; v2.outputs[0].default_value = e_
        bg.inputs[1].default_value = 1.15 * (1 - .30 * g_) * (1 - .22 * e_)
        sun.energy = 1.3 * (1 - ramp(T, 150, 176)) + 1.7 * g_ * (1 - e_); sun.angle = .5 if T < 170 else .06; sun.color = (1., .96, .90) if T < 172 else (1., .62, .34)
        so.rotation_euler = (math.radians(38), math.radians(-28), 0) if T < 172 else (math.radians(-83.0), 0, math.radians(-14))
        inside = sm(ramp(T, 64, 92)); 
        for ld in ports: ld.energy = (30 + 130 * inside) * (1 - .25 * g_) * (1 - .86 * e_); ld.color = (.86, .93, 1.) if e_ < .5 else (.55, .70, 1.)
        ap_.energy = 700 * ramp(T, 115, 128) * (1 + 1.1 * e_)
        k = .0011 * (1 - sm(ramp(T, 30, 44))) + .0036 * sm(ramp(T, 34, 46)) * (1 - inside) + .0012 * inside
        for n in FOGK: n.outputs[0].default_value = k
        fc = [(.60, .64, .68), (.62, .54, .48), (.09, .09, .13)]; col = [a + (b - a) * g_ for a, b in zip(fc[0], fc[1])]; col = [a + (b - a) * e_ for a, b in zip(col, fc[2])]; dim = 1 - .42 * sm(ramp(T, 32, 44))
        for n in FOGE: n.inputs[0].default_value = (*[a * dim for a in col], 1)
    anims.append(f)
sky()

def waves(T):
    v = {'struct': front(T) + 1.0, 'clean': front(T) + .5, 'paint': -4 + 62 * sm(ramp(T, 112, 130)), 'brick': 60 * sm(ramp(T, 100, 123)) , 'screed': 1.6 * 36 ** ramp(T, 136, 152) - (3 if T < 136 else 0), 'dry': -12 + 74 * ramp(T, 143, 166)}
    for k, x in v.items():
        for n in WAVE.get(k, []): n.outputs[0].default_value = x
anims.append(waves)

# ---------------------------------------------------------------- caméra : un seul mouvement, vitesse douce
KEYS = [  # T, position, cible, focale
    (0, (-35.5, -6.5, 12.6), (-8, 14.0, -2.4), 25), (13, (-26.5, .8, 7.2), (-7, 13.0, 1.4), 25), (25, (-17.2, 6.4, 2.9), (-3, 10.6, 2.0), 24), (35, (-10.6, 8.3, 1.95), (3, 12.4, 2.3), 23), (45, (-6.0, 8.2, 1.85), (6.2, 19.5, 2.4), 22),
    (57, (-4.0, 7.8, 1.8), (8.0, 18.2, 2.5), 22), (72, (-3.4, 7.4, 1.8), (8.0, 18.8, 2.6), 22), (92, (-2.8, 6.8, 1.8), (7.0, 21.5, 2.6), 22), (112, (-2.1, 5.8, 1.85), (5.2, 25.0, 2.6), 22), (130, (-.8, 4.2, 1.9), (1.8, 27.0, 2.2), 22),
    (150, (0, 2.9, 1.9), (0, 28, 1.75), 22), (176, (-.1, 2.3, 1.95), (0, 28, 1.6), 22), (200, (-.45, 1.9, 2.05), (.7, 28, 1.5), 22), (220, (-.15, 1.4, 2.25), (.15, 28, 1.45), 22), (239, (0, 1.0, 2.4), (0, 28, 1.45), 22)]
def spline(ts, ys):
    """spline cubique naturelle : accélération continue"""
    ts, ys = np.asarray(ts, float), np.asarray(ys, float); n = len(ts); h = np.diff(ts); Mm = np.eye(n); r = np.zeros_like(ys)
    for i in range(1, n - 1): Mm[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]; r[i] = 6 * ((ys[i + 1] - ys[i]) / h[i] - (ys[i] - ys[i - 1]) / h[i - 1])
    m = np.linalg.solve(Mm, r)
    def f(t):
        i = int(np.clip(np.searchsorted(ts, t) - 1, 0, n - 2)); a, b = ts[i + 1] - t, t - ts[i]
        return m[i] * a ** 3 / (6 * h[i]) + m[i + 1] * b ** 3 / (6 * h[i]) + (ys[i] / h[i] - m[i] * h[i] / 6) * a + (ys[i + 1] / h[i] - m[i + 1] * h[i] / 6) * b
    return f
path = spline([k[0] for k in KEYS], [[*k[1], *k[2], k[3]] for k in KEYS])
cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera')); S.collection.objects.link(cam); S.camera = cam; cam.data.clip_end = 900; cam.data.clip_start = .05
def fcam(T):
    v = path(T); p, t = Vector(v[:3]), Vector(v[3:6]); cam.location = p; cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = v[6]
anims.append(fcam)
def expo(T):   # exposition : l'œil s'habitue en entrant
    S.view_settings.exposure = float(np.interp(T, [0, 23, 35, 60, 90, 114, 132, 176, 205, 232, 239], [.30, .30, 1.70, 1.75, 1.75, 1.85, .90, .85, .95, 1.15, 1.15]))
anims.append(expo)
def apply(T):
    for f in anims: f(T)

# ---------------------------------------------------------------- rendu
S.render.engine = 'CYCLES'; C = S.cycles; C.device = 'GPU' if A.gpu else 'CPU'; C.samples = A.spp; C.use_adaptive_sampling = True; C.adaptive_threshold = .02; C.adaptive_min_samples = 16
C.use_denoising = True; C.denoiser = 'OPENIMAGEDENOISE'; C.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; C.denoising_prefilter = 'ACCURATE'
C.max_bounces = 6; C.diffuse_bounces = 3; C.glossy_bounces = 4; C.transmission_bounces = 2; C.transparent_max_bounces = 12; C.caustics_reflective = False; C.caustics_refractive = False; C.sample_clamp_indirect = 4; C.blur_glossy = 1.; C.use_light_tree = True
S.render.use_persistent_data = True; S.render.resolution_x, S.render.resolution_y = A.w, A.h; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.compression = 15
if A.gpu:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'OPTIX'
    C.denoiser = 'OPENIMAGEDENOISE'; C.denoising_use_gpu = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
os.makedirs(A.out, exist_ok=True)
def bake():
    """transforme le film calculé en images clés Blender, pour le parcourir dans l'interface (image = T + 1)"""
    S.frame_start, S.frame_end = 1, 240; S.render.fps = 24
    tg = []                                                        # (bloc, propriété, indice, lecture)
    for o in S.objects:
        for pr, n in (('location', 3), ('rotation_euler', 3), ('scale', 3)):
            for i in range(n): tg.append((o, pr, i, lambda o=o, pr=pr, i=i: getattr(o, pr)[i]))
        tg.append((o, 'hide_render', -1, lambda o=o: float(o.hide_render)))
        if o.color[3] != 1 or o.name.startswith('barre'): tg.append((o, 'color', 3, lambda o=o: o.color[3]))
        if o.type == 'ARMATURE':
            for b in o.pose.bones:
                for pr, n in (('rotation_quaternion', 4), ('location', 3)):
                    for i in range(n): tg.append((o, f'pose.bones["{b.name}"].{pr}', i, lambda b=b, pr=pr, i=i: getattr(b, pr)[i]))
    for l in bpy.data.lights:
        tg.append((l, 'energy', -1, lambda l=l: l.energy))
        for i in range(3): tg.append((l, 'color', i, lambda l=l, i=i: l.color[i]))
    for t in [m.node_tree for m in bpy.data.materials if m.node_tree] + [S.world.node_tree]:
        for n in t.nodes:
            for col, sks in (('outputs', n.outputs[:1] if n.type == 'VALUE' else []), ('inputs', [q for q in n.inputs if n.type in ('EMISSION', 'BACKGROUND') and q.type == 'VALUE' and not q.is_linked])):
                for q in sks: k = list(getattr(n, col)).index(q); tg.append((t, f'nodes["{n.name}"].{col}[{k}].default_value', -1, lambda q=q: q.default_value))
    tg += [(cam.data, 'lens', -1, lambda: cam.data.lens), (S, 'view_settings.exposure', -1, lambda: S.view_settings.exposure)]
    data = np.empty((240, len(tg)))
    for T in range(240): apply(T); data[T] = [g() for *_, g in tg]
    for p in PEOPLE:                                               # plis des vêtements : une forme par image
        for o, _ in getattr(p, 'cloths', []): o.shape_key_add(name='Base')
        for T in range(217, 240):
            for o, V in p.folds((T - 239) * 299 / 239 / BOUCLE):
                k = o.shape_key_add(name=f'T{T}', from_mix=False); k.data.foreach_set('co', V.ravel())
                for f, x in ((T, 0. if T > 217 else 1.), (T + 1, 1.), (T + 2, 0.)):
                    if T < 239 or f <= 240: k.value = x; k.keyframe_insert('value', frame=f)
        for o, _ in getattr(p, 'cloths', []):
            ac = o.data.shape_keys.animation_data
            for fc in ac.action.layers[0].strips[0].channelbag(ac.action_slot).fcurves: fc.keyframe_points.foreach_set('interpolation', [1] * len(fc.keyframe_points))
    for (id_, pr, i, _), v in zip(tg, data.T):
        if np.ptp(v) < 1e-6: continue
        d = np.abs(np.diff(v)) > 1e-6; keep = np.zeros(240, bool); keep[[0, 239]] = True; keep[:-1] |= d; keep[1:] |= d
        ts = np.nonzero(keep)[0]
        for path_ in ([pr, 'hide_viewport'] if pr == 'hide_render' else [pr]):
            ac = id_.animation_data_create()
            if not ac.action: ac.action = bpy.data.actions.new(id_.name)
            fc = ac.action.fcurve_ensure_for_datablock(id_, path_, index=max(i, 0)); fc.keyframe_points.add(len(ts))
            fc.keyframe_points.foreach_set('co', np.stack([ts + 1, v[ts]], 1).ravel()); fc.keyframe_points.foreach_set('interpolation', [0 if pr == 'hide_render' else 1] * len(ts)); fc.update()
if A.blend:
    S.name = 'KT Groupe - hangar'; bake(); S.frame_set(int(A.at) + 1); bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A.blend), compress=True); print('BLEND', len(S.objects)); sys.exit()
import time
DENSITE = ((2, 23), (4, 29), (8, 40), (4, 54), (2, 64), (1, 299))      # images par pas de film, jusqu'à ce pas : davantage là où la caméra va vite ; même valeur que data-densite dans index.html
def instant(k):
    a = 0
    for d, b in DENSITE:
        if k <= (b - a) * d: return (a + k / d) * 239 / 299
        k -= (b - a) * d; a = b
jobs = [(f't{float(t):06.2f}', float(t)) for t in A.list.split(',')] if A.list else [(f'{k + 1:03d}', instant(k)) for k in range(A.a, (A.b if A.b >= 0 else 469) + 1, A.step)]
if A.boucle: jobs = [(f'{k + 1:03d}', 239. + 1e-9 * k) for k in range(A.a, (A.b if A.b >= 0 else A.boucle - 1) + 1, A.step)]
for name, T in jobs:
    f = os.path.join(A.out, name + '.png')
    if os.path.exists(f): continue
    t = time.time(); n = A.flou if A.boucle else 1; parts = []; first = os.path.join(A.out, '001.png')
    band = [float(x) for x in A.bande.split(',')] if A.boucle and A.bande and name != '001' else None
    S.render.use_border = bool(band); S.render.use_crop_to_border = False
    if band: S.render.border_min_x, S.render.border_max_x, S.render.border_min_y, S.render.border_max_y = 0, 1, 1 - band[1], 1 - band[0]
    for j in range(n):                                             # obturateur ouvert la moitié du temps d'une image
        PHASE[0] = (int(name) - 1 + (j / n - .5 + .5 / n) * .5) / A.boucle if A.boucle else 0.; apply(min(T, 239)); C.seed = j + 1 if A.boucle else int(T * 100)      # boucle : même tirage à chaque image, les ombres ne fourmillent pas
        S.render.filepath = f if n == 1 else f[:-4] + f'.{j}.png'; bpy.ops.render.render(write_still=True); parts.append(S.render.filepath)
    if n > 1 or band:
        def pixels(q): im = bpy.data.images.load(q); im.colorspace_settings.name = 'Non-Color'; a = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(A.h, A.w, 4)
        px = sum(pixels(q) for q in parts) / n
        for q in parts: os.remove(q)
        if band: y = 1 - (np.arange(A.h) + .5) / A.h; m = np.clip(np.minimum(y - band[0], band[1] - y) * A.h / 24 - .1, 0, 1)[:, None, None]; px = px * m + pixels(first) * (1 - m)      # raccord fondu sur 24 lignes
        im = bpy.data.images.new('moyenne', A.w, A.h, alpha=False); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(px.astype(np.float32).ravel()); im.filepath_raw = f; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    print('OK', name, round(time.time() - t, 1), flush=True)
