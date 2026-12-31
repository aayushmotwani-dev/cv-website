"""Makes the surfaces and the printed labels of the cabinet: python cabinet/textures.py
Needs numpy, Pillow and Bahnschrift, the DIN font that comes with Windows. Run it before model.py, which reads labels.json."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
OUT = HERE / "textures"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(4)
N = 512


def noise(x, y=None, size=(N, N)):
    """Soft noise that repeats without a seam. x and y: how many pixels one bump is wide."""
    y = x if y is None else y
    fy, fx = np.meshgrid(np.fft.fftfreq(size[0]), np.fft.rfftfreq(size[1]), indexing="ij")
    n = np.fft.irfft2(np.fft.rfft2(rng.normal(size=size)) * np.exp(-2 * np.pi ** 2 * ((fx * x) ** 2 + (fy * y) ** 2)), s=size)
    return (n - n.mean()) / n.std()


def normal(name, height, strength):
    dx, dy = ((np.roll(height, -1, a) - np.roll(height, 1, a)) * strength for a in (1, 0))
    v = np.stack([-dx, dy, np.ones_like(dx)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    Image.fromarray(((v * .5 + .5) * 255).round().astype(np.uint8)).save(OUT / f"{name}.webp", quality=88, method=6)


def grey(name, values):
    Image.fromarray((np.clip(values, 0, 1) * 255).astype(np.uint8)).convert("RGB").save(OUT / f"{name}.webp", quality=80, method=6)


normal("plastic", np.tanh(noise(2.2) * .8) + .4 * noise(1.1), .11)                      # spark-eroded mould
normal("coat", noise(7) + .35 * noise(2.5), .5)                                        # powder coat, like orange peel
normal("cast", np.maximum(noise(4), -.4) + .5 * noise(1.6), .22)                        # sand-cast metal under paint
normal("brushed", noise(60, .8) + .6 * noise(18, .6), .10)                              # fine lines along the sheet
grey("wear", .80 + .05 * noise(26) + .035 * noise(7) + .02 * noise(40, 1))              # where hands and dust have been

# hot-dip zinc: every crystal reflects a little differently
points, tone = rng.random((150, 2)) * N, rng.random(150)
yy, xx = np.mgrid[:N, :N]
near = np.full((N, N), 1e9)
zinc = np.zeros((N, N))
bent = xx + 5 * noise(9)
for (px, py), t in zip(points, tone):
    dx, dy = np.abs(bent - px), np.abs(yy - py)
    d = np.minimum(dx, N - dx) ** 2 + np.minimum(dy, N - dy) ** 2
    zinc, near = np.where(d < near, t, zinc), np.minimum(d, near)
grey("zinc", .86 + .10 * (zinc - .5) + .012 * noise(3, .7))

# birch veneer, the grain runs from left to right
h, w = 512, 1024
wave = noise(210, 26, (h, w)) * 1.3 + np.linspace(0, 9, h, endpoint=False)[:, None]
rings = .5 + .5 * np.sin(2 * np.pi * wave)
line = noise(70, .7, (h, w)) * .5 + noise(14, .6, (h, w)) * .3
light, dark = np.array([236, 214, 178.]), np.array([205, 170, 124.])
mix = np.clip(.20 + .30 * rings ** 3 + .13 * line + .05 * noise(60, 60, (h, w)), 0, 1)[..., None]
Image.fromarray((light + (dark - light) * mix).clip(0, 255).astype(np.uint8)).save(OUT / "wood.webp", quality=82, method=6)

# ------------------------------------------------------------------ everything that is printed
SHEET = 2048
labels = []
INK, LIGHT, RED = "#1c2023", "#eceae2", "#b3261a"


class Print:
    """One label. All sizes in millimetres, the middle is (0, 0)."""

    def __init__(self, name, w, h, back=None, dots=16):
        self.name, self.w, self.h, self.k = name, w, h, dots * .84
        tone = (236, 234, 226, 0) if back is None else back
        self.im = Image.new("RGBA", (round(w * self.k), round(h * self.k)), tone)
        self.d = ImageDraw.Draw(self.im)

    def p(self, x, y):
        return (x + self.w / 2) * self.k, (self.h / 2 - y) * self.k

    def text(self, words, size, x=0, y=0, colour=INK, weight=600, width=88, anchor="mm"):
        f = ImageFont.truetype("bahnschrift.ttf", round(size * 1.38 * self.k))
        f.set_variation_by_axes([weight, width])
        if self.im.getpixel((0, 0))[3] == 0:  # keeps the soft edge of the letters in the right colour
            layer = Image.new("RGBA", self.im.size, colour)
            mask = Image.new("L", self.im.size)
            ImageDraw.Draw(mask).text(self.p(x, y), words, 255, f, anchor)
            self.im = Image.composite(layer, self.im, mask.point(lambda v: 255 if v > 0 else 0))
            old = self.im.getchannel("A")
            old.paste(mask, mask=mask.point(lambda v: 255 if v > 0 else 0))
            self.im.putalpha(old)
            self.d = ImageDraw.Draw(self.im)
        else:
            self.d.text(self.p(x, y), words, colour, f, anchor)
        return self

    def box(self, x, y, w, h, fill=None, line=None, r=0, t=.3):
        a, b = self.p(x - w / 2, y + h / 2), self.p(x + w / 2, y - h / 2)
        self.d.rounded_rectangle([a, b], r * self.k, fill, line, max(1, round(t * self.k)))
        return self

    def lines(self, points, colour=INK, t=.3):
        self.d.line([self.p(*q) for q in points], colour, max(1, round(t * self.k)), joint="curve")
        return self

    def ring(self, x, y, r, colour=INK, t=.3, a=0, b=360):
        self.d.arc([self.p(x - r, y + r), self.p(x + r, y - r)], a, b, colour, max(1, round(t * self.k)))
        return self

    def done(self):
        labels.append(self)


# the motor's rating plate, with the values of the data sheet
p = Print("plate", 96, 50, (203, 206, 207, 255), 9)
p.box(0, 0, 94, 48, None, INK, 1.5, .35)
p.text("3~ MOTOR", 4.6, -44, 19, anchor="lm").text("112M   IM B3   IP55", 3.4, 44, 19, anchor="rm")
for y in (14.5, 8.5, -2.6, -8.2, -14):
    p.lines([(-47, y), (47, y)], t=.25)
for x, head in zip((-35, -13.5, 2, 15, 27, 39.5), ("V", "A", "kW", "cos φ", "1/min", "Nm")):
    p.text(head, 2.7, x, 11.4, weight=400)
for y, row in ((5.4, ("400 Δ", "7.9", "4.0", "0.82", "1460", "26")), (.2, ("690 Y", "4.65", "4.0", "0.82", "1460", "26"))):
    for x, v in zip((-35, -13.5, 2, 15, 27, 39.5), row):
        p.text(v, 3.7, x, y)
p.text("50 Hz     IE3  88.6 %     Th.Cl. 155 (F)     S1", 3.1, 0, -5.4).text("IA/IN 7.1     Tamb 40 °C     34 kg", 3.1, 0, -11.1).text("IEC/EN 60034-1", 2.9, 0, -18.6, weight=400)
p.done()

# front of the controller: only what stands beside lamps and screen
p = Print("plc", 158, 60, dots=9)
p.text("PLC", 6.4, -28, -17.5, LIGHT, 700).text("CPU 14 DI / 10 DO  24 V DC", 2.5, -21, -23.6, "#aeb4b7", 400)
p.text("RUN", 2.6, 9, -20, LIGHT, anchor="lm").text("INPUTS", 2.9, 46, 15.6, LIGHT).text("OUTPUTS", 2.9, 46, -15.6, LIGHT)
for i in range(6):
    p.text(f".{i}", 2.7, 26 + i * 8, 11.2, LIGHT).text(f".{i}", 2.7, 26 + i * 8, -11.2, LIGHT)
p.text("I0", 3, 26 - 7, 7, LIGHT).text("Q0", 3, 26 - 7, -7, LIGHT)
p.done()
for name, words in (("plc_in", ["L+", "M", "PE"] + [f"I0.{i}" for i in range(8)] + [f"I1.{i}" for i in range(3)]), ("plc_out", ["L+", "M"] + [f"Q0.{i}" for i in range(8)] + ["Q1.0", "Q1.1", "L+", "M"])):
    p = Print(name, 150, 4, dots=10)
    for i, t in enumerate(words):
        p.text(t, 2.1, -67.6 + i * 10.4, 0, LIGHT, 500, 78)
    p.done()

p = Print("contactor_top", 43, 4, dots=18)
for i, t in enumerate(("1/L1", "3/L2", "5/L3", "13 NO", "A1")):
    p.text(t, 1.95, (i - 2) * 8.6, 0, LIGHT, 500, 76)
p.done()
p = Print("contactor_low", 43, 4, dots=18)
for i, t in enumerate(("2/T1", "4/T2", "6/T3", "14 NO", "A2")):
    p.text(t, 1.95, (i - 2) * 8.6, 0, LIGHT, 500, 76)
p.done()
p = Print("contactor_data", 15, 11, dots=20)
p.text("AC-3  400 V", 1.7, -7, 4, "#33383b", 600, 80, "lm").text("4 kW   9 A", 1.7, -7, 1.3, "#33383b", 600, 80, "lm").text("coil 230 V~", 1.7, -7, -1.4, "#33383b", 500, 80, "lm").text("EN 60947-4-1", 1.35, -7, -4.1, "#33383b", 400, 80, "lm")
p.done()
p = Print("coil", 24, 6, (238, 228, 190, 255), 16)
p.text("230 V~  50 Hz", 2.5, 0, 0).done()

p = Print("q1", 42, 48, dots=10)
p.ring(0, 0, 14.6, "#8f979b", .3, 180, 0)
p.text("I", 4.2, 0, 17.8, LIGHT, 700).text("ON", 2.2, 6.4, 17.8, LIGHT).text("0", 4.2, -17.6, 0, LIGHT, 700).text("OFF", 2.2, -17.4, -4.4, LIGHT).text("10 A    I> 130 A", 2.1, 0, -20.6, LIGHT, 500).done()
p = Print("dial_q1", 11, 11, (226, 224, 214, 255), 16)
p.text("7", 2.3, -3.4, -2.6).text("8.5", 2.3, 0, 3.6).text("10", 2.3, 3.2, -2.6).done()
for rating in ("B6", "B10"):
    p = Print("mcb_" + rating, 15, 17, dots=16)
    p.text(rating, 4.2, 0, 5.8, INK, 700).text("230/400 V~", 1.7, 0, 1.8, INK, 500, 80).box(-2.4, -2.4, 7, 3, None, INK, 0, .16).text("6000", 1.9, -2.4, -2.4).box(4, -2.4, 3, 3, None, INK, 0, .16).text("3", 1.9, 4, -2.4)
    p.lines([(-4, -6.6), (-1.6, -6.6), (1.4, -5.2)], t=.18).lines([(1.6, -6.6), (4.4, -6.6)], t=.18).done()
p = Print("psu", 52, 100, dots=8)
p.text("24 V", 9, 0, 14, LIGHT, 600).text("DC  5 A  120 W", 3.2, 0, 6.2, LIGHT, 500).text("IN 230 V~  50/60 Hz  1.1 A", 2.3, 0, 1.2, "#aeb4b7", 400).text("DC OK", 2.4, 5, -22.4, LIGHT, 500, anchor="lm").text("24-28 V", 2.2, -10, -27, "#aeb4b7", 400)
for x, t in zip((-18, -6, 6), ("L", "N", "PE")):
    p.text(t, 2.9, x, 35.6, LIGHT)
for x, t in zip((-18, -6, 6, 18), ("+", "+", "-", "-")):
    p.text(t, 4, x, -36.4, LIGHT)
p.done()
p = Print("di8", 36, 56, dots=11)
p.text("DI 8 x 24 V DC", 2.7, 0, 22, LIGHT)
for i in range(8):
    p.text(str(i), 2.3, -14 + i * 4, 8, LIGHT)
p.done()
p = Print("overload", 44, 26, dots=16)
p.text("TEST", 1.7, 4, 10.4, INK).text("STOP", 1.7, 11, 10.4, INK).text("RESET", 1.7, 18, 10.4, INK).text("H", 2, 16.4, -1.4, INK).text("A", 2, 20, -1.4, INK).text("CLASS 10", 1.8, 12, -5.6, INK, 500).text("95  NC  96     97  NO  98", 1.7, 9, -9.6, INK, 500, 78).done()
p = Print("dial_f4", 17, 17, (236, 234, 226, 255), 16)
p.ring(0, 0, 7.9, INK, .15)
for i, v in enumerate(("3.5", "4", "4.5", "5")):
    a = np.radians(210 - i * 80)
    p.text(v, 2.1, 5.7 * np.cos(a), 5.7 * np.sin(a))
p.done()
p = Print("relay", 13, 30, dots=12)
p.text("24 V DC", 2, 0, 9, LIGHT, 500, 80).text("6 A 250 V~", 1.7, 0, 5.8, "#aeb4b7", 400, 78).lines([(-3.6, -4), (-1.2, -4), (2, -2.2)], LIGHT, .22).lines([(2.2, -4), (4, -4)], LIGHT, .22).text("11   14", 1.8, 0, -7.4, LIGHT, 500).done()

for t in ("-Q1", "-F1", "-T1", "-A1", "-A2", "-K1", "-K2", "-K3", "-K4", "-K5", "-F4", "-X1"):
    p = Print("tag" + t, 22, 7, (240, 238, 230, 255), 11)
    p.text(t, 4.4, 0, -.1, INK, 600).done()
for t in ["U1", "V1", "W1", "U2", "V2", "W2", "PE", "N"] + [str(i) for i in range(1, 15)]:
    p = Print("x_" + t, 6 if t.isdigit() or t == "N" else 9, 6, (240, 238, 230, 255), 12)
    p.text(t, 3.5 if t.isdigit() else 3.9, 0, -.1, INK, 600, 78).done()

p = Print("station", 240, 20, dots=8)
for x, t, size in ((-90, "LINKS", 7), (-38, "STOPP", 7), (14, "RECHTS", 7), (86, "NOT-HALT", 8)):
    p.text(t, size, x, 2 if size == 7 else -3, INK, 600)
p.done()
for t in ("U1", "V1", "W1", "B"):
    p = Print("w_" + t, 22, 16, dots=9)
    p.text(t, 11, 0, 0, LIGHT, 500).done()
for t in "UVW":
    p = Print("coil_" + t, 14, 14, (240, 238, 230, 255), 9)
    p.text(t, 9.5, 0, -.2, INK, 700).done()
p = Print("compass", 72, 72, (240, 238, 230, 0), 7)
for i in range(72):
    a, long = np.radians(i * 5), 6 if i % 18 == 0 else 4 if i % 6 == 0 else 2
    p.lines([((34 - long) * np.sin(a), (34 - long) * np.cos(a)), (34 * np.sin(a), 34 * np.cos(a))], INK, .7 if i % 6 == 0 else .3)
for i, t in enumerate(("0°", "90°", "180°", "270°")):
    a = np.radians(i * 90)
    p.text(t, 4.4, 21 * np.sin(a), 21 * np.cos(a), INK, 500)
p.done()
p = Print("danger", 50, 44, dots=6)                                                     # the sign for dangerous voltage
p.d.polygon([p.p(0, 21), p.p(-24, -20), p.p(24, -20)], INK)
p.d.polygon([p.p(0, 16.6), p.p(-20.2, -17.6), p.p(20.2, -17.6)], "#f0c419")
p.d.polygon([p.p(2.6, 9), p.p(-5.6, -4), p.p(-.6, -3.2), p.p(-3.4, -11), p.p(-5.4, -10.4), p.p(-2, -15.6), p.p(1, -9.6), p.p(-1.4, -10.6), p.p(5.2, -.2), p.p(.4, -.8)], INK)
p.done()

sheet, where = Image.new("RGBA", (SHEET, SHEET), (128, 128, 128, 0)), {}
print("area", round(sum(p.im.width * p.im.height for p in labels) / SHEET ** 2 * 100), "%")
top = np.zeros(SHEET, int)                                                              # how full every column is
for p in sorted(labels, key=lambda p: -p.im.height):
    w, h = p.im.size
    y, x = min((top[x:x + w + 6].max(), x) for x in range(0, SHEET - w - 5, 4))
    assert y + h + 6 <= SHEET, "the sheet is full"
    top[x:x + w + 6] = y + h + 6
    for dx, dy in ((0, 3), (6, 3), (3, 0), (3, 6), (3, 3)):  # the border is repeated, so that small versions of the sheet do not bleed
        sheet.paste(p.im, (x + dx, int(y) + dy))
    y = int(y)
    where[p.name] = [(x + 3) / SHEET, 1 - (y + 3 + h) / SHEET, (x + 3 + w) / SHEET, 1 - (y + 3) / SHEET, p.w, p.h]
sheet.save(OUT / "labels.webp", quality=86, alpha_quality=92, method=6)
(OUT / "labels.json").write_text(json.dumps(where, indent=0))
unity = HERE / "unity-project" / "Assets" / "Model" / "Textures"                         # Unity cannot read webp
unity.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.webp"):
    im = Image.open(f)
    im.convert("L" if f.stem in ("wear", "zinc") else im.mode).save(unity / f"{f.stem}.png", optimize=True)
for f in sorted(OUT.iterdir()):
    print(f.stat().st_size // 1024, "KB", f.name)
print("sheet used to", round(top.max() / SHEET * 100), "%")
