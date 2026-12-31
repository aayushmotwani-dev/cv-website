"""Builds the control cabinet, the motor and the contactor that comes apart.

blender -b --factory-startup -P cabinet/model.py -- <folder> [--fast]
Writes cabinet.blend, cabinet.glb for the web page, and cabinet.fbx with materials.json for Unity. All sizes are millimetres; x is right, z is up, the front looks towards -y.
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
OUT, FAST = Path(args[0]).resolve(), "--fast" in args
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
MM = 0.001

# name: colour (sRGB hex), roughness, metal, surface (a file made by textures.py)
MATERIALS = {
    "sheet": ("d3d5d0", .55, 0, "coat"), "plate": ("cfd3d4", .5, .3, "zinc"), "zinc": ("d3d7d8", .42, .55, "zinc"), "rail": ("d3d7d9", .36, .85, "brushed"),
    "duct": ("a6aaab", .62, 0, "plastic"), "duct_dark": ("565b5e", .8, 0, ""), "slot": ("2b2e30", .85, 0, ""),
    "white": ("e6e4dc", .5, 0, "plastic"), "grey": ("9a9fa0", .55, 0, "plastic"), "dark": ("42474b", .55, 0, "plastic"), "black": ("1d1f21", .5, 0, "plastic"),
    "steel": ("c3c6c8", .28, 1, "brushed"), "alu": ("c9cccd", .42, .9, "brushed"), "brass": ("cfa957", .3, 1, "wear"), "copper": ("d08c64", .3, 1, "wear"), "silver": ("e2e4e5", .16, 1, "wear"),
    "winding": ("9a4522", .3, .55, "wear"), "lamination": ("83888c", .42, .9, "brushed"), "red": ("bf271d", .4, 0, "plastic"), "yellow": ("e9b10f", .48, 0, "plastic"),
    "green": ("2f8a55", .5, 0, "plastic"), "blue": ("2f69ad", .48, 0, "plastic"), "earth": ("4f9a35", .45, 0, "wear"), "brown": ("6b3f22", .42, 0, "wear"),
    "wire24": ("22386a", .42, 0, "wear"), "motor": ("33604f", .5, .15, "cast"), "motor_dark": ("294d40", .48, .15, "coat"), "accent": ("b0402c", .45, 0, "plastic"),
    "wood": ("ffffff", .6, 0, "wood"), "ply_a": ("d2b48a", .75, 0, "wear"), "ply_b": ("a98458", .8, 0, "wear"), "ink": ("22262a", .7, 0, ""),
    "paper": ("f1efe8", .85, 0, ""), "lamp_off": ("3c4a40", .3, 0, ""), "lamp_on": ("52e08a", .3, 0, ""), "lens": ("dfe4e6", .18, 0, ""), "rubber": ("191a1b", .85, 0, "plastic"), "cable": ("232527", .6, 0, "wear"),
    "print": ("ffffff", .55, 0, "labels"),
}
LABELS = json.loads((Path(__file__).parent / "textures" / "labels.json").read_text())


def linear(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    colour, rough, metal, skin = MATERIALS[name]
    m = bpy.data.materials.new(name)
    m["skin"] = skin
    m.use_nodes = True
    shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = [linear(int(colour[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [1]
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    return m


class Part:
    """Collects simple bodies into one mesh."""

    def __init__(self, name):
        self.name, self.bm, self.slots = name, bmesh.new(), []
        self.bm.loops.layers.uv.new("UVMap")

    def add(self, bm, mat, matrix=Matrix()):
        if mat not in self.slots:
            self.slots.append(mat)
        for f in bm.faces:
            f.material_index, f.smooth = self.slots.index(mat), True
        bm.transform(matrix)
        uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        if mat != "print":                        # the surface is laid on from the side that the face looks to, 100 mm per picture
            bm.normal_update()
            for f in bm.faces:
                n = [abs(v) for v in f.normal]
                a, b = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[n.index(max(n))]
                for l in f.loops:
                    l[uv].uv = l.vert.co[a] / 100, l.vert.co[b] / 100
        mesh = bpy.data.meshes.new("t")
        bm.to_mesh(mesh)
        bm.free()
        self.bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
        return self

    def box(self, mat, size, at, bevel=.8, grid=0, turn=Matrix()):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * .45), segments=1 if bevel < 1.5 else 3, profile=.5, affect="EDGES")
        if grid:  # large sheets need vertices, the soft shadows are stored in them
            for axis in range(3):
                steps = int(size[axis] / grid)
                for i in range(1, steps):
                    normal = [0, 0, 0]
                    normal[axis] = 1
                    co = [0, 0, 0]
                    co[axis] = -size[axis] / 2 + size[axis] * i / steps
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=normal)
        return self.add(bm, mat, Matrix.Translation(at) @ turn)

    def cyl(self, mat, r, h, at, axis="y", sides=20, bevel=.6, r2=None, turn=Matrix(), soft=2):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r if r2 is None else r2, depth=h)
        if bevel:
            caps = [e for e in bm.edges if any(len(f.verts) > 4 for f in e.link_faces)]
            bmesh.ops.bevel(bm, geom=caps, offset=min(bevel, h * .45, r * .45), segments=soft, profile=.5, affect="EDGES")
        rot = {"z": Matrix(), "y": Matrix.Rotation(math.pi / 2, 4, "X"), "x": Matrix.Rotation(math.pi / 2, 4, "Y")}[axis]
        return self.add(bm, mat, Matrix.Translation(at) @ turn @ rot)

    def lathe(self, mat, profile, at=(0, 0, 0), axis="x", sides=48, ring=False):
        """Turns a line of (position, radius) around the axis. A ring stays open in the middle."""
        bm = bmesh.new()
        rings = []
        for p, r in profile:
            rings.append([bm.verts.new((p, r * math.cos(a), r * math.sin(a))) for a in (2 * math.pi * i / sides for i in range(sides))])
        for a, b in zip(rings, rings[1:] + rings[:1] if ring else rings[1:]):
            for i in range(sides):
                bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
        if not ring:
            bm.faces.new(rings[0][::-1])
            bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        rot = {"x": Matrix(), "z": Matrix.Rotation(-math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "Z")}[axis]
        return self.add(bm, mat, Matrix.Translation(at) @ rot)

    def tube(self, mat, points, r, sides=6, steps=5, only=None):
        """A wire through the points. Earth wires are green and yellow."""
        if mat == "earth" and only is None:
            self.tube(mat, points, r, 8, steps, (0, 1, 4, 5))
            return self.tube("yellow", points, r, 8, steps, (2, 3, 6, 7))
        pts = [Vector(p) for p in points]
        pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
        path = []
        for i in range(1, len(pts) - 2):
            a, b, c, d = pts[i - 1:i + 3]
            for k in range(steps):
                t = k / steps
                path.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        path.append(pts[-2])
        bm = bmesh.new()
        rings, side = [], None
        for i, p in enumerate(path):
            along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            if side is None:
                side = along.orthogonal().normalized()
            side = (side - along * side.dot(along)).normalized()
            other = along.cross(side)
            rings.append([bm.verts.new(p + r * (math.cos(w) * side + math.sin(w) * other)) for w in (2 * math.pi * j / sides for j in range(sides))])
        for a, b in zip(rings, rings[1:]):
            for i in only or range(sides):
                bm.faces.new((b[i], b[(i + 1) % sides], a[(i + 1) % sides], a[i]))
        if only is None:
            bm.faces.new(rings[0]), bm.faces.new(rings[-1][::-1])
        bm.normal_update()
        return self.add(bm, mat)

    def print(self, name, at, turn=Matrix(), scale=1):
        """A printed label, facing the viewer."""
        u0, v0, u1, v1, w, h = LABELS[name]
        w, h = w * scale / 2, h * scale / 2
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        f = bm.faces.new([bm.verts.new(c) for c in ((-w, 0, -h), (w, 0, -h), (w, 0, h), (-w, 0, h))])
        for l, c in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            l[uv].uv = c
        return self.add(bm, "print", Matrix.Translation(at) @ turn)

    def extrude(self, mat, outline, width, x, z=None):
        """A side view, given as (y, z), pulled along x."""
        bm = bmesh.new()
        ends = [[bm.verts.new((s * width / 2, a, b)) for a, b in outline] for s in (-1, 1)]
        bm.faces.new(ends[0]), bm.faces.new(ends[1][::-1])
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            bm.faces.new((ends[0][j], ends[0][i], ends[1][i], ends[1][j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        caps = [f for f in bm.faces if len(f.verts) > 4]
        bmesh.ops.bevel(bm, geom=list({e for f in caps for e in f.edges}), offset=.35, segments=1, affect="EDGES")
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        return self.add(bm, mat, Matrix.Translation((x, 0, ROW_A if z is None else z)))

    def blade(self, mat, angle, r0, r1, middle):
        """One twisted blade of the fan: steep at the hub, flat at the tip."""
        bm = bmesh.new()
        rows = []
        for i in range(9):
            t = i / 8
            b, chord = math.radians(50 - 24 * t), 30 + 20 * math.sin(math.pi * min(1, t * .62 + .1))
            row = []
            for k in list(range(9)) + list(range(7, 0, -1)):
                front = len(row) < 9
                u = k / 8 - .5
                lift = 5 * (1 - 4 * u * u) + (1 if front else -1) * 1.7 * math.sqrt(max(0, 1 - (2 * u) ** 2))
                side, along = u * chord * math.cos(b) - lift * math.sin(b), u * chord * math.sin(b) + lift * math.cos(b)
                row.append(bm.verts.new((middle + along, side, math.sqrt(max(1, (r0 + (r1 - r0) * t) ** 2 - side * side)))))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for k in range(16):
                bm.faces.new((a[k], a[(k + 1) % 16], b[(k + 1) % 16], b[k]))
        bm.faces.new(rows[0][::-1]), bm.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, mat, Matrix.Rotation(angle, 4, "X"))

    def cross(self, at, r, mat="slot"):
        """The cross in the head of a screw."""
        turn = Matrix.Rotation(random.uniform(0, 3), 4, "Y")
        self.box(mat, (r * 1.7, .3, r * .32), at, 0, turn=turn)
        return self.box(mat, (r * .32, .3, r * 1.2), at, 0, turn=turn)

    def hole(self, x, y, z, r):
        """Where the wire goes in, on the upper or lower side of a part."""
        return self.box("slot", (r * 2, r * 2, .4), (x, y, z), 0)

    def terminal(self, x, y, z, r, turn=0):
        """A screw that sits deep in its funnel."""
        self.lathe("black", [(y, r + 1), (y - .9, r + .8), (y - .1, r + .1)], (x, 0, z), "y", 12, True)
        self.cyl("steel", r * .9, 1, (x, y - .3, z), sides=12, bevel=.25, soft=1)
        return self.cross((x, y - .85, z), r * .86)

    def screw_up(self, at, r):
        """A screw on a level surface."""
        x, y, z = at
        self.cyl("steel", r, 2, at, "z", 18, .5)
        return self.box("slot", (r * 1.5, 1, .4), (x, y, z + 1), 0, turn=Matrix.Rotation(random.uniform(0, 3), 4, "Z"))

    def screw(self, at, r=3.4, mat="steel"):
        x, y, z = at
        self.cyl(mat, r, 2, at, sides=14, bevel=.4, soft=1)
        return self.cross((x, y - 1.05, z), r)

    def done(self, at=(0, 0, 0), parent=None):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.transform(Matrix.Scale(MM, 4))
        self.bm.to_mesh(mesh)
        self.bm.free()
        for s in self.slots:
            mesh.materials.append(material(s))
        mesh.set_sharp_from_angle(angle=math.radians(42))
        return place(self.name, mesh, at, parent)


def place(name, mesh, at=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.parent = Vector(at) * MM, parent
    if mesh:
        o.modifiers.new("normals", "WEIGHTED_NORMAL").keep_sharp = True
    return o


# ------------------------------------------------------------------ the cabinet
CAB = place("Cabinet", None, (-330, 60, 470))
ROW_A, ROW_B, ROW_C = 205, -5, -215
box = Part("Housing")
W, H, D = 640, 800, 230
FRONT = 14 - D
box.box("plate", (W - 40, 3, H - 40), (0, 2, 0), .5, grid=14)
box.box("sheet", (W, 3, H), (0, 14, 0), .8)
for s in (-1, 1):
    box.box("sheet", (3, D, H), (s * (W / 2 - 1.5), 14 - D / 2, 0), .8, grid=20)
    box.box("sheet", (W, D, 3), (0, 14 - D / 2, s * (H / 2 - 1.5)), .8, grid=20)
    box.box("sheet", (16, 3, H), (s * (W / 2 - 8), FRONT, 0), 1)            # folded edge, then the rain channel
    box.box("sheet", (W - 30, 3, 16), (0, FRONT, s * (H / 2 - 8)), 1)
    box.box("sheet", (2, 12, H - 30), (s * (W / 2 - 15), FRONT - 5, 0), .5)
    box.box("sheet", (W - 30, 12, 2), (0, FRONT - 5, s * (H / 2 - 15)), .5)
    box.cyl("steel", 5.5, 46, (-W / 2 - 5, FRONT - 6, s * 260), "z", 20)     # hinges
    box.cyl("dark", 3, 52, (-W / 2 - 5, FRONT - 6, s * 260), "z", 12)
    box.box("zinc", (3, 30, 40), (-W / 2 - 1, FRONT + 18, s * 260), 1)
    for t in (-1, 1):
        box.screw((s * (W / 2 - 34), -.5, t * (H / 2 - 34)), 6)
        box.cyl("zinc", 9, 1.4, (s * (W / 2 - 34), .1, t * (H / 2 - 34)), sides=24, bevel=.3)
box.box("zinc", (3, 14, 34), (W / 2 - 17, FRONT + 6, 0), 1)                  # the bolt of the lock goes in here
box.box("white", (300, 30, 18), (0, -140, H / 2 - 13), 3)                    # cabinet lamp
box.box("lens", (280, 24, 4), (0, -140, H / 2 - 23), 1.5)
box.box("zinc", (260, 110, 3), (-110, -70, -H / 2 + 4), .6, grid=20)         # plate that carries the glands
for a in (-1, 1):
    for b in (-1, 1):
        box.screw_up((-110 + a * 120, -70 + b * 46, -H / 2 + 6), 4)

DUCT = 40


def duct(x0, z0, x1, z1):
    along_x = z0 == z1
    length = (x1 - x0) if along_x else (z1 - z0)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    size = lambda a, d, b: (a, d, b) if along_x else (b, d, a)
    put = lambda a, y, b: (cx + a, y, cz + b) if along_x else (cx + b, y, cz + a)
    box.box("duct", size(length, 2, DUCT - 2), (cx, -1.2, cz), 0)
    box.box("duct_dark", size(length - 2, 52, DUCT - 7), (cx, -28, cz), 0)
    box.box("duct", size(length, 3, DUCT + 1), (cx, -58.5, cz), 1)            # lid with its two edges
    for s in (-1, 1):
        box.box("duct", size(length, 7, 1.4), put(0, -55, s * DUCT / 2), .4)
    n = int(length / 12.5)
    for i in range(n):
        a = -length / 2 + (i + .5) * length / n
        for s in (-1, 1):
            box.box("duct", size(7.6, 52, 1.5), put(a, -29, s * (DUCT / 2 - 1.6)), 0)


X = 268
for z in (312, 100, -112):
    duct(-X + DUCT / 2 + 1, z, X - DUCT / 2 - 1, z)
for x in (-X, X):
    duct(x, -300, x, 332)
for z in (ROW_A, ROW_B, ROW_C):                                             # rails, 35 x 7.5 mm
    for dz, y, h, t in ((0, -1.2, 27, 1), (15, -7.4, 5, 1), (-15, -7.4, 5, 1), (13, -4.3, 1, 7), (-13, -4.3, 1, 7)):
        box.box("rail", (486, t, h), (0, y, z + dz), .3)
    for x in range(-225, 226, 25):
        box.box("slot", (15, .6, 5.2), (x, -1.8, z), 0)
        for s in (-1, 1):
            box.cyl("slot", 2.6, .6, (x + s * 7.5, -1.8, z), sides=12, bevel=0)


def tag(words, x, y, z, w=20):
    """An engraved plate."""
    box.box("white", (w, 1.2, w / 22 * 7), (x, y, z), .3)
    box.print("tag" + words, (x, y - .65, z), scale=w / 22)


wires = Part("Wires")
DUCTS = {1: 312, 2: 100, 3: -112}
FERRULE = {2.0: "grey", 1.2: "red"}


def wire(mat, x, y, z, to, r=1.2, bend=None):
    """From the hole of a terminal straight up or down, then between the fingers of a duct."""
    up = 1 if DUCTS[to] > z else -1
    edge = DUCTS[to] - up * (DUCT / 2 - 3)
    bend = random.uniform(-2.5, 2.5) if bend is None else bend
    deep = random.uniform(-40, -24)
    far = abs(edge - z)
    wires.tube(mat, [(x, y, z - up * 3), (x, y, z + up * 4), (x + bend * .1, y - .4, z + up * min(12, far * .3)), (x + bend * .7, (y * .45 + deep * .55), z + up * far * .68), (x + bend, deep, edge), (x + bend, deep + 2, edge + up * 7)], r, 6 if r > 1.5 else 5, 4)
    wires.cyl(FERRULE.get(r, "white"), r + .55, 4, (x, y, z + up * 1.4), "z", 8, 0)   # ferrule
    wires.cyl("white", r + .7, 7, (x + bend * .06, y - .2, z + up * 9), "z", 8, 0)      # number sleeve


# row A: motor protection, breakers, power supply, controller, inputs and outputs
x = -205
box.box("dark", (45, 60, 90), (x, -36, ROW_A), 1.4)
box.box("dark", (45, 26, 54), (x, -72, ROW_A), 1.8)
box.box("black", (45.4, .5, 54.6), (x, -60, ROW_A), 0)
box.lathe("black", [(-85, 13.6), (-88, 13.6), (-89, 12.8), (-89, 0.1)], (x, 0, ROW_A), "y", 40)
box.box("grey", (6.5, 11, 25), (x, -93, ROW_A), 2.4)
box.box("white", (1.4, .5, 9), (x, -98.6, ROW_A + 7), 0)
box.print("q1", (x, -85.2, ROW_A))
box.cyl("white", 5.4, 1.4, (x + 15.5, -85.4, ROW_A - 17), sides=28, bevel=.3)
box.print("dial_q1", (x + 15.5, -86.2, ROW_A - 17), scale=.8)
box.cross((x + 15.5, -86.3, ROW_A - 17), 1.7)
tag("-Q1", x - 7, -85.4, ROW_A - 20.5, 15)
for i, c in enumerate(("brown", "black", "grey")):
    for s in (1, -1):
        box.terminal(x + (i - 1) * 14, -66.2, ROW_A + s * 36, 4.1, 45)
        box.hole(x + (i - 1) * 14, -52, ROW_A + s * 45.1, 3.4)
        wire(c, x + (i - 1) * 14, -52, ROW_A + s * 45, 1 if s > 0 else 2, 2.0)
for i in range(3):                                                          # circuit breakers, 18 mm each
    x = -161 + i * 18.4
    box.extrude("white", [(-6, -44), (-44, -44), (-46, -42), (-46, -24), (-58, -22.5), (-60, -20.5), (-60, 20.5), (-58, 22.5), (-46, 24), (-46, 42), (-44, 44), (-6, 44)], 17.8, x)
    box.box("dark", (10.4, 1, 21), (x, -60, ROW_A - 5), .3)
    box.box("black", (8.6, 13, 8), (x, -64, ROW_A), 1.8, turn=Matrix.Rotation(-.45, 4, "X"))
    box.box("green", (5, .5, 2.2), (x, -60.7, ROW_A - 13), 0)
    box.print("mcb_" + ("B6", "B10", "B6")[i], (x, -60.2, ROW_A + 13), scale=.84)
    for s in (1, -1):
        box.terminal(x, -46.2, ROW_A + s * 34, 3.6)
        box.hole(x, -34, ROW_A + s * 44.1, 3.2)
        wire((("brown", "black", "grey") if s > 0 else ("brown", "black", "red"))[i], x, -34, ROW_A + s * 44, 1 if s > 0 else 2, 1.2)
box.box("zinc", (.4, 38, 88), (-133.4, -26, ROW_A), 0)
tag("-F1", -161, -60.3, ROW_A - 19.6, 11)
x = -68
box.box("alu", (60, 84, 112), (x, -48, ROW_A), 1)
box.box("dark", (58, 6, 110), (x, -91, ROW_A), 1.6)
for k in range(11):
    for y in (-28, -48, -68):
        box.box("slot", (60.5, 14, 2.4), (x, y, ROW_A - 40 + k * 8), 0)
for k in range(9):
    box.box("slot", (3, 60, .5), (x - 24 + k * 6, -48, ROW_A + 56), 0)
box.print("psu", (x, -94.1, ROW_A))
tag("-T1", x, -94.2, ROW_A - 10, 20)
box.box("lamp_on", (3, 1, 3), (x + 1, -94, ROW_A - 22.4), .4)
box.cyl("slot", 2.4, .4, (x - 10, -94, ROW_A - 21), sides=14, bevel=0)
box.cross((x - 10, -94.1, ROW_A - 21), 1.8, "yellow")
for i, dx in enumerate((-18, -6, 6, 18)):
    box.terminal(x + dx, -94.1, ROW_A - 45, 3.2)
    wire(("wire24", "wire24", "wire24", "wire24")[i], x + dx, -84, ROW_A - 55, 2)
    if i < 3:
        box.terminal(x + dx, -94.1, ROW_A + 44, 3.2)
        wire(("black", "blue", "earth")[i], x + dx, -84, ROW_A + 55, 1)
x = 62                                                                    # the controller
box.box("dark", (164, 50, 100), (x, -31, ROW_A), 1.8)
box.box("grey", (164, 20, 66), (x, -65, ROW_A), 2)
box.box("dark", (84, 2.4, 52), (x - 36, -75.6, ROW_A), 1)
box.box("black", (62, 1.6, 31), (x - 36, -77.4, ROW_A + 5), .6)
box.box("black", (56, 2.4, 40), (x + 46, -75.6, ROW_A), 1.2)
for k in range(26):                                                       # air slots above and below
    for s in (1, -1):
        box.box("slot", (3, 12, .5), (x - 75 + k * 6, -64, ROW_A + s * 33), 0)
box.print("plc", (x, -77, ROW_A))
tag("-A1", x - 58, -77.2, ROW_A - 18.6, 20)
for s, name in ((1, "plc_in"), (-1, "plc_out")):
    box.box("black", (152, 3, 5.4), (x, -56.4, ROW_A + s * 36.4), .3)
    box.print(name, (x, -58.1, ROW_A + s * 36.4))
    for i in range(14):                                                   # plug-in terminal strip
        a = x - 67.6 + i * 10.4
        box.box("green", (10.1, 15, 11.5), (a, -60, ROW_A + s * 45), .7)
        box.terminal(a, -67.7, ROW_A + s * 45, 2.5)
        box.hole(a, -61, ROW_A + s * 50.8, 2.2)
        if i % 2 == 0 or i < 8:
            wire("wire24" if i != 2 or s < 0 else "earth", a, -61, ROW_A + s * 51, 1 if s > 0 else 2)
x = 184
box.box("dark", (44, 50, 100), (x, -31, ROW_A), 1.8)
box.box("grey", (44, 20, 66), (x, -65, ROW_A), 2)
box.box("dark", (38, 2.4, 58), (x, -75.6, ROW_A), 1)
box.print("di8", (x, -77, ROW_A))
tag("-A2", x, -77.2, ROW_A - 18.6, 20)
for i in range(8):
    box.box("lamp_off", (2.6, 1, 2.6), (x - 14 + i * 4, -77, ROW_A + 4), .3)
for i in range(4):
    for s in (1, -1):
        a = x - 15.6 + i * 10.4
        box.box("green", (10.1, 15, 11.5), (a, -60, ROW_A + s * 45), .7)
        box.terminal(a, -67.7, ROW_A + s * 45, 2.5)
        wire("wire24", a, -61, ROW_A + s * 51, 1 if s > 0 else 2)


# row B: four contactors, 45 x 57.5 x 73 mm with a coil for 230 V, and the overload relay
POLE = 8.6


def base(p):
    """Rear part with the foot for the rail."""
    for s in (-1, 1):
        p.box("dark", (45, 5, 9), (0, -2.8, s * 24.2), .8)
        for t in (-1, 1):
            p.box("dark", (8, 5, 7), (t * 17.5, -2.8, s * 25.2), 1.4)
            p.cyl("slot", 2.4, 5.4, (t * 17.5, -2.9, s * 25), sides=16, bevel=0)
        p.box("dark", (2.4, 33, 51), (s * 21.2, -21.5, 0), .6)
        p.box("dark", (44, 33, 2.4), (0, -21.5, s * 24.6), .6)
        for t in (-1, 1):                                                 # hooks that hold the front
            p.box("dark", (1.6, 7, 6), (s * 22.5, -33, t * 14), .4)
            p.box("slot", (.3, 4, 3), (s * 23.4, -33.5, t * 14), 0)
    p.box("dark", (43, 2.4, 50), (0, -5.6, 0), .5)
    p.box("grey", (14, 4, 5), (0, -2.6, -29), .8)


def cover(p, k):
    """Front part, hollow, with ten screw terminals."""
    for s in (-1, 1):
        p.box("dark", (2, 33, 57.5), (s * 21.5, -54, 0), .7)
        p.box("dark", (45, 33, 2), (0, -54, s * 27.75), .7)
        p.box("grey", (45, 1.6, 4.6), (0, -72.2, s * 14), .3)
        p.print(("contactor_low", "contactor_top")[s > 0], (0, -73.05, s * 14))
        for i in range(-2, 3):
            p.terminal(i * POLE, -72, s * 21.8, 2.75)
            p.hole(i * POLE, -62, s * 28.8, 2.6)
        for z in range(-20, 21, 5):
            p.box("dark", (.8, 15, 2.2), (s * 22.6, -52, z), .3)
        p.box("dark", (.6, 5, 50), (s * 22.6, -66, 0), .2)
        for i in range(-2, 3):
            p.box("slot", (4.4, 5, .4), (i * POLE, -47, s * 28.8), 0)
    p.box("dark", (45, 2.6, 57.5), (0, -70.6, 0), .7)
    p.box("grey", (40, 2, 21), (0, -72.4, 0), .7)
    p.box("slot", (9, .5, 8), (-11, -73.4, 5), .1)
    p.print("contactor_data", (7, -73.45, 3.6), scale=1.12)
    p.box("white", (16, .9, 5.1), (-9, -73.6, -5), .3)
    p.print("tag" + k, (-9, -74.1, -5), scale=.72)


NAMES = ("-K1", "-K2", "-K3", "-K4")
KX = (-196, -122, -48, 26)
for i, (name, x) in enumerate(zip(NAMES, KX)):
    p = Part(f"K{i + 1}")
    base(p)
    cover(p, name)
    p.done((x, 0, ROW_B), CAB)
    Part(f"K{i + 1}_plunger").box("accent", (7.6, 7, 4.6), (0, 0, 0), .8).done((x - 11, -71.6, ROW_B + 5), CAB)
    for j, c in enumerate(("brown", "black", "grey", "wire24", "red")):
        for s in (1, -1):
            wire("blue" if j == 4 and s < 0 else c, x + (j - 2) * POLE, -62, ROW_B + s * 28.6, 2 if s > 0 else 3, 2.0 if j < 3 else 1.2, random.uniform(-1.5, 1.5))
x = 108
box.box("dark", (45, 60, 76), (x, -36, ROW_B), 1.4)
box.box("grey", (45, 20, 44), (x, -72, ROW_B + 4), 1.8)
box.print("overload", (x, -82.1, ROW_B + 6))
box.cyl("white", 8.2, 1.6, (x - 11.5, -82.4, ROW_B + 8), sides=36, bevel=.4)
box.print("dial_f4", (x - 11.5, -83.3, ROW_B + 8), scale=.94)
box.lathe("blue", [(-83, 3.6), (-85.4, 3.4), (-85.8, 3), (-85.8, .1)], (x - 11.5, 0, ROW_B + 8), "y", 24)
box.box("white", (.8, .4, 3), (x - 11.2, -86, ROW_B + 9.6), 0)
for dx, c in ((4, "green"), (11, "red"), (18, "blue")):
    box.lathe("black", [(-81.8, 3.1), (-82.8, 3.1), (-82.8, 2.6), (-81.8, 2.6)], (x + dx, 0, ROW_B + 11), "y", 20, True)
    box.cyl(c, 2.4, 3.4, (x + dx, -83.2, ROW_B + 11), sides=20, bevel=.5)
tag("-F4", x - 10, -82.2, ROW_B - 12, 16)
for j, c in enumerate(("brown", "black", "grey")):
    for s in (1, -1):
        box.terminal(x + (j - 1) * 14, -66.2, ROW_B + s * 32, 3.9)
        box.hole(x + (j - 1) * 14, -54, ROW_B + s * 38.1, 3.2)
        wire(c, x + (j - 1) * 14, -54, ROW_B + s * 38, 2 if s > 0 else 3, 2.0)
for i, x in enumerate((176, 199, 222)):                                     # relays in their sockets
    box.extrude("grey", [(-6, -39), (-34, -39), (-36, -37), (-36, -20), (-28, -18), (-28, 18), (-36, 20), (-36, 37), (-34, 39), (-6, 39)], 15.6, x, ROW_B)
    box.box("dark", (13, 40, 33), (x, -48, ROW_B), 1.2)
    box.box("black", (13.4, 6, 33.4), (x, -31, ROW_B), .6)
    box.print("relay", (x, -68.2, ROW_B - 1), scale=.94)
    box.box("lamp_off", (3, 1, 2), (x + 3, -68, ROW_B + 13.4), .3)
    box.box("dark", (4, 44, 1.6), (x, -50, ROW_B + 17.6), .4)
    for s in (1, -1):
        for dx in (-3.8, 3.8):
            box.terminal(x + dx, -36.2, ROW_B + s * 30, 2.3)
            box.hole(x + dx, -24, ROW_B + s * 39.1, 1.9)
            wire(("wire24", "red")[dx > 0], x + dx, -24, ROW_B + s * 39, 2 if s > 0 else 3)
tag("-K5", 176, -36.2, ROW_B - 21.4, 13)

# row C: terminals. Six for the motor, two for earth, three for neutral, then 24 V
kinds = ["duct"] * 6 + ["earth"] * 2 + ["blue"] * 3 + ["duct"] * 14
MARKS = ["U1", "V1", "W1", "U2", "V2", "W2", "PE", "PE", "N", "N", "N"] + [str(i) for i in range(1, 15)]
SHAPE = [(-5, -29), (-27, -29), (-30, -27), (-38, -24), (-39, -14), (-45, -11), (-45, 11), (-39, 14), (-38, 24), (-30, 27), (-27, 29), (-5, 29)]
END = [(-3, -31), (-46, -31), (-49, -28), (-49, 28), (-46, 31), (-3, 31)]
x = -196
MOTOR_X = []
box.extrude("dark", [(-3, -25), (-32, -25), (-35, -22), (-35, 22), (-32, 25), (-3, 25)], 9.5, x - 12, ROW_C)
box.screw((x - 12, -35.6, ROW_C + 10), 3)
for i, c in enumerate(kinds):
    w = 11 if i < 8 else 6.4
    box.extrude(c, SHAPE, w - .5, x, ROW_C)
    if c == "earth":
        box.box("yellow", (w - .4, 1, 9), (x, -45.1, ROW_C - 5), 0)
    for s in (1, -1):
        box.cyl("slot", w * .37, .5, (x, -38.6, ROW_C + s * 19), sides=16, bevel=0)
        box.screw((x, -38, ROW_C + s * 19), w * .30, "brass")
        box.hole(x, -20, ROW_C + s * 29.1, w * .28)
    wide = 9 if i < 8 else 6
    box.box("white", (wide * .92, 1, 5.6), (x, -45.4, ROW_C + 5), .2)
    box.print("x_" + MARKS[i], (x, -46, ROW_C + 5), scale=.92)
    if i < 6:
        MOTOR_X.append(x)
    wire(("brown", "black", "grey")[i % 3] if i < 6 else {"earth": "earth", "blue": "blue"}.get(c, "wire24"), x, -20, ROW_C + 29, 3, 2.0 if i < 8 else 1.2, bend=random.uniform(-1, 1))
    x += w
    if i in (5, 7, 10):
        box.extrude("dark", SHAPE, .8, x - w / 2 - .25, ROW_C)
box.extrude("dark", [(-3, -25), (-32, -25), (-35, -22), (-35, 22), (-32, 25), (-3, 25)], 9.5, x + 2, ROW_C)
box.screw((x + 2, -35.6, ROW_C + 10), 3)
tag("-X1", -208, -35.8, ROW_C - 9, 9.4)
# glands in the floor of the cabinet, and the cores that fan out from them
for gx, r, c in ((-160, 15, "cable"), (-60, 10, "duct")):
    box.cyl(c, r + 2, 8, (gx, -60, -391), "z", 6, 1)
    box.cyl(c, r, 14, (gx, -60, -382), "z", 24, 2.4)
    box.cyl(c, r + 2, 8, (gx, -60, -405), "z", 6, 1)
    box.cyl(c, r, 16, (gx, -60, -416), "z", 24, 3)
for i, mx in enumerate(MOTOR_X):
    a = i * math.pi / 3
    wires.tube(("brown", "black", "grey")[i % 3], [(mx, -20, ROW_C - 26), (mx, -20, ROW_C - 34), (mx, -26, ROW_C - 44), (-160 + (mx + 163) * .55, -56 + 8 * math.sin(a), -300), (-160 + 6 * math.cos(a), -60 + 6 * math.sin(a), -345), (-160 + 5 * math.cos(a), -60 + 5 * math.sin(a), -376)], 2.0)
    wires.cyl("grey", 2.6, 5, (mx, -20, ROW_C - 31), "z", 10, .3)
wires.tube("earth", [(-130, -20, ROW_C - 26), (-130, -20, ROW_C - 36), (-133, -34, ROW_C - 60), (-156, -57, -330), (-160, -60, -376)], 2.0)
wires.tube("cable", [(-160, -60, -346), (-160, -60, -362), (-160, -60, -384)], 10, 16)
for i in range(6):
    sx = -79 + i * 6.4
    a = i * math.pi / 3
    wires.tube("wire24", [(sx, -20, ROW_C - 26), (sx, -20, ROW_C - 34), (sx, -26, ROW_C - 44), (-60 + (sx + 60) * .5, -58, -300), (-60 + 4 * math.cos(a), -60 + 4 * math.sin(a), -345), (-60 + 3 * math.cos(a), -60 + 3 * math.sin(a), -376)], 1.2)
wires.tube("duct", [(-60, -60, -344), (-60, -60, -362), (-60, -60, -384)], 6, 12)
# earth strap from the plate to the door
box.cyl("brass", 6, 3, (-W / 2 + 40, -1, -330), sides=6, bevel=.4)
wires.tube("earth", [(-W / 2 + 40, -4, -330), (-W / 2 + 36, -40, -336), (-W / 2 + 18, -150, -362), (-W / 2 + 14, FRONT - 20, -350), (-W / 2 - 1, FRONT - 70, -330)], 2.6, 8)
box.done(parent=CAB)
wires.done(parent=CAB)

# the door, open
door = Part("Door")
door.box("sheet", (W, 2, H), (W / 2, -17, 0), .8, grid=20)
for s in (-1, 1):
    door.box("sheet", (2, 17, H), (W / 2 + s * (W / 2 - 1), -9, 0), .8, grid=30)
    door.box("sheet", (W, 17, 2), (W / 2, -9, s * (H / 2 - 1)), .8, grid=30)
    door.box("rubber", (9, 5, H - 26), (W / 2 + s * (W / 2 - 13), -13.6, 0), 1.6)   # foamed seal
    door.box("rubber", (W - 26, 5, 9), (W / 2, -13.6, s * (H / 2 - 13)), 1.6)
    door.box("zinc", (16, 9, H - 90), (W / 2 + s * (W / 2 - 42), -11.5, 0), 1)       # perforated bars
    for k in range(28):
        door.cyl("slot", 2.6, .5, (W / 2 + s * (W / 2 - 42), -6.9, -338 + k * 25), sides=10, bevel=0)
door.box("duct", (300, 2, 190), (W / 2, 14, -190), 1)                         # pocket for the circuit diagrams
door.box("duct", (300, 28, 2), (W / 2, 0, -284), .8)
for s in (-1, 1):
    door.box("duct", (2, 28, 190), (W / 2 + s * 149, 0, -190), .8)
door.box("paper", (212, 5, 200), (W / 2 - 14, 4, -170), .3)
door.box("paper", (206, 2, 196), (W / 2 + 12, 9, -174), .3)
door.cyl("zinc", 11, 26, (W - 34, -6, 0), sides=24)                          # lock and its bolt
door.box("zinc", (44, 3, 16), (W - 24, 5, 0), 1)
door.cyl("black", 14, 4, (W - 34, -20, 0), sides=32, bevel=1)
door.cyl("slot", 6, .6, (W - 34, -22.2, 0), sides=20, bevel=0)
door.cyl("steel", 2.2, 5, (W - 34, -21, 0), sides=12)
door.print("danger", (W / 2, -18.2, 250), scale=1.6)
o = door.done((-W / 2 - 5, FRONT - 6, 0), CAB)
o.rotation_euler.z = math.radians(-95)

# lamps of the controller, one object each so the website can switch them
px = 62
Part("LED_run").box("lamp_off", (3.4, 1.2, 3.4), (0, 0, 0), .4).done((px + 5, -76.6, ROW_A - 20), CAB)
for i in range(6):
    Part(f"LED_I{i}").box("lamp_off", (3.4, 1.2, 3.4), (0, 0, 0), .4).done((px + 26 + i * 8, -77, ROW_A + 7), CAB)
    Part(f"LED_Q{i}").box("lamp_off", (3.4, 1.2, 3.4), (0, 0, 0), .4).done((px + 26 + i * 8, -77, ROW_A - 7), CAB)
Part("Screen").box("black", (56, .6, 25), (0, 0, 0), 0).done((px - 36, -78.4, ROW_A + 5), CAB)

# ------------------------------------------------------------------ the base
floor = Part("Base")
BW, BD = 1420, 620
floor.box("wood", (BW, BD, 5.4), (0, -110, -2.7), 1, grid=16)
for i in range(6):
    floor.box(("ply_b", "ply_a")[i % 2], (BW - .6, BD - .6, 5.4), (0, -110, -8.1 - i * 5.4), .3)
for sx in (-1, 1):
    for sy in (-1, 1):
        floor.cyl("rubber", 22, 14, (sx * (BW / 2 - 70), -110 + sy * (BD / 2 - 60), -44), "z", 28, 2)
    # two slotted aluminium posts carry the cabinet
    px = -330 + sx * 200
    for a in (-1, 1):
        for b in (-1, 1):
            floor.box("alu", (15, 15, 760), (px + a * 12.5, 98 + b * 12.5, 382), 1.4, grid=60)
    floor.box("slot", (30, 30, 758), (px, 98, 382), 0)
    floor.box("dark", (40, 40, 3), (px, 98, 763), 1)
    floor.box("alu", (90, 90, 8), (px, 98, 4), 1.4)
    for t in (-1, 1):
        for b in (-1, 1):
            floor.cyl("steel", 5, 5, (px + t * 33, 98 + b * 33, 10), "z", 20, .8)
            floor.cyl("slot", 2.6, .5, (px + t * 33, 98 + b * 33, 12.6), "z", 6, 0)
# the two cables, from the glands along the board
cab = lambda x, y, z: (x - 330, y + 60, z + 470)
floor.tube("cable", [cab(-160, -60, -418), cab(-160, -62, -442), (-474, -26, 14), (-390, -120, 10.5), (-130, -170, 10.5), (60, -120, 10.5), (165, 0, 10.5), (196, 84, 24), (194, 128, 110), (206, 142, 210), (240, 117, 246), (272, 92.6, 250), (288, 80, 250)], 10.2, 16, 8)
floor.tube("duct", [cab(-60, -60, -420), cab(-60, -62, -446), (-380, -52, 10), (-270, -215, 6.4), (-40, -276, 6.4), (50, -262, 6.4), (100, -266, 16), (126, -269, 28)], 6, 12, 8)
floor.done()

# ------------------------------------------------------------------ the motor, frame size 112 M: the shaft is 112 mm above the ground
MOTOR = place("Motor", None, (365, 20, 113))
MOTOR.rotation_euler.z = math.radians(-38)
m = Part("Stator")
R = 111
m.lathe("motor", [(-104, 60), (-104, 88), (92, 88), (92, 60)], sides=64)
for i in range(-8, 9):                                                      # cooling fins: level at the sides, upright above and below
    o = i * 8.6
    tip = math.sqrt(R * R - o * o)
    root = math.sqrt(86 * 86 - min(abs(o), 80) ** 2)
    for s in (-1, 1):
        mid, long = s * (tip + root) / 2, tip - root + 4
        m.box("motor", (194, long, 2.6), (-6, mid, o), .7)
        if s < 0 or abs(o) > 62:
            m.box("motor", (194, 2.6, long), (-6, o, mid), .7)
for a in (45, 135, 225, 315):                                               # corners with the long bolts
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    m.box("motor", (194, 15, 15), (-6, 92 * c, 92 * s), 3, turn=Matrix.Rotation(math.radians(a), 4, "X"))
    m.cyl("steel", 5.4, 5, (116, 97 * c, 97 * s), "x", 6, .8)
    m.cyl("steel", 7, 1.4, (113, 97 * c, 97 * s), "x", 20, .3)
m.lathe("motor", [(88, 60), (88, 105), (90, 107), (108, 107), (112, 104), (113, 92), (117, 70), (118, 58), (126, 50), (133, 47), (134, 45), (134, 20)], sides=72)   # end shield
for k in range(8):
    a = math.pi / 8 + k * math.pi / 4
    m.box("motor", (10, 4, 40), (117, 73 * -math.sin(a), 73 * math.cos(a)), 1.4, turn=Matrix.Rotation(a, 4, "X"))
m.lathe("rubber", [(133, 26), (136, 24), (136.6, 15), (133, 14.4)], sides=36)
m.lathe("motor", [(-104, 70), (-104, 105), (-112, 105), (-112, 70)], sides=64)
m.lathe("motor_dark", [(-106, 108.4), (-106, 110), (-178, 110), (-186, 107), (-190, 100), (-190.6, 24), (-190.6, .1)], sides=72)                               # fan cover
for ring in range(5):
    r = 32 + ring * 15
    n = 8 + ring * 4
    for k in range(n):
        a = 2 * math.pi * k / n
        m.cyl("slot", 4.6, .5, (-190.8, r * math.cos(a), r * math.sin(a)), "x", 6, 0)
for k in range(4):
    a = math.radians(45 + k * 90)
    m.cyl("steel", 4, 3, (-116, 110.6 * math.cos(a), 110.6 * math.sin(a)), "x", 12, .6)
for sx in (-1, 1):                                                          # feet, 190 x 140 mm between the holes
    for sy in (-1, 1):
        fx = -6 + sx * 70
        m.box("motor", (44, 50, 13), (fx, sy * 89, -106.4), 3)
        m.box("motor", (34, 22, 40), (fx, sy * 70, -86), 4, turn=Matrix.Rotation(sy * -.5, 4, "X"))
        for t in (-1, 1):
            m.box("motor", (5, 34, 30), (fx + t * 15, sy * 82, -92), 1.6, turn=Matrix.Rotation(sy * -.5, 4, "X"))
        m.cyl("steel", 8.5, 7, (fx, sy * 100, -95), "z", 6, 1)
        m.cyl("steel", 12, 2, (fx, sy * 100, -99), "z", 28, .4)
        m.cyl("steel", 4.6, 5, (fx, sy * 100, -89.4), "z", 16, .6)
m.box("motor", (112, 106, 16), (-22, 0, 104), 3)                             # terminal box
m.box("motor", (124, 118, 44), (-22, 0, 134), 6, 0)
m.box("rubber", (122, 116, 2), (-22, 0, 156.6), .4)
m.box("motor", (126, 120, 10), (-22, 0, 162), 4)
m.box("motor", (92, 86, 4), (-22, 0, 168), 1.8)
for sx in (-1, 1):
    for sy in (-1, 1):
        m.cyl("motor", 8, 12, (-22 + sx * 54, sy * 51, 162), "z", 24, 1.4)
        m.cyl("steel", 4.6, 4, (-22 + sx * 54, sy * 51, 169), "z", 20, .8)
        m.cyl("slot", 2.4, .5, (-22 + sx * 54, sy * 51, 171.1), "z", 6, 0)
m.cyl("motor", 21, 6, (-86, 0, 137), "x", 32, 1.4)                           # cable gland M32, and a plug beside it
m.cyl("dark", 19, 9, (-92, 0, 137), "x", 6, 1.2)
m.cyl("dark", 16.4, 14, (-102, 0, 137), "x", 28, 3)
m.cyl("dark", 13, 5, (-86, -42, 137), "x", 6, 1)
m.lathe("steel", [(-3.4, 9), (0, 5.6), (3.4, 9), (3.4, 13), (0, 15.6), (-3.4, 13)], (58, 0, 126), "x", 28, True)                                                   # lifting eye
m.cyl("steel", 7, 6, (58, 0, 110), "z", 20, 1)
m.box("motor", (104, 12, 58), (-6, -108, 14), 2)                             # rating plate on its pad
m.box("alu", (97, 1, 51), (-6, -114.4, 14), .3)
m.print("plate", (-6, -115.05, 14))
for sx in (-1, 1):
    m.cyl("steel", 1.7, 1.4, (-6 + sx * 45.4, -115, 14), sides=14, bevel=.5)
# guard in front of the fan
for r, gx in ((101, 140), (101, 176), (101, 208), (80, 214), (58, 216), (36, 217), (14, 217.6)):
    m.lathe("steel", [(gx + 1.5 * math.cos(t), r + 1.5 * math.sin(t)) for t in (k * math.pi / 3 for k in range(6))], sides=72, ring=True)
for k in range(8):
    a = math.pi / 8 + k * math.pi / 4
    c, s = math.cos(a), math.sin(a)
    m.tube("steel", [(112, 101 * c, 101 * s), (160, 101 * c, 101 * s), (204, 101 * c, 101 * s), (212, 93 * c, 93 * s), (215, 70 * c, 70 * s), (217, 14 * c, 14 * s)], 1.7, 6, 4)
m.done(parent=MOTOR)
r = Part("Rotor")
r.lathe("steel", [(-20, 14), (57, 14), (60, 12.6)], sides=40)                                 # shaft, 28 x 60 mm
r.box("steel", (40, 8, 3), (30, 0, 14.4), .5)                                                  # feather key
r.lathe("alu", [(18, 15), (18, 27), (21, 30), (54, 30), (58, 27), (58, 15)], sides=48)          # fan hub
r.lathe("accent", [(56, 28), (61, 27), (68, 20), (71, 10), (72, .1)], sides=48)                 # cap
for k in range(7):
    a = 2 * math.pi * k / 7
    r.blade("alu", a, 28, 94, 38)
r.done((134, 0, 0), MOTOR)

# ------------------------------------------------------------------ the operator station
DESK = place("Station", None, (270, -300, 52))
DESK.rotation_euler.z = math.radians(-6)
st = Part("Station_box")
st.box("yellow", (270, 116, 54), (0, 0, -20), 8, grid=20)
st.box("black", (264, 110, 3), (0, 0, 8), 1)
st.box("yellow", (270, 116, 20), (0, 0, 20), 7, grid=20)
st.box("dark", (258, 104, 8), (0, 0, -48), 2)
st.box("white", (252, 80, 1.4), (0, 0, 30.4), .4)
flat = Matrix.Rotation(-math.pi / 2, 4, "X")
st.print("station", (0, -30, 31.2), flat)
for sx in (-1, 1):
    for sy in (-1, 1):
        st.cyl("steel", 4.4, 3, (sx * 122, sy * 47, 30), "z", 20, .8)
        st.box("slot", (6, 1.1, .5), (sx * 122, sy * 47, 31.6), 0, turn=Matrix.Rotation(sx * .7 + sy, 4, "Z"))
BUTTONS = {"left": -90, "stop": -38, "right": 14, "estop": 86}
for name, bx in BUTTONS.items():
    big = name == "estop"
    if big:
        st.cyl("yellow", 30, 2, (bx, 8, 31.6), "z", 56, .6)
    st.lathe("dark" if big else "silver", [(30.6, 13.6), (30.6, 17.6 if not big else 19), (33, 17.6 if not big else 19), (35.6, 16), (36.2, 14.6), (35.6, 13.6)], (bx, 8, 0), "z", 48, True)
    st.cyl("black", 14, 2, (bx, 8, 32), "z", 32, 0)
st.cyl("dark", 13, 8, (-139, 12, -22), "x", 6, 1.2)
st.cyl("dark", 11, 14, (-148, 12, -22), "x", 28, 3)
st.done(parent=DESK)
for name, bx in BUTTONS.items():
    p = Part(f"Button_{name}")
    if name == "estop":
        p.cyl("red", 11, 14, (0, 0, 5), "z", 28, 1)
        p.lathe("red", [(7, 15), (9, 19), (12, 23.4), (16, 25), (20, 24.6), (23, 21), (24.4, 15), (24.8, .1)], axis="z", sides=56)
        for k in range(3):                                                  # arrows: turn to release
            a = 2 * math.pi * k / 3
            p.box("white", (8, 1.6, .5), (14 * -math.sin(a), 14 * math.cos(a), 24.7), .1, turn=Matrix.Rotation(a, 4, "Z"))
    else:
        c = {"left": "white", "stop": "red", "right": "white"}[name]
        p.lathe(c, [(-3, 13), (5.6, 13), (7, 12.2), (7.4, 11), (6.9, 6), (6.8, .1)], axis="z", sides=40)
        if name != "stop":
            s = -1 if name == "left" else 1
            p.box("ink", (10, 1.8, .5), (-s * 1, 0, 6.95), 0)
            for t in (-1, 1):
                p.box("ink", (6, 1.8, .5), (s * 2.4, t * 1.9, 6.95), 0, turn=Matrix.Rotation(-s * t * .75, 4, "Z"))
        else:
            p.lathe("white", [(6.7, 4), (7.1, 4), (7.1, 5.6), (6.7, 5.6)], axis="z", sides=32, ring=True)
    p.done((bx, 8, 34), DESK)

# ------------------------------------------------------------------ the contactor that comes apart
OPEN = place("Open", None, (0, 0, 3000))
p = Part("X_base")
base(p)
p.done(parent=OPEN)


def e_core(p, back, tip):
    """Iron core shaped like an E, made of sheets."""
    d = 1 if tip > back else -1
    for i in range(11):
        x = -6.5 + i * 1.3
        for z, h, y0, y1 in ((0, 42, back, back + d * 6), (-17.5, 7, back + d * 6, tip), (0, 12, back + d * 6, tip), (17.5, 7, back + d * 6, tip)):
            p.box("lamination", (1.16, abs(y1 - y0), h), (x, (y0 + y1) / 2, z), 0)
    for z in (-17.5, 0, 17.5):
        for s in (-1, 1):
            p.cyl("steel", 1.5, .8, (s * 7.3, back + d * 3, z), "x", 14, .3)


p = Part("X_core")
e_core(p, -7, -21)
for z in (-17.5, 17.5):                                                      # copper rings keep it quiet with alternating current
    for a, b, w, h in ((0, 1, 10, 1.4), (0, -1, 10, 1.4), (1, 0, 1.4, 4), (-1, 0, 1.4, 4)):
        p.box("copper", (w, 2.2, h), (a * 5.2, -20.4, z + b * 2.4), .3)
p.done(parent=OPEN)
p = Part("X_coil")
for y in (-13, -24):                                                        # bobbin with a square hole for the core
    for a, b, w, h in ((0, 1, 31, 6.4), (0, -1, 31, 6.4), (1, 0, 7.6, 14), (-1, 0, 7.6, 14)):
        p.box("white", (w, 1.5, h), (a * 11.6, y, b * 10.1), .4)
for a, b, w, h in ((0, 1, 18, 1.6), (0, -1, 18, 1.6), (1, 0, 1.6, 14), (-1, 0, 1.6, 14)):
    p.box("white", (w, 10, h), (a * 8.3, -18.5, b * 7.5), .3)
loop = [(x * 11.4 + dx, z * 11.4 + dz) for x, z, dx, dz in ((1, 1, 1.6, -1), (1, 1, -1, 1.6), (-1, 1, 1, 1.6), (-1, 1, -1.6, -1), (-1, -1, -1.6, 1), (-1, -1, 1, -1.6), (1, -1, -1, -1.6), (1, -1, 1.6, 1))]
p.tube("winding", [(q[0], -14.4 - (n * 8 + k) * .137, q[1]) for n in range(8) for k, q in enumerate(loop)], .56, 6, 2)
p.box("winding", (22, 9, 22), (0, -18.5, 0), 1)
for s, z in ((1, 14), (1, -14)):
    p.box("brass", (4, 1, 12), (17.2, -25, z + (6 if z > 0 else -6)), .3)
    p.box("brass", (7, 1, 4), (14, -25, z), .3)
p.box("white", (22, .8, 6), (0, -24.4, 10), .2)
p.print("coil", (0, -24.9, 10), scale=.9)
p.done(parent=OPEN)
p = Part("X_spring")
for z in (-10.5, 10.5):
    p.tube("steel", [(3.4 * math.cos(a * .7), -25.6 - a * .22, z + 3.4 * math.sin(a * .7)) for a in range(0, 46)], .5, 6, 2)
p.done(parent=OPEN)
p = Part("X_armature")
e_core(p, -40.8, -26.8)
p.done(parent=OPEN)
p = Part("X_carrier")
p.box("black", (38, 4, 24), (0, -43, 0), 1)
for i in range(4):                                                          # cages for the four bridges
    x = (i - 2) * POLE
    for s in (-1, 1):
        p.box("black", (1.4, 16, 8), (x + s * 3.5, -52, 0), .3)
    p.box("black", (8.2, 2, 8), (x, -60, 0), .4)
p.box("black", (7, 18, 5), (14.6, -53, 0), .6)
p.box("black", (5, 8, 5), (-11, -64, 5), .5)
p.box("accent", (7.6, 5, 4.6), (-11, -69.4, 5), .8)
p.done(parent=OPEN)
p = Part("X_bridge")
for i in range(4):                                                          # three phases and the auxiliary contact
    x, w = (i - 2) * POLE, 4.8 if i < 3 else 3
    p.box("copper", (w, 1.2, 25), (x, -53, 0), .4)
    p.box("copper", (w, 1.4, 6), (x, -53.6, 0), .5)
    for s in (-1, 1):
        p.cyl("silver", w * .44, 1.2, (x, -51.9, s * 10.4), sides=20, bevel=.4)
    p.tube("steel", [(x + 1.9 * math.cos(a * .8), -54.2 - a * .12, 1.9 * math.sin(a * .8)) for a in range(0, 38)], .32, 5, 2)
p.done(parent=OPEN)
p = Part("X_fixed")
for i in range(5):
    x, w = (i - 2) * POLE, 5 if i < 3 else 3.4
    for s in (-1, 1):
        if i < 4:
            p.box("copper", (w, 1.2, 13), (x, -46.6, s * 14.6), .4)
            p.cyl("silver", w * .44, 1.2, (x, -47.6, s * 10.4), sides=20, bevel=.4)
            p.box("copper", (w, 14, 1.2), (x, -53, s * 20.6), .4)
        p.box("brass", (6.6, 6, 8.4), (x, -62, s * 22.4), .6)
        p.box("zinc", (6.4, 1, 7.6), (x, -66, s * 22), .3)
        p.cyl("steel", 1.6, 9, (x, -65, s * 21.8), sides=12, bevel=.3)
p.done(parent=OPEN)
p = Part("X_cover")
cover(p, "-K3")
p.done(parent=OPEN)

# ------------------------------------------------------------------ the three windings, which the page turns from star to delta
WIND = place("Wind", None, (0, 0, 6000))
CORNER = 105                                  # from the middle to U1, V1 and W1
p = Part("W_board")
p.box("ply_a", (364, 15, 254), (0, 14, 18), 1, 14).box("dark", (350, 8, 240), (0, 4, 18), 3, 10)
p.box("ply_b", (300, 110, 16), (0, 8, -117), 2, 14)
corners = [(CORNER * math.cos(math.radians(a)) - 28, CORNER * math.sin(math.radians(a)) - 8) for a in (90, 330, 210)]
for i, (x, z) in enumerate(corners):
    p.cyl("brass", 9, 6, (x, -3, z), sides=32).cyl("brass", 4.5, 26, (x, -16, z), sides=24)
    p.print("w_" + ("U1", "V1", "W1")[i], ((x, x + 18, x - 18)[i], -.4, z + (24 if i == 0 else -27)))
for x in (-164, 164):
    for z in (-92, 128):
        p.screw((x, -1, z), 4)
p.lathe("steel", [(-3, 36), (-3, 40), (3, 40), (3, 36)], (112, -3, 62), "y", 64, True).cyl("white", 36, 1.6, (112, -.6, 62), sides=64, bevel=.3)
p.print("compass", (112, -1.55, 62), scale=.98)
p.print("w_B", (112, -.4, 8), scale=.8)
p.done(parent=WIND)
for k, (x, z) in zip("UVW", corners):
    p = Part(f"W_{k}")
    p.box("lamination", (78, 13, 13), (0, 0, 0), .8)
    for s in (-1, 1):
        p.box("white", (3.5, 42, 42), (s * 33, 0, 0), 4).cyl("brass", 4.6, 7, (s * 41, 0, 0), "x", 20)
    wave = [(-31 + i * 62 / 78, 17.2 + 1.7 * abs(math.sin(math.pi * i / 6))) for i in range(79)]
    p.lathe("winding", wave, sides=40)
    p.box("white", (14, 1, 14), (0, -19.4, 0), .3).print("coil_" + k, (0, -20, 0), scale=.96)
    o = p.done(((x - 28) / 2, -25, (z - 8) / 2), WIND)
    o.rotation_euler.y = -math.atan2(z + 8, x + 28)
p = Part("W_node")
p.cyl("copper", 8, 8, (0, 0, 0), sides=32).cyl("steel", 3.4, 11, (0, 0, 0), sides=20)
p.done((-28, -25, -8), WIND)
p = Part("W_lead")
p.cyl("copper", 2.5, 1000, (0, 0, 0), "x", 14, 0)
p.done((0, -400, 0), WIND)
p = Part("W_needle")
for mat, s in (("accent", 1), ("steel", -1)):
    p.box(mat, (4.5, 1.6, 26), (0, 0, s * 13), .5)
p.cyl("brass", 4, 5, (0, 0, 0), sides=24)
p.done((112, -6, 62), WIND)

# ------------------------------------------------------------------ soft shadows, stored in the vertices
scene = bpy.context.scene
meshes = [o for o in scene.objects if o.type == "MESH"]
tri = {}
for o in meshes:
    for f in o.data.polygons:
        k = o.name + " " + o.data.materials[f.material_index].name
        tri[k] = tri.get(k, 0) + len(f.vertices) - 2
print("MOST", sorted(((n, k) for k, n in tri.items()), reverse=True)[:26])
print("TRIANGLES", sum(len(f.vertices) - 2 for o in meshes for f in o.data.polygons), "OBJECTS", len(meshes))
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    o.data.color_attributes.new("Shade", "BYTE_COLOR", "CORNER")
    o.data.color_attributes.active_color_index = o.data.color_attributes.render_color_index = 0
scene.render.engine = "CYCLES"
scene.world = scene.world or bpy.data.worlds.new("World")
scene.world.light_settings.distance = .11
scene.cycles.samples = 8 if FAST else 400
scene.render.bake.target = "VERTEX_COLORS"
# the contactor gets its shadows while it is apart, otherwise its inside would be black
spread = {o: Vector((0, -i * .12, 0)) for i, o in enumerate(o for o in meshes if o.name.startswith("X_"))}
for o, away in spread.items():
    o.location += away
nodes = bpy.data.materials["print"].node_tree                                # a label lies on a surface and must not shade it
output, clear = next(n for n in nodes.nodes if n.type == "OUTPUT_MATERIAL"), nodes.nodes.new("ShaderNodeBsdfTransparent")
paint = output.inputs["Surface"].links[0].from_socket
nodes.links.new(clear.outputs[0], output.inputs["Surface"])
bpy.ops.object.bake(type="AO")
nodes.links.new(paint, output.inputs["Surface"])
nodes.nodes.remove(clear)
for o, away in spread.items():
    o.location -= away
for o in meshes:  # keep some light in the corners; faces that are pressed together would turn black
    shade = o.data.color_attributes[0].data
    values = [0.0] * (len(shade) * 4)
    shade.foreach_get("color", values)
    values = [1 if i % 4 == 3 else .22 + .78 * v for i, v in enumerate(values)]
    for f in o.data.polygons:
        if o.data.materials[f.material_index].name == "print":
            for i in f.loop_indices:
                values[i * 4:i * 4 + 3] = .92, .92, .92
    shade.foreach_set("color", values)

OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "cabinet.blend"))
bpy.ops.export_scene.gltf(filepath=str(OUT / "cabinet.glb"), export_apply=True, export_yup=True, export_texcoords=True, export_extras=True, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
bpy.ops.export_scene.fbx(filepath=str(OUT / "cabinet.fbx"), object_types={"EMPTY", "MESH"}, use_mesh_modifiers=True, colors_type="LINEAR",
                         apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, bake_anim=False)
# Blender writes the folder of this computer into the file; blank it out, the length has to stay the same
fbx = (OUT / "cabinet.fbx").read_bytes()
for folder in {str(OUT.resolve()), OUT.resolve().as_posix()}:
    fbx = fbx.replace(folder.encode(), b"x" * len(folder.encode()))
(OUT / "cabinet.fbx").write_bytes(fbx)
(OUT / "materials.json").write_text(json.dumps({"all": [{"name": n, "colour": "#" + c, "rough": r, "metal": m, "skin": k} for n, (c, r, m, k) in MATERIALS.items()]}))
print("WROTE", (OUT / "cabinet.glb").stat().st_size)
