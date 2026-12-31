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

# name: colour (sRGB hex), roughness, metal
MATERIALS = {
    "sheet": ("c9ccc8", .5, 0), "plate": ("cdd1d2", .5, .35), "rail": ("d3d6d8", .42, .55), "duct": ("a9adae", .6, 0), "slot": ("4b4f51", .8, 0),
    "white": ("e6e4dc", .45, 0), "grey": ("8b9092", .5, 0), "dark": ("383c40", .5, 0), "black": ("1e2022", .42, 0),
    "steel": ("b9bdc0", .28, 1), "brass": ("c9a45a", .3, 1), "copper": ("c98a66", .34, 1), "silver": ("dfe2e4", .2, 1),
    "winding": ("9a4a2c", .42, .5), "lamination": ("8d9296", .4, .85), "red": ("c0281f", .35, 0), "yellow": ("e8b414", .42, 0),
    "green": ("2f7d4f", .4, 0), "blue": ("2f62a0", .42, 0), "earth": ("7fae2c", .45, 0), "brown": ("6b3f22", .45, 0),
    "wire24": ("27406f", .45, 0), "motor": ("3f6a5c", .45, .1), "motor_dark": ("2c4b41", .5, .1), "accent": ("a8432f", .45, 0),
    "top": ("e9e4d8", .55, 0), "ply_a": ("d2b48a", .7, 0), "ply_b": ("a98458", .75, 0), "ink": ("22262a", .7, 0),
    "paper": ("f4f2ea", .7, 0), "lamp_off": ("3c4a40", .3, 0), "rubber": ("1c1d1f", .85, 0), "cable": ("2b2d30", .6, 0),
}


def linear(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    colour, rough, metal = MATERIALS[name]
    m = bpy.data.materials.new(name)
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

    def add(self, bm, mat, matrix=Matrix()):
        if mat not in self.slots:
            self.slots.append(mat)
        for f in bm.faces:
            f.material_index, f.smooth = self.slots.index(mat), True
        bm.transform(matrix)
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

    def cyl(self, mat, r, h, at, axis="y", sides=20, bevel=.6, r2=None, turn=Matrix()):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r if r2 is None else r2, depth=h)
        if bevel:
            caps = [e for e in bm.edges if any(len(f.verts) > 4 for f in e.link_faces)]
            bmesh.ops.bevel(bm, geom=caps, offset=min(bevel, h * .45, r * .45), segments=2, profile=.5, affect="EDGES")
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

    def tube(self, mat, points, r, sides=6, steps=5):
        """A wire through the points."""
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
            for i in range(sides):
                bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, mat)

    def text(self, mat, words, size, at, turn=Matrix(), align="CENTER"):
        curve = bpy.data.curves.new("t", "FONT")
        curve.body, curve.size, curve.align_x, curve.align_y, curve.resolution_u = words, size, align, "CENTER", 1
        o = bpy.data.objects.new("t", curve)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(mesh)
        return self.add(bm, mat, Matrix.Translation(at) @ turn @ Matrix.Rotation(math.pi / 2, 4, "X"))

    def screw(self, at, r=3.4, mat="steel"):
        x, y, z = at
        self.cyl(mat, r, 2, at, sides=14, bevel=.4)
        return self.box("slot", (r * 1.5, .5, .9), (x, y - 1, z), 0, turn=Matrix.Rotation(random.uniform(0, 3), 4, "Y"))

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
box.box("plate", (W - 40, 3, H - 40), (0, 2, 0), .5, grid=14)
box.box("sheet", (W, 3, H), (0, 14, 0), .8)
for s in (-1, 1):
    box.box("sheet", (3, D, H), (s * (W / 2 - 1.5), 14 - D / 2, 0), .8, grid=20)
    box.box("sheet", (W, D, 3), (0, 14 - D / 2, s * (H / 2 - 1.5)), .8, grid=20)
    box.box("sheet", (16, 3, H), (s * (W / 2 - 8), 14 - D, 0), 1)          # folded edge with the seal
    box.box("sheet", (W - 30, 3, 16), (0, 14 - D, s * (H / 2 - 8)), 1)
    box.box("rubber", (4, 5, H - 26), (s * (W / 2 - 13), 11 - D, 0), 1.2)
    box.box("rubber", (W - 26, 5, 4), (0, 11 - D, s * (H / 2 - 13)), 1.2)
    box.cyl("steel", 6, 46, (-W / 2 - 4, 22 - D, s * 260), "z", 16)         # hinges
    box.box("steel", (10, 22, 40), (-W / 2 - 2, 32 - D, s * 260), 1)
    for t in (-1, 1):
        box.screw((s * (W / 2 - 34), -.5, t * (H / 2 - 34)), 6)
box.box("steel", (4, 14, 60), (W / 2 + 1, 40 - D, 0), 1)                     # lock plate

DUCT = 40


def duct(x0, z0, x1, z1):
    along_x = z0 == z1
    length = (x1 - x0) if along_x else (z1 - z0)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    size = lambda a, d, b: (a, d, b) if along_x else (b, d, a)
    box.box("duct", size(length, 56, DUCT - 5), (cx, -28, cz), .5)
    box.box("duct", size(length, 5, DUCT), (cx, -59, cz), 1.2)
    n = int(length / 11)
    for i in range(n):
        a = -length / 2 + (i + .5) * length / n
        for s in (-1, 1):
            b = s * (DUCT / 2 - 1.2)
            box.box("duct", size(6.6, 54, 2.2), ((cx + a, -29, cz + b) if along_x else (cx + b, -29, cz + a)), 0)


X = 268
for z in (312, 100, -112):
    duct(-X + DUCT / 2 + 1, z, X - DUCT / 2 - 1, z)
for x in (-X, X):
    duct(x, -300, x, 332)
for z in (ROW_A, ROW_B, ROW_C):                                             # DIN rails
    for dz, y, h, t in ((0, -2.5, 27, 2), (15, -8, 7, 1.4), (-15, -8, 7, 1.4), (12.6, -5, 1.4, 7), (-12.6, -5, 1.4, 7)):
        box.box("rail", (486, t, h), (0, y, z + dz), .3)
    for x in range(-225, 226, 25):
        box.box("slot", (12, .6, 5), (x, -3.8, z), 0)


def label(words, x, y, z, w=26):
    box.box("white", (w, 1.6, 9), (x, y, z), .4)
    box.text("ink", words, 7.4, (x, y - .95, z))


wires = Part("Wires")
DUCTS = {1: 312, 2: 100, 3: -112}


def wire(mat, x, y, z, to, r=1.7, bend=None):
    """From a terminal into the slots of a duct."""
    edge = DUCTS[to] + (-1 if DUCTS[to] > z else 1) * (DUCT / 2 - 3)
    up = 1 if edge > z else -1
    bend = random.uniform(-3, 3) if bend is None else bend
    out = random.uniform(5, 9)
    wires.tube(mat, [(x, y + 5, z), (x, y - out, z + up * 5), (x + bend * .5, y - out * .7, (z + edge) / 2), (x + bend, -36, edge - up * 2), (x + bend, -30, edge + up * 5)], r)
    wires.cyl("white", r + .9, 6, (x + bend * .25, y - out * 1.0, z + up * 12), "z", 8, 0)   # number sleeve


# row A: motor protection, breakers, power supply, controller, inputs and outputs
x = -205
box.box("dark", (54, 62, 92), (x, -42, ROW_A), 2)
box.box("dark", (50, 20, 50), (x, -80, ROW_A), 2)
box.cyl("black", 15, 12, (x, -94, ROW_A), sides=28, bevel=1.5)
box.box("grey", (7, 12, 32), (x, -102, ROW_A), 2)
box.text("white", "ON", 6, (x, -90.3, ROW_A + 20.5))
box.text("white", "OFF", 6, (x, -90.3, ROW_A - 20.5))
label("-Q1", x, -74, ROW_A + 32)
for i, (dx, c) in enumerate(((-17, "brown"), (0, "black"), (17, "grey"))):
    for s in (1, -1):
        box.screw((x + dx, -74, ROW_A + s * 41), 4)
    wire(c, x + dx, -66, ROW_A + 46, 1, 2.4)
    wire(c, x + dx, -66, ROW_A - 46, 2, 2.4)
for i in range(3):
    x = -161 + i * 18.6
    box.box("white", (18, 56, 88), (x, -34, ROW_A), 1.2)
    box.box("white", (18, 16, 46), (x, -68, ROW_A), 1.2)
    box.box("slot", (11, 1.4, 21), (x, -76, ROW_A), .3)
    box.box("black", (9, 12, 9), (x, -79, ROW_A + 5), 1.6, turn=Matrix.Rotation(-.4, 4, "X"))
    box.box("blue", (12, .6, 2.4), (x, -76.4, ROW_A - 15), 0)
    box.text("ink", ("B6", "B10", "B6")[i], 5, (x, -76.4, ROW_A + 18))
    for s in (1, -1):
        box.screw((x, -63, ROW_A + s * 36), 3.4)
    wire(("brown", "black", "grey")[i], x, -56, ROW_A + 44, 1)
    wire(("brown", "black", "wire24")[i], x, -56, ROW_A - 44, 2)
label("-F1", -142.4, -63.5, ROW_A + 27, 20)
x = -68
box.box("steel", (62, 84, 112), (x, -48, ROW_A), 1.6)
box.box("dark", (56, 4, 106), (x, -91, ROW_A), 1.4)
for k in range(9):
    box.box("slot", (62.6, 50, 2.2), (x, -45, ROW_A - 36 + k * 9), 0)
box.text("white", "24 V", 13, (x, -93.3, ROW_A + 14))
box.text("white", "DC  5 A", 6.5, (x, -93.3, ROW_A + 1))
label("-T1", x, -93, ROW_A - 14)
for i, dx in enumerate((-18, -6, 6, 18)):
    box.screw((x + dx, -93, ROW_A - 44), 3.2)
    wire(("wire24", "wire24", "blue", "blue")[i], x + dx, -86, ROW_A - 52, 2)
    if i < 3:
        box.screw((x + dx, -93, ROW_A + 44), 3.2)
        wire(("black", "blue", "earth")[i], x + dx, -86, ROW_A + 52, 1)
x = 62                                                                    # the controller
box.box("dark", (164, 58, 104), (x, -37, ROW_A), 2.4)
box.box("grey", (164, 12, 62), (x, -70, ROW_A), 2.4)
box.box("dark", (84, 3, 50), (x - 36, -76, ROW_A), 1)
box.box("black", (62, 1.5, 30), (x - 36, -78, ROW_A + 5), .6)
box.box("black", (52, 3, 40), (x + 46, -76, ROW_A), 1.6)
box.text("white", "RUN", 5, (x + 8, -77.5, ROW_A - 20), align="LEFT")
label("-A1", x - 58, -78, ROW_A - 18, 24)
box.text("white", "PLC", 9, (x - 26, -77.8, ROW_A - 18))
for s, name in ((1, "INPUTS"), (-1, "OUTPUTS")):
    box.box("green", (150, 18, 13), (x, -60, ROW_A + s * 43), 1)
    box.text("white", name, 4.6, (x + 46, -77.7, ROW_A + s * 14.5))
    for i in range(14):
        a = x - 68 + i * 10.4
        box.screw((a, -69, ROW_A + s * 43), 2.4)
        if i % 2 == 0 or i < 8:
            wire("wire24" if i else "blue", a, -60, ROW_A + s * 50, 1 if s > 0 else 2, 1.25)
x = 184
box.box("grey", (44, 60, 104), (x, -38, ROW_A), 2)
box.box("dark", (38, 4, 60), (x, -69, ROW_A), 1)
box.text("white", "DI 8", 7, (x, -71.4, ROW_A + 20))
label("-A2", x, -71, ROW_A - 20, 24)
for i in range(8):
    box.box("lamp_off", (3.4, 1, 3.4), (x - 14 + i * 4, -71.3, ROW_A + 4), 0)
for i in range(4):
    for s in (1, -1):
        box.screw((x - 14 + i * 9.4, -69, ROW_A + s * 44), 2.4)
        wire("wire24", x - 14 + i * 9.4, -60, ROW_A + s * 50, 1 if s > 0 else 2, 1.25)


# row B: four contactors and the overload relay
def cover(p, cy=0, k=""):
    """Front half of a contactor, hollow."""
    for s in (-1, 1):
        p.box("dark", (3, 40, 88), (s * 25.5, -62 + cy, 0), 1)
        p.box("dark", (54, 40, 3), (0, -62 + cy, s * 42.5), 1)
        for i in (-1, 0, 1):
            p.box("black", (13, 3, 15), (i * 16.5, -83 + cy, s * 34), .8)
            p.screw((i * 16.5, -84.5 + cy, s * 34), 4.4)
        for i in (-.5, .5):
            p.box("dark", (3, 7, 20), (i * 33 / 1, -84 + cy, s * 34), .6)
    p.box("dark", (54, 3, 88), (0, -81 + cy, 0), 1)
    p.box("grey", (54, 14, 46), (0, -89 + cy, 0), 1.8)
    p.box("slot", (20, 1, 13), (0, -96 + cy, 8), .3)
    p.text("white", "1L1   3L2   5L3", 4.6, (0, -96.3 + cy, 19.4))
    p.text("white", "2T1   4T2   6T3", 4.6, (0, -96.3 + cy, -19.4))
    p.box("white", (34, 1, 10), (0, -96.3 + cy, -8), .3)
    if k:
        p.text("ink", k, 8, (0, -97 + cy, -8))


def base(p, cy=0):
    for s in (-1, 1):
        p.box("dark", (3, 40, 82), (s * 25.5, -24 + cy, 0), 1)
        p.box("dark", (54, 40, 3), (0, -24 + cy, s * 39.5), 1)
    p.box("dark", (54, 4, 82), (0, -6 + cy, 0), 1)
    for s in (-1, 1):
        p.box("dark", (12, 12, 10), (s * 21, -36 + cy, 45), 1)
        p.screw((s * 21, -43 + cy, 45), 3)


NAMES = ("-K1", "-K2", "-K3", "-K4")
KX = (-196, -122, -48, 26)
for i, (name, x) in enumerate(zip(NAMES, KX)):
    p = Part(f"K{i + 1}")
    base(p)
    cover(p, 0, name)
    p.done((x, 0, ROW_B), CAB)
    Part(f"K{i + 1}_plunger").box("accent", (13, 14, 7), (0, 0, 0), 1).done((x, -92, ROW_B + 8), CAB)
    for j, c in enumerate(("brown", "black", "grey")):
        dx = (j - 1) * 16.5
        wire(c, x + dx, -78, ROW_B + 40, 2, 2.4)
        wire(c, x + dx, -78, ROW_B - 40, 3, 2.4)
    wire("wire24", x - 21, -38, ROW_B + 51, 2, 1.25)
    wire("blue", x + 21, -38, ROW_B + 51, 2, 1.25)
x = 108
box.box("dark", (58, 66, 84), (x, -42, ROW_B), 2)
box.box("grey", (54, 14, 46), (x, -80, ROW_B), 1.8)
box.cyl("white", 9, 4, (x - 13, -88, ROW_B + 8), sides=24)
box.box("ink", (1.6, 1, 8), (x - 13, -90.4, ROW_B + 11), 0)
box.cyl("blue", 5, 6, (x + 9, -89, ROW_B + 9))
box.cyl("red", 5, 6, (x + 21, -89, ROW_B + 9))
label("-F4", x, -88, ROW_B - 13)
for j, c in enumerate(("brown", "black", "grey")):
    dx = (j - 1) * 17
    for s in (1, -1):
        box.screw((x + dx, -76, ROW_B + s * 34), 4)
    wire(c, x + dx, -68, ROW_B + 40, 2, 2.4)
    wire(c, x + dx, -68, ROW_B - 40, 3, 2.4)
for i, x in enumerate((176, 199, 222)):                                     # coupling relays
    box.box("white", (20, 62, 78), (x, -38, ROW_B), 1.4)
    box.box("dark", (15, 14, 40), (x, -74, ROW_B), 1.2)
    box.text("white", "24V", 4.6, (x, -81.4, ROW_B - 10))
    for s in (1, -1):
        for dx in (-5, 5):
            box.screw((x + dx, -70, ROW_B + s * 31), 2.6)
            wire("wire24", x + dx, -62, ROW_B + s * 38, 2 if s > 0 else 3, 1.25)

# row C: terminals. Six for the motor, then earth, then 24 V
kinds = ["grey"] * 6 + ["earth"] * 2 + ["blue"] * 3 + ["duct"] * 14
MARKS = ["U1", "V1", "W1", "U2", "V2", "W2"]
x = -196
MOTOR_X = []
box.box("dark", (9, 40, 52), (x - 11, -24, ROW_C), 1)
for i, c in enumerate(kinds):
    w = 11 if i < 8 else 6.4
    box.box(c, (w - .6, 44, 62), (x, -26, ROW_C), .7)
    box.box(c, (w - .6, 10, 30), (x, -51, ROW_C), .7)
    if c == "earth":
        box.box("yellow", (w - .4, 10.4, 8), (x, -51, ROW_C), .4)
    for s in (1, -1):
        box.screw((x, -48.5, ROW_C + s * 23), w * .32, "brass")
    if i < 6:
        MOTOR_X.append(x)
        box.box("white", (w - 1.6, 1, 8), (x, -56.4, ROW_C + 9), 0)
        box.text("ink", MARKS[i], 5.4, (x, -57, ROW_C + 9))
    wire(("brown", "black", "grey")[i % 3] if i < 6 else {"earth": "earth", "blue": "blue"}.get(c, "wire24"), x, -40, ROW_C + 28, 3, 2.4 if i < 8 else 1.25, bend=random.uniform(-1, 1))
    x += w
box.box("dark", (9, 40, 52), (x + 1, -24, ROW_C), 1)
label("-X1", -207, -45, ROW_C + 2, 18)
# glands in the floor of the cabinet, and the cores that fan out from them
for gx, r in ((-160, 15), (-60, 10)):
    for z, h, rr in ((-396, 14, r), (-410, 14, r + 2), (-424, 14, r - 1)):
        box.cyl("dark", rr, h, (gx, -60, z), "z", 6 if h == 14 and rr == r + 2 else 24, .8)
for i, mx in enumerate(MOTOR_X):
    a = i * math.pi / 3
    wires.tube(("brown", "black", "grey")[i % 3], [(mx, -44, ROW_C - 24), (mx, -58, ROW_C - 40), (-160 + (mx + 163) * .55, -60 + 8 * math.sin(a), -300), (-160 + 6 * math.cos(a), -60 + 6 * math.sin(a), -350), (-160 + 5 * math.cos(a), -60 + 5 * math.sin(a), -396)], 2.4)
wires.tube("cable", [(-160, -60, -340), (-160, -60, -365), (-160, -60, -398)], 10, 14)
for i in range(6):
    sx = -60 + i * 9
    a = i * math.pi / 3
    wires.tube("wire24", [(sx, -42, ROW_C - 24), (sx, -55, ROW_C - 42), (-60 + (sx + 40) * .5, -60, -300), (-60 + 4 * math.cos(a), -60 + 4 * math.sin(a), -345), (-60 + 3 * math.cos(a), -60 + 3 * math.sin(a), -396)], 1.25)
wires.tube("grey", [(-60, -60, -338), (-60, -60, -365), (-60, -60, -398)], 6, 12)
box.done(parent=CAB)
wires.done(parent=CAB)

# lamps of the controller, one object each so the website can switch them
px = 62
Part("LED_run").box("lamp_off", (4, 1.4, 4), (0, 0, 0), .4).done((px + 4, -78, ROW_A - 20), CAB)
for i in range(6):
    Part(f"LED_I{i}").box("lamp_off", (4, 1.4, 4), (0, 0, 0), .4).done((px + 26 + i * 8, -78, ROW_A + 7), CAB)
    Part(f"LED_Q{i}").box("lamp_off", (4, 1.4, 4), (0, 0, 0), .4).done((px + 26 + i * 8, -78, ROW_A - 7), CAB)
Part("Screen").box("black", (56, .6, 25), (0, 0, 0), 0).done((px - 36, -79, ROW_A + 5), CAB)

# ------------------------------------------------------------------ the base
floor = Part("Base")
BW, BD = 1420, 620
floor.box("top", (BW, BD, 8), (0, -110, -4), 3, grid=16)
for i in range(6):
    floor.box(("ply_a", "ply_b")[i % 2], (BW - 1, BD - 1, 5.4), (0, -110, -10.6 - i * 5.4), .6)
for sx in (-1, 1):
    for sy in (-1, 1):
        floor.cyl("rubber", 22, 14, (sx * (BW / 2 - 70), -110 + sy * (BD / 2 - 60), -48), "z", 28, 2)
    # two posts carry the cabinet
    floor.box("steel", (40, 40, 760), (-330 + sx * 200, 98, 382), 4, grid=60)
    floor.box("slot", (9, 1, 750), (-330 + sx * 200, 77.6, 382), 0)
    floor.box("steel", (90, 90, 8), (-330 + sx * 200, 98, 4), 1.4)
    for t in (-1, 1):
        floor.cyl("dark", 5, 6, (-330 + sx * 200 + t * 33, 66, 10), "z", 6, .6)
# the two cables, from the glands along the board
cab = lambda x, y, z: (x - 330, y + 60, z + 470)
floor.tube("cable", [cab(-160, -60, -420), cab(-160, -62, -448), (-470, -30, 13), (-380, -120, 11), (-120, -160, 11), (120, -90, 11), (205, 46, 11), (270, 116, 13), (318, 118, 90), (338, 82, 190), (347, 46, 226)], 10.5, 14, 7)
floor.tube("grey", [cab(-60, -60, -430), cab(-60, -62, -452), (-375, -60, 9), (-270, -215, 7), (-40, -270, 7), (50, -250, 7), (108, -262, 14), (133, -270, 24)], 6, 12, 7)
floor.done()

# ------------------------------------------------------------------ the motor
MOTOR = place("Motor", None, (365, 20, 150))
MOTOR.rotation_euler.z = math.radians(-38)
m = Part("Stator")
m.lathe("motor", [(-118, 60), (-116, 76), (96, 76), (98, 60)])
for i in range(40):
    a = 2 * math.pi * i / 40
    if abs(math.sin(a) - 1) < .12 or math.sin(a) < -.93:
        continue
    m.box("motor", (206, 3, 17), (-10, 82 * math.cos(a), 82 * math.sin(a)), .8, turn=Matrix.Rotation(a - math.pi / 2, 4, "X"))
m.lathe("motor", [(94, 40), (94, 88), (100, 92), (110, 92), (116, 86), (120, 52), (132, 46), (134, 26), (134, 18)])
m.lathe("motor_dark", [(-196, 30), (-196, 80), (-190, 90), (-184, 93), (-118, 93), (-112, 91), (-112, 60)])
for r in range(28, 82, 9):
    m.lathe("slot", [(-196.6, r), (-197, r + .4), (-197, r + 3.6), (-196.6, r + 4)], sides=40, ring=True)
for i in range(6):
    a = i * math.pi / 3
    m.cyl("steel", 5, 6, (118, 78 * math.cos(a), 78 * math.sin(a)), "x", 6, .6)
for sx in (-1, 1):                                                          # feet
    for sy in (-1, 1):
        m.box("motor", (52, 46, 12), (-10 + sx * 72, sy * 82, -138), 2.4)
        m.box("motor", (44, 12, 74), (-10 + sx * 72, sy * 66, -104), 2.4, turn=Matrix.Rotation(sy * .24, 4, "X"))
        m.cyl("steel", 8, 9, (-10 + sx * 72, sy * 90, -129), "z", 6, .8)
        m.cyl("steel", 12, 2, (-10 + sx * 72, sy * 90, -132), "z", 20, .4)
m.box("motor_dark", (128, 100, 12), (-10, 0, 88), 2)                         # terminal box
m.box("motor", (124, 96, 40), (-10, 0, 112), 5)
m.box("motor", (128, 100, 9), (-10, 0, 135), 3)
for sx in (-1, 1):
    for sy in (-1, 1):
        m.cyl("steel", 4, 4, (-10 + sx * 54, sy * 40, 141), "z", 12, .6)
m.cyl("dark", 17, 16, (-40, 55, 110), "y", 6, 1)
m.cyl("dark", 14, 16, (-40, 68, 110), "y", 20, 2)
m.box("silver", (74, 1.6, 34), (-10, -92.5, 12), .6)                          # name plate
m.text("ink", "3~  4 kW", 8, (-10, -93.8, 21))
m.text("ink", "400 V  \u0394   7.9 A", 6, (-10, -93.8, 11))
m.text("ink", "1460 /min   50 Hz", 5.4, (-10, -93.8, 2))
m.box("motor", (84, 12, 44), (-10, -86, 12), 2)
m.done(parent=MOTOR)
r = Part("Rotor")
r.lathe("steel", [(-60, 13), (28, 13), (29, 12), (68, 12), (70, 10)], sides=28)
r.lathe("accent", [(20, 14), (20, 22), (24, 24), (56, 24), (60, 22), (60, 14)], sides=36)       # hub
r.lathe("steel", [(27, 66), (27, 82), (29, 84), (51, 84), (53, 82), (53, 66)], sides=72, ring=True)        # rim
for k in range(5):
    a = 2 * math.pi * k / 5
    r.box("accent", (13, 15, 50), (40, 45 * -math.sin(a), 45 * math.cos(a)), 3, turn=Matrix.Rotation(a, 4, "X"))
r.box("white", (27, 9, 4), (40, 0, 82.6), .8)                                # the mark that shows it turning
r.done((134, 0, 0), MOTOR)

# ------------------------------------------------------------------ the operator station
DESK = place("Station", None, (270, -300, 52))
DESK.rotation_euler.z = math.radians(-6)
st = Part("Station_box")
st.box("yellow", (270, 116, 76), (0, 0, -8), 7, grid=30)
st.box("dark", (262, 108, 8), (0, 0, -48), 2)
st.box("white", (252, 98, 2), (0, 0, 31), .6)
flat = Matrix.Rotation(-math.pi / 2, 4, "X")
BUTTONS = {"left": (-90, "LINKS"), "stop": (-38, "0"), "right": (14, "RECHTS"), "estop": (86, "NOT-HALT")}
for name, (bx, words) in BUTTONS.items():
    st.text("ink", words, 10, (bx, -37 if name != "estop" else -43, 32.4), flat)
    st.cyl("steel" if name != "estop" else "yellow", 17 if name != "estop" else 28, 6, (bx, 6, 34), "z", 32, 1.4)
st.cyl("dark", 9, 26, (-150, 12, -20), "x", 20, 2)
st.done(parent=DESK)
for name, (bx, _) in BUTTONS.items():
    p = Part(f"Button_{name}")
    if name == "estop":
        p.cyl("red", 11, 14, (0, 0, 5), "z", 24, 1)
        p.lathe("red", [(10, 20), (12, 23), (18, 24), (23, 21), (25.5, 12), (26, 3)], axis="z", sides=36)
    else:
        p.cyl({"left": "white", "stop": "red", "right": "white"}[name], 12.5, 10, (0, 0, 4), "z", 32, 1.6)
        if name != "stop":
            s = -1 if name == "left" else 1
            p.box("ink", (10, 2, .6), (-s * 1, 0, 9.2), 0)
            for t in (-1, 1):
                p.box("ink", (6, 2, .6), (s * 2.4, t * 1.9, 9.2), 0, turn=Matrix.Rotation(-s * t * .75, 4, "Z"))
    p.done((bx, 6, 36), DESK)

# ------------------------------------------------------------------ the contactor that comes apart
OPEN = place("Open", None, (0, 0, 3000))
p = Part("X_base")
base(p)
p.box("slot", (30, 5, 8), (0, -2, 0), .6)
p.done(parent=OPEN)


def e_core(p, back, tip):
    """Iron core shaped like an E, made of sheets."""
    d = 1 if tip > back else -1
    for i in range(12):
        x = -11 + i * 2
        for z, h, y0, y1 in ((0, 62, back, back + d * 9), (-26, 10, back, tip), (0, 14, back, tip), (26, 10, back, tip)):
            p.box("lamination", (1.7, abs(y1 - y0), h), (x, (y0 + y1) / 2, z), .2)


p = Part("X_core")
e_core(p, -9, -36)
for z in (-26, 26):
    p.box("copper", (25, 2.4, 6), (0, -35, z), .6)
p.done(parent=OPEN)
p = Part("X_coil")
for y in (-19.5, -33.5):
    p.box("white", (40, 2, 38), (0, y, 0), .8)
for i in range(8):
    p.box("winding", (36, 1.7, 34), (0, -21.6 - i * 1.5, 0), .9)
for s in (-1, 1):
    p.box("copper", (5, 2, 24), (s * 16, -34.8, 26), .5)
    p.text("ink", ("A1", "A2")[s > 0], 6, (s * 13, -34.8, 14))
p.done(parent=OPEN)
p = Part("X_spring")
for z in (-13, 13):
    p.tube("steel", [(5.4 * math.cos(a * .7), -36.5 - a * .42, z + 5.4 * math.sin(a * .7)) for a in range(0, 38)], .8, 6, 2)
p.done(parent=OPEN)
p = Part("X_armature")
e_core(p, -66, -44)
p.done(parent=OPEN)
p = Part("X_carrier")
p.box("black", (49, 9, 26), (0, -71, 0), 1.6)
for i in (-1, 0, 1):
    p.box("black", (11, 12, 15), (i * 16.5, -78, 0), 1.2)
p.box("accent", (13, 12, 7), (0, -90, 8), 1)
p.done(parent=OPEN)
p = Part("X_bridge")
for i in (-1, 0, 1):
    p.box("copper", (8, 2.2, 42), (i * 16.5, -79, 0), .8)
    for s in (-1, 1):
        p.cyl("silver", 3.6, 2, (i * 16.5, -77.2, s * 17), sides=18)
p.done(parent=OPEN)
p = Part("X_fixed")
for i in (-1, 0, 1):
    for s in (-1, 1):
        p.box("copper", (9, 2.4, 26), (i * 16.5, -71, s * 28), .8)
        p.cyl("silver", 3.6, 2, (i * 16.5, -73, s * 17.5), sides=18)
        p.box("steel", (11, 9, 9), (i * 16.5, -74, s * 35), 1)
p.done(parent=OPEN)
p = Part("X_cover")
cover(p, 0, "-K3")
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
    p.text("paper", ("U1", "V1", "W1")[i], 15, ((x, x + 18, x - 18)[i], -.4, z + (24 if i == 0 else -27)))
for x in (-164, 164):
    for z in (-92, 128):
        p.screw((x, -1, z), 4)
p.lathe("steel", [(-3, 36), (-3, 40), (3, 40), (3, 36)], (112, -3, 62), "y", 64, True).cyl("paper", 36, 1.6, (112, -.6, 62), sides=64, bevel=.3)
for i in range(12):
    a = math.radians(i * 30)
    p.box("ink", (1.2 if i % 3 else 2.2, .6, 6), (112 + 30 * math.sin(a), -1.6, 62 + 30 * math.cos(a)), 0, turn=Matrix.Rotation(a, 4, "Y"))
p.text("paper", "B", 13, (112, -.4, 8))
p.done(parent=WIND)
for k, (x, z) in zip("UVW", corners):
    p = Part(f"W_{k}")
    p.box("lamination", (78, 13, 13), (0, 0, 0), .8)
    for s in (-1, 1):
        p.box("white", (3.5, 42, 42), (s * 33, 0, 0), 4).cyl("brass", 4.6, 7, (s * 41, 0, 0), "x", 20)
    wave = [(-31 + i * 62 / 78, 17.2 + 1.7 * abs(math.sin(math.pi * i / 6))) for i in range(79)]
    p.lathe("winding", wave, sides=40)
    p.box("paper", (15, 1, 15), (0, -19.4, 0), .4).text("ink", k, 12, (0, -20.1, 0))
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
bpy.ops.object.bake(type="AO")
for o, away in spread.items():
    o.location -= away
for o in meshes:  # keep some light in the corners; faces that are pressed together would turn black
    shade = o.data.color_attributes[0].data
    values = [0.0] * (len(shade) * 4)
    shade.foreach_get("color", values)
    values = [1 if i % 4 == 3 else .22 + .78 * v for i, v in enumerate(values)]
    shade.foreach_set("color", values)

OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "cabinet.blend"))
bpy.ops.export_scene.gltf(filepath=str(OUT / "cabinet.glb"), export_apply=True, export_yup=True, export_texcoords=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
bpy.ops.export_scene.fbx(filepath=str(OUT / "cabinet.fbx"), object_types={"EMPTY", "MESH"}, use_mesh_modifiers=True, colors_type="LINEAR",
                         apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, bake_anim=False)
# Blender writes the folder of this computer into the file; blank it out, the length has to stay the same
fbx = (OUT / "cabinet.fbx").read_bytes()
for folder in {str(OUT.resolve()), OUT.resolve().as_posix()}:
    fbx = fbx.replace(folder.encode(), b"x" * len(folder.encode()))
(OUT / "cabinet.fbx").write_bytes(fbx)
(OUT / "materials.json").write_text(json.dumps({"all": [{"name": n, "colour": "#" + c, "rough": r, "metal": m} for n, (c, r, m) in MATERIALS.items()]}))
print("WROTE", (OUT / "cabinet.glb").stat().st_size)
