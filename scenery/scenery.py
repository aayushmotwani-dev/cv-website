"""The two miniature landscapes of the page, by day and by night.

    blender -b --factory-startup -P scenery/scenery.py -- out/folder [--fast]

One unit is 100 pixels of the 1200 pixel wide picture. The camera has no perspective, so the train and the rotors
can be separate pictures that the page moves. Writes valley, train, coast (each also as -night) and rotor as PNG, and rotors.json with
the place of every hub.
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT, FAST = Path(ARGS[0]).resolve(), "--fast" in ARGS
OUT.mkdir(parents=True, exist_ok=True)
TILT = math.radians(13)

# name: day, night, roughness, light it gives off at night
COLOURS = {
    "stone": ("a9ab9c", "7f8c8a", .9, 0), "stone_light": ("c6c4b2", "95a09b", .9, 0), "ballast": ("8d8a80", "545d60", 1, 0), "steel": ("66736d", "8b9a99", .45, 0),
    "hill": ("a9bb96", "41585a", 1, 0), "hill_far": ("d5cfb9", "303f47", 1, 0), "fir1": ("5f8069", "2a4445", .95, 0), "fir2": ("4c6d5a", "223b3d", .95, 0), "fir3": ("7b9a78", "35504d", .95, 0), "leaf": ("c08a4e", "5a5146", .95, 0),
    "bark": ("6b5442", "3c3936", 1, 0), "wall": ("f1e7d3", "8a8f8d", .85, 0), "wall2": ("e2cfae", "7c7f7c", .85, 0), "roof": ("b2573d", "6e4a44", .8, 0), "roof2": ("5d756b", "46595a", .8, 0), "brick": ("b9785c", "6b5552", .9, 0),
    "window": ("4a5a5c", "ffd27a", .3, 2.4), "solar": ("26394f", "1d2c40", .15, 0), "sun": ("f0a071", "ffeab8", .6, 1.5), "cloud": ("fffaf0", "4b5a62", 1, 0), "star": ("ffffff", "ffe3a0", 1, 6),
    "red": ("b8452b", "c0553c", .35, 0), "white": ("fbf4e4", "b9bdb8", .35, 0), "glass": ("22313a", "ffd98f", .1, 1.5), "dark": ("333b3d", "272e31", .6, 0),
    "sea": ("7fb0ac", "27464f", .16, 0), "cliff": ("7d8272", "4a585a", .95, 0), "grass": ("6f9070", "35504c", 1, 0), "sand": ("d9c9a3", "6c706a", 1, 0), "yellow": ("e5b23a", "b0903f", .5, 0), "turbine": ("8ea39b", "c3cbc6", .5, 0), "lamp": ("ffe9b0", "fff0c0", .3, 14),
}
night = False


def linear(c):
    c = int(c, 16) / 255
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4


def rgb(h): return tuple(linear(h[i:i + 2]) for i in (0, 2, 4))


def material(name):
    if name in bpy.data.materials: return bpy.data.materials[name]
    day, dark, rough, glow = COLOURS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    colour = rgb(dark if night else day)
    b.inputs["Base Color"].default_value = (*colour, 1); b.inputs["Roughness"].default_value = rough
    if glow and night or name == "sun":
        b.inputs["Emission Color"].default_value = (*colour, 1); b.inputs["Emission Strength"].default_value = glow if night else .45
    t = m.node_tree
    if name in ("hill", "hill_far", "grass", "stone", "stone_light", "cliff", "sand"):  # a little variation, like painted plaster
        tex = t.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 14 if "stone" in name else 5; tex.inputs["Detail"].default_value = 6
        geo = t.nodes.new("ShaderNodeNewGeometry"); t.links.new(geo.outputs["Position"], tex.inputs["Vector"])
        ramp = t.nodes.new("ShaderNodeValToRGB"); t.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .3, .7
        ramp.color_ramp.elements[0].color = (*[c * .74 for c in colour], 1); ramp.color_ramp.elements[1].color = (*[min(1, c * 1.16) for c in colour], 1)
        t.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        bump = t.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .35; bump.inputs["Distance"].default_value = .02
        fine = t.nodes.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 60; t.links.new(geo.outputs["Position"], fine.inputs["Vector"])
        t.links.new(fine.outputs["Fac"], bump.inputs["Height"]); t.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if name == "sea":
        geo = t.nodes.new("ShaderNodeNewGeometry"); size = t.nodes.new("ShaderNodeVectorMath"); size.operation = "MULTIPLY"; size.inputs[1].default_value = (3, 14, 1)
        tex = t.nodes.new("ShaderNodeTexNoise"); tex.inputs["Detail"].default_value = 3; bump = t.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .5; bump.inputs["Distance"].default_value = .012
        t.links.new(geo.outputs["Position"], size.inputs[0]); t.links.new(size.outputs[0], tex.inputs["Vector"]); t.links.new(tex.outputs["Fac"], bump.inputs["Height"]); t.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def add(mesh, at=(0, 0, 0), turn=0, scale=1, smooth=False):
    o = bpy.data.objects.new(mesh.name, mesh); bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = at, (0, 0, turn), (scale,) * 3
    if smooth: mesh.shade_smooth()
    return o


def solid(name, build, mats):
    bm = bmesh.new(); build(bm); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    for m in mats: mesh.materials.append(material(m))
    return mesh


def paint(bm, index):
    """Gives all faces that are new since the last call this material."""
    done = bm.faces.layers.int.get("done") or bm.faces.layers.int.new("done")
    for f in bm.faces:
        if not f[done]: f.material_index, f[done] = index, 1


def box(bm, size, at, mat=0, bevel=0):
    g = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(at) @ Matrix.Diagonal((*size, 1)))
    if bevel: bmesh.ops.bevel(bm, geom=list({e for v in g["verts"] for e in v.link_edges}), offset=bevel, segments=3, profile=.6, affect="EDGES")
    paint(bm, mat)


def cone(bm, r1, r2, h, at, mat=0, sides=12, axis=None):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation(at) @ (axis or Matrix())); paint(bm, mat)


def bar(bm, a, b, r, mat=0, sides=6):
    a, b = Vector(a), Vector(b); d = b - a
    cone(bm, r, r, d.length, (a + b) / 2, mat, sides, d.to_track_quat("Z", "Y").to_matrix().to_4x4())


def prism(bm, points, y0, y1, mat=0):
    """An outline in x and z, pulled through from y0 to y1."""
    f = bm.faces.new([bm.verts.new((x, y0, z)) for x, z in points])
    top = bmesh.ops.extrude_face_region(bm, geom=[f])["geom"]
    for v in top:
        if isinstance(v, bmesh.types.BMVert): v.co.y = y1
    paint(bm, mat)


def ground(name, mat, x0, x1, y0, y1, height, step=.05):
    nx, ny = round((x1 - x0) / step), max(2, round((y1 - y0) / step))
    v = [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny) for j in range(ny + 1) for i in range(nx + 1)]
    mesh = bpy.data.meshes.new(name); mesh.from_pydata([(x, y, height(x, y)) for x, y in v], [], [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)])
    mesh.materials.append(material(mat)); return add(mesh, smooth=True)


def soft(a, b, x):
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)


def rough(x, y, scale, seed=0): return noise.fractal(Vector((x * scale, y * scale, seed)), 1, 2, 4)


def fir(kind):
    def build(bm):
        cone(bm, .012, .01, .06, (0, 0, .03), 1)
        for i in range(4): cone(bm, .075 - i * .015, .004, .1, (random.uniform(-.003, .003), random.uniform(-.003, .003), .09 + i * .055), 0, 9, Matrix.Rotation(i * .5, 4, "Z"))
    return solid("Fir", build, [kind, "bark"])


def leaf_tree():
    def build(bm):
        cone(bm, .01, .008, .08, (0, 0, .04), 1)
        for a in ((0, 0, .13, .06), (.035, .01, .11, .042), (-.03, -.01, .115, .045)):
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=a[3], matrix=Matrix.Translation(a[:3])); paint(bm, 0)
    return solid("Tree", build, ["leaf", "bark"])


def house(w, d, h, roof, wall="wall", chimney=True):
    def build(bm):
        box(bm, (w, d, h), (0, 0, h / 2))
        r = d * .62; prism_y = [(-w / 2 - .012, h), (w / 2 + .012, h)]
        # a gable roof along x
        a = [bm.verts.new(p) for p in ((prism_y[0][0], -d / 2 - .016, h - .008), (prism_y[1][0], -d / 2 - .016, h - .008), (prism_y[1][0], d / 2 + .016, h - .008), (prism_y[0][0], d / 2 + .016, h - .008), (prism_y[0][0], 0, h + r), (prism_y[1][0], 0, h + r))]
        for q in ((0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (3, 2, 1, 0)): bm.faces.new([a[i] for i in q])
        paint(bm, 1)
        if chimney: box(bm, (.02, .02, .07), (w * .25, d * .15, h + r * .8), 3)
        k = max(2, round(w / .055))
        for i in range(k): box(bm, (.022, .006, .03), (-w / 2 + (i + .5) * w / k, -d / 2 - .001, h * .55), 2)
    return solid("House", build, [wall, roof, "window", "brick"])


def tower(height):
    """Lattice pylon with two cross arms."""
    def build(bm):
        s, r = height / .76, .0052
        P = lambda t: .12 * s * (1 - t) ** 1.25 + .013
        steps = [0, .2, .38, .54, .68, .8, .9, 1]
        for t0, t1 in zip(steps, steps[1:]):
            a, b, z0, z1 = P(t0), P(t1), t0 * height, t1 * height
            for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)): bar(bm, (a * sx, a * sy * .7, z0), (b * sx, b * sy * .7, z1), r)
            for sy in (1, -1): bar(bm, (a, a * sy * .7, z0), (-b, b * sy * .7, z1), r * .7); bar(bm, (-a, a * sy * .7, z0), (b, b * sy * .7, z1), r * .7)
            bar(bm, (-b, -b * .7, z1), (b, -b * .7, z1), r * .7)
        for z, w in ((.74, .19), (.9, .14)):
            z *= height; w *= s
            bar(bm, (-w, 0, z), (w, 0, z), r); bar(bm, (-w, 0, z), (0, 0, z + .05 * s), r * .8); bar(bm, (w, 0, z), (0, 0, z + .05 * s), r * .8)
            for x in (-w, w): cone(bm, .006, .006, .045 * s, (x, 0, z - .022 * s), 1, 8)
    return solid("Pylon", build, ["steel", "white"])


def cable(a, b, sag, r=.0032):
    c = bpy.data.curves.new("Cable", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; s = c.splines.new("POLY"); s.points.add(24)
    for i in range(25):
        t = i / 24; p = Vector(a).lerp(Vector(b), t); s.points[i].co = (p.x, p.y, p.z - sag * 4 * t * (1 - t), 1)
    c.materials.append(material("steel")); bpy.context.collection.objects.link(bpy.data.objects.new("Cable", c))


def ball(mat, r, at, squash=1):
    m = solid(mat, lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=r), [mat]); o = add(m, at, smooth=True); o.scale.z = squash; return o


def sky(y, spots):
    if night:
        for x, z in spots: ball("star", .012, (x, y, z))
    else:
        for x, z, s in ((spots[1][0], spots[1][1] - .02, 1), (spots[4][0], spots[4][1], .8)):
            for dx, dz, r in ((0, 0, .09), (.1, -.02, .07), (-.1, -.025, .065), (.18, -.04, .045)): ball("cloud", r * s, (x + dx * s, y, z + dz * s), .72)


# ------------------------------------------------------------------ the valley with the railway
def deck_z(): return .34


def valley():
    random.seed(4)
    span, top, deep = .48, deck_z(), .44
    def tile(bm):
        arch = [(span / 2 - .045 + 0, -.2)] + [((span / 2 - .045) * math.cos(a), .015 + .235 * math.sin(a)) for a in [math.pi * i / 22 for i in range(23)]] + [(-span / 2 + .045, -.2)]
        prism(bm, [(-span / 2, -.2), (-span / 2, top - .03), (span / 2, top - .03), (span / 2, -.2)] + arch, 0, deep)
        for i in range(13):  # the stones of the arch
            a = math.pi * (i + .5) / 13; m = Matrix.Translation(((span / 2 - .03) * math.cos(a), -.006, .015 + .25 * math.sin(a))) @ Matrix.Rotation(math.pi / 2 - a, 4, "Y") @ Matrix.Diagonal((.042, .02, .032, 1))
            bmesh.ops.create_cube(bm, size=1, matrix=m); paint(bm, 1)
        box(bm, (.075, .05, .3), (span / 2, -.012, .05)); box(bm, (.1, .07, .022), (span / 2, -.012, .2), 1)
        box(bm, (span, deep + .06, .032), (0, deep / 2, top - .016), 1)
        box(bm, (span, deep - .06, .014), (0, deep / 2, top + .006), 2)
        for y in (.12, .31):
            for i in range(8): box(bm, (.022, .115, .01), (-span / 2 + (i + .5) * span / 8, y, top + .016), 3)
            for d in (-.034, .034): box(bm, (span, .007, .012), (0, y + d, top + .026), 4)
        for i in range(4): bar(bm, (-span / 2 + (i + .5) * span / 4, deep, top), (-span / 2 + (i + .5) * span / 4, deep, top + .06), .003, 4)
        for z in (.03, .06): bar(bm, (-span / 2, deep, top + z), (span / 2, deep, top + z), .0025, 4)
    t = solid("Bridge", tile, ["stone", "stone_light", "ballast", "bark", "steel"])
    for i in range(-13, 14): add(t, (i * span, 0, 0))
    mast = solid("Mast", lambda bm: (bar(bm, (0, 0, 0), (0, 0, .4), .006), bar(bm, (0, 0, .37), (0, -.29, .36), .004), bar(bm, (0, 0, .3), (0, -.29, .36), .003)), ["steel"])
    for i in range(-5, 6):
        add(mast, (i * 1.44 + .24, .42, top))
        cable((i * 1.44 + .24, .13, top + .355), (i * 1.44 + 1.68, .13, top + .355), .012, .002)

    def near(x, y):
        rise = soft(.5, 1.25, y); hills = .1 * math.sin(x * 1.05 + .8) + .08 * math.sin(x * 2.3 + 2)
        return -.1 + .42 * rise + soft(1.2, 2.6, y) * (.17 + hills) + .035 * rough(x, y, 1.6) * rise
    def far(x, y): return .05 + soft(2.6, 3.5, y) * (.36 + .2 * math.sin(x * .9 - 1) + .1 * math.sin(x * 2.1 + .5)) + .03 * rough(x, y, 2, 5)
    ground("Hill", "hill", -6.4, 6.4, .5, 2.9, near); ground("Far hills", "hill_far", -6.4, 6.4, 2.6, 3.7, far)

    # power line
    line = [(-4.9, 1.75, .8), (-2.62, 1.55, .78), (-.1, 1.7, .84), (2.55, 1.6, .8), (4.75, 1.7, .86)]
    for x, y, h in line: add(tower(h), (x, y, near(x, y) - .01), .12)
    ends = [(-7.4, 1.8, .8)] + line + [(7.2, 1.7, .8)]
    for (x0, y0, h0), (x1, y1, h1) in zip(ends, ends[1:]):
        for z, w in ((.74, .19), (.9, .14)):
            for side in (-1, 1):
                w0, w1 = w * h0 / .76 * side, w * h1 / .76 * side
                cable((x0 + w0, y0, near(x0, y0) + h0 * z - .045), (x1 + w1, y1, near(x1, y1) + h1 * z - .045), .16)

    blocked = [(x, y, .2) for x, y, h in line]
    def put(mesh, x, y, turn=0, r=.2): add(mesh, (x, y, near(x, y) - .015), turn); blocked.append((x, y, r))
    # village on the left with the church
    church = solid("Church", lambda bm: (box(bm, (.3, .16, .17), (.12, 0, .085)), box(bm, (.12, .12, .34), (-.1, 0, .17)), cone(bm, .098, .001, .3, (-.1, 0, .49), 1, 4, Matrix.Rotation(math.pi / 4, 4, "Z")),
        prism(bm, [(-.04, .165), (.285, .165), (.27, .26), (-.04, .26)], -.012, .012, 1), box(bm, (.33, .1, .1), (.12, 0, .19), 1, .03), [box(bm, (.022, .006, .06), (.03 + i * .06, -.081, .1), 2) for i in range(4)], box(bm, (.03, .006, .05), (-.1, -.061, .27), 2)), ["wall", "roof2", "window"])
    put(church, -1.35, 1.35, .1, .32)
    for x, y, w, h, r, t in ((-3.75, 1.2, .26, .13, "roof", .1), (-3.42, 1.35, .22, .12, "roof2", -.2), (-3.98, 1.45, .2, .11, "roof2", .3), (-1.85, 1.15, .24, .13, "roof", -.1), (-.86, 1.12, .24, .12, "roof", .15), (-1.72, 1.62, .22, .12, "roof2", .1), (-.72, 1.5, .2, .12, "roof2", -.2),
                             (.62, 1.12, .24, .13, "roof2", .1), (.95, 1.28, .26, .13, "roof", -.12), (1.28, 1.1, .2, .12, "roof", .2), (.72, 1.55, .22, .12, "roof", 0), (2.08, 1.18, .26, .13, "roof", -.1)):
        put(house(w, .15, h, r, random.choice(["wall", "wall2"])), x, y, t, .2)
    # factory with saw-tooth roof and two chimneys
    def factory(bm):
        box(bm, (.72, .26, .15), (0, 0, .075))
        for i in range(4): prism(bm, [(-.36 + i * .18, .15), (-.18 + i * .18, .15), (-.36 + i * .18, .24)], -.13, .13, 1); box(bm, (.005, .2, .05), (-.362 + i * .18, 0, .19), 2)
        for i in range(9): box(bm, (.045, .006, .05), (-.31 + i * .078, -.131, .08), 2)
        for x, h in ((.44, .58), (.54, .5)): cone(bm, .034, .024, h, (x, .06, h / 2), 3, 20); cone(bm, .026, .025, .03, (x, .06, h - .05), 4, 20)
        box(bm, (.16, .16, .22), (-.45, .03, .11)); box(bm, (.1, .006, .03), (-.45, -.051, .16), 2)
    put(solid("Factory", factory, ["wall2", "roof2", "window", "brick", "white"]), 3.75, 1.3, .03, .62)
    # solar field on the slope
    panel = solid("Solar", lambda bm: (box(bm, (.3, .1, .006), (0, 0, 0), 0), box(bm, (.31, .11, .004), (0, 0, -.004), 1), [box(bm, (.003, .1, .008), (-.15 + i * .06, 0, 0), 1) for i in range(6)]), ["solar", "white"])
    for row in range(3):
        for i in range(4):
            x, y = 1.62 + i * .34 + row * .05, 1.95 + row * .2
            o = add(panel, (x, y, near(x, y) + .055)); o.rotation_euler = (math.radians(38), 0, 0); blocked.append((x, y, .22))
    # trees
    kinds = [fir("fir1"), fir("fir2"), fir("fir3"), fir("fir1"), fir("fir2")]; round_tree = leaf_tree(); planted = 0
    for _ in range(2600):
        x, y = random.uniform(-6.2, 6.2), random.uniform(.92, 2.75)
        if rough(x, y, .9, 9) < -.05 + (.12 if y < 1.5 else 0) or any((x - a) ** 2 + ((y - b) * .8) ** 2 < r * r for a, b, r in blocked): continue
        leafy = random.random() < .13; add(round_tree if leafy else random.choice(kinds), (x, y, near(x, y) - .01), random.uniform(0, 6), random.uniform(.6, 1.15)); blocked.append((x, y, .075)); planted += 1
    for _ in range(130):
        x, y = random.uniform(-6.2, 6.2), random.uniform(2.85, 3.5); add(random.choice(kinds), (x, y, far(x, y) - .02), 0, random.uniform(.4, .65))
    print("TREES", planted)
    ball("sun", .2, (1.55, 3.75, .5))
    sky(3.9, [(-4.7, .55), (-2.9, .62), (-1.5, .58), (.8, .6), (3.2, .58), (4.6, .62), (2.4, .7)])


def train():
    top = deck_z() + .032; y = .12
    def car(front):
        L, H, W = .62, .15, .115
        def build(bm):
            if front:  # a nose on the right side
                side = [(-L / 2, .03), (-L / 2, H), (L / 2 - .17, H), (L / 2 - .1, H * .93), (L / 2 - .035, H * .66), (L / 2, H * .36), (L / 2 - .006, .035), (L / 2 - .02, .03)]
            else: side = [(-L / 2, .03), (-L / 2, H), (L / 2, H), (L / 2, .03)]
            prism(bm, side, -W / 2, W / 2)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < .09 and abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-6], offset=.017, segments=4, profile=.6, affect="EDGES")
            for f in bm.faces: f.material_index = 0
            end = L / 2 - (.17 if front else .03)
            box(bm, (end + L / 2 - .03, W + .003, .04), ((end - L / 2 + .03) / 2, 0, .1), 2, .004)              # window band
            box(bm, (L - (.05 if front else .012), W + .004, .022), (-(.02 if front else 0), 0, .052), 1, .004)      # red stripe
            for x in (-L / 2 + .07, end - .05): box(bm, (.042, W + .006, .085), (x, 0, .085), 1, .004); box(bm, (.026, W + .008, .035), (x, 0, .1), 2, .003)
            for i in range(6): box(bm, (.006, W + .006, .042), (-L / 2 + .13 + i * (end + L / 2 - .24) / 5, 0, .1), 0)
            if front: box(bm, (.055, W * .8, .042), (L / 2 - .066, 0, .1), 2, .012); [ball_at(bm, (L / 2 - .008, s * .034, .055)) for s in (-1, 1)]
            else: box(bm, (.2, .06, .016), (.05, 0, H + .004), 3, .004)
            box(bm, (L * .84, W * .8, .03), (-.02, 0, .026), 3, .004)
            for x in (-L / 2 + .11, L / 2 - .15):
                box(bm, (.12, W * .9, .02), (x, 0, .02), 3, .004)
                for d in (-.036, .036): cone(bm, .019, .019, W * .98, (x + d, 0, .017), 4, 20, Matrix.Rotation(math.pi / 2, 4, "X"))
        return solid("Car", build, ["white", "red", "glass", "dark", "steel", "lamp"])
    def ball_at(bm, at): bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=.008, matrix=Matrix.Translation(at)); paint(bm, 5)
    head = car(True); add(head, (.645, y, top)); add(head, (-.645, y, top), math.pi); add(car(False), (0, y, top))
    joint = solid("Joint", lambda bm: box(bm, (.04, .09, .1), (0, 0, .085)), ["dark"])
    for x in (-.3225, .3225): add(joint, (x, y, top))
    def arm(bm):
        bar(bm, (-.03, 0, .155), (.04, 0, .24), .0035); bar(bm, (.04, 0, .24), (-.01, 0, .315), .003); bar(bm, (-.01, -.05, .317), (-.01, .05, .317), .0035)
    add(solid("Pantograph", arm, ["dark"]), (.05, y, top))
    deck = add(solid("Shadow", lambda bm: box(bm, (4, .44, .01), (0, .22, deck_z() + .008)), ["ballast"])); deck.is_shadow_catcher = True


# ------------------------------------------------------------------ the coast with the wind farm
TURBINES = [(-4.72, .3, 1.0, 14), (-3.4, 1.9, .56, 10), (-2.45, 1.45, .72, 12), (-1.5, .85, 1.02, 13), (-.68, 2.2, .45, 9), (3.2, 2.0, .52, 10), (4.55, .4, .98, 15), (2.35, 2.35, .4, 11)]  # x, y, size, seconds for a turn


def hub(x, y, s): return Vector((x, y, .98 * s + (.12 if s > .95 else 0)))


def coast():
    random.seed(11)
    ground("Sea", "sea", -6.4, 6.4, -1.2, 2.75, lambda x, y: .006 * rough(x, y, 3), .05)
    def edge(x, y): return .16 * rough(x, y, 1.7, 3)
    def left(x, y): return -.1 + .5 * soft(-3.35, -5.4, x + .3 * y + edge(x, y) * 1.6) + .05 * rough(x, y, 3) - .16 * soft(.5, 1.3, y)
    def right(x, y): return -.1 + .5 * soft(3.0, 5.4, x - .3 * y + edge(x, y) * 1.6) + .05 * rough(x, y, 3) - .16 * soft(.6, 1.4, y)
    def isle(x, y): return -.12 + .27 * max(0, 1 - ((x - 1.3) / .72) ** 2 - ((y - .85) / .36) ** 2) ** .5 + .03 * rough(x, y, 4) if ((x - 1.3) / .72) ** 2 + ((y - .85) / .36) ** 2 < 1 else -.12
    for name, f, x0, x1, y0, y1 in (("Left", left, -6.4, -2.3, -2.4, 1.4), ("Right", right, 2.3, 6.4, -2.4, 1.6), ("Isle", isle, .5, 2.1, .4, 1.3)):
        o = ground(name, "grass", x0, x1, y0, y1, f, .025); o.data.materials.append(material("cliff")); o.data.materials.append(material("sand"))
        for p in o.data.polygons: p.material_index = 2 if p.center.z < .02 else 1 if p.normal.z < .8 else 0
    ground("Far hills", "hill_far", -6.4, 6.4, 2.72, 3.3, lambda x, y: -.05 + soft(2.7, 3.2, y) * (.2 + .14 * math.sin(x * 1.1 + 2) + .07 * math.sin(x * 2.7)))
    ball("sun", .24, (2.12, 3.4, .32))
    # turbines without rotors
    for x, y, s, _ in TURBINES:
        h = hub(x, y, s); foot = left(x, y) if x < -4 else right(x, y) if x > 4 else 0
        def build(bm, h=h, s=s, foot=foot):
            cone(bm, .03 * s, .017 * s, h.z - foot, (0, 0, (h.z + foot) / 2 - .01 * s), 0, 24); box(bm, (.05 * s, .15 * s, .055 * s), (0, .045 * s, h.z + .005 * s), 0, .014 * s)
            if foot == 0: cone(bm, .04 * s, .04 * s, .1, (0, 0, .03), 1, 20); cone(bm, .055 * s, .055 * s, .012, (0, 0, .085), 0, 20)
        add(solid("Turbine", build, ["turbine", "yellow"]), (x, y, 0))
    # lighthouse and house
    z = isle(1.42, .85) - .01
    def light(bm):
        for i in range(5): cone(bm, .083 - i * .009, .075 - i * .009, .1, (0, 0, .05 + i * .1), i % 2, 32)
        cone(bm, .062, .062, .014, (0, 0, .505), 2, 32); cone(bm, .032, .032, .07, (0, 0, .545), 3, 20); cone(bm, .046, .002, .05, (0, 0, .605), 1, 24)
        for i in range(10): a = i * math.pi / 5; bar(bm, (.058 * math.cos(a), .058 * math.sin(a), .51), (.058 * math.cos(a), .058 * math.sin(a), .54), .002, 2)
        for h in (.13, .33): box(bm, (.018, .006, .03), (0, -.078 + h * .07, h), 4)
    add(solid("Lighthouse", light, ["white", "red", "dark", "lamp", "window"]), (1.42, .85, z)); add(house(.22, .14, .11, "roof"), (1.66, .84, isle(1.66, .84) - .015), -.08); add(house(.13, .1, .08, "roof2", chimney=False), (1.18, .8, isle(1.18, .8) - .015), .1)
    # the platform that collects the power of the wind farm
    def platform(bm):
        for x in (-.1, .1):
            for y in (-.06, .06): cone(bm, .012, .012, .26, (x, y, .08), 0, 12)
        for y in (-.06, .06): bar(bm, (-.1, y, .02), (.1, y, .17), .005); bar(bm, (.1, y, .02), (-.1, y, .17), .005)
        box(bm, (.3, .18, .02), (0, 0, .2)); box(bm, (.19, .13, .09), (-.03, 0, .255), 1, .004); box(bm, (.08, .1, .06), (.1, 0, .24), 2, .004); bar(bm, (-.1, 0, .3), (-.1, 0, .42), .004, 0); bar(bm, (.06, 0, .3), (.15, 0, .38), .005, 0)
        for i in range(4): box(bm, (.022, .004, .03), (-.1 + i * .045, -.066, .26), 3)
    add(solid("Platform", platform, ["yellow", "white", "steel", "window"]), (-2.95, .75, 0), .1)
    # boats
    def boat(bm):
        prism(bm, [(-.08, .035), (.09, .035), (.065, 0), (-.065, 0)], -.022, .022, 0); bar(bm, (0, 0, .03), (0, 0, .24), .003, 2)
        bm.faces.new([bm.verts.new(p) for p in ((.006, 0, .05), (.075, .01, .055), (.006, 0, .23))]); bm.faces.new([bm.verts.new(p) for p in ((-.006, 0, .05), (-.07, .01, .06), (-.006, 0, .2))]); paint(bm, 1)
    b = solid("Boat", boat, ["red", "white", "bark"]); add(b, (2.75, .55, 0), .2, 1.1); add(b, (-.35, 1.2, 0), -.2, .7); add(b, (-3.75, 1.35, 0), .3, .6)
    # trees and grass on the land
    kinds = [fir("fir1"), fir("fir2"), fir("fir3")]; bush = leaf_tree()
    for f, x0, x1 in ((left, -6.2, -4.1), (right, 4.1, 6.2)):
        for _ in range(300):
            x, y = random.uniform(x0, x1), random.uniform(-1.6, 1)
            if f(x, y) > .17 and all((x - t[0]) ** 2 + (y - t[1]) ** 2 > .05 for t in TURBINES): add(random.choice(kinds) if random.random() < .8 else bush, (x, y, f(x, y) - .01), 0, random.uniform(.4, .75))
    for _ in range(120):  # rocks at the water
        x = random.choice((random.uniform(-4.6, -2.8), random.uniform(2.9, 4.6), random.uniform(.6, 2))); y = random.uniform(-.2, 1.1); f = left if x < -2 else right if x > 2.3 else isle
        if -.03 < f(x, y) < .05:
            o = ball("cliff", random.uniform(.015, .045), (x, y, .005), .6); o.rotation_euler = (random.random(), random.random(), random.random())
    sky(3.4, [(-5.2, .85), (-3.2, .92), (-1.1, .8), (.9, .95), (2.9, .9), (4.0, .8), (5.4, .92)])


def rotor():
    """One rotor that looks into the camera, with a radius of 0.47."""
    def build(bm):
        for k in range(3):
            n = len(bm.verts); ring = []
            for t, w, d in ((.03, .012, .012), (.07, .016, .012), (.13, .031, .009), (.25, .025, .006), (.36, .017, .004), (.45, .009, .002), (.47, .002, .001)):
                ring.append([bm.verts.new(p) for p in ((-w * .3, 0, t), (0, -d, t), (w, 0, t), (0, d, t))])
            for a, b in zip(ring, ring[1:]):
                for i in range(4): bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
            bm.faces.new(ring[-1]); bm.verts.ensure_lookup_table()
            bmesh.ops.rotate(bm, verts=bm.verts[n:], matrix=Matrix.Rotation(k * 2 * math.pi / 3, 3, "Y"))
        paint(bm, 0)
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=.036); paint(bm, 1)
    add(solid("Rotor", build, ["turbine", "red"]), smooth=True).rotation_euler = (-TILT, 0, 0)


# ------------------------------------------------------------------ light, camera, pictures
def shoot(name, build, width, height, bottom, scale=2):
    """`bottom` is the height above the ground, at y = 0, that touches the lower edge of the picture."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(); sc = bpy.context.scene
    up, view = Vector((0, math.sin(TILT), math.cos(TILT))), Vector((0, math.cos(TILT), -math.sin(TILT)))
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = max(width, height); cam.data.clip_end = 60
    cam.rotation_euler = (math.pi / 2 - TILT, 0, 0); cam.location = up * (bottom * math.cos(TILT) + height / 2) - view * 20
    for energy, colour, turn, size in (((1.5, (.78, .88, 1), (48, 0, -38), 8), (.5, (.9, .92, 1), (62, 0, 55), 30)) if night else ((3.1, (1, .93, .82), (50, 0, -40), 4), (.7, (.8, .9, 1), (55, 0, 60), 40))):
        s = bpy.data.lights.new("Sun", "SUN"); s.energy, s.color, s.angle = energy, colour, math.radians(size); o = bpy.data.objects.new("Sun", s); o.rotation_euler = [math.radians(a) for a in turn]; sc.collection.objects.link(o)
    world = bpy.data.worlds.new("World"); sc.world = world; world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.62, .72, .84, 1) if night else (.86, .91, .95, 1); bg.inputs[1].default_value = .62 if night else .85
    sc.render.engine = "CYCLES"; sc.cycles.samples = 24 if FAST else 220; sc.cycles.use_denoising = True; sc.render.film_transparent = True
    sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x, sc.render.resolution_y = round(width * 100 * scale), round(height * 100 * scale)
    sc.render.filepath = str(OUT / f"{name}{'-night' if night else ''}.png"); bpy.ops.render.render(write_still=True); print("DONE", sc.render.filepath)


COAST = 1.72, -.02
only = [a for a in ARGS[1:] if not a.startswith("--")]
for night in (False, True):
    for name, args in dict(valley=(valley, 12, 1.6, .06), train=(train, 2.1, .5, .3, 3), coast=(coast, 12, COAST[0], COAST[1]), rotor=(rotor, 1, 1, -.5 / math.cos(TILT), 3)).items():
        if (not only or name in only) and not (night and name == "rotor"): shoot(name, *args)
place = []
for x, y, s, seconds in TURBINES:  # the hub sits a little in front of the housing
    h = hub(x, y - .045 * s, s); v = (h.y * math.sin(TILT) + h.z * math.cos(TILT)) - COAST[1] * math.cos(TILT)
    place.append(dict(x=round(600 + x * 100, 1), y=round((COAST[0] - v) * 100, 1), size=s, seconds=seconds))
(OUT / "rotors.json").write_text(json.dumps(place))
