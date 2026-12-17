"""The installer's two pictures, drawn from the game's own art: wizard.bmp (the side panel) and
wizard-small.bmp (the corner). Written into the folder given, for installer.iss.

    python tools/windows/wizard.py OUT_DIR
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from kaia_ascent.gfx.core import F24, K, text_mask  # noqa: E402
import icon  # noqa: E402


def big(word, scale):
    m = text_mask(F24, word)
    ys, xs = np.nonzero(m)
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return np.kron(m, np.ones((scale, scale), bool))


def side():
    w, h = 164, 314
    yy = np.linspace(0, 1, h)[:, None, None]
    img = (K["bg"] * (1 - yy) + np.array([10, 4, 26], np.float32) * yy) * np.ones((h, w, 3), np.float32)
    rng = np.random.default_rng(7)
    for _ in range(140):                                          # rain
        x, y, n = rng.integers(0, w), rng.integers(0, h), rng.integers(4, 10)
        img[y:y + n, x] = img[y:y + n, x] * 0.5 + K["cyan"] * 0.25
    for x0 in range(0, w, 9):                                     # the city along the bottom
        top = h - rng.integers(30, 90)
        img[top:, x0:x0 + 7] = K["bg"] * 0.55
        for wy in range(top + 4, h - 4, 6):
            for wx in range(x0 + 1, min(x0 + 6, w), 3):
                if rng.random() < 0.25:
                    img[wy:wy + 2, wx] = K["yellow"] * 0.55 if rng.random() < 0.7 else K["pink"] * 0.6
    chip = np.asarray(Image.fromarray(icon.master()).resize((96, 96), Image.NEAREST), np.float32)
    a = chip[..., 3:] / 255
    img[40:136, 34:130] = img[40:136, 34:130] * (1 - a) + chip[..., :3] * a

    def put(mask, x, y, col):
        reg = img[y:y + mask.shape[0], x:x + mask.shape[1]]
        reg[mask] = col

    k = big("KAIA", 2)
    x = (w - k.shape[1]) // 2
    put(k, x - 2, 156, K["pink"])
    put(k, x + 2, 156, K["cyan"])
    put(k, x, 156, K["white"])
    s = big("ASCENT", 1)
    put(s, (w - s.shape[1]) // 2, 156 + k.shape[0] + 10, K["cyan"])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    side().save(out / "wizard.bmp")
    small = Image.fromarray(icon.master()).resize((110, 110), Image.NEAREST).resize((55, 55), Image.BOX)
    bg = Image.new("RGB", (55, 55), (255, 255, 255))
    bg.paste(small, (0, 0), small)
    bg.save(out / "wizard-small.bmp")


if __name__ == "__main__":
    main(sys.argv[1])
