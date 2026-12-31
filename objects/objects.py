"""The five objects next to the section titles. Each one comes from my own work.

    blender -b --factory-startup -P objects/objects.py -- out/folder [name] [--fast]

controller: the star-delta starter from my Bachelor's    headset: Take One, my film studio for the headset
crane: the gantry crane from our team project            scope: the curve of my summing amplifier from the lab
tower: signal tower and console of the Lichttest station

One unit is 100 mm, the front looks towards -y. Every object is drawn 24 times while it turns; the crane drives, the
board claps, the curve runs and the tower goes from red to green. pack.py puts the pictures together. The devices
follow photos of real products, without their names and logos.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
FAST = "--fast" in ARGS
ARGS = [a for a in ARGS if a != "--fast"]
OUT, ONLY = Path(ARGS[0]).resolve(), ARGS[1:]
FRAMES, SIZE = 24, 400

# colour, roughness, metal, grain of the surface (size, depth), clear coat
LOOKS = {
    "cream": ("e9e4d8", .42, 0, (90, .05), 0), "white": ("b9b7b0", .3, 0, (120, .02), .3), "grey": ("a5a9a6", .45, 0, (90, .05), 0), "graphite": ("2f3436", .42, 0, (110, .06), 0), "black": ("151718", .35, 0, (110, .05), 0),
    "glass": ("0a0d0f", .06, 0, None, 1), "foam": ("26292a", .95, 0, (60, .3), 0), "strap": ("4a504f", .85, 0, (45, .25), 0), "rubber": ("1a1b1c", .62, 0, (80, .08), 0),
    "accent": ("a93c27", .38, 0, (90, .05), .15), "case": ("66717c", .48, 0, (130, .09), 0), "case_dark": ("4d5761", .5, 0, (130, .09), 0), "cloth": ("b4b1a7", .9, 0, (55, .5), 0), "shell": ("c9c7c0", .36, 0, (160, .02), 0), "holster": ("eda90c", .42, 0, (110, .06), 0), "front": ("3a4147", .5, 0, (150, .1), 0), "light": ("a4a9a9", .4, 0, (100, .05), 0), "cable": ("e0762a", .5, 0, (60, .05), 0),
    "red": ("bd231c", .34, 0, (100, .05), .2), "green": ("71807a", .4, 0, (70, .04), .25), "green_dark": ("5a6862", .42, 0, (70, .03), .4), "yellow": ("e3ab2a", .4, 0, None, 0), "blue": ("2f62a0", .4, 0, None, 0), "brown": ("7a4326", .4, 0, None, 0),
    "porcelain": ("6e2f22", .12, 0, None, 1), "steel": ("c4c8ca", .25, 1, (200, .02), 0), "zinc": ("b9bec0", .38, 1, (40, .03), 0), "brass": ("d0a452", .24, 1, None, 0), "copper": ("cd8258", .26, 1, None, 0),
    "alu": ("aab0b3", .36, .85, (150, .03), 0), "pcb": ("1f7a4a", .4, 0, None, .3), "trace": ("ffe14a", .4, 0, None, 0), "line": ("5d6a6c", .6, 0, None, 0), "sky": ("7ec8ee", .4, 0, None, 0), "tan": ("cfcabd", .42, 0, (120, .04), 0), "orange": ("e58a2e", .4, 0, None, .2),
    "lamp_led": ("fff3cf", .3, 0, None, .3), "wood": ("b98a56", .6, 0, (18, .15), 0), "wood_dark": ("8e6238", .6, 0, (18, .15), 0),
    "lamp_red": ("d1261c", .12, 0, None, 1), "lamp_yellow": ("f0b323", .12, 0, None, 1), "lamp_green": ("23a35a", .12, 0, None, 1),
    "lcd": ("bccab0", .25, 0, None, .6), "lcd_ink": ("1d2820", .5, 0, None, 0), "print": ("f4f1e8", .6, 0, None, 0), "ink": ("33393a", .6, 0, None, 0), "led": ("57e693", .3, 0, None, 0), "led_amber": ("ffb347", .3, 0, None, 0), "led_off": ("3c4742", .25, 0, None, .5), "hole": ("060707", .9, 0, None, 0),
}


def linear(h):
    c = int(h, 16) / 255
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    colour, rough, metal, grain, coat = LOOKS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    b = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    rgb = (*(linear(colour[i:i + 2]) for i in (0, 2, 4)), 1)
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Coat Weight"].default_value = rgb, rough, metal, coat
    if name in ("led", "led_amber", "trace", "sky"):
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = rgb, 2.2
    if grain:
        place, noise, bump = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeTexNoise"), tree.nodes.new("ShaderNodeBump")
        noise.inputs["Scale"].default_value, bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = grain[0], grain[1], .02
        for a, i, c, o in ((place, "Object", noise, "Vector"), (noise, "Fac", bump, "Height"), (bump, "Normal", b, "Normal")):
            tree.links.new(a.outputs[i], c.inputs[o])
    return m


table = None                                       # everything hangs on it and turns with it


def put(name, data, mat, matrix=Matrix(), smooth=True):
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    o.matrix_world, o.parent = matrix, table
    data.materials.append(material(mat))
    if smooth and hasattr(data, "polygons"):
        data.shade_smooth()
        o.modifiers.new("n", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def from_bm(bm, mat, matrix=Matrix()):
    mesh = bpy.data.meshes.new(mat)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    return put(mat, mesh, mat, matrix)


def box(mat, size, at, r=.03, turn=Matrix(), only=None):
    """only: round just the edges along this axis, as on a plate"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if r:
        edges = [e for e in bm.edges if only is None or abs((e.verts[0].co - e.verts[1].co).normalized()[only]) > .9]
        bmesh.ops.bevel(bm, geom=edges, offset=min(r, min(s for i, s in enumerate(size) if i != only) * .49), segments=5 if r < .1 else 14, profile=.5, affect="EDGES")
    if only is not None:
        rim = [e for e in bm.edges if len(e.link_faces) == 2 and any(len(f.verts) > 4 for f in e.link_faces)]
        bmesh.ops.bevel(bm, geom=rim, offset=min(.012, size[only] * .3), segments=3, profile=.5, affect="EDGES")
    return from_bm(bm, mat, Matrix.Translation(at) @ turn)


def pull(mat, outline, x0, x1, e=.012):
    """A profile in y and z, pulled along x"""
    bm = bmesh.new()
    ends = [[bm.verts.new((x, y, z)) for y, z in outline] for x in (x0, x1)]
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((ends[0][i], ends[0][j], ends[1][j], ends[1][i]))
    rims = [bm.faces.new(v) for v in ends]
    bmesh.ops.bevel(bm, geom=[k for f in rims for k in f.edges], offset=e, segments=3, profile=.5, affect="EDGES")
    return from_bm(bm, mat)


def dome(mat, line, a, b, at, power=2.7, sides=160):
    """Rings with the shape of a rounded rectangle; line holds (size 0..1, depth)"""
    bm = bmesh.new()
    unit = [(math.copysign(abs(math.cos(t)) ** (2 / power), math.cos(t)), math.copysign(abs(math.sin(t)) ** (2 / power), math.sin(t))) for t in (2 * math.pi * i / sides for i in range(sides))]
    rings = [[bm.verts.new((a * k * u, y, b * k * v)) for u, v in unit] for k, y in line]
    for p, q in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((p[i], p[(i + 1) % sides], q[(i + 1) % sides], q[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return from_bm(bm, mat, Matrix.Translation(at))


AXIS = {"z": Matrix(), "y": Matrix.Rotation(math.pi / 2, 4, "X"), "x": Matrix.Rotation(math.pi / 2, 4, "Y")}


def lathe(mat, line, at=(0, 0, 0), axis="z", sides=72, turn=Matrix(), ribs=0, deep=0):
    """Turns a line of (radius, height) around the axis; ribs make a grip. With axis y the height goes to the front."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * k * math.cos(a), r * k * math.sin(a), h)) for a in (2 * math.pi * i / sides for i in range(sides)) for k in [1 - deep * (math.cos(a * ribs) > .3) if ribs else 1]] for r, h in line]
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return from_bm(bm, mat, Matrix.Translation(at) @ turn @ AXIS[axis])


def cyl(mat, r, h, at, axis="z", e=.012, sides=48, turn=Matrix()):
    e = min(e, r * .4, h * .4)
    arc = [(math.sin(a) * e, math.cos(a) * e) for a in (math.pi / 2 * i / 3 for i in range(4))]
    return lathe(mat, [(r - e + s, -h / 2 + e - c) for s, c in arc] + [(r - e + s, h / 2 - e + c) for s, c in reversed(arc)], at, axis, sides, turn)


def tube(mat, points, r, closed=False):
    c = bpy.data.curves.new(mat, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u, c.use_fill_caps = "3D", r, 6, 16, True
    s = c.splines.new("NURBS")
    s.points.add(len(points) - 1)
    for p, co in zip(s.points, points):
        p.co = (*co, 1)
    s.order_u, s.use_endpoint_u, s.use_cyclic_u = 4, not closed, closed
    return put(mat, c, mat, smooth=False)


def band(mat, points, wide, thick, up=Vector((0, 0, 1))):
    """A flat strap along the points"""
    pts, bm, rings = [Vector(p) for p in points], bmesh.new(), []
    for i, p in enumerate(pts):
        along = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        out = along.cross(up).normalized()
        side = out.cross(along).normalized()
        rings.append([bm.verts.new(p + side * w * wide / 2 + out * t * thick / 2) for w, t in ((-1, -.5), (-.96, -1), (.96, -1), (1, -.5), (1, .5), (.96, 1), (-.96, 1), (-1, .5))])
    for a, b in zip(rings, rings[1:]):
        for i in range(8):
            bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return from_bm(bm, mat)


def text(mat, words, size, at, turn=Matrix.Rotation(math.pi / 2, 4, "X"), align="CENTER"):
    c = bpy.data.curves.new(words, "FONT")
    c.body, c.size, c.extrude, c.align_x, c.align_y = words, size, .0015, align, "CENTER"
    return put(words, c, mat, Matrix.Translation(at) @ turn, False)


def screw(at, r=.045, axis="y", angle=.5):
    cyl("steel", r, .02, at, axis, .006, 28)
    n = Vector((0, -1, 0)) if axis == "y" else Vector((0, 0, 1))
    box("hole", (r * 1.5, .006, r * .28) if axis == "y" else (r * 1.5, r * .28, .006), Vector(at) + n * .0105, 0, Matrix.Rotation(angle, 4, "Y" if axis == "y" else "Z"))


# ------------------------------------------------------------------ the objects

def controller():
    """A compact controller with two signal modules on a 35 mm rail"""
    z = .62
    box("zinc", (2.5, .02, .35), (0, .42, z), .004)
    for s in (-1, 1):
        box("zinc", (2.5, .075, .014), (0, .385, z + s * .135), .003)
        box("zinc", (2.5, .014, .05), (0, .352, z + s * .158), .003)
    for x in (-1.12, 1.17):                                                     # a small stand holds the rail
        box("graphite", (.09, .05, .78), (x, .455, .39), .015)
        box("graphite", (.12, .8, .05), (x, .2, .025), .02)
        box("hole", (.12, .024, .055), (x * .98, .409, z), .027, only=1)
    # seen from the side: a door above and below, both bow outwards, and the lamps on a lower band between them
    door = [(-.30 - .075 * math.sin(math.pi * t) ** .7 * (1 - .45 * t), .135 + .335 * t) for t in (i / 12 for i in range(13))]
    side = [(.33, .5), (.33, -.5)] + [(y, -h) for y, h in reversed(door)] + [(-.285, -.125), (-.285, .125)] + door + [(-.2, .5)]
    front = -.2855

    def module(x, w, title, kind, wires):
        l = x - w / 2
        pull("case", [(y, z + h) for y, h in side], l + .004, l + w - .004)
        for h in (.133, -.133):                                                 # the gaps above and below the band
            box("hole", (w - .03, .02, .007), (x, -.296, z + h), 0)
        for i in range(round((w - .08) / .05)):                                 # vents and terminals under the top edge
            box("hole", (.026, .3, .012), (l + .06 + i * .05, .13, z + .4975), 0)
        n = round((w - .1) / .072)
        for i in range(n):
            at = l + .07 + i * .072
            for s in (-1, 1):
                box("case_dark", (.056, .1, .03), (at, -.2, z + s * .492), .006)
                if (i * 3 + (s > 0)) % wires == 0:
                    c = ("graphite", "blue", "brown", "accent")[(i // 2 + (s > 0)) % 4]
                    tube(c, [(at, -.21, z + s * .47), (at, -.23, z + s * .56), (at + .01, -.2, z + s * (.68 if s > 0 else .59)), (at + .02, -.02, z + s * (.8 if s > 0 else .6)), (at + .02, .2, z + s * (.86 if s > 0 else .6))], .017)
        for i in range(min(8, n)):                                              # lamps of the inputs above, of the outputs below
            for s, on in ((1, i % 3 != 1), (-1, i in (0, 3, 4))):
                at = l + w - .075 - (min(8, n) - 1 - i) * .052
                box("led" if on else "led_off", (.027, .012, .02), (at, front, z + s * .098), .003)
                text("print", str(i), .034, (at, front - .002, z + s * .066))
        text("print", title, .062, (l + w - .06, front - .002, z + .008), align="RIGHT")
        text("print", kind, .034, (l + w - .06, front - .002, z - .035), align="RIGHT")

    module(-.42, 1.1, "CPU", "DC/DC/DC", 4)
    module(.37, .45, "DI 8", "24 V", 4)
    module(.83, .45, "DQ 8", "24 V", 4)
    for i, c in enumerate(("led", "led_off", "led_off")):                       # state of the CPU
        box(c, (.03, .012, .024), (-.9, front, z + .06 - i * .06), .004)
        text("print", ("RUN", "ERR", "MNT")[i], .04, (-.87, front - .002, z + .06 - i * .06), align="LEFT")
    for x in (.215, .675):                                                      # paper strips for the name
        box("print", (.1, .012, .07), (x, front, z), .006)
    box("print", (.4, .006, .1), (-.7, -.3655, z + .33), .008, Matrix.Rotation(math.radians(4), 4, "X"))
    text("ink", "STAR-DELTA", .05, (-.7, -.3705, z + .33))
    for i in range(4):                                                          # right, left, star, delta
        box("print", (.075, .006, .05), (.68 + i * .098, -.3655, z - .33), .006, Matrix.Rotation(math.radians(-4), 4, "X"))
        text("ink", f"K{i + 1}", .042, (.68 + i * .098, -.3705, z - .33))
    # network cable at the lower left
    box("case_dark", (.2, .06, .17), (-.8, -.33, z - .36), .02)
    box("green_dark", (.13, .12, .1), (-.8, -.38, z - .36), .02)
    tube("cable", [(-.8, -.42, z - .36), (-.8, -.6, z - .37), (-.82, -.74, z - .5), (-.95, -.68, z - .58), (-1.25, -.5, z - .585), (-1.6, -.3, z - .585)], .034)
    return 3.2, (0, 0, .6)


def group(at=(0, 0, 0), turn=0):
    """An empty object that takes its parts along"""
    o = bpy.data.objects.new("Group", None)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler, o.parent = at, (0, 0, turn), table
    return o


def stripes(x0, z0):
    """A bar of the clapper"""
    box("black", (.92, .15, .13), (x0, 0, z0 + .055), .012)
    for i in range(5):
        x = x0 - .4 + i * .18
        o = pull(("orange", "orange", "print", "print", "sky")[i], [(x, z0 + .002), (x + .085, z0 + .002), (x + .125, z0 + .108), (x + .04, z0 + .108)], -.004, .004, .001)
        o.matrix_basis = Matrix.Translation((0, -.077, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z")


def headset():
    """A standalone headset for mixed reality"""
    global table
    home, table = table, group((-.28, .2, 0))
    z, a, b = .5, .95, .5
    face = lambda x, h: -.36 + .13 * ((x / a) ** 2 + (h / b) ** 2)              # the front is slightly round
    line = [(k, -.36 + .13 * k * k) for k in (.02, .2, .4, .6, .75, .868)] + [(.872, -.236), (.888, -.236), (.892, -.252)]
    line += [(.9 + .1 * math.sin(t), -.25 + .16 * (1 - math.cos(t))) for t in (math.pi / 2 * i / 10 for i in range(1, 11))] + [(1, .02), (.985, .05), (.9, .06)]
    dome("shell", line, a, b, (0, 0, z))
    dome("case_dark", [(.95, 0), (.95, .1), (.93, .13), (.8, .13)], a, b, (0, 0, z))
    dome("foam", [(.86, .1), (.88, .2), (.88, .4), (.84, .45), (.74, .45), (.72, .3), (.02, .3)], a, b, (0, 0, z))
    for s in (-1, 1):
        cyl("black", .2, .06, (s * .3, .32, z), "y")
        lathe("glass", [(.17, 0), (.16, .02), (.1, .045), (.004, .057)], (s * .3, .35, z), "y", turn=Matrix.Rotation(math.pi, 4, "Z"))
    for x in (-.42, 0, .42):                                                    # three windows for the cameras
        h = -.17 if x else -.19
        y = face(x, h)
        box("white", (.15, .09, .33), (x, y + .012, z + h), .07, only=1)
        box("glass", (.112, .02, .292), (x, y - .034, z + h), .055, only=1)
        for k in ((-.075, .075) if x else (0,)):
            cyl("steel", .038, .004, (x, y - .0445, z + h + k), "y", .001)
            cyl("black", .034, .006, (x, y - .0448, z + h + k), "y", .001)
            cyl("blue", .013, .004, (x, y - .0475, z + h + k), "y", .001)
    box("print", (.045, .006, .012), (0, face(0, .3) - .001, z + .3), .005)
    for s in (-1, 1):                                                           # joints and arms
        cyl("shell", .15, .06, (s * .95, .13, z + .02), "x", .02)
        cyl("light", .06, .012, (s * .984, .13, z + .02), "x", .004)
        box("shell", (.05, .5, .19), (s * .925, .36, z + .03), .024, Matrix.Rotation(math.radians(s * 4), 4, "Z"))
        for i in range(4):
            box("hole", (.006, .014, .07), (s * .951, .4 + i * .035, z + .03), 0)
    ring = [(.9 * math.cos(t), .58 + 1.0 * math.sin(t), z + .03 + .12 * math.sin(t)) for t in (math.pi * i / 60 for i in range(61))]
    band("cloth", ring, .19, .035)
    over = [(0, .08 + 1.48 * t, z + .46 + .52 * math.sin(math.pi * t ** .8) - .3 * t * t) for t in (i / 50 for i in range(51))]
    band("cloth", over, .2, .032, Vector((1, 0, 0)))
    box("shell", (.24, .1, .05), (0, .07, z + .485), .02)
    box("light", (.4, .08, .26), (0, 1.57, z + .15), .035)
    table = home
    # the Take One board: a film clapper with a lens in it
    home, table = table, group((.72, -.62, .02), .28)
    box("graphite", (.92, .16, .74), (0, 0, .37), .05)
    box("black", (.86, .02, .68), (0, -.082, .37), .04, only=1)
    lathe("graphite", [(.25, 0), (.25, .05), (.235, .07), (.215, .07), (.205, .03), (.004, .03)], (0, -.09, .44), "y", ribs=40, deep=.03, sides=160)
    lathe("steel", [(.2, 0), (.2, .055), (.19, .06), (.18, .055), (.18, 0)], (0, -.105, .44), "y")
    lathe("orange", [(.17, 0), (.17, .02), (.13, .024), (.125, 0)], (0, -.13, .44), "y")
    lathe("glass", [(.18, 0), (.172, .03), (.12, .055), (.05, .066), (.004, .068)], (0, -.125, .44), "y")
    lathe("sky", [(.05, 0), (.05, .004), (.044, .006), (.04, 0)], (0, -.192, .44), "y")
    cyl("led_amber", .012, .004, (-.05, -.186, .5), "y", .001)
    cyl("red", .022, .012, (.37, -.094, .66), "y")
    text("print", "TAKE ONE", .085, (0, -.0935, .115))
    stripes(0, .765)
    table = arm = group((-.46, 0, .84))
    stripes(.46, 0)
    table = home
    cyl("steel", .03, .19, (-.42, 0, .82), "y")

    def step(t):
        arm.rotation_euler.y = -math.radians(30) * max(0, 1 - t * 1.25) ** 1.4
    return 3.3, (.05, .1, .62), step


def crane():
    """The gantry crane: a frame of aluminium profiles, a bridge that drives and a trolley with a hook"""
    global table
    w, d, h, p = 2.0, 1.5, 1.4, .13

    def profile(a, b):
        a, b = Vector(a), Vector(b)
        i = max(range(3), key=lambda k: abs(b[k] - a[k]))
        size = [p] * 3
        size[i] = abs(b[i] - a[i])
        box("alu", size, (a + b) / 2, .012)
        for j in range(3):                                                      # the slot along each side
            if j != i:
                for s in (-1, 1):
                    at, slot = (a + b) / 2, [.034] * 3
                    slot[i], slot[j] = size[i] - .004, .006
                    at[j] += s * p / 2
                    box("hole", slot, at, 0)

    x, y = w / 2 - p / 2, d / 2 - p / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            profile((sx * x, sy * y, .06), (sx * x, sy * y, h))
            cyl("rubber", .07, .06, (sx * x, sy * y, .03))
            for z in (.06 + p, h - p):                                          # corner brackets
                for k in (0, 1):
                    at = [sx * (x - (p * .9 if k == 0 else 0)), sy * (y - (p * .9 if k else 0)), z + (.05 if z < 1 else -.05)]
                    box("zinc", (.09, .06, .09) if k == 0 else (.06, .09, .09), at, .02)
        for z in (.06 + p / 2, h - p / 2):
            profile((sx * x, -y + p / 2, z), (sx * x, y - p / 2, z))
        cyl("steel", .022, d - .06, (sx * x, 0, h + .05), "y")                  # rails of the bridge
        for i in range(5):
            box("alu", (.05, .05, .05), (sx * x, -y + .1 + i * (2 * y - .2) / 4, h + .02), .006)
    for sy in (-1, 1):
        for z in (.06 + p / 2, h - p / 2):
            profile((-x + p / 2, sy * y, z), (x - p / 2, sy * y, z))
    # controller on the frame, with the orange line of the B&R modules
    box("white", (.42, .12, .3), (-.42, y - .1, .42), .015)
    for i in range(4):
        box("orange", (.09, .012, .03), (-.57 + i * .1, y - .165, .52), .004)
        box("led" if i < 2 else "led_off", (.03, .01, .02), (-.57 + i * .1, y - .165, .45), .003)
    home, table = table, group()
    bridge = table
    z = h + .1
    for sx in (-1, 1):
        box("black", (.2, .26, .09), (sx * x, 0, z - .03), .015)
        for k in (-.08, .08):
            screw((sx * x, k, z + .02), .024, "z")
    box("black", (w + .02, .13, .11), (0, 0, z + .05), .012)
    box("steel", (w - .1, .03, .02), (0, -.04, z + .112), .004)
    box("rubber", (w - .1, .03, .012), (0, .035, z + .11), .002)                # belt
    box("graphite", (.2, .2, .2), (x + .02, .17, z + .06), .02)                  # stepper motor
    cyl("steel", .075, .02, (x + .02, .065, z + .06), "y")
    table = trolley = group()
    trolley.parent = bridge
    box("accent", (.3, .24, .07), (0, 0, z + .155), .015)
    box("accent", (.3, .03, .26), (0, -.105, z + .04), .012)
    for k in (-.1, .1):
        for j in (-.06, .06):
            screw((k, -.121, z + .04 + j), .018)
    box("graphite", (.18, .16, .13), (0, -.02, z - .085), .02)
    cyl("steel", .055, .19, (0, -.02, z - .12), "y")
    table = load = group((0, -.02, z - .14))
    rope = lathe("steel", [(.008, 0), (.008, -1)], (0, 0, 0), sides=12)
    table = hook = group()
    hook.parent = load
    cyl("yellow", .05, .09, (0, 0, -.04))
    tube("steel", [(0, 0, -.08), (0, 0, -.14), (.05, 0, -.17), (.06, 0, -.23), (0, 0, -.27), (-.06, 0, -.23), (-.055, 0, -.19)], .016)
    for a in (-.17, .17):                                                       # slings
        for b in (-.13, .13):
            tube("graphite", [(0, 0, -.255), (a * .33, b * .33, -.32), (a * .66, b * .66, -.385), (a, b, -.45)], .009)
    box("wood", (.42, .32, .24), (0, 0, -.56), .012)
    for k in (-1, 1):
        box("wood_dark", (.05, .335, .25), (k * .14, 0, -.56), .006)
    table = home

    def step(t):
        s = t * t * (3 - 2 * t)
        long = .2 + .22 * math.sin(math.pi * t)
        bridge.location.y, trolley.location.x = .3 - .55 * s, -.58 + 1.16 * s
        load.rotation_euler.y = math.radians(7) * math.sin(2 * math.pi * t)      # the load swings when the trolley speeds up and brakes
        rope.scale.z, hook.location.z = long, -long
    return 3.15, (0, 0, .82), step


def scope():
    """A lab oscilloscope with the sum of two signals, as I measured it"""
    w, h, z = 2.5, 1.36, .82
    box("tan", (w, .62, h), (0, .08, z), .09)
    box("tan", (w + .05, .16, h + .06), (0, -.24, z), .1)
    box("graphite", (w - .08, .03, h - .08), (0, -.315, z), .07, only=1)
    box("black", (1.5, .03, 1.0), (-.42, -.328, z + .12), .05, only=1)
    box("glass", (1.42, .012, .92), (-.42, -.342, z + .12), .02, only=1)
    gx, gz, gw, gh, f = -.6, z + .13, .98, .72, -.3495
    for i in range(11):
        box("line", (.003 if i % 5 else .006, .001, gh), (gx - gw / 2 + i * gw / 10, f, gz), 0)
    for i in range(9):
        box("line", (gw, .001, .003 if i % 4 else .006), (gx, f, gz - gh / 2 + i * gh / 8), 0)
    curve = tube("trace", [(0, 0, 0)] * 90, .0085)
    for words, x, k, mat in (("1  5V/", -1.07, .435, "trace"), ("20 us/", -.62, .435, "print"), ("Auto", -.3, .435, "print")):
        text(mat, words, .05, (x, f - .001, z + .12 + k - .015), align="LEFT")
    box("blue", (.33, .002, .06), (.1, f, z + .46), 0)
    box("blue", (.33, .002, .06), (.1, f, z + .13), 0)
    for words, k, mat in (("Kanal 1", .46, "print"), ("DC 1:1", .38, "trace"), ("Messung", .13, "print"), ("9.9974", .05, "trace"), ("kHz", -.01, "trace"), ("25.1 mV", -.1, "trace")):
        text(mat, words, .046, (-.055, f - .003, z + k), align="LEFT")
    for i in range(6):                                                          # keys under the screen
        box("light", (.13, .04, .055), (-1.03 + i * .245, -.335, z - .46), .015)

    def knob(x, k, r, mat="graphite"):
        lathe("black", [(r + .02, 0), (r + .02, .012), (.004, .012)], (x, -.33, k), "y")
        lathe(mat, [(r, 0), (r, .06), (r * .93, .08), (.004, .08)], (x, -.34, k), "y", ribs=24, deep=.04, sides=144)
        box("print", (.01, .003, r * .5), (x, -.4215, k + r * .55), 0)

    knob(.56, z + .47, .085, "light")
    knob(.92, z + .47, .055, "light")
    for i, c in enumerate(("trace", "led", "sky", "red")):
        x = .5 + i * .205
        box(c, (.12, .03, .05), (x, -.335, z + .02), .014)
        knob(x, z - .13, .058, "light")
        knob(x, z + .17, .036, "light")
        lathe("graphite", [(.085, 0), (.085, .012), (.004, .012)], (x, -.33, z - .44), "y")
        lathe(c, [(.082, 0), (.082, .006), (.066, .006), (.066, 0)], (x, -.342, z - .44), "y")
        lathe("steel", [(.052, 0), (.052, .1), (.045, .104), (.036, .1), (.036, .03), (.004, .03)], (x, -.34, z - .44), "y")
    for i in range(3):
        for j in range(2):
            box("light" if (i, j) != (0, 1) else "led", (.1, .03, .045), (1.1 + 0 * i, -.335, z + .52 - i * .09), .014) if j else None
    text("print", "Run", .036, (1.1, -.352, z + .575))
    # the probe on channel 1
    lathe("graphite", [(.062, 0), (.066, .02), (.066, .12), (.05, .14), (.03, .2), (.004, .2)], (.5, -.4, z - .44), "y")
    tube("graphite", [(.5, -.58, z - .44), (.5, -.78, z - .46), (.42, -.98, z - .66), (.1, -1.0, .03), (-.4, -.94, .03), (-.75, -.8, .03)], .022)
    lie = Matrix.Rotation(math.radians(70), 4, "Z")
    lathe("graphite", [(.03, 0), (.045, .03), (.045, .3), (.06, .32), (.06, .35), (.035, .38), (.02, .56), (.004, .56)], (-.75, -.8, .06), "y", 40, lie @ Matrix.Rotation(math.pi / 2 * 0 + math.radians(200), 4, "Z"))
    for x in (-.95, .95):
        box("rubber", (.24, .5, .09), (x, .05, .09), .03)
        box("tan", (.1, .1, .16), (x, .12, z + h / 2 + .06), .03)
    box("graphite", (2.0, .11, .08), (0, .12, z + h / 2 + .16), .035)

    def step(t):
        for i, p in enumerate(curve.data.splines[0].points):
            u = i / 89
            v = 2 * math.pi * (u * 2 + t)                                       # 10 kHz and 15 kHz together
            p.co = (gx + (u - .5) * gw, f - .006, gz + .02 + gh * .4 * (.55 * math.cos(2 * v) + .44 * math.cos(3 * v)), 1)
    return 3.3, (0, -.1, .8), step


def tower():
    """Signal tower and console of the LED test station"""
    box("alu", (2.3, 1.5, .07), (0, 0, .035), .02)
    for i in range(7):
        box("hole", (2.3, .02, .006), (0, -.63 + i * .21, .069), 0)
    slope = math.atan2(.4, .8)
    pull("white", [(-.62, .07), (.35, .07), (.35, .72), (.2, .72), (-.62, .3)], -.62, 1.02, .025)
    before = set(bpy.data.objects)
    for i, (word, c) in enumerate((("START", "print"), ("STOP", "black"), ("RESET", "blue"), ("AUTO", "black"))):
        x = -.62 + i * .27
        cyl("steel", .092, .035, (x, .06, .012))
        cyl(c, .07, .05, (x, .06, .035), e=.018)
        if word == "AUTO":
            box("graphite", (.035, .12, .04), (x, .06, .075), .012, Matrix.Rotation(-.6, 4, "Z"))
        box("black", (.23, .075, .012), (x, -.13, .006), .008)
        text("print", word, .055, (x, -.13, .0135), Matrix())
    cyl("yellow", .165, .025, (.56, .06, .012))
    cyl("black", .07, .09, (.56, .06, .05))
    lathe("red", [(.075, .06), (.12, .075), (.13, .1), (.122, .125), (.09, .143), (.004, .15)], (.56, .06, 0))
    box("black", (.27, .075, .012), (.56, -.17, .006), .008)
    text("print", "E-STOP", .055, (.56, -.17, .0135), Matrix())
    face = Matrix.Translation((.2, -.21, .51)) @ Matrix.Rotation(slope, 4, "X")
    for o in set(bpy.data.objects) - before:
        o.matrix_world = face @ o.matrix_world
    box("black", (.8, .01, .13), (.2, -.622, .185), .01)
    text("print", "LICHTTEST S7", .085, (.2, -.6285, .185))
    # the tower
    x, y = -.86, .3
    cyl("black", .2, .05, (x, y, .095))
    cyl("alu", .05, .62, (x, y, .4))
    cyl("black", .185, .07, (x, y, .74))
    lamps = []
    for i, c in enumerate(("lamp_green", "lamp_yellow", "lamp_red")):
        k = .775 + i * .37
        lathe(c, [(.17, 0), (.17, .33), (.16, .335), (.004, .335)], (x, y, k), ribs=36, deep=.025, sides=216)
        cyl("black", .178, .03, (x, y, k + .35))
        lamps.append(bpy.data.materials[c])
    lathe("black", [(.178, 0), (.175, .05), (.14, .1), (.07, .125), (.004, .13)], (x, y, .775 + 3 * .37 - .01))
    # the LED module that the station tests
    box("graphite", (.3, .62, .05), (-.88, -.33, .095), .02)
    box("pcb", (.2, .54, .02), (-.88, -.33, .13), .004)
    for i in range(5):
        box("lamp_led", (.06, .06, .02), (-.88, -.53 + i * .1, .15), .006)

    def step(t):
        on = 2 if t < .34 else 1 if t < .7 else 0
        for i, m in enumerate(lamps + [bpy.data.materials["lamp_led"]]):
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Emission Color"].default_value = b.inputs["Base Color"].default_value
            b.inputs["Emission Strength"].default_value = (2.6 if i == on else 0) if i < 3 else (3 if on == 0 else 0)
    return 3.05, (.03, 0, .86), step, (-32, 14)


# ------------------------------------------------------------------ light, camera, pictures

def shoot(build):
    global table
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    table = bpy.data.objects.new("Table", None)
    sc.collection.objects.link(table)
    wide, centre, step, turn = (*build(), None, (-34, 34))[:4] if build is controller else (*build(), (-34, 34))[:4]
    bpy.context.view_layer.update()
    sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.8, .84, .9, 1)
    next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = .38
    for at, size, power, colour in (((-3.2, -3.4, 4.6), (2.6, 2.6), 300, (1, .95, .88)), ((4.2, -.6, 2.6), (.7, 3.4), 130, (.86, .93, 1)), ((.6, 3.6, 3.6), (4, 1), 190, (1, 1, 1)), ((0, -5, .8), (5, .5), 40, (1, 1, 1))):
        l = bpy.data.lights.new("Softbox", "AREA")
        l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", *size, power, colour
        o = bpy.data.objects.new("Softbox", l)
        o.location = at
        o.rotation_euler = (Vector(centre) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, size=6)
    mesh = bpy.data.meshes.new("Floor")
    bm.to_mesh(mesh)
    bm.free()
    floor = bpy.data.objects.new("Floor", mesh)
    floor.is_shadow_catcher = True
    sc.collection.objects.link(floor)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    cam.data.lens, cam.data.sensor_width = 85, 36
    away = wide * 85 / 36
    cam.location = Vector(centre) + Vector((0, -math.cos(math.radians(16)), math.sin(math.radians(16)))) * away
    cam.rotation_euler = (Vector(centre) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "METAL", "HIP"):                              # the graphics card when there is one
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.refresh_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            break
    sc.cycles.samples, sc.cycles.use_denoising, sc.render.film_transparent = 32 if FAST else 112, True, True
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x = sc.render.resolution_y = SIZE
    for i in ((0, 12, 23) if FAST else range(FRAMES)):
        t = i / (FRAMES - 1)
        table.rotation_euler.z = math.radians(turn[0] + (turn[1] - turn[0]) * t)
        if step:
            step(t)
        sc.render.filepath = str(OUT / f"{build.__name__}-{i:02}.png")
        bpy.ops.render.render(write_still=True)
    print("DONE", build.__name__)


for thing in (controller, headset, crane, scope, tower):
    if not ONLY or thing.__name__ in ONLY:
        shoot(thing)
