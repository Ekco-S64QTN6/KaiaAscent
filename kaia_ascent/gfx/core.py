"""The look shared by everything drawn: the KAIA palette, the Terminus bitmap fonts,
the 16-bit framebuffer's ordered dither, and small drawing helpers.

The palette and the dither are the KAIA desktop's (arch-config kaia-desktop/intro
and maze), so the game and the screensaver are one world.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"

W, H = 480, 270            # the framebuffer, scaled 4x to 1920x1080


def hexrgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


K = {k: hexrgb(v) for k, v in dict(
    bg="#04060c", navy="#0a0d18", line="#18223a", faint="#2a3554", dim="#5d6b8f",
    mid="#8fa0c4", text="#d6e2ff", white="#ffffff", cyan="#00f0ff", cyanSoft="#3fd4e8",
    green="#3dff8a", yellow="#ffe45c", orange="#ffa23d", red="#ff3860", pink="#ff2fd1",
    purple="#a259ff").items()}

# ── fonts ─────────────────────────────────────────────────────────────────

def _font(name: str) -> ImageFont.ImageFont:
    return ImageFont.load(str(ASSETS / "fonts" / f"{name}.pil"))


F12, F16, F24 = _font("ter-x12b"), _font("ter-x16b"), _font("ter-x24b")
CELL = {id(F12): (6, 12), id(F16): (8, 16), id(F24): (12, 24)}
_MASKS: dict = {}


def text_mask(font, s: str) -> np.ndarray:
    key = (id(font), s)
    m = _MASKS.get(key)
    if m is None:
        cw, ch = CELL[id(font)]
        im = Image.new("L", (max(1, cw * len(s)), ch))
        ImageDraw.Draw(im).text((0, 0), s, font=font, fill=255)
        m = np.asarray(im) > 127
        if len(_MASKS) > 4000:
            _MASKS.clear()
        _MASKS[key] = m
    return m


def text_width(font, s: str) -> int:
    return CELL[id(font)][0] * len(s)


def blit_mask(img, mask, x, y, color, alpha=1.0):
    """Paint `color` (rgb, or an array the mask's size) where `mask` is set, its top left at x, y."""
    hh, ww = img.shape[:2]
    h, w = mask.shape
    x, y = int(x), int(y)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, ww), min(y + h, hh)
    if x0 >= x1 or y0 >= y1:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    reg = img[y0:y1, x0:x1]
    col = np.asarray(color, np.float32)
    if col.ndim == 3:
        col = col[y0 - y:y1 - y, x0 - x:x1 - x][m]
    reg[m] = reg[m] * (1 - alpha) + col * alpha


def text(img, font, s, x, y, color, alpha=1.0, shadow=True):
    if not s:
        return
    m = text_mask(font, s)
    if shadow:
        blit_mask(img, m, x + 1, y + 1, K["bg"], alpha)
    blit_mask(img, m, x, y, color, alpha)


def text_center(img, font, s, cx, y, color, alpha=1.0, shadow=True):
    text(img, font, s, int(cx - text_width(font, s) / 2), y, color, alpha, shadow)


def wrap(s: str, cols: int) -> list[str]:
    out = []
    for para in s.split("\n"):
        line = ""
        for word in para.split():
            if line and len(line) + 1 + len(word) > cols:
                out.append(line)
                line = word
            else:
                line = f"{line} {word}" if line else word
        out.append(line)
    return out


# ── pixels ────────────────────────────────────────────────────────────────

LEVELS = np.array([31, 63, 31], np.float32)
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 + 1 / 32
DITH = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W, None]


_DITHERS = {(H, W): DITH}


def to565(img: np.ndarray) -> np.ndarray:
    """RGB565 with an ordered dither: a 16-bit framebuffer of the time."""
    h, w = img.shape[:2]
    d = _DITHERS.get((h, w))
    if d is None:
        d = _DITHERS[(h, w)] = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w, None]
    q = np.floor(np.clip(img, 0, 255) * (LEVELS / 255) + d)
    return (np.minimum(q, LEVELS) * (255 / LEVELS)).astype(np.uint8)


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def mix(a, b, m):
    m = np.asarray(m, np.float32)
    if m.ndim == 2:
        m = m[..., None]
    return a * (1 - m) + np.asarray(b, np.float32) * m


def draw_mask(fn, size) -> np.ndarray:
    """A float mask (0..1) of `size` (w, h) drawn by fn(ImageDraw)."""
    im = Image.new("L", size)
    fn(ImageDraw.Draw(im))
    return np.asarray(im, np.float32) / 255


def text_on(tex, font, s, x, y, color):
    m = text_mask(font, s)
    blit_mask(tex, m, x, y, color)


def box(img, x, y, w, h, color, alpha=1.0):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(img.shape[1], int(x + w)), min(img.shape[0], int(y + h))
    if x0 < x1 and y0 < y1:
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - alpha) + np.asarray(color, np.float32) * alpha


def frame_box(img, x, y, w, h, color, alpha=1.0):
    box(img, x, y, w, 1, color, alpha)
    box(img, x, y + h - 1, w, 1, color, alpha)
    box(img, x, y, 1, h, color, alpha)
    box(img, x + w - 1, y, 1, h, color, alpha)


def shade_box(img, x, y, w, h, dark=0.55, rim=K["faint"]):
    """A panel of dark glass, the desktop widgets' look."""
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(img.shape[1], int(x + w)), min(img.shape[0], int(y + h))
    if x0 < x1 and y0 < y1:
        img[y0:y1, x0:x1] *= 1 - dark
        img[y0:y1, x0:x1] += K["navy"] * dark * 0.6
    frame_box(img, x, y, w, h, rim, 0.9)


def blit_rgba(img, rgba, x, y, alpha=1.0, tint=None):
    hh, ww = img.shape[:2]
    h, w = rgba.shape[:2]
    x, y = int(x), int(y)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, ww), min(y + h, hh)
    if x0 >= x1 or y0 >= y1:
        return
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = src[..., 3:4] / 255.0 * alpha
    rgb = src[..., :3] if tint is None else src[..., :3] * tint
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + rgb * a


def sprite_from_rows(rows: list[str], colors: dict) -> np.ndarray:
    """An RGBA sprite from rows of characters, each a colour in `colors` ('.' or ' ' is clear)."""
    h, w = len(rows), max(len(r) for r in rows)
    out = np.zeros((h, w, 4), np.float32)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            c = colors.get(ch)
            if c is not None:
                out[y, x, :3] = c
                out[y, x, 3] = 255
    return out


def scale_nearest(rgba: np.ndarray, k: int) -> np.ndarray:
    return np.kron(rgba, np.ones((k, k, 1), np.float32)) if k > 1 else rgba


def angle_wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi
