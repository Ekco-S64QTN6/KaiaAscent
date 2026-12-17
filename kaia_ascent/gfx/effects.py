"""Weather and signage: rain across the screen, lightning, the Spire against the night, big type."""
from __future__ import annotations

import math

import numpy as np

from .core import H, W, K, blit_mask, text_mask


class Rain:
    """Streaks falling across the view, slanted by the wind."""

    def __init__(self, n=320, w=W, h=H, seed=3, color=(150, 170, 215), slope=0.28):
        r = np.random.default_rng(seed)
        self.w, self.h = w, h
        self.x = r.uniform(0, w, n).astype(np.float32)
        self.y = r.uniform(0, h, n).astype(np.float32)
        self.len = r.integers(3, 9, n)
        self.speed = r.uniform(260, 420, n).astype(np.float32)
        self.alpha = r.uniform(0.12, 0.42, n).astype(np.float32)
        self.color = np.array(color, np.float32)
        self.slope = slope

    def update(self, dt, turn=0.0):
        self.y += self.speed * dt
        self.x += self.speed * dt * self.slope - turn * 300
        wrap = self.y > self.h
        self.y[wrap] -= self.h + 10
        self.x %= self.w

    def draw(self, img, k=1.0):
        for s in range(int(self.len.max())):
            on = s < self.len
            px = (self.x[on] + s * self.slope).astype(np.int32) % self.w
            py = (self.y[on] + s).astype(np.int32)
            ok = (py >= 0) & (py < self.h)
            px, py, a = px[ok], py[ok], (self.alpha[on][ok] * k)[:, None]
            img[py, px] = img[py, px] * (1 - a) + self.color * a


class Lightning:
    """Now and then the sky goes white; the thunder follows."""

    def __init__(self, seed=9, lo=7.0, hi=19.0):
        self.rng = np.random.default_rng(seed)
        self.lo, self.hi = lo, hi
        self.next = self.rng.uniform(2.0, 6.0)
        self.t = 0.0
        self.flash = 0.0
        self.thunder_at = None

    def update(self, dt):
        """Returns True on the frame the thunder should sound."""
        self.t += dt
        self.flash *= math.exp(-dt * 7)
        if self.t >= self.next:
            self.flash = 1.0
            self.next = self.t + self.rng.uniform(self.lo, self.hi)
            self.thunder_at = self.t + self.rng.uniform(0.3, 1.4)
            if self.rng.random() < 0.5:
                self.second = self.t + 0.12
        if getattr(self, "second", None) and self.t >= self.second:
            self.flash = max(self.flash, 0.7)
            self.second = None
        if self.thunder_at is not None and self.t >= self.thunder_at:
            self.thunder_at = None
            return True
        return False


def big_text(img, font, s, x, y, k, color, alpha=1.0):
    m = text_mask(font, s)
    m = np.kron(m, np.ones((k, k), bool)) if k > 1 else m
    blit_mask(img, m, x, y, color, alpha)
    return m.shape[1]


def big_width(font, s, k):
    return text_mask(font, s).shape[1] * k


def skyline(sky, seed=4):
    """The title's backdrop: the city's night, and the NOX Spire in the middle of it, lit floor by floor."""
    r = np.random.default_rng(seed)
    rows = np.linspace(0, sky.shape[0] - 1, H).astype(np.int32)
    cols = np.arange(W)
    img = sky[rows[:, None], cols[None, :]].copy()
    img *= 0.9
    # the middle distance: darker blocks
    x = 0
    while x < W:
        bw = int(r.integers(18, 48))
        top = H - int(r.integers(40, 120))
        img[top:, x:x + bw] = K["bg"] * 1.2
        win = r.random((H - top, min(bw, W - x))) < 0.06
        win[:, ::2] = False
        win[1::3] = False
        img[top:, x:x + bw][win] = K["cyan"] * 0.45 if r.random() < 0.4 else K["yellow"] * 0.4
        x += bw + int(r.integers(2, 10))
    # the Spire: setbacks narrowing to a mast
    cx = W // 2
    lit = np.zeros((H, W), bool)
    body = np.zeros((H, W), bool)
    for (y0, half) in ((40, 22), (78, 30), (120, 38), (170, 46)):
        body[y0:, cx - half:cx + half] = True
    body[12:40, cx - 2:cx + 2] = True
    img[body] = K["bg"] * 0.7
    yy, xx = np.nonzero(body)
    win = ((yy % 4) == 1) & ((xx % 3) != 0) & (yy > 44)
    pick = r.random(len(yy)) < 0.22
    lit[yy[win & pick], xx[win & pick]] = True
    img[lit] = K["cyan"] * 0.55
    # the roof: a red light, a glow where HEGEMON is building itself
    return img, (cx, 12)


def glow(img, x, y, r, color, k=1.0):
    y0, y1 = max(0, int(y - r)), min(img.shape[0], int(y + r))
    x0, x1 = max(0, int(x - r)), min(img.shape[1], int(x + r))
    if y0 >= y1 or x0 >= x1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.clip(1 - np.hypot(xx - x, yy - y) / r, 0, 1) ** 2 * k
    img[y0:y1, x0:x1] += np.asarray(color, np.float32) * d[..., None]
