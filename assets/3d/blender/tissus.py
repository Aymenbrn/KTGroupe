"""Plis des vêtements : simule le tissu de chaque sportif sur sa boucle de 5 secondes (moteur « cloth » de Blender).
blender --background --factory-startup --python tissus.py -- <dossier de sortie> [nom,nom…]
Écrit tissu_<nom>.npz : positions des sommets (dixième de millimètre) pour chaque image de la boucle, lues par sportifs.py."""
import math, os, sys, time
import bpy, numpy as np
from mathutils import Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sportifs as sp

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
OUT = A[0]; NAMES = A[1].split(',') if len(A) > 1 else [n for n in sp.LOOKS]
N, RAMP, PRE, MIX = round(sp.PERIODE * sp.IPS), 45, 25, 12                                  # boucle, mise en place, élan, fondu de fermeture
v = sp.v3; S = bpy.context.scene; S.render.fps = sp.IPS
os.makedirs(OUT, exist_ok=True)


def run(name):
    t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = sp.IPS; S.gravity = (0, 0, -9.81)
    p = sp.Person(name, sp.LOOKS[name], S, tissu=False); loose = [o for o in p.objs if o.get('libre')]
    if not loose: return
    for o in p.objs:
        if o not in loose: o.hide_viewport = o.hide_render = True; [setattr(m, 'show_viewport', False) for m in o.modifiers]
    # corps complet comme obstacle, sans les mains (elles accrocheraient le tissu)
    F = sp.DATA['F_body']; dom = np.take_along_axis(sp.WI, sp.WW.argmax(1)[:, None], 1)[:, 0]; hand = np.array([b[:5] in ('hand_', 'index', 'middl', 'ring_', 'pinky', 'thumb') for b in np.array(sp.BONES)[dom]]); F = F[~hand[F].any(1)]
    u = np.unique(F); re = np.full(len(p.V), -1); re[u] = np.arange(len(u)); col = p.add('obstacle', p.V[u], re[F], [], (sp.WI[u], sp.WW[u]), sub=0)
    c = col.modifiers.new('choc', 'COLLISION'); col.collision.thickness_outer = .005; col.collision.thickness_inner = .02; col.collision.cloth_friction = 6.
    if name == 'couche':
        me = bpy.data.meshes.new('banc'); x, y0, y1, z = .15, -.45, .75, .50; me.from_pydata([(a, b, c_) for c_ in (z - .06, z) for a, b in ((-x, y0), (x, y0), (x, y1), (-x, y1))], [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        b = bpy.data.objects.new('banc', me); S.collection.objects.link(b); b.modifiers.new('choc', 'COLLISION'); b.collision.thickness_outer = .003
    loose.sort(key=lambda o: not o.name.startswith('bas'))         # le haut tombe par-dessus le bas
    move = sp.MOVES[name]; pb = p.arm.pose.bones; end = RAMP + PRE + N + MIX
    def key(f):
        for b in pb: b.keyframe_insert('rotation_quaternion', frame=f); b.keyframe_insert('location', frame=f)
    key(1); last = {}
    for f in range(RAMP, end + 1):
        p.pose(move(p, (f - RAMP - PRE) / N))
        for b in pb:                                               # pas de demi-tour entre deux images
            q = b.rotation_quaternion.copy()
            if b.name in last and last[b.name].dot(q) < 0: q.negate(); b.rotation_quaternion = q
            last[b.name] = q
        key(f)
    for o in loose:
        for m in list(o.modifiers):
            if m.type in ('SOLIDIFY', 'SUBSURF'): o.modifiers.remove(m)
        q = o.modifiers.new('tissu', 'CLOTH'); s = q.settings; s.quality = 7; s.mass = .22; s.air_damping = 1.2
        s.tension_stiffness = s.compression_stiffness = 14; s.shear_stiffness = 4; s.bending_stiffness = .12; s.tension_damping = s.compression_damping = 6; s.bending_damping = .4; s.shrink_min = -.035
        s.vertex_group_mass = 'tenue'; s.pin_stiffness = 1.; q.collision_settings.collision_quality = 4; q.collision_settings.distance_min = .003; q.collision_settings.use_self_collision = False
        if o.name.startswith('bas') and len(loose) > 1: o.modifiers.new('choc', 'COLLISION'); o.collision.thickness_outer = .003; o.collision.thickness_inner = .01; o.collision.cloth_friction = 1.
        q.point_cache.frame_start, q.point_cache.frame_end = 1, end
    R = {o.name.split('_')[0]: np.empty((N + MIX, len(o.data.vertices), 3), np.float32) for o in loose}
    for f in range(1, end + 1):
        S.frame_set(f); k = f - RAMP - PRE; dg = bpy.context.evaluated_depsgraph_get()
        for o in loose:
            me = o.evaluated_get(dg).data
            if 0 <= k < N + MIX: a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', a); R[o.name.split('_')[0]][k] = a.reshape(-1, 3)
    out = {}
    for k, a in R.items():
        w = np.linspace(0, 1, MIX + 2)[1:-1, None, None]; a[:MIX] = a[N:N + MIX] * (1 - w) + a[:MIX] * w; a = a[:N]     # la fin rejoint le début
        out[k] = np.round(a * 1e4).astype(np.int16); print(name, k, a.shape, 'saut max mm', round(float(np.abs(np.diff(np.concatenate([a, a[:1]]), axis=0)).max() * 1000), 1), flush=True)
    np.savez_compressed(os.path.join(OUT, f'tissu_{name}.npz'), **out); print('OK', name, round(time.time() - t0), 's', flush=True)
for n in NAMES: run(n)
