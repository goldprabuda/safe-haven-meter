"""Widescreen (1920x1080) versions of our own 3D scenes for the full-length videos (25 Dec 2026).
Run: python props_wide.py <out dir> [scale %] [samples] [scene ...]     Scenes: hero desk bill stacks0 stacks1 umbrella umbrella_tall
The left half stays quiet on purpose: titles and cards sit there."""
import sys, os, math, random, json
ARG = sys.argv[:]; sys.argv = [ARG[0], ARG[1], *(ARG[2:4] or ['100', '96']), 'none']
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'real'))
import bpy
from mathutils import Vector
from props import *            # helpers only: 'none' makes no portrait scene
import props as P
ONLY = ARG[4:]; want = lambda n: not ONLY or n in ONLY; POS = {}
def wide():
    s = reset(); s.render.resolution_x, s.render.resolution_y = 1920, 1080; return s
def wcam(loc, target, lens, sx=0, sy=0, f=None, stop=.35):
    o = cam(loc, target, lens, f); d = o.data; d.sensor_fit = 'HORIZONTAL'; d.sensor_width = 36; d.shift_x = sx; d.shift_y = sy
    if f: d.dof.aperture_fstop = stop
    return o
def px(name, p):
    from bpy_extras.object_utils import world_to_camera_view as w
    bpy.context.view_layer.update(); s = bpy.context.scene; c = w(s, s.camera, Vector(p)); POS[name] = [round(c.x * 1920), round((1 - c.y) * 1080)]

if want('hero'):
    wide(); room(); lights(); g = goldmat(); me = coin_mesh(g); random.seed(4)
    for x, y, n in ((1.9, .9, 9), (4.6, 1.3, 14), (3.4, 2.1, 6), (6.6, 2.4, 10)):
        for i in range(n): coin(me, (x + random.uniform(-.05, .05), y + random.uniform(-.05, .05), .08 + i * .163), (0, 0, random.random() * 6))
    for x, y in ((2.5, -1.2), (4.7, -1.1), (6.2, .1), (.3, -.3), (-3.4, -1.7), (-1.6, 1.4)): coin(me, (x, y, .08), (0, 0, random.random() * 6))
    coin(me, (3.6, .12, 1.02), (1.12, 0, .12)); wcam((0, -12.5, 5.2), (0, .3, 1.75), 38, f=(3.6, -.4, .6)); shoot('hero')
if want('desk'):
    wide(); room(((.03, .022, .018), (.115, .075, .05))); lights(.8); g = goldmat(); me = coin_mesh(g)
    for p, r in (((-5.4, -2.7, .08), 1), ((-5.0, -2.95, .243), 2), ((5.5, -2.8, .08), 3), ((7.1, 3.3, .08), 4)): coin(me, p, (0, 0, r), .9)
    wcam((0, -5.5, 12), (0, .4, 0), 34, f=(0, .6, 0)); shoot('desk')
if want('bill'):
    wide(); room(); lights(.9)
    tm = mat('tomato', (.62, .025, .012), 0, .16, Coat_Weight=.6, Subsurface_Weight=.1); gr = mat('leaf', (.05, .17, .02), 0, .6)
    for x, y, r, t in ((-4.6, .2, .72, .2), (-3.3, .75, .66, 1.1), (-4.2, 1.7, .7, 2)):
        o = ball((x, y, r * .84), (r, r, r * .84), seg=64)
        for v in o.data.vertices:
            a = math.atan2(v.co.y, v.co.x); q = 1 + .035 * math.cos(5 * a) * (1 - abs(v.co.z)); v.co.x *= q; v.co.y *= q
            if v.co.z > .8: v.co.z -= (v.co.z - .8) * 1.1
        add(o, tm)
        for i in range(5): a = t + i * 1.257; add(ball((x + .238 * r * math.cos(a), y + .238 * r * math.sin(a), r * 1.5), (.27 * r, .06 * r, .03 * r), (0, .25, a), 16), gr)
        bpy.ops.mesh.primitive_cylinder_add(radius=.045 * r, depth=.3 * r, location=(x, y, r * 1.62)); add(bpy.context.object, gr)
    st = mat('steel', (.78, .78, .78), 1, .16)
    add(lathe('tumbler', [(.001, .05), (.50, .05), (.55, .0), (.56, .08), (.70, 1.55), (.78, 1.62), (.775, 1.65), (.72, 1.63), (.66, 1.55), (.53, .12), (.001, .12)]), st).location = (-1.9, 1.7, 0)
    add(lathe('coffee', [(.001, 1.32), (.645, 1.32)]), mat('coffee', (.20, .085, .03), 0, .25)).location = (-1.9, 1.7, 0)
    wcam((0, -9.5, 8.2), (0, .55, .35), 38, f=(-3.5, .4, .3)); shoot('bill')
if want('stacks0') or want('stacks1'):
    wide(); room(); lights(1.1); g = goldmat(); me = coin_mesh(g); random.seed(11); T = .163; X = 4.4; D = 1.9; cs = []
    for x, n in ((X - D, 43), (X + D, 39)):
        for i in range(n): cs.append(coin(me, (x + random.uniform(-.035, .035), random.uniform(-.035, .035), .08 + i * T), (0, 0, random.random() * 6)))
    wcam((0, -21, 7.2), (0, 0, 4.1), 42)
    for k, x, n in (('left', X - D, 43), ('right', X + D, 39)): px(k + 'Top', (x, 0, n * T)); px(k + 'Base', (x, -1, 0)); px(k + 'Edge', (x + 1, 0, n * T))
    if want('stacks1'): shoot('stacks1')
    for c in cs: c.hide_render = True
    if want('stacks0'): shoot('stacks0')
if want('umbrella') or want('umbrella_tall'):
    wide(); room(wall=(.55, .60, .66)); lights(1.0); N = 8; R = 2.5; H = 1.25; V, F = [], []; rings, per = 14, 12; S = N * per     # canopy: panels sag between the ribs, scalloped edge
    for j in range(rings + 1):
        u = j / rings
        for i in range(S):
            a = 2 * math.pi * i / S; k = abs(math.sin(a * N / 2)); r = R * u * (1 - .10 * k * u); V.append((r * math.cos(a), r * math.sin(a), H * math.cos(u * math.pi / 2 * .98) - .10 * k * u * (1 - u) * 2 + .10 * k * u ** 6))
    for j in range(rings):
        for i in range(S): F.append((j * S + i, j * S + (i + 1) % S, (j + 1) * S + (i + 1) % S, (j + 1) * S + i))
    m = bpy.data.meshes.new('canopy'); m.from_pydata(V, [], F); m.update(); o = bpy.data.objects.new('canopy', m); bpy.context.collection.objects.link(o)
    red, cream = mat('red', (.50, .018, .022), 0, .55), mat('cream', (.86, .72, .46), 0, .6); m.materials.append(red); m.materials.append(cream)
    for f in m.polygons: f.use_smooth = True; f.material_index = ((f.index % S) // per) % 2
    so = o.modifiers.new('s', 'SOLIDIFY'); so.thickness = .02; parts = [o]
    st = mat('steel', (.7, .7, .7), 1, .25); wd = mat('handle', (.20, .075, .03), 0, .35, Coat_Weight=.5)
    bpy.ops.mesh.primitive_cylinder_add(radius=.045, depth=3.9, location=(0, 0, -.55)); parts.append(add(bpy.context.object, st))
    bpy.ops.mesh.primitive_cone_add(radius1=.07, radius2=.02, depth=.35, location=(0, 0, H + .14)); parts.append(add(bpy.context.object, st))
    c = bpy.data.curves.new('hook', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = .10; c.bevel_resolution = 6; sp = c.splines.new('POLY'); pts = [(0, 0, -2.1), (0, 0, -2.7)] + [(.35 - .35 * math.cos(t * math.pi / 12), 0, -2.7 - .35 * math.sin(t * math.pi / 12)) for t in range(1, 13)]; sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts): q.co = (*p, 1)
    ho = bpy.data.objects.new('hook', c); bpy.context.collection.objects.link(ho); c.materials.append(wd); parts.append(ho)
    e = bpy.data.objects.new('e', None); bpy.context.collection.objects.link(e)
    for p in parts: p.parent = e
    e.rotation_euler = (math.radians(62), 0, math.radians(-38)); bpy.context.view_layer.update()
    low = min((e.matrix_world @ Vector(v)).z for v in V); e.location = (2.9, .6, -low + .01); g = goldmat(); me = coin_mesh(g)
    for x, y in ((-.4, -1.3), (.4, -1.9)): coin(me, (x, y, .05), (0, 0, x), .6)
    wcam((0, -12, 4.6), (0, .3, 1.95), 38, f=(2.6, -1, 1.5), stop=.6)
    if want('umbrella'): shoot('umbrella')
    if want('umbrella_tall'):          # 1080x1920 for the Instagram cut: umbrella in the lower half, quiet wall above
        e.location.x = .25; s = bpy.context.scene; s.render.resolution_x, s.render.resolution_y = 1080, 1920; cam((0, -15, 5.6), (0, .3, 3.55), 62, (0, -1, 1.5)); shoot('umbrella_tall')
json.dump(POS, open(os.path.join(P.OUT, 'pos.json'), 'w')) if POS else None
