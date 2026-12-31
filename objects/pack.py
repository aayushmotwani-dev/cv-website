"""Puts the 24 pictures of every object into one file, 6 beside each other. python objects/pack.py out/folder"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

here, S = Path(sys.argv[1]), 400
edge = np.clip(np.minimum(np.arange(S), np.arange(S)[::-1]) / 56, 0, 1)
edge = edge * edge * (3 - 2 * edge)                # shadows and cables fade out instead of being cut off
for name in ("controller", "headset", "crane", "scope", "tower"):
    sheet = Image.new("RGBA", (6 * S, 4 * S))
    for i in range(24):
        a = np.asarray(Image.open(here / f"{name}-{i:02}.png").convert("RGBA")).astype(float)
        a[..., 3] = np.clip((a[..., 3] - 26) / 229, 0, 1) * 255 * np.minimum.outer(edge, edge)
        sheet.paste(Image.fromarray(a.round().astype("uint8")), (i % 6 * S, i // 6 * S))
    file = Path(__file__).parent.parent / "img" / f"object-{name}.webp"
    sheet.save(file, quality=74, alpha_quality=100, method=6)
    print(file.name, file.stat().st_size // 1024, "KB")
