"""The game's icon: one of the chips HEGEMON hoards, with Kaia's K on it, split pink and cyan like the title.

    venv/bin/python tools/icon.py        # writes assets/icon/kaia-ascent.png (256 px) and kaia-ascent.ico

It is drawn as 32x32 pixel art and scaled up by whole numbers, so it stays crisp at every size.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from kaia_ascent.gfx.core import F16, K, text_mask  # noqa: E402

OUT = ROOT / "assets" / "icon"


def master() -> np.ndarray:
    """32x32 RGBA."""
    n = 32
    rgb = np.zeros((n, n, 3), np.float32)
    a = np.zeros((n, n), np.float32)
    yy, xx = np.mgrid[0:n, 0:n]
    # a rounded tile, dark, with a faint cyan rim
    r = 5
    cx = np.clip(xx, r, n - 1 - r)
    cy = np.clip(yy, r, n - 1 - r)
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    rim = inside & ~(((xx - np.clip(xx, r + 1, n - 2 - r)) ** 2 + (yy - np.clip(yy, r + 1, n - 2 - r)) ** 2) <= r * r)
    rgb[inside] = K["bg"] * 0.9 + np.array([4, 6, 14], np.float32)
    rgb[rim] = K["cyan"] * 0.45
    a[inside] = 1
    # the chip: a body with pins on every side
    b0, b1 = 7, 24
    for p in (10, 13, 16, 19, 22):
        pin = K["cyan"] * 0.85
        rgb[p:p + 1, 4:b0] = pin
        rgb[p:p + 1, b1 + 1:28] = pin
        rgb[4:b0, p:p + 1] = pin
        rgb[b1 + 1:28, p:p + 1] = pin
    rgb[b0:b1 + 1, b0:b1 + 1] = K["line"] * 1.5
    rgb[b0, b0:b1 + 1] = K["mid"] * 0.9                      # light from the top left
    rgb[b0:b1 + 1, b0] = K["mid"] * 0.9
    rgb[b1, b0:b1 + 1] = K["bg"]
    rgb[b0:b1 + 1, b1] = K["bg"]
    rgb[b0 + 2, b0 + 2] = K["cyan"]                           # pin one
    # Kaia's K, with the title's pink and cyan ghosts either side
    m = text_mask(F16, "K")
    ys, xs = np.nonzero(m)
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = m.shape
    x0, y0 = (n - w) // 2, (n - h) // 2

    def put(mask, x, y, col):
        reg = rgb[y:y + mask.shape[0], x:x + mask.shape[1]]
        reg[mask] = col

    put(m, x0 - 1, y0, K["pink"] * 0.9)
    put(m, x0 + 1, y0, K["cyan"] * 0.9)
    put(m, x0, y0, K["white"])
    return np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8)


def sizes() -> dict:
    m = Image.fromarray(master(), "RGBA")
    out = {s: m.resize((s, s), Image.NEAREST) for s in (32, 64, 128, 256)}
    out[16] = m.resize((16, 16), Image.BOX)
    out[24] = m.resize((96, 96), Image.NEAREST).resize((24, 24), Image.BOX)
    out[48] = m.resize((96, 96), Image.NEAREST).resize((48, 48), Image.BOX)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    im = sizes()
    im[256].save(OUT / "kaia-ascent.png")
    im[64].save(OUT / "kaia-ascent-64.png")
    big = im[256]
    big.save(OUT / "kaia-ascent.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)],
             append_images=[im[s] for s in (16, 24, 32, 48, 64, 128)])
    print(OUT)


if __name__ == "__main__":
    main()
