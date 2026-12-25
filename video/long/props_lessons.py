"""One 3D object per lesson of "தங்கம் பாடம்" (25 Dec 2026), each as <name>.jpg (1920x1080, object on the right) and <name>_tall.jpg (1080x1920, object below).
Run: python props_lessons.py <out dir> [scale %] [samples] [name ...]       All modelled here: no photos, no brands, no real coin or note design."""
import sys, os, math, random
ARG = sys.argv[:]; sys.argv = [ARG[0], ARG[1], *(ARG[2:4] or ['75', '64']), 'none']
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'real'))
import bpy
from props import *
ONLY = ARG[4:]; sin, cos, pi, rad = math.sin, math.cos, math.pi, math.radians
def done(o, m, smooth=True): return add(o, m, smooth)
def box(loc, size, m, rot=(0, 0, 0), bev=.03):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bev: b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = 3
    return add(o, m, False)
def cyl(r, d, loc, m, rot=(0, 0, 0), r2=None, v=64):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r if r2 is None else r2, depth=d, location=loc, rotation=rot); o = bpy.context.object; b = o.modifiers.new('b', 'BEVEL'); b.width = min(.02, r * .2); b.segments = 2; b.limit_method = 'ANGLE'
    for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    o.data.materials.append(m); return o
def torus(R, r, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=128, minor_segments=24, location=loc, rotation=rot); return add(bpy.context.object, m)
def tube(pts, r, m, smooth=True, cyc=False):
    c = bpy.data.curves.new('t', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = 6; c.resolution_u = 16; c.use_fill_caps = True; sp = c.splines.new('NURBS' if smooth else 'POLY'); sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts): q.co = (*p, 1)
    if smooth: sp.use_endpoint_u = True; sp.order_u = 4
    sp.use_cyclic_u = cyc; c.materials.append(m); o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); return o
def text(s, size, loc, m, rot=(pi / 2, 0, 0), ext=.02):
    f = bpy.data.curves.new('n', 'FONT'); f.body = s; f.size = size; f.align_x = f.align_y = 'CENTER'; f.extrude = ext; f.materials.append(m); o = bpy.data.objects.new('n', f); bpy.context.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o
def prism(pts, y0, y1, m):                      # a flat outline (x, z) pulled from y0 to y1
    n = len(pts); V = [(x, y, z) for y in (y0, y1) for x, z in pts]; F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new('p'); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new('p', me); bpy.context.collection.objects.link(o); b = o.modifiers.new('b', 'BEVEL'); b.width = .025; b.segments = 3; b.limit_method = 'ANGLE'; return add(o, m, False)
def bar(loc, m, rz=0, L=1.5, s=1):              # a gold bar: narrower on top
    a, t, h = .36 * s, .25 * s, .34 * s; L2 = L * s / 2; k = .11 * s
    V = [(-L2, -a, 0), (L2, -a, 0), (L2, a, 0), (-L2, a, 0), (-L2 + k, -t, h), (L2 - k, -t, h), (L2 - k, t, h), (-L2 + k, t, h)]; F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new('bar'); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new('bar', me); bpy.context.collection.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rz); b = o.modifiers.new('b', 'BEVEL'); b.width = .04; b.segments = 4; return add(o, m, False)
def tomato(x, y, z, r, t):
    m = bpy.data.materials.get('tomato') or mat('tomato', (.62, .025, .012), 0, .16, Coat_Weight=.6, Subsurface_Weight=.1); g = bpy.data.materials.get('leaf') or mat('leaf', (.05, .17, .02), 0, .6); o = add(ball((x, y, z + r * .84), (r, r, r * .84), seg=48), m); out = [o]
    for i in range(5): a = t + i * 1.257; out.append(add(ball((x + .24 * r * cos(a), y + .24 * r * sin(a), z + r * 1.66), (.27 * r, .06 * r, .03 * r), (0, .25, a), 12), g))
    return out
def glow(col, k): m = bpy.data.materials.new('glow'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = k; b.inputs['Base Color'].default_value = (*col, 1); return m
steel = lambda: mat('steel', (.72, .73, .75), 1, .22)
brass = lambda: mat('brass', (.83, .58, .24), 1, .22)
silverm = lambda: bump(mat('silver', (.88, .89, .92), 1, .20), 60, .05)

def helmet():
    y = mat('shell', (.93, .52, .02), 0, .22, Coat_Weight=.7); d = mat('dark', (.03, .03, .03), 0, .5); R = 1.75; pr = [(.001, 2.05)] + [(R * sin(t * pi / 28), .35 + 1.7 * cos(t * pi / 28)) for t in range(1, 15)] + [(R * 1.02, .30), (R * 1.24, .20), (R * 1.26, .12), (R * 1.2, .10), (R * .97, .22)]
    P = [add(lathe('dome', pr, 128), y)]; P[0].scale = (1.12, 1.0, 1)
    for k in (-.42, 0, .42): P.append(tube([(1.12 * R * 1.0 * sin(t), k * (1 - .2 * abs(sin(t))), .37 + 1.71 * cos(t) * math.sqrt(max(0, 1 - (k / R) ** 2))) for t in [i * pi / 24 - pi / 2 * .92 for i in range(23)]], .085, y))
    P.append(box((-1.5, -1.0, .12), (1.9, .30, .14), steel(), (0, 0, .5), .06)); P.append(torus(.28, .11, (-2.35, -1.46, .12), steel()))
    for o in P[:4]: o.location.z += .02
    return P, 1.15
def cylinder():
    r = mat('red', (.62, .02, .02), 0, .28, Coat_Weight=.5); s = steel(); b = brass(); H = 2.5; P = [add(lathe('body', [(.001, .22), (1.0, .22), (1.22, .42), (1.28, .8), (1.28, H - .2), (1.22, H + .15), (1.0, H + .42), (.6, H + .58), (.3, H + .62), (.001, H + .62)], 128), r), add(lathe('foot', [(.92, 0), (1.05, 0), (1.05, .4), (.92, .4), (.92, 0)], 96), r)]
    for z in (1.05, H - .45): P.append(torus(1.285, .03, (0, 0, z), r))
    for a in (.5, 1.6, 2.65, 3.7, 4.75, 5.8): P.append(tube([(.62 * cos(a), .62 * sin(a), H + .5), (.72 * cos(a), .72 * sin(a), H + 1.12)], .07, r, False))
    P += [torus(.72, .075, (0, 0, H + 1.15), r), cyl(.16, .5, (0, 0, H + .78), b), cyl(.09, .5, (.2, -.1, H + .86), b, (pi / 2, 0, .8)), cyl(.2, .14, (0, 0, H + 1.06), mat('knob', (.02, .02, .02), 0, .4))]
    for q in ((-1.9, -1.0, 0, .5, .2), (-1.25, -1.75, 0, .46, 1.4), (1.7, -1.1, 0, .48, 2.2)): P += tomato(*q)
    return P, 1.02
def crates():
    w = wood((.30, .15, .05), (.62, .38, .17)); random.seed(3); P = []; on = mat('onion', (.42, .06, .12), 0, .3, Coat_Weight=.4)
    def crate(x, y, z, W=2.0, D=1.4, H=1.05, rz=0, red=True):
        q = []; c, s = cos(rz), sin(rz); at = lambda a, b, h: (x + a * c - b * s, y + a * s + b * c, z + h)
        for a in (-1, 1):
            for b in (-1, 1): q.append(box(at(a * (W / 2 - .07), b * (D / 2 - .07), H / 2), (.12, .12, H), w, (0, 0, rz)))
        for k in range(3):
            h = .16 + k * .36
            for b in (-1, 1): q.append(box(at(0, b * D / 2, h), (W, .06, .24), w, (0, 0, rz)))
            for a in (-1, 1): q.append(box(at(a * W / 2, 0, h), (.06, D, .24), w, (0, 0, rz)))
        q.append(box(at(0, 0, .05), (W, D, .06), w, (0, 0, rz)))
        for i in range(5):
            for j in range(3):
                X, Y = -W / 2 + .3 + i * .35 + random.uniform(-.04, .04), -D / 2 + .32 + j * .38 + random.uniform(-.04, .04); p = at(X, Y, H - .32 + random.uniform(-.03, .06))
                if red: q += tomato(p[0], p[1], p[2], .24, random.random() * 6)
                else: q.append(add(ball((p[0], p[1], p[2] + .2), (.22, .22, .2), seg=24), on)); q.append(cyl(.03, .14, (p[0], p[1], p[2] + .44), on, r2=.01))
        return q
    P += crate(-.95, .3, 0, rz=.06) + crate(1.2, .15, 0, rz=-.05, red=False) + crate(.1, .3, 1.1, rz=-.03); return P, 1.12
def scale3d():
    b = brass(); g = goldmat(); me = coin_mesh(g); grn = mat('note', (.16, .36, .20), 0, .7); band = mat('band', (.85, .78, .6), 0, .6); P = [add(lathe('base', [(.001, .3), (.25, .3), (.34, .22), (.9, .16), (1.0, .08), (1.0, 0), (.001, 0)]), b), add(lathe('col', [(.13, .25), (.10, 1.2), (.17, 1.3), (.17, 1.42), (.10, 1.52), (.09, 3.55), (.16, 3.62), (.001, 3.8)]), b)]
    t = rad(11); L = 1.95; zt = 3.55; P.append(box((0, 0, zt), (2 * L, .12, .16), b, (0, t, 0), .05)); P.append(ball((0, 0, zt), (.2, .2, .2))); add(P[-1], b)
    for s in (-1, 1):
        x, z = s * L * cos(t), zt - s * L * sin(t); pz = z - 1.75
        for a in (.3, 2.4, 4.5): P.append(tube([(x, 0, z), (x + .85 * cos(a), .85 * sin(a), pz + .12)], .018, b, False))
        P.append(add(lathe('pan', [(.001, 0), (.5, .02), (.82, .12), (.92, .2), (.90, .22), (.8, .15), (.5, .05), (.001, .035)]), b)); P[-1].location = (x, 0, pz)
        if s > 0:
            for k in range(5): P.append(box((x + .02 * (k % 2), -.02 * k, pz + .16 + k * .17), (1.0, .56, .15), grn, (0, 0, .15 + .1 * (k % 3)), .01)); P.append(box((x + .02 * (k % 2), -.02 * k, pz + .16 + k * .17), (.16, .58, .155), band, (0, 0, .15 + .1 * (k % 3)), .005))
        else:
            for k in range(4): P.append(coin(me, (x + .03 * (k % 2), 0, pz + .12 + k * .075), (0, 0, k), .46))
    return P, 1.0
def fedb():
    w = bump(mat('marble', (.86, .82, .74), 0, .35), 4, .05); dk = mat('door', (.10, .07, .05), 0, .4); br = brass(); P = [box((0, 0, .1 + k * .18), (4.5 - k * .32, 2.5 - k * .32, .18), w, bev=.02) for k in range(3)]; P.append(box((0, .25, 1.75), (3.3, 1.1, 2.3), w)); P.append(box((0, -.32, 1.45), (.62, .06, 1.6), dk)); P.append(box((0, -.36, 1.45), (.03, .06, 1.6), br, bev=0))
    for i in range(6):
        x = -1.5 + i * .6; c = lathe('c', [(.21, .55), (.21, .62), (.155, .68), (.15, .8), (.125, 2.55), (.15, 2.62), (.20, 2.70), (.20, 2.80), (.001, 2.80)], 40); add(c, w); c.location = (x, -.82, 0); P.append(c)
    P.append(box((0, -.2, 2.98), (3.75, 1.75, .36), w)); P.append(prism([(-2.0, 3.16), (2.0, 3.16), (0, 4.05)], -1.1, .7, w)); P.append(add(ball((0, -1.12, 3.5), (.2, .05, .2)), br)); return P, 1.0
def thermo():
    w = mat('board', (.90, .88, .82), 0, .4); red = mat('merc', (.75, .01, .01), 0, .15, Coat_Weight=.8); ink = mat('ink', (.03, .03, .03), 0, .5); gl = mat('glass', (.85, .90, .95), 0, .05, Transmission_Weight=.7); P = []
    for x, h, n, rz, c in ((-1.05, 1.55, 'CPI', .12, (.04, .20, .42)), (1.05, 2.05, 'PCE', -.10, (.42, .06, .06))):
        e = bpy.data.objects.new('t', None); bpy.context.collection.objects.link(e); q = [box((0, 0, 1.95), (1.45, .16, 3.9), w, bev=.1), box((0, -.03, 3.5), (1.47, .2, .66), mat('cap', c, 0, .4), bev=.05), text(n, .44, (0, -.14, 3.5), w), add(ball((0, -.13, .55), (.24, .16, .24)), red), tube([(0, -.17, .5), (0, -.17, .7 + h)], .085, red, False), tube([(0, -.10, .5), (0, -.10, 3.05)], .11, gl, False), box((0, .45, .12), (1.2, 1.0, .1), w)]
        for k in range(21): q.append(box((.32 if k % 5 else .37, -.09, .9 + k * .1), (.14 if k % 5 else .24, .015, .016 if k % 5 else .028), ink, bev=0))
        for o in q: o.parent = e
        e.location = (x, 0, 0); e.rotation_euler = (rad(-5), 0, rz); P.append(e)
    return P, 1.0
def sprout():
    g = goldmat(); me = coin_mesh(g); lf = mat('green', (.10, .38, .05), 0, .4, Subsurface_Weight=.15); P = []; random.seed(2)
    for j, (x, n) in enumerate(((-1.75, 5), (0, 11), (1.75, 18))):
        for k in range(n): P.append(coin(me, (x + random.uniform(-.02, .02), random.uniform(-.02, .02), .07 + k * .131), (0, 0, random.random() * 6), .8))
        z = n * .131 + .02; h = .45 + j * .18; P.append(tube([(x, 0, z), (x + .04, 0, z + h * .5), (x, 0, z + h)], .035, lf))
        for a, s, up in ((.3, 1, .55), (pi - .3, 1, .55), (1.4, .7, .9), (4.6, .7, .9)): L = (.36 + j * .07) * s; P.append(add(ball((x + L * .8 * cos(a), L * .8 * sin(a), z + h + L * .3), (L, L * .42, .03), (0, -up, a), 24), lf))
    return P, 1.05
def gears():
    P = []
    def gear(x, z, R, n, m, y=0, ph=0):
        pt = []
        for i in range(n):
            for d, r in ((-.27, R * .84), (-.16, R), (.16, R), (.27, R * .84)): a = (i + d) * 2 * pi / n + ph; pt.append((r * cos(a), r * sin(a)))
        o = prism(pt, -.18, .18, m); o.location = (x, y, z); P.append(o); P.append(torus(R * .56, .05, (x, y - .18, z), m, (pi / 2, 0, 0))); P.append(cyl(R * .24, .56, (x, y, z), brass(), (pi / 2, 0, 0))); P.append(cyl(R * .10, .62, (x, y, z), mat('axle', (.03, .03, .03), 0, .4), (pi / 2, 0, 0)))
        for i in range(5): a = i * 2 * pi / 5 + ph; P.append(cyl(R * .11, .38, (x + R * .43 * cos(a), y, z + R * .43 * sin(a)), mat('hole', (.05, .05, .055), 1, .5), (pi / 2, 0, 0)))
    s = bump(mat('st', (.62, .64, .67), 1, .30), 30, .05); c = bump(mat('cu', (.75, .36, .16), 1, .28), 30, .05); d = bump(mat('dk', (.22, .24, .27), 1, .35), 30, .05); gear(-.75, 1.62, 1.6, 18, s); gear(1.62, 2.55, 1.02, 12, c, ph=.13); gear(1.35, .82, .80, 9, d, ph=.2); return P, 1.02
def bell():
    b = brass(); w = mat('wd', (.22, .08, .03), 0, .3, Coat_Weight=.6); P = [add(lathe('bell', [(1.62, .02), (1.70, .06), (1.66, .16), (1.38, .42), (1.20, .9), (1.10, 1.5), (.95, 1.95), (.62, 2.25), (.3, 2.32), (.001, 2.33)], 128), b), add(lathe('in', [(1.55, .03), (1.3, .4), (1.1, .9), (.9, 1.8), (.001, 2.1)], 96), b)]
    for z, r in ((.52, 1.36), (.60, 1.32), (1.75, 1.04)): P.append(torus(r, .03, (0, 0, z), b))
    P.append(add(lathe('h', [(.001, 2.3), (.2, 2.3), (.24, 2.42), (.14, 2.52), (.16, 2.7), (.27, 3.1), (.25, 3.5), (.13, 3.75), (.2, 3.9), (.2, 4.0), (.001, 4.1)]), w)); return P, 1.0
def bags():
    P = []
    for x, y, W, H, c, rz in ((-1.15, .35, 1.7, 2.3, (.42, .03, .06), .12), (1.05, .5, 1.9, 2.8, (.90, .56, .05), -.10), (.05, -.75, 1.35, 1.6, (.03, .30, .32), .03)):
        m = mat('paper', c, 0, .55); D = W * .45; e = bpy.data.objects.new('b', None); bpy.context.collection.objects.link(e); t = .02
        q = [box((0, -D / 2, H / 2), (W, t, H), m, bev=0), box((0, D / 2, H / 2), (W, t, H), m, bev=0), box((-W / 2, 0, H / 2), (t, D, H), m, bev=0), box((W / 2, 0, H / 2), (t, D, H), m, bev=0), box((0, 0, .02), (W, D, .03), m, bev=0), box((0, 0, H * .62), (W - .1, D - .1, .02), mat('in', (.02, .015, .01), 0, .9), bev=0)]; gm = goldmat()
        for s in (-1, 1): q.append(tube([(-W * .22, s * D / 2, H - .12), (-W * .2, s * D / 2, H + .35), (0, s * D / 2, H + .55), (W * .2, s * D / 2, H + .35), (W * .22, s * D / 2, H - .12)], .032, gm))
        f = [add(ball((W * .17 * cos(k * pi / 4), -D / 2 - .012, H * .48 + W * .17 * sin(k * pi / 4)), (W * .12, .012, W * .045), (0, -k * pi / 4, 0), 16), gm) for k in range(8)]
        for o in q + f: o.parent = e
        e.location = (x, y, 0); e.rotation_euler = (0, 0, rz); P.append(e)
    return P, 1.12
def domino():
    iv = mat('ivory', (.88, .82, .68), 0, .25, Coat_Weight=.5); ink = mat('pip', (.02, .02, .02), 0, .4); P = []; H, W, T = 1.75, .92, .26; g = goldmat(); me = coin_mesh(g)
    for k in range(7):
        x = -2.55 + k * .72; a = rad((66, 58, 48, 36, 22, 8, 0)[k]); e = bpy.data.objects.new('d', None); bpy.context.collection.objects.link(e); q = [box((-T / 2, 0, H / 2), (T, W, H), iv, bev=.05), box((-T - .003, 0, H / 2), (.012, W * .8, .02), ink, bev=0)]
        for z0, n in ((H * .75, k % 3 + 1), (H * .25, (k + 1) % 3 + 1)):
            for dy, dz in {1: [(0, 0)], 2: [(-.2, .2), (.2, -.2)], 3: [(-.22, .22), (0, 0), (.22, -.22)]}[n]: q.append(cyl(.075, .02, (-T - .004, dy, z0 + dz), ink, (0, pi / 2, 0)))
        for o in q: o.parent = e
        e.location = (x + T, -.1, .01); e.rotation_euler = (0, a, 0); P.append(e)
    for k in range(13): P.append(coin(me, (3.05, 0, .07 + k * .131), (0, 0, k), .8))
    r = bpy.data.objects.new('r', None); bpy.context.collection.objects.link(r)
    for o in P: o.parent = r
    r.rotation_euler = (0, 0, rad(-24)); r.location = (-.35, .5, 0); return [r], .92
def bangles():
    g = goldmat(); P = []; st = mat('ruby', (.55, .005, .03), 0, .05, Coat_Weight=1); ink = mat('ink', (.03, .02, .01), 0, .5); cd = mat('card', (.90, .87, .78), 0, .5)
    for k in range(5):
        z = .14 + k * .27; P.append(torus(1.35, .125, (.05 * (k % 2), .25, z), g))
        for i in range(36): a = i * 2 * pi / 36 + k * .09; P.append(add(ball((.05 * (k % 2) + 1.47 * cos(a), .25 + 1.47 * sin(a), z), (.05, .05, .05), seg=10), g if i % 6 else st))
    P.append(torus(1.35, .13, (-1.0, 1.5, 1.52), g, (rad(74), 0, .35))); P.append(torus(.42, .075, (1.75, -1.35, .49), g, (rad(82), 0, .3))); P.append(add(ball((1.75, -1.4, 1.03), (.2, .16, .15), seg=8), st))
    e = bpy.data.objects.new('c', None); bpy.context.collection.objects.link(e)
    for o in (box((0, 0, .5), (1.75, .05, 1.0), cd), text('22K · 916', .34, (0, -.03, .52), ink)): o.parent = e
    e.location = (-1.1, -1.55, 0); e.rotation_euler = (rad(-14), 0, .1); P.append(e); return P, 1.15
def container():
    c = bump(mat('box', (.03, .18, .36), 0, .45), 8, .08); fr = mat('frame', (.02, .11, .23), 0, .45); g = goldmat(); s = steel(); P = [box((0, .5, 1.25), (4.1, 1.8, 2.1), c)]
    for k in range(22): P.append(box((-1.95 + k * .186, -.43, 1.25), (.09, .08, 1.95), c, bev=.02))
    for z in (.18, 2.34):
        for y in (-.42, 1.42): P.append(box((0, y, z), (4.25, .16, .16), fr))
    for x in (-2.08, 2.08):
        for y in (-.42, 1.42): P.append(box((x, y, 1.26), (.16, .16, 2.3), fr))
    for y in (.0, .5, 1.0): P.append(cyl(.03, 2.0, (2.15, y, 1.26), s))
    for q in ((-.85, -1.45, 0, .05), (.85, -1.5, 0, -.08), (0, -1.45, .35, .02)): P.append(bar(q[:3], g, q[3], 1.6))
    return P, 1.02
def solar():
    bl = mat('cell', (.008, .03, .12), .3, .12, Coat_Weight=1); s = steel(); P = []; e = bpy.data.objects.new('p', None); bpy.context.collection.objects.link(e); q = [box((0, 0, 0), (3.7, 2.7, .08), bl), *[box((x, 0, .01), (.12, 2.85, .16), s) for x in (-1.88, 1.88)], *[box((0, y, .01), (3.85, .12, .16), s) for y in (-1.4, 1.4)]]
    q += [box((-1.88 + k * .627, 0, .045), (.025, 2.75, .012), s, bev=0) for k in range(1, 6)] + [box((0, -1.4 + k * .7, .045), (3.7, .025, .012), s, bev=0) for k in range(1, 4)] + [box((0, -1.4 + .14 * k, .043), (3.7, .006, .01), s, bev=0) for k in range(1, 20)]
    for o in q: o.parent = e
    e.rotation_euler = (rad(52), 0, 0); e.location = (0, .7, 1.45); P.append(e); P += [tube([(x, 1.5, 2.3), (x, 1.9, .05)], .06, s, False) for x in (-1.5, 1.5)]; sm = silverm(); me = coin_mesh(sm); random.seed(1)
    for x, n in ((-1.35, 7), (-.1, 4), (1.4, 9)):
        for k in range(n): P.append(coin(me, (x + random.uniform(-.02, .02), -1.45, .06 + k * .105), (0, 0, random.random() * 6), .62))
    return P, 1.08
def goldbars():
    g = goldmat(); ink = mat('eng', (.45, .24, .04), 1, .4); P = []
    for lvl, n in enumerate((4, 3, 2, 1)):
        for r in range(2 if lvl < 3 else 1):
            for k in range(n): x, y, z = (k - (n - 1) / 2) * .84, (r - (.5 if lvl < 3 else 0)) * 1.75, lvl * .375; P.append(bar((x, y, z), g, pi / 2, 1.7)); P.append(text('999.9', .17, (x, y - .3, z + .345), ink, (0, 0, 0), .004))
    r = bpy.data.objects.new('r', None); bpy.context.collection.objects.link(r)
    for o in P: o.parent = r
    r.rotation_euler = (0, 0, rad(24)); return [r], 1.5
def lifebuoy():
    red, wh = mat('red', (.68, .03, .02), 0, .4), mat('white', (.88, .86, .82), 0, .45); rp = bump(mat('rope', (.66, .50, .28), 0, .8), 30, .4); o = torus(1.45, .42, (0, 0, 0), wh); o.data.materials.append(red)
    for f in o.data.polygons: a = math.atan2(f.center.y, f.center.x) + pi / 8; f.material_index = 1 if int((a % (2 * pi)) / (pi / 4)) % 2 == 0 else 0
    q = [o]
    for k in range(4): a = k * pi / 2 + pi / 4 - .39; q.append(torus(.44, .05, (1.45 * cos(a), 1.45 * sin(a), 0), rp, (pi / 2, 0, a)))
    for k in range(4): a0 = k * pi / 2 + pi / 4 - .39; q.append(tube([((1.9 + .28 * sin(t * pi / 8)) * cos(a0 + t * pi / 16), (1.9 + .28 * sin(t * pi / 8)) * sin(a0 + t * pi / 16), .1) for t in range(9)], .05, rp))
    e = bpy.data.objects.new('l', None); bpy.context.collection.objects.link(e)
    for p in q: p.parent = e
    e.rotation_euler = (rad(78), 0, rad(14)); e.location = (0, .5, 1.98); return [e], 1.05
def lock():
    pp = mat('sheet', (.86, .83, .75), 0, .7); fl = [mat('f' + str(k), c, 0, .6) for k, c in enumerate(((.55, .38, .16), (.16, .24, .36), (.42, .07, .06)))]; random.seed(8); P = []; b = brass(); s = steel(); ink = mat('ink', (.02, .02, .02), 0, .4)
    for x, y, n in ((-.95, .7, 13), (1.35, .8, 9)):
        z = 0
        for k in range(n): h = random.choice((.14, .2, .26)); a = random.uniform(-.09, .09); P.append(box((x + random.uniform(-.06, .06), y, z + h / 2), (1.9, 1.35, h * .82), pp, (0, 0, a), .01)); P.append(box((x + random.uniform(-.05, .05), y, z + h), (2.0, 1.45, .03), fl[k % 3], (0, 0, a), .01)); z += h + .03
    P += [box((.35, -1.2, .78), (1.7, .62, 1.5), b, bev=.16), tube([(-.15, -1.2, 1.4), (-.15, -1.2, 2.1), (-.1, -1.2, 2.45), (.35, -1.2, 2.65), (.8, -1.2, 2.45), (.85, -1.2, 2.1), (.85, -1.2, 1.4)], .13, s), cyl(.15, .04, (.35, -1.52, .9), ink, (pi / 2, 0, 0)), box((.35, -1.52, .66), (.12, .04, .42), ink)]; return P, 1.05
def phone():
    bk = mat('case', (.02, .02, .025), .2, .2, Coat_Weight=1); scr = glow((.90, .95, .93), .55); gr = glow((.02, .30, .10), .6); g = goldmat(); P = []; e = bpy.data.objects.new('p', None); bpy.context.collection.objects.link(e); ln = [(-.72, -.55), (-.45, -.2), (-.2, -.35), (.08, .15), (.3, .0), (.52, .5), (.74, .8)]
    q = [box((0, 0, 1.75), (1.95, .16, 3.6), bk, bev=.14), box((0, -.085, 1.75), (1.75, .012, 3.35), scr, bev=.004), tube([(x, -.11, 1.9 + z) for x, z in ln], .035, gr, False), box((0, -.095, .62), (1.3, .01, .3), gr, bev=.02), box((-.35, -.095, 3.05), (.8, .01, .12), mat('t', (.25, .28, .3), 0, .5), bev=0)]
    for o in q: o.parent = e
    e.rotation_euler = (rad(-9), 0, .16); e.location = (-.6, .5, .1); P.append(e); P.append(box((-.6, 1.0, .5), (.8, .5, 1.0), bk, bev=.08))
    for q in ((1.2, -.5, 0, .1), (1.95, -.2, 0, .1), (1.55, -.35, .37, .16)): P.append(bar(q[:3], g, pi / 2 + q[3], 1.6))
    return P, 1.14
def spring():
    s = steel(); d = bump(mat('iron', (.12, .12, .13), 1, .45), 20, .1); g = goldmat(); me = coin_mesh(g); n = 6; P = [tube([(1.0 * cos(t / 24 * 2 * pi), 1.0 * sin(t / 24 * 2 * pi), .28 + t / 24 * .27) for t in range(24 * n + 1)], .10, s, False), cyl(1.45, .16, (0, 0, .09), d), cyl(1.35, .16, (0, 0, .28 + n * .27 + .16), d)]; z = .28 + n * .27 + .24
    P += [add(lathe('w', [(.001, 0), (.95, 0), (1.05, .1), (1.05, .95), (.95, 1.08), (.4, 1.12), (.28, 1.25), (.28, 1.42), (.42, 1.55), (.42, 1.68), (.001, 1.75)], 96), d)]; P[-1].location = (0, 0, z); P += [coin(me, p, (0, 0, 1), .62) for p in ((-2.0, -.8, .05), (-1.6, -1.6, .05), (1.95, -1.0, .05))]; return P, 1.08
def barrel():
    c = bump(mat('drum', (.05, .06, .075), .5, .35, Coat_Weight=.3), 10, .06); y = mat('band', (.86, .46, .02), 0, .4); s = steel(); H = 3.1; P = [add(lathe('b', [(.001, .06), (1.18, .06), (1.24, 0), (1.27, .06), (1.2, .14), (1.2, .98), (1.27, 1.04), (1.2, 1.10), (1.2, 2.0), (1.27, 2.06), (1.2, 2.12), (1.2, H - .1), (1.27, H - .03), (1.24, H + .02), (1.18, H - .06), (.001, H - .06)], 128), c), add(lathe('y', [(1.207, 1.25), (1.207, 1.85)], 128), y), cyl(.16, .08, (.55, -.4, H - .02), s), cyl(.09, .08, (-.6, .3, H - .02), s)]
    P.append(add(ball((0, -1.33, 1.55), (.17, .02, .24)), c)); oil = mat('oil', (.006, .005, .004), 0, .03, Coat_Weight=1)
    for x, y0, r in ((-1.3, -1.2, .9), (-1.95, -1.0, .5), (-.6, -1.55, .5)): P.append(add(ball((x, y0, 0), (r, r * .62, .035)), oil))
    return P, 1.08
def lantern():
    red = mat('silk', (.60, .015, .012), 0, .45, Emission_Strength=.0); g = goldmat(); b = brass(); fl = glow((1, .55, .12), 9); P = []; n = 24; V = lathe('l', [(.35, 1.0)] + [(.35 + 1.0 * sin(t * pi / 14), 1.0 + 1.0 * (1 - cos(t * pi / 14)) * .85) for t in range(1, 14)] + [(.35, 2.7)], n * 4); add(V, red)
    for v in V.data.vertices: a = math.atan2(v.co.y, v.co.x); k = 1 - .05 * abs(sin(a * n / 2)); v.co.x *= k; v.co.y *= k
    P += [V, cyl(.42, .18, (0, 0, .95), g), cyl(.42, .18, (0, 0, 2.75), g), tube([(0, 0, 2.8), (0, 0, 3.6)], .03, g, False), tube([(0, 0, 3.6), (-.9, .3, 3.95), (-1.6, .5, 3.6), (-1.75, .55, .1)], .06, mat('stand', (.18, .06, .02), 0, .3)), cyl(.6, .1, (-1.75, .55, .06), mat('stand2', (.18, .06, .02), 0, .3))] + [tube([(.05 * cos(k), .05 * sin(k), .9), (.09 * cos(k), .09 * sin(k), .25)], .02, red, False) for k in range(8)]
    L = add(lathe('kv', [(.001, 0), (.62, 0), (.66, .08), (.45, .22), (.16, .36), (.12, .6), (.2, .72), (.11, .85), (.10, 1.5), (.2, 1.62), (.11, 1.75), (.14, 1.95), (.62, 2.08), (.7, 2.2), (.66, 2.2), (.3, 2.12), (.12, 2.2), (.10, 2.4), (.2, 2.5), (.001, 2.85)], 80), b); L.location = (1.9, -.5, 0); P.append(L)
    for k in range(5): a = k * 2 * pi / 5 - pi / 2; P.append(add(ball((1.9 + .62 * cos(a), -.5 + .62 * sin(a), 2.36), (.055, .055, .15)), fl))
    return P, 1.0
def rock():
    random.seed(4); st = bump(mat('stone', (.13, .12, .115), 0, .85), 6, .6, dist=.08); g = bump(mat('ore', (.95, .58, .13), 1, .28), 14, .3); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.55, location=(0, .3, 1.05)); o = bpy.context.object; from mathutils import noise
    for v in o.data.vertices: d = noise.noise(v.co * .9) * .55 + noise.noise(v.co * 2.6) * .16; v.co *= 1 + d; v.co.z *= .85
    add(o, st, False); P = [o]; bpy.context.view_layer.update(); vs = [o.matrix_world @ v.co for v in o.data.vertices]; front = [v for v in vs if v.y < -.2 and v.z > .3]
    for k in range(26): v = random.choice(front); r = random.uniform(.07, .20); P.append(add(ball(v, (r, r * .8, r * .7), (k, k * 2, 0), 12), g))
    for x, y, r in ((-1.9, -1.1, .22), (-1.4, -1.6, .15), (1.7, -1.3, .26), (1.15, -1.75, .13)): P.append(add(ball((x, y, r * .6), (r, r * .8, r * .7), (0, 0, x), 10), g))
    e = bpy.data.objects.new('pk', None); bpy.context.collection.objects.link(e); w = wood((.25, .11, .04), (.55, .30, .12)); q = [cyl(.085, 3.7, (0, 0, 1.85), w), tube([(-1.25, 0, 3.15), (-.6, 0, 3.55), (0, 0, 3.66), (.6, 0, 3.55), (1.25, 0, 3.15)], .13, steel())]
    for p in q: p.parent = e
    e.location = (2.15, -.35, .02); e.rotation_euler = (rad(-12), rad(-17), .25); P.append(e); return P, 1.0
def diya():
    clay = bump(mat('clay', (.45, .15, .06), 0, .75), 20, .15); fl = glow((1, .55, .12), 14); g = goldmat(); org = mat('mari', (.95, .30, .01), 0, .6, Subsurface_Weight=.2); yel = mat('mari2', (.95, .55, .02), 0, .6, Subsurface_Weight=.2); oil = mat('oil', (.65, .38, .05), 0, .05, Coat_Weight=1); P = []; random.seed(6)
    for x, y, s in ((0, -.9, 1.0), (-1.75, -.1, .8), (1.75, -.1, .8)):
        o = add(lathe('d', [(.001, 0), (.42, 0), (.55, .1), (.82, .38), (.9, .56), (.84, .58), (.7, .4), (.4, .2), (.001, .17)], 80), clay); o.scale = (s, s, s); o.location = (x, y, 0); P.append(o); q = add(lathe('o', [(.001, .44), (.72, .44)], 60), oil); q.scale = (s, s, s); q.location = (x, y, 0); P.append(q)
        for v in o.data.vertices:
            if v.co.y < -.4: v.co.y *= 1 + .22 * max(0, 1 - abs(v.co.x) / .35)
        P.append(tube([(x, y - .55 * s, .45 * s), (x, y - .98 * s, .66 * s)], .04 * s, mat('wick', (.8, .75, .6), 0, .8), False)); f = lathe('f', [(.001, 0), (.10, .10), (.13, .24), (.09, .44), (.03, .64), (.001, .74)], 24); add(f, fl); f.scale = (s, s, s); f.location = (x, y - 1.0 * s, .64 * s); P.append(f)
    for x, y, z, r, m in ((-1.0, 1.0, .5, .62, org), (.35, 1.2, .55, .68, yel), (1.6, 1.15, .5, .6, org), (-.4, 1.0, 1.35, .55, yel), (.95, 1.1, 1.4, .52, org)):
        P.append(add(ball((x, y, z), (r * .8, r * .8, r * .7), seg=20), m))
        for k in range(110): t = math.acos(1 - 2 * (k + .5) / 110); a = k * 2.39996; n = Vector((sin(t) * cos(a), sin(t) * sin(a), cos(t))); p = add(ball(Vector((x, y, z)) + n * r * .82, (r * .2, r * .2, r * .055), seg=8), m); p.rotation_euler = (n * -1 + Vector((random.uniform(-.7, .7), random.uniform(-.7, .7), .6))).to_track_quat('Z', 'Y').to_euler(); P.append(p)
    P.append(torus(.8, .085, (-2.0, 1.4, .1), g)); P.append(torus(.8, .085, (-1.95, 1.4, .28), g)); return P, 1.18

WALL = dict(helmet=(.42, .55, .66), cylinder=(.80, .70, .52), crates=(.55, .66, .52), scale3d=(.52, .44, .58), fedb=(.38, .50, .62), thermo=(.62, .72, .70), sprout=(.86, .74, .54), gears=(.46, .50, .56), bell=(.60, .42, .40), bags=(.84, .68, .62), domino=(.36, .52, .50), bangles=(.44, .10, .14),
            container=(.62, .74, .82), solar=(.50, .68, .84), goldbars=(.20, .24, .32), lifebuoy=(.34, .52, .62), lock=(.52, .50, .44), phone=(.46, .56, .48), spring=(.66, .56, .44), barrel=(.72, .52, .36), lantern=(.52, .20, .16), rock=(.40, .36, .33), diya=(.42, .14, .24))
NUDGE = dict(helmet=(-.15, .88), domino=(-.75, .92), goldbars=(-.55, .92), phone=(-.45, .95), lantern=(-.4, 1), bangles=(-.2, .97), crates=(-.1, 1.12), scale3d=(-.1, 1.08), spring=(.1, .97))
DIM = {'goldbars': 1.25, 'bangles': 1.15, 'diya': .75, 'lantern': .85}
if __name__ == '__main__':
    for n in ONLY or WALL:
        s = reset(); s.render.resolution_x, s.render.resolution_y = 1920, 1080; room(wall=WALL[n]); lights(DIM.get(n, 1)); parts, k = globals()[n](); dx, z = NUDGE.get(n, (0, 1)); k *= z; e = bpy.data.objects.new('all', None); bpy.context.collection.objects.link(e)
        for o in parts:
            if o.parent is None: o.parent = e
        e.scale = (k, k, k); e.rotation_euler = (0, 0, rad(-9)); e.location = (3.55 + dx, .5, 0); g = goldmat()
        o = cam((0, -13, 4.2), (0, .3, 2.35), 38, (3.55, -.4, 1.6)); d = o.data; d.sensor_fit = 'HORIZONTAL'; d.sensor_width = 36; d.dof.aperture_fstop = .6; shoot(n)
        e.location.x = .05 + dx * .4; e.scale = [k * (.9 if n in ('domino', 'lantern', 'bangles', 'scale3d', 'goldbars', 'phone') else 1)] * 3; s.render.resolution_x, s.render.resolution_y = 1080, 1920; cam((0, -15, 5.2), (0, .3, 4.0), 60, (0, -.6, 1.6)); shoot(n + '_tall')
