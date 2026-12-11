# Machines de la salle finie, modélisées en code et exportées en GLB
#   blender --background --factory-startup --python assets/3d/blender/machines.py -- <dossier de sortie>
# Repère : Z en haut, l'utilisateur regarde vers -Y (devient +Z dans three.js, sens attendu par les ancres de world.js)
# Inspiration : noir mat poudré, chromes, sellerie anthracite, accents orange, écrans allumés
import bpy, math, os, sys
from mathutils import Vector

OUT = sys.argv[sys.argv.index('--') + 1]
os.makedirs(OUT, exist_ok=True)

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c)

MATS = {}
def mat(name, hexc, metal=0.0, rough=.5, emit=None, strength=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*srgb(hexc), 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*srgb(emit), 1); b.inputs['Emission Strength'].default_value = strength
    MATS[name] = m; return m

POWDER = mat('noir_poudre', '#151618', .35, .55)
CHROME = mat('chrome', '#d9dcdf', 1, .14)
ALU = mat('alu', '#a9adb2', .9, .32)
RUBBER = mat('caoutchouc', '#121213', 0, .82)
PAD = mat('sellerie', '#232427', 0, .62)
ORANGE = mat('orange', '#e2601a', .1, .42)
PLASTIC = mat('plastique', '#2b2d31', 0, .45)
SCREEN = mat('ecran', '#0b1726', 0, .2, '#2f7fe0', 2.2)
DARK = mat('trou', '#050505', 0, .9)
WOOD = mat('contreplaque', '#c79b67', 0, .7)
RED = mat('vinyle_rouge', '#a3161c', 0, .4)
WHITE = mat('blanc', '#e9e9e6', 0, .5)

PARTS = []
def keep(o, m): o.data.materials.append(m); PARTS.append(o); return o

def box(sx, sy, sz, loc, m, bevel=0.0, rot=(0, 0, 0), seg=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new('b', 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'
    return keep(o, m)

def tube(a, b, r, m, seg=14):
    a, b = Vector(a), Vector(b); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return keep(o, m)

def disc(c, r, w, axis, m, seg=32):  # cylindre court (disque, volant, roue)
    rot = {'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0), 'Z': (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=w, location=c, rotation=rot)
    o = bpy.context.object; md = o.modifiers.new('b', 'BEVEL'); md.width = min(w, r) * .18; md.segments = 2; md.limit_method = 'ANGLE'
    return keep(o, m)

def ring(c, R, r, axis, m):
    rot = {'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0), 'Z': (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=28, minor_segments=8, location=c, rotation=rot)
    return keep(bpy.context.object, m)

def ball(c, r, m, sz=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=r, location=c)
    o = bpy.context.object; o.scale = (1, 1, sz); bpy.ops.object.transform_apply(scale=True); return keep(o, m)

def plate(c, r, w, axis):  # disque caoutchouc avec marquage orange
    disc(c, r, w, axis, RUBBER); disc(c, r * .32, w + .006, axis, ORANGE, 20); disc(c, .028, w + .012, axis, CHROME, 12)

def dumbbell(c, r, axis='Y'):
    v = Vector({'X': (1, 0, 0), 'Y': (0, 1, 0)}[axis]); c = Vector(c); L = .13 + r * .4
    tube(c - v * (L / 2 + .02), c + v * (L / 2 + .02), .016, CHROME, 12)
    for s in (-1, 1):
        p = c + v * s * (L / 2 + .035); disc(p, r, .07, axis, RUBBER, 24); disc(p + v * s * .036, r * .62, .004, axis, ORANGE, 3)

def export(name):
    for o in PARTS:
        bpy.context.view_layer.objects.active = o
        for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]; bpy.ops.object.join()
    o = bpy.context.object; o.name = name
    bpy.ops.object.shade_auto_smooth(angle=math.radians(32))
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB', use_selection=True, export_apply=True)
    st = (name, len(o.data.polygons), [round(v, 2) for v in o.dimensions])
    bpy.ops.object.delete(); PARTS.clear()
    for me in list(bpy.data.meshes): bpy.data.meshes.remove(me)
    return st

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
STATS = []

# ---------- Tapis de course ----------
box(.86, 2.0, .16, (0, .1, .12), POWDER, .03)
box(.54, 1.62, .02, (0, .18, .215), RUBBER)                                    # bande
for x in (-.35, .35): box(.15, 1.75, .04, (x, .15, .22), PLASTIC, .012)        # marchepieds
box(.86, .38, .2, (0, -.78, .3), PLASTIC, .06)                                  # capot moteur
for x in (-.4, .4):
    tube((x, -.82, .3), (x * .95, -1.02, 1.28), .038, POWDER, 12)              # montants
    tube((x * .95, -.98, 1.12), (x * 1.0, -.5, 1.08), .022, CHROME, 12)        # main courante
box(.9, .14, .48, (0, -1.04, 1.36), PLASTIC, .03, (math.radians(-18), 0, 0))  # console
box(.66, .01, .38, (0, -.97, 1.37), SCREEN, 0, (math.radians(-18), 0, 0))      # écran tourné vers le coureur
box(.2, .03, .05, (0, -.9, 1.16), ORANGE, .008)                                  # touche rapide
for x in (-.38, .38): disc((x, 1.08, .12), .05, .05, 'X', PLASTIC, 16)          # embouts du rouleau
STATS.append(export('treadmill'))

# ---------- Vélo elliptique ----------
box(.5, 1.75, .1, (0, .05, .07), POWDER, .025)
box(.42, .5, .62, (0, -.7, .42), PLASTIC, .1)                                   # carter du volant
disc((.22, -.7, .42), .2, .02, 'X', ORANGE, 28)
for x in (-.13, .13):
    tube((x, -.5, .55), (x, .45, .3), .025, POWDER, 10)                         # bras de pédale
    box(.13, .36, .03, (x, .38, .33), RUBBER, .01)                              # pédales
    tube((x * 1.4, -.62, .55), (x * 2.2, -.45, 1.65), .022, CHROME, 12)         # bras mobiles
tube((0, -.75, .7), (0, -.82, 1.35), .04, POWDER, 12)
box(.36, .1, .26, (0, -.82, 1.44), PLASTIC, .025, (math.radians(-22), 0, 0))
box(.28, .01, .18, (0, -.77, 1.45), SCREEN, 0, (math.radians(-22), 0, 0))
STATS.append(export('elliptical'))

# ---------- Rack à squat ----------
W, D, H = 1.25, 1.2, 2.3
for x in (-W / 2, W / 2):
    for y in (-D / 2, D / 2):
        box(.075, .075, H, (x, y, H / 2), POWDER, .006)
        for k in range(30): box(.024, .004, .042, (x, y - .039 if y < 0 else y + .039, .35 + k * .055), DARK)  # perçages
    box(.075, D + .1, .06, (x, 0, .03), POWDER, .006)                           # pieds
    box(.075, D, .075, (x, 0, H - .04), POWDER, .006)
for y in (-D / 2, D / 2): box(W, .075, .075, (0, y, H - .04), POWDER, .006)
tube((-W / 2 - .05, -D / 2 - .1, H + .02), (W / 2 + .05, -D / 2 - .1, H + .02), .016, CHROME)  # barre de traction
box(.36, .006, .09, (0, -D / 2 - .04, H - .04), ORANGE)                           # plaque de marque
for x in (-W / 2, W / 2):
    box(.06, .1, .05, (x, -D / 2 - .07, 1.36), ORANGE, .01)                     # crochets en J
    box(.05, D * .9, .05, (x * .82, 0, .62), POWDER, .008)                      # bras de sécurité
    for z in (.5, .9): tube((x, D / 2, z), (x * 1.0 + (.22 if x > 0 else -.22), D / 2, z), .025, CHROME, 12)  # cornes à disques
# barre chargée posée sur les crochets
tube((-1.1, -D / 2 - .07, 1.42), (1.1, -D / 2 - .07, 1.42), .014, CHROME, 12)
for s in (-1, 1):
    tube((s * .82, -D / 2 - .07, 1.42), (s * 1.1, -D / 2 - .07, 1.42), .025, CHROME, 14)
    plate((s * .86, -D / 2 - .07, 1.42), .225, .055, 'X'); plate((s * .93, -D / 2 - .07, 1.42), .225, .055, 'X')
    for k, z in enumerate((.5, .9)): plate((s * (W / 2 + .14), D / 2, z), .2 - k * .05, .05, 'X')
STATS.append(export('power_rack'))

# ---------- Banc réglable ----------
tube((0, -.62, .2), (0, .62, .2), .035, POWDER, 4)
for y in (-.6, .6): box(.48, .06, .05, (0, y, .03), POWDER, .01)
for y, z in ((-.6, .03), (.6, .03)): tube((0, y, z + .02), (0, y * .97, .2), .03, POWDER, 4)
box(.3, .36, .08, (0, .36, .45), PAD, .025, seg=3)                                # assise
tube((0, .36, .2), (0, .36, .41), .03, POWDER, 4)
box(.28, .82, .08, (0, -.18, .62), PAD, .025, (math.radians(-28), 0, 0), 3)       # dossier incliné
tube((0, -.1, .2), (0, -.38, .55), .03, POWDER, 4)
for k in range(5): box(.06, .03, .02, (0, -.2 - k * .07, .22), ORANGE)          # crémaillère
for x in (-.18, .18): disc((x, -.64, .06), .045, .035, 'X', RUBBER, 16)          # roulettes
tube((-.12, .64, .3), (.12, .64, .3), .018, CHROME, 10)                          # poignée
STATS.append(export('bench'))

# ---------- Rack d'haltères (2 étages, 10 paires) ----------
L = 2.2
for x in (-L / 2 + .04, L / 2 - .04):
    box(.06, .62, .05, (x, 0, .03), POWDER, .01)
    tube((x, .2, .05), (x, .05, .86), .03, POWDER, 4); tube((x, -.2, .05), (x, -.12, .56), .03, POWDER, 4)
for y, z in ((.12, .86), (-.18, .56)):
    for dy in (-.07, .07): tube((-L / 2, y + dy, z), (L / 2, y + dy, z), .022, POWDER, 4)
for i in range(10):
    x = -L / 2 + .16 + i * (L - .32) / 9
    dumbbell((x, .12, .93), .055 + i * .004)
    dumbbell((x, -.18, .64), .075 + i * .004)
STATS.append(export('dumbbell_rack'))

# ---------- Vélo de biking ----------
box(.5, .08, .06, (0, -.48, .03), POWDER, .01); box(.5, .08, .06, (0, .5, .03), POWDER, .01)
tube((0, -.48, .06), (0, .5, .06), .03, POWDER, 6)
tube((0, .3, .06), (0, .05, .62), .045, POWDER, 10)                               # cadre
tube((0, -.35, .06), (0, -.25, .55), .04, POWDER, 10)
tube((0, -.25, .55), (0, .05, .62), .04, POWDER, 10)
disc((0, -.36, .34), .24, .045, 'X', CHROME, 36); disc((0, -.36, .34), .1, .06, 'X', POWDER, 20)   # volant
box(.1, .3, .26, (0, -.18, .42), ORANGE, .03)                                       # carter
tube((0, .12, .55), (0, .2, .98), .03, ALU, 10); box(.15, .27, .06, (0, .2, 1.01), PAD, .025, seg=3)  # selle
tube((0, -.26, .55), (0, -.3, 1.05), .03, ALU, 10)
for x in (-.22, .22): tube((0, -.3, 1.05), (x, -.42, 1.08), .018, POWDER, 10)
tube((-.22, -.42, 1.08), (.22, -.42, 1.08), .018, PAD, 10)
box(.14, .05, .09, (0, -.36, 1.12), PLASTIC, .01); box(.11, .005, .06, (0, -.385, 1.12), SCREEN)
for s in (-1, 1): tube((s * .06, .02, .38), (s * .12, .02 + s * .1, .3), .015, CHROME, 8); box(.1, .05, .02, (s * .15, .02 + s * .1, .3), ORANGE, .005)
STATS.append(export('spin_bike'))

# ---------- Rameur ----------
box(.12, 1.9, .06, (0, .2, .32), ALU, .015)                                        # rail
tube((0, 1.12, .32), (0, 1.15, .02), .025, POWDER, 8); box(.4, .06, .04, (0, 1.15, .02), POWDER, .01)
disc((0, -.82, .38), .3, .24, 'X', POWDER, 36); disc((.125, -.82, .38), .2, .01, 'X', ORANGE, 30)   # volant
box(.5, .06, .05, (0, -.82, .03), POWDER, .01)
for x in (-.12, .12): box(.11, .28, .025, (x, -.5, .25), RUBBER, .008, (math.radians(-50), 0, 0))     # cale-pieds
box(.32, .34, .07, (0, .25, .4), PAD, .025, seg=3)                                  # siège
tube((0, -.95, .55), (0, -.7, 1.0), .018, POWDER, 10)                               # bras du moniteur
box(.24, .04, .18, (0, -.68, 1.04), PLASTIC, .01, (math.radians(-25), 0, 0)); box(.19, .004, .13, (0, -.655, 1.045), SCREEN, 0, (math.radians(-25), 0, 0))
tube((-.25, -.62, .5), (.25, -.62, .5), .016, PAD, 10)                               # poignée
STATS.append(export('rower'))

# ---------- Kettlebell ----------
ball((0, 0, .13), .13, RUBBER, .92); box(.16, .16, .02, (0, 0, .01), RUBBER, .005)
bpy.ops.mesh.primitive_torus_add(major_radius=.085, minor_radius=.017, location=(0, 0, .25), rotation=(math.pi / 2, 0, 0)); keep(bpy.context.object, POWDER)
disc((0, -.118, .13), .045, .01, 'Y', ORANGE, 20)
STATS.append(export('kettlebell'))

# ---------- Sac de frappe (chaînes comprises, suspendu) ----------
disc((0, 0, .72), .19, 1.36, 'Z', RED, 32)
for z in (.06, 1.38): disc((0, 0, z), .193, .1, 'Z', RUBBER, 32)
disc((0, 0, .9), .192, .16, 'Z', WHITE, 32)
for a in range(4):
    ang = a * math.pi / 2 + math.pi / 4; tube((math.cos(ang) * .15, math.sin(ang) * .15, 1.43), (0, 0, 1.95), .007, CHROME, 6)
ring((0, 0, 1.97), .03, .008, 'X', CHROME); tube((0, 0, 1.99), (0, 0, 2.25), .009, CHROME, 6)
STATS.append(export('punching_bag'))

# ---------- Box de saut en contreplaqué ----------
box(.75, .6, .6, (0, 0, .3), WOOD, .02)
for y in (-.301, .301): box(.18, .01, .06, (0, y, .45), DARK, .01)
STATS.append(export('plyo_box'))

# ---------- Traîneau de poussée ----------
for x in (-.32, .32): box(.08, 1.0, .05, (x, 0, .03), POWDER, .01, (0, 0, 0))
box(.72, .5, .03, (0, 0, .07), POWDER, .01)
tube((0, 0, .07), (0, 0, .5), .025, CHROME, 12); plate((0, 0, .13), .225, .05, 'Z'); plate((0, 0, .19), .2, .05, 'Z')
for x in (-.3, .3):
    tube((x, .45, .07), (x, .52, 1.05), .03, ORANGE, 10); tube((x, .52, 1.05), (x, .6, 1.12), .02, CHROME, 10)
    tube((x, .45, .07), (x, .5, .55), .02, POWDER, 8)
STATS.append(export('sled'))

# ---------- Poulie double (vis-à-vis) ----------
for s in (-1, 1):
    x = s * 1.35
    for dx in (-.24, .24): box(.07, .07, 2.3, (x + dx, 0, 1.15), POWDER, .006)
    box(.62, .5, .06, (x, 0, .03), POWDER, .01)
    for k in range(14): box(.4, .14, .04, (x, .1, .1 + k * .045), POWDER if k else ORANGE, .006)   # pile de charges
    for dx in (-.15, .15): tube((x + dx, .1, .06), (x + dx, .1, 1.6), .009, CHROME, 8)
    box(.07, .04, 1.9, (x - s * .24, -.07, 1.15), ALU, .005)                                       # rail de poulie
    disc((x - s * .24, -.11, 1.3), .055, .03, 'Y', PLASTIC, 16)
    tube((x - s * .24, -.13, 1.3), (x - s * .5, -.35, 1.05), .004, DARK, 6)                         # câble
    tube((x - s * .55, -.38, 1.05), (x - s * .45, -.38, 1.05), .014, PAD, 8)                        # poignée
    box(.62, .1, .3, (x, -.05, 2.02), PLASTIC, .02)                                                  # capot haut
box(2.7, .08, .08, (0, 0, 2.3), POWDER, .006)
for x in (-.35, .35): tube((x, -.15, 2.3), (x, -.35, 2.2), .016, CHROME, 10)                         # poignées de traction
box(.9, .02, .16, (0, -.05, 2.3), ORANGE, .005)
STATS.append(export('cable_cross'))

# ---------- Rack à médecine-balls ----------
for x in (-.75, .75):
    tube((x, 0, 0), (x, 0, 1.35), .025, POWDER, 4); box(.06, .45, .04, (x, 0, .02), POWDER, .008)
for k, z in enumerate((.3, .75, 1.2)):
    for dy in (-.1, .1): tube((-.75, dy, z), (.75, dy, z), .018, POWDER, 4)
    for i in range(3):
        r = .17 - k * .02; c = (-.48 + i * .48, 0, z + r * .8); ball(c, r, RUBBER); ring(c, r * .995, .006, 'X', ORANGE)
STATS.append(export('medball_rack'))

# ---------- Porte-disques ----------
box(.55, .55, .05, (0, 0, .025), POWDER, .01); tube((0, 0, .05), (0, 0, 1.4), .04, POWDER, 4)
for k, (z, r) in enumerate(((.3, .225), (.62, .2), (.94, .17), (1.22, .14))):
    for s in (-1, 1):
        tube((0, 0, z), (s * .22, 0, z + .03), .025, CHROME, 12)
        for j in range(3 - k // 2): plate((s * (.07 + j * .05), 0, z + .02), r, .045, 'X')
STATS.append(export('plate_tree'))

print('STATS', STATS)
