"""Realistic props for the "real" video look: our own 3D scenes, rendered once and kept as images (25 Dec 2026).
Run (needs Python 3.13):  pip install bpy==5.3.1 && python props.py <out dir> [scale %] [samples] [scene ...]
Scenes: hero bill stacks0 stacks1 desk spin. Everything is modelled here: no photos, no real coin design."""
import bpy, bmesh, math, random, sys, os, json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
OUT, SCALE, SAMP, ONLY = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100, int(sys.argv[3]) if len(sys.argv) > 3 else 96, sys.argv[4:]
os.makedirs(OUT, exist_ok=True); POS = {}

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene
    s.render.engine = 'CYCLES'; s.cycles.samples = SAMP; s.cycles.use_denoising = True; s.cycles.max_bounces = 10; s.cycles.transmission_bounces = 10; s.cycles.caustics_refractive = False
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1080, 1920, SCALE
    s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, .93, .84, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .45
    return s
def mat(name, col, metal=0, rough=.5, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k.replace('_', ' ')].default_value = v
    return m
def bump(m, scale, strength, detail=6, dist=.02):
    t = m.node_tree; n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength; b.inputs['Distance'].default_value = dist
    t.links.new(n.outputs[0], b.inputs['Height']); t.links.new(b.outputs[0], t.nodes['Principled BSDF'].inputs['Normal']); return m
def wood(dark, light):
    m = mat('wood', light, 0, .42, Coat_Weight=.25, Coat_Roughness=.25); t = m.node_tree; N = t.nodes; L = t.links; b = N['Principled BSDF']
    c = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (.3, 9, 1)
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 2.2; n.inputs['Detail'].default_value = 9; n.inputs['Distortion'].default_value = .8
    r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .32; r.color_ramp.elements[0].color = (*dark, 1); r.color_ramp.elements[1].position = .7; r.color_ramp.elements[1].color = (*light, 1)
    L.new(c.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], n.inputs['Vector']); L.new(n.outputs[0], r.inputs[0]); L.new(r.outputs[0], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .12; L.new(n.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal']); return m
def add(o, m, smooth=True):
    o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o
def lathe(name, prof, seg=96, ridge=0):
    v, f = [], []; n = len(prof)
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for r, z, *e in prof: rr = r + (ridge if e and i % 2 else 0); v.append((rr * math.cos(a), rr * math.sin(a), z))
    for i in range(seg):
        for j in range(n - 1): a, b = i * n + j, ((i + 1) % seg) * n + j; f.append((a, b, b + 1, a + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0015); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o
def ball(loc, sc, rot=(0, 0, 0), seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=loc, rotation=rot); o = bpy.context.object; o.scale = sc; return o
GOLD = (.95, .60, .16)
def coin_mesh(m):
    """Plain fineness-coin look: raised rim, bead ring and an eight-petal flower. Our own design."""
    R, H = 1, .16; h = H / 2
    prof = [(.001, -h * .72), (.86, -h * .72), (.89, -h), (.965, -h), (1, -h * .8, 1), (1, h * .8, 1), (.965, h), (.89, h), (.86, h * .72), (.001, h * .72)]
    objs = [lathe('coin', prof, 240, -.012)]
    for s in (1, -1):
        for i in range(8): a = i * math.pi / 4; objs.append(ball((.34 * math.cos(a), .34 * math.sin(a), s * h * .66), (.25, .095, .035), (0, 0, a), 20))
        objs.append(ball((0, 0, s * h * .66), (.11, .11, .05), seg=20))
        for i in range(56): a = i * 2 * math.pi / 56; objs.append(ball((.76 * math.cos(a), .76 * math.sin(a), s * h * .72), (.024, .024, .018), seg=8))
    for o in objs: add(o, m)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.object; me = o.data; bpy.data.objects.remove(o); return me
def coin(me, loc, rot=(0, 0, 0), s=1):
    o = bpy.data.objects.new('c', me); bpy.context.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; o.scale = (s, s, s); return o
def goldmat(): return bump(mat('gold', GOLD, 1, .2), 60, .05)
def room(w=((.10, .045, .02), (.36, .19, .09)), wall=(.80, .73, .62)):
    bpy.ops.mesh.primitive_plane_add(size=60); add(bpy.context.object, wood(*w), False)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 14, 0), rotation=(math.pi / 2, 0, 0)); add(bpy.context.object, bump(mat('wall', wall, 0, .9), 3, .15), False)
def light(loc, size, power, col, target=(0, 0, 1)):
    d = bpy.data.lights.new('l', 'AREA'); d.size = size; d.energy = power; d.color = col; o = bpy.data.objects.new('l', d); bpy.context.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def lights(k=1): light((-7, -4, 8), 4, 1500 * k, (1, .86, .68)); light((7, -6, 5), 6, 420 * k, (.80, .89, 1)); light((0, 6, 9), 5, 500 * k, (1, .95, .88))
def cam(loc, target, lens=60, f=None):
    d = bpy.data.cameras.new('c'); d.lens = lens; d.sensor_fit = 'VERTICAL'; d.sensor_height = 36; o = bpy.data.objects.new('c', d); bpy.context.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.camera = o
    if f: d.dof.use_dof = True; d.dof.focus_distance = (Vector(f) - Vector(loc)).length; d.dof.aperture_fstop = .35
    return o
def px(name, p):
    bpy.context.view_layer.update(); s = bpy.context.scene; c = world_to_camera_view(s, s.camera, Vector(p)); POS[name] = [round(c.x * 1080), round((1 - c.y) * 1920)]
def shoot(name, alpha=False):
    s = bpy.context.scene; s.render.film_transparent = alpha; s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
    s.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True); print('done', name, flush=True)
want = lambda n: not ONLY or n in ONLY

if want('hero'):
    reset(); room(); lights(); g = goldmat(); me = coin_mesh(g); random.seed(4)
    for x, y, n in ((-1.45, .9, 9), (1.25, 1.3, 14), (.1, 2.1, 6)):
        for i in range(n): coin(me, (x + random.uniform(-.05, .05), y + random.uniform(-.05, .05), .08 + i * .163), (0, 0, random.random() * 6))
    for x, y in ((-.7, -1.2), (1.35, -1.1), (2.6, .1), (-2.6, -.5)): coin(me, (x, y, .08), (0, 0, random.random() * 6))
    coin(me, (.3, .12, 1.02), (1.12, 0, .12)); cam((0, -12.5, 6.2), (0, .3, 1.55), 62, (0, -.4, .6)); shoot('hero')
if want('bill'):
    reset(); room(); lights(.9)
    tm = mat('tomato', (.62, .025, .012), 0, .16, Coat_Weight=.6, Subsurface_Weight=.1); gr = mat('leaf', (.05, .17, .02), 0, .6)
    for x, y, r, t in ((-1.75, 2.0, .72, .2), (-.45, 2.45, .66, 1.1), (-1.25, 3.3, .7, 2)):
        o = ball((x, y, r * .84), (r, r, r * .84), seg=64)
        for v in o.data.vertices:
            a = math.atan2(v.co.y, v.co.x); q = 1 + .035 * math.cos(5 * a) * (1 - abs(v.co.z)); v.co.x *= q; v.co.y *= q
            if v.co.z > .8: v.co.z -= (v.co.z - .8) * 1.1
        add(o, tm)
        for i in range(5): a = t + i * 1.257; add(ball((x + .17 * r * 1.4 * math.cos(a), y + .17 * r * 1.4 * math.sin(a), r * 1.5), (.27 * r, .06 * r, .03 * r), (0, .25, a), 16), gr)
        bpy.ops.mesh.primitive_cylinder_add(radius=.045 * r, depth=.3 * r, location=(x, y, r * 1.62)); add(bpy.context.object, gr)
    st = mat('steel', (.78, .78, .78), 1, .16)
    add(lathe('tumbler', [(.001, .05), (.50, .05), (.55, .0), (.56, .08), (.70, 1.55), (.78, 1.62), (.775, 1.65), (.72, 1.63), (.66, 1.55), (.53, .12), (.001, .12)]), st).location = (1.45, 2.4, 0)
    add(lathe('coffee', [(.001, 1.32), (.645, 1.32)]), mat('coffee', (.20, .085, .03), 0, .25)).location = (1.45, 2.4, 0)
    cam((0, -9.5, 9.2), (0, .55, .1), 58, (0, .4, .2)); shoot('bill')
if want('desk'):
    reset(); room(((.03, .022, .018), (.115, .075, .05))); lights(.8); g = goldmat(); me = coin_mesh(g)
    for p, r in (((-2.05, 3.0, .08), 1), ((-1.75, 3.15, .243), 2), ((2.2, 2.6, .08), 3)): coin(me, p, (0, 0, r), .9)
    cam((0, -7.5, 11), (0, .5, 0), 58, (0, .6, 0)); shoot('desk')
if want('stacks0') or want('stacks1'):
    reset(); room(); lights(1.1); g = goldmat(); me = coin_mesh(g); random.seed(11); T = .163; X = 1.42; cs = []
    for x, n in ((-X, 43), (X, 39)):
        for i in range(n): cs.append(coin(me, (x + random.uniform(-.035, .035), random.uniform(-.035, .035), .08 + i * T), (0, 0, random.random() * 6)))
    cam((0, -21, 7.2), (0, 0, 4.05), 66)
    for k, x, n in (('left', -X, 43), ('right', X, 39)): px(k + 'Top', (x, 0, n * T)); px(k + 'Base', (x, -1, 0)); px(k + 'Edge', (x + 1, 0, n * T))
    if want('stacks1'): shoot('stacks1')
    for c in cs: c.hide_render = True
    if want('stacks0'): shoot('stacks0')
if want('spin'):
    s = reset(); lights(1.0); s.render.resolution_x = s.render.resolution_y = 640; s.cycles.samples = max(24, SAMP // 3); g = goldmat(); me = coin_mesh(g)
    e = bpy.data.objects.new('e', None); bpy.context.collection.objects.link(e); c = coin(me, (0, 0, 0), (math.pi / 2, 0, 0)); c.parent = e; e.location = (0, 0, 1)
    cam((0, -9, 1.6), (0, 0, 1), 125)
    for i in range(20): e.rotation_euler = (.18, 0, math.pi * i / 20); shoot(f'spin{i:02d}', True)
json.dump(POS, open(os.path.join(OUT, 'pos.json'), 'w')); print(POS)
