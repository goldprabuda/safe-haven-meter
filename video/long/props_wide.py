"""Widescreen (1920x1080) versions of our own 3D scenes for the full-length videos (25 Dec 2026).
Run: python props_wide.py <out dir> [scale %] [samples] [scene ...]     Scenes: hero desk bill stacks0 stacks1 umbrella umbrella_tall clock clock_tall steth silver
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
def tube(pts, rad, m, smooth=True):
    c = bpy.data.curves.new('tube', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = rad; c.bevel_resolution = 8; c.resolution_u = 24; sp = c.splines.new('NURBS' if smooth else 'POLY'); sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts): q.co = (*p, 1)
    if smooth: sp.use_endpoint_u = True; sp.order_u = 4
    c.materials.append(m); o = bpy.data.objects.new('tube', c); bpy.context.collection.objects.link(o); return o
if want('clock') or want('clock_tall'):          # alarm clock at 7:00, when most US data comes out in India
    wide(); room(wall=(.60, .55, .60)); lights(1.0); red = mat('enamel', (.45, .02, .025), 0, .22, Coat_Weight=.8); cream = mat('face', (.93, .88, .76), 0, .5); ink = mat('ink', (.02, .015, .012), 0, .45); br = mat('brass', (.83, .58, .24), 1, .22); R = 2.0
    e = bpy.data.objects.new('clock', None); bpy.context.collection.objects.link(e); P2 = []
    P2.append(add(lathe('case', [(.001, -.75), (R * .86, -.75), (R * .98, -.6), (R, -.2), (R, .12), (R * .985, .24), (R * .93, .28), (R * .90, .22), (R * .90, .06)], 160), red)); P2.append(add(lathe('dial', [(.001, .07), (R * .905, .07)], 160), cream, False))
    for i in range(60):
        a = i * math.pi / 30; big = i % 5 == 0; r = R * (.82 if big else .845); bpy.ops.mesh.primitive_cube_add(size=1, location=(r * math.sin(a), r * math.cos(a), .08), rotation=(0, 0, -a)); o = bpy.context.object; o.scale = (.05 if big else .018, .14 if big else .07, .012); P2.append(add(o, ink, False))
    for h in range(1, 13):
        a = h * math.pi / 6; f = bpy.data.curves.new('n', 'FONT'); f.body = str(h); f.size = .46; f.align_x = 'CENTER'; f.align_y = 'CENTER'; f.extrude = .008; f.materials.append(ink); o = bpy.data.objects.new('n', f); bpy.context.collection.objects.link(o); o.location = (R * .64 * math.sin(a), R * .64 * math.cos(a), .085); P2.append(o)
    for a, L, w, z in ((210 * math.pi / 180, .86, .13, .13), (0, 1.12, .085, .17)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(L * .42 * math.sin(a), L * .42 * math.cos(a), z), rotation=(0, 0, -a)); o = bpy.context.object; o.scale = (w, L * 1.16, .03); P2.append(add(o, ink, False))
    bpy.ops.mesh.primitive_cylinder_add(radius=.12, depth=.1, location=(0, 0, .19)); P2.append(add(bpy.context.object, br))
    for sx in (-1, 1):
        a = sx * .62; o = ball((sx * R * .62, R * .98, -.25), (.62, .62, .40)); o.rotation_euler = (-math.pi / 2, 0, 0); o.rotation_euler = (math.pi / 2, 0, -a); P2.append(add(o, br)); P2.append(tube([(sx * R * .5, R * .75, -.25), (sx * R * .62, R * 1.0, -.25)], .06, br, False)); P2.append(tube([(sx * R * .55, -R * .75, -.25), (sx * R * .78, -R * 1.09, -.25)], .12, br, False))
    P2.append(tube([(-1.0, R * 1.1, -.25), (-.8, R * 1.52, -.25), (.8, R * 1.52, -.25), (1.0, R * 1.1, -.25)], .055, br))
    for o in P2: o.parent = e
    e.rotation_euler = (math.radians(86), 0, math.radians(-10)); e.location = (3.7, .6, R * 1.09 + .12); g = goldmat(); me = coin_mesh(g)
    for x, y in ((.4, -1.2), (1.3, -1.9), (6.6, -.6)): coin(me, (x, y, .05), (0, 0, x), .6)
    wcam((0, -13, 4.2), (0, .3, 2.35), 38, f=(3.7, 0, 2), stop=.6)
    if want('clock'): shoot('clock')
    if want('clock_tall'): e.location.x = .1; s = bpy.context.scene; s.render.resolution_x, s.render.resolution_y = 1080, 1920; cam((0, -15, 5.2), (0, .3, 4.0), 60, (0, -.6, 2)); shoot('clock_tall')
if want('steth'):                                 # a doctor's desk: the Fed reads the economy's test report
    wide(); room(((.03, .022, .018), (.115, .075, .05))); lights(.85); rub = mat('rubber', (.03, .09, .16), 0, .38, Coat_Weight=.3); st = mat('chrome', (.80, .80, .82), 1, .14); blk = mat('tip', (.02, .02, .02), 0, .5); white = mat('dia', (.86, .84, .78), 0, .45)
    tube([(3.1, -1.5, .16), (4.4, -2.5, .16), (6.4, -1.9, .16), (6.5, .2, .16), (4.2, .4, .30), (3.4, 1.4, .22), (4.6, 2.2, .18)], .13, rub)
    for q in ([(4.6, 2.2, .18), (5.0, 2.7, .18), (4.2, 3.4, .18), (3.5, 4.1, .18)], [(4.6, 2.2, .18), (5.3, 2.5, .18), (6.0, 3.3, .18), (6.3, 4.2, .18)]): tube(q, .075, st)
    add(ball((3.45, 4.15, .18), (.13, .17, .13), (0, 0, .7)), blk); add(ball((6.32, 4.28, .18), (.13, .17, .13), (0, 0, -.2)), blk)
    add(lathe('chest', [(.001, .10), (.60, .10), (.68, .14), (.70, .24), (.60, .30), (.34, .34), (.26, .46), (.10, .52), (.001, .52)]), st).location = (2.75, -1.2, 0); add(lathe('ring', [(.52, .312), (.60, .318), (.62, .31)]), white).location = (2.75, -1.2, 0)
    wcam((0, -5.5, 12), (0, .4, 0), 34, f=(0, .6, 0)); shoot('steth')
if want('silver'):                                # stacks of 8 gold and 14 silver coins: a 1 % and a 1.75 % day
    wide(); room(); lights(1.1); g = goldmat(); me = coin_mesh(g); sm = bump(mat('silver', (.88, .89, .92), 1, .20), 60, .05); me2 = coin_mesh(sm); random.seed(5); T = .163
    for m, x, n in ((me, 1.6, 8), (me2, 4.7, 14)):
        for i in range(n): coin(m, (x + random.uniform(-.04, .04), .8 + random.uniform(-.04, .04), .08 + i * T), (0, 0, random.random() * 6))
    for m, x, y in ((me, -.1, -1.0), (me2, 3.2, -1.3), (me2, 6.4, -.7)): coin(m, (x, y, .08), (0, 0, x))
    wcam((0, -12.5, 5.2), (0, .3, 1.75), 38, f=(3.6, .2, .8))
    px('gold', (1.6, .8, 8 * T)); px('silver', (4.7, .8, 14 * T)); shoot('silver')
json.dump(POS, open(os.path.join(P.OUT, 'pos.json'), 'w')) if POS else None
