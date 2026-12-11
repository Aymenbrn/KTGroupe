# Modélise les engins de chantier et les exporte en GLB (Blender en arrière-plan)
# Repère Blender : Z vers le haut, l'avant de chaque engin vers -Y (→ +Z dans three.js)
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index('--') + 1]
os.makedirs(OUT, exist_ok=True)

def reset():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
    for c in (bpy.data.meshes,):
        for d in list(c): c.remove(d)

MATS = {}
def mat(name, color, metal=0.0, rough=0.5):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    MATS[name] = m; return m

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c)

PARTS = []
def keep(o, m):
    o.data.materials.append(m); PARTS.append(o); return o

def box(sx, sy, sz, loc, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new('b', 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'
    return keep(o, m)

def tube(a, b, r, m, seg=12):
    a, b = Vector(a), Vector(b); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return keep(o, m)

def wheel(loc, r, w, m_tyre, m_rim, axis='X'):
    rot = (0, math.pi / 2, 0) if axis == 'X' else (math.pi / 2, 0, 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=r - w * .35, minor_radius=w * .45, major_segments=32, minor_segments=12, location=loc, rotation=rot)
    t = bpy.context.object; t.scale = (1, 1, 1); keep(t, m_tyre)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r * .62, depth=w * .8, location=loc, rotation=rot); keep(bpy.context.object, m_rim)

def solid(verts, faces, m):
    me = bpy.data.meshes.new('s'); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new('s', me); bpy.context.collection.objects.link(o); return keep(o, m)

def export(name):
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    for o in PARTS:  # applique les chanfreins puis réunit les pièces par matière
        bpy.context.view_layer.objects.active = o
        for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]; bpy.ops.object.join()
    o = bpy.context.object; o.name = name
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB', use_selection=True, export_apply=True)
    stats = (name, len(o.data.polygons), [round(v, 2) for v in o.dimensions])
    PARTS.clear(); reset(); return stats

GALVA = mat('galva', srgb('#b9bdc1'), .85, .42)
STEEL = mat('acier', srgb('#5d6166'), .8, .5)
TYRE = mat('pneu', srgb('#1b1b1c'), 0, .85)
RIM = mat('jante', srgb('#8d9196'), .7, .45)
ORANGE = mat('orange', srgb('#e2731c'), .1, .45)
YELLOW = mat('jaune', srgb('#e8b21a'), .1, .45)
BLACK = mat('noir', srgb('#2a2b2d'), .2, .6)
WOOD = mat('bois', srgb('#9b7444'), 0, .8)
BLUE = mat('bleu', srgb('#2f5b8c'), .3, .55)
RUST = mat('rouille', srgb('#7a4a2e'), .4, .8)
GREEN = mat('vert', srgb('#2f6b3d'), .2, .5)
GLASS = mat('vitre', srgb('#9fb3bf'), .1, .1)
RUBBLE = mat('gravats', srgb('#8d877e'), 0, .95)
STATS = []

# ---------- 1. Échafaudage de façade : 4 niveaux de 2 m, travée 2,5 m ----------
reset()
L, D, H, LV = 2.5, .75, 2.0, 4
for x in (0, L):
    for y in (0, D):
        tube((x, y, 0), (x, y, H * LV + 1), .024, GALVA)
        box(.15, .15, .01, (x, y, .005), STEEL)                       # semelle
        for k in range(LV * 4 + 2): tube((x, y, k * .5 + .25), (x, y, k * .5 + .3), .032, GALVA)  # rosaces
for lv in range(LV + 1):
    z = lv * H
    tube((0, 0, z + .2), (L, 0, z + .2), .024, GALVA); tube((0, D, z + .2), (L, D, z + .2), .024, GALVA)
    tube((0, 0, z + .2), (0, D, z + .2), .024, GALVA); tube((L, 0, z + .2), (L, D, z + .2), .024, GALVA)
    if lv:
        for i in range(3): box(L - .04, .23, .04, (L / 2, .13 + i * .245, z + .22), STEEL, .006)   # planchers acier
        box(L, .02, .15, (L / 2, -.01, z + .3), WOOD)                                          # plinthe
        for zz in (.7, 1.2): tube((0, -.02, z + zz), (L, -.02, z + zz), .024, GALVA)           # garde-corps
        tube((0, D + .02, z + 1.2), (L, D + .02, z + 1.2), .024, GALVA)
    if lv < LV:
        tube((0, D, z + .2), (L, D, z + H + .2), .024, GALVA)                                  # diagonale
        # échelle intérieure
        tube((L - .55, .45, z + .25), (L - .55, .45, z + H + .25), .02, STEEL); tube((L - .15, .45, z + .25), (L - .15, .45, z + H + .25), .02, STEEL)
        for k in range(1, 7): tube((L - .55, .45, z + .25 + k * .28), (L - .15, .45, z + .25 + k * .28), .016, STEEL)
STATS.append(export('echafaudage'))

# ---------- 2. Nacelle ciseaux déployée (plateforme à 4,6 m) ----------
reset()
CL, CW = 2.45, 1.15
box(CW, CL, .42, (0, 0, .36), ORANGE, .03)                      # châssis
box(CW - .1, CL * .55, .3, (0, .2, .62), STEEL, .02)            # caisson batteries
box(.04, .5, .24, (CW / 2 + .02, -.5, .5), BLACK)                # marchepied
for x in (-CW / 2 + .02, CW / 2 - .02):
    for y in (-.85, .85): wheel((x * 1.04, y, .22), .22, .16, TYRE, RIM)
box(.2, .04, .06, (0, -CL / 2 - .01, .3), YELLOW)                 # pare-chocs
# ciseaux : 4 étages de bras croisés
top = 4.6; base = .7; n = 4; dz = (top - .3 - base) / n
for side in (-CW / 2 + .12, CW / 2 - .12):
    for k in range(n):
        z0, z1 = base + k * dz, base + (k + 1) * dz
        tube((side, -1.0, z0), (side, 1.0, z1), .045, STEEL, 8); tube((side, 1.0, z0), (side, -1.0, z1), .045, STEEL, 8)
        tube((side - .05, 0, (z0 + z1) / 2), (side + .05, 0, (z0 + z1) / 2), .06, BLACK, 10)
    tube((-CW / 2 + .12, -1, base + n * dz), (CW / 2 - .12, -1, base + n * dz), .04, STEEL, 8)
tube((-.2, -.6, base + .1), (-.2, -.2, base + dz * 1.6), .06, STEEL, 10)     # vérin
box(CW + .05, CL + .3, .12, (0, 0, top - .2), ORANGE, .02)                       # plateforme
box(CW - .06, CL + .2, .02, (0, 0, top - .13), STEEL)                            # caillebotis
for x in (-CW / 2, CW / 2):
    for y in (-(CL + .3) / 2, 0, (CL + .3) / 2): tube((x, y, top - .14), (x, y, top + .96), .025, YELLOW, 8)
for zz in (top + .45, top + .96):
    for x in (-CW / 2, CW / 2): tube((x, -(CL + .3) / 2, zz), (x, (CL + .3) / 2, zz), .025, YELLOW, 8)
    for y in (-(CL + .3) / 2, (CL + .3) / 2): tube((-CW / 2, y, zz), (CW / 2, y, zz), .025, YELLOW, 8)
box(.32, .18, .25, (0, -(CL + .3) / 2 + .15, top + .82), BLACK, .02)             # pupitre
box(.06, .06, .08, (.08, -(CL + .3) / 2 + .17, top + .98), ORANGE)               # arrêt d'urgence
STATS.append(export('nacelle'))

# ---------- 3. Chariot élévateur ----------
reset()
box(1.1, 1.55, .5, (0, .1, .55), YELLOW, .04)                                     # caisse
box(1.12, .55, .75, (0, .95, .72), YELLOW, .08)                                   # contrepoids
box(1.0, .1, .2, (0, 1.24, .42), BLACK, .02)
box(.5, .45, .12, (0, .45, .88), BLACK, .03); box(.5, .1, .5, (0, .68, 1.15), BLACK, .03)   # siège
box(.5, .5, .35, (0, -.25, .95), YELLOW, .05)                                     # tablier avant
tube((0, -.3, 1.1), (0, -.15, 1.45), .025, BLACK, 8)
bpy.ops.mesh.primitive_torus_add(major_radius=.17, minor_radius=.018, location=(0, -.13, 1.47), rotation=(math.radians(60), 0, 0)); keep(bpy.context.object, BLACK)
for x in (-.5, .5):
    tube((x, -.35, .8), (x, -.35, 2.15), .04, BLACK, 8); tube((x, .95, 1.05), (x, .95, 2.15), .04, BLACK, 8)  # protège-conducteur
    tube((x, -.35, 2.15), (x, .95, 2.15), .04, BLACK, 8)
for y in (-.1, .25, .6): tube((-.5, y, 2.15), (.5, y, 2.15), .03, BLACK, 8)
for x in (-.32, .32): tube((x, -.72, .15), (x, -.72, 2.4), .05, STEEL, 8)          # mât
for z in (.6, 1.4, 2.3): tube((-.32, -.72, z), (.32, -.72, z), .035, STEEL, 8)
box(.9, .06, .5, (0, -.8, .45), BLACK, .01)                                        # tablier porte-fourches
for x in (-.25, .25):
    box(.1, .05, .5, (x, -.84, .45), STEEL); box(.1, 1.1, .045, (x, -1.38, .045), STEEL, .005)   # fourches
for y, r in ((-.42, .3), (.85, .25)):
    for x in (-.5, .5): wheel((x * 1.08, y, r), r, .2, TYRE, RIM)
box(.08, .08, .06, (-.42, .95, 1.12), ORANGE)                                       # gyrophare
STATS.append(export('chariot'))

# ---------- 4. Benne à gravats ----------
reset()
bl, bw, bh = 3.6, 1.8, 1.25
v = [(-bw / 2 + .1, -bl / 2 + .5, 0), (bw / 2 - .1, -bl / 2 + .5, 0), (bw / 2 - .1, bl / 2 - .5, 0), (-bw / 2 + .1, bl / 2 - .5, 0),
     (-bw / 2, -bl / 2, bh), (bw / 2, -bl / 2, bh), (bw / 2, bl / 2, bh), (-bw / 2, bl / 2, bh)]
o = solid(v, [(0, 1, 2, 3), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], BLUE)
md = o.modifiers.new('e', 'SOLIDIFY'); md.thickness = .04
for x in (-bw / 2, bw / 2): box(.06, bl, .1, (x * 1.0, 0, bh - .05), BLUE, .01)    # rebord
for y in (-.9, -.3, .3, .9):
    for x in (-1, 1): box(.05, .1, bh * .95, (x * (bw / 2 - .03), y, bh / 2), BLUE, .01)  # raidisseurs
for x in (-.55, .55): box(.12, bl - .9, .12, (x, 0, .06), STEEL)                   # patins
for y in (-bl / 2 + .25, bl / 2 - .25):
    for x in (-1, 1): tube((x * .7, y, bh - .1), (x * .7, y, bh + .15), .03, STEEL, 8)  # anneaux de levage
for i in range(10): box(.5, .7, .25, ((i % 3 - 1) * .45, (i // 3 - 1.5) * .7, .25 + (i % 2) * .15), RUST, .02, (0, 0, i))  # tôles
for i in range(26):  # gravats
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=.12 + (i * 37 % 11) / 30, location=(((i * 53) % 13 / 13 - .5) * 1.3, ((i * 29) % 17 / 17 - .5) * 2.4, .5 + (i * 7 % 5) / 10))
    keep(bpy.context.object, RUBBLE)
STATS.append(export('benne'))

# ---------- 5. Brouette de chantier ----------
reset()
v = [(-.22, -.18, .38), (.22, -.18, .38), (.22, .3, .38), (-.22, .3, .38), (-.34, -.42, .66), (.34, -.42, .66), (.33, .42, .66), (-.33, .42, .66)]
o = solid(v, [(0, 1, 2, 3), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], GREEN)
md = o.modifiers.new('e', 'SOLIDIFY'); md.thickness = .012
for x in (-.25, .25):
    tube((x * .5, -.62, .2), (x, .3, .44), .016, STEEL, 10); tube((x, .3, .44), (x * 1.15, .95, .58), .016, STEEL, 10)   # brancards
    box(.03, .04, .12, (x * 1.15, .98, .59), BLACK, .005, (math.radians(-12), 0, 0))                                  # poignées
    tube((x, .25, .44), (x, .3, .02), .014, STEEL, 8)                                                                # pieds
tube((-.06, -.62, .2), (.06, -.62, .2), .012, STEEL, 8)
wheel((0, -.62, .2), .2, .09, TYRE, RIM)
STATS.append(export('brouette'))

print('STATS', STATS)
