"""Kaia's face, alive: the KAIA desktop's codec rig (kaia-shaders.js, kaia-animator.js) ported to numpy.

The rig moves the photograph itself: brows, lids and gaze, cheeks and mouth corners, the jaw,
breathing and the sway of her head, all from the MediaPipe landmarks in kaia_rig.json. Fields that
only depend on where a pixel is are worked out once; a frame is a few dozen array operations.

Her lips follow what she says: as each character of a line is typed, its sound picks a mouth
shape (open, rounded, spread or closed) and springs carry the mouth from shape to shape.
"""
from __future__ import annotations

import json
import math
import random

import numpy as np
from PIL import Image

from .core import ASSETS

RIG = json.loads((ASSETS / "kaia" / "kaia_rig.json").read_text())
P = {k: np.array(v, np.float32) for k, v in RIG.items() if not k.startswith("_")}
FACE_W = abs(P["cheekL"][0] - P["cheekR"][0])
FACE_H = P["chin"][1] - P["forehead"][1]
FS = FACE_W / 0.40
ASPECT = RIG["_size"][0] / RIG["_size"][1]
METRIC = np.array([1, ASPECT], np.float32)
IRIS = {k: float(np.hypot(*((P[f"iris{k}_edge"] - P[f"iris{k}"]) / METRIC))) for k in "RL"}
# Unit vectors in image pixels, then converted back to UV for texture sampling.
CENTER = (P["mouth_R"] + P["mouth_L"]) * .5
HALF = (P["mouth_L"] - CENTER) / METRIC
WIDTH = np.linalg.norm(HALF)
TX, TY = HALF / WIDTH
ACROSS = np.array([TX, TY], np.float32) * METRIC
DOWN = np.array([-TY, TX], np.float32) * METRIC


def lip_point(key):
    x, y = (P[key] - CENTER) / METRIC
    return (TX * x + TY * y) / WIDTH, TX * y - TY * x


UPPER = lip_point("lip_upper_in")
LOWER = lip_point("lip_lower_in")
LIP_HEIGHT = lip_point("lip_bot")[1] - lip_point("lip_top")[1]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gauss(px, py, c, r):
    dx = (px - c[0]) / r[0]
    dy = (py - c[1]) / r[1]
    return np.exp(-(dx * dx + dy * dy))


def quad3(x, a, b, c):
    la = (x - b[0]) * (x - c[0]) / ((a[0] - b[0]) * (a[0] - c[0]))
    lb = (x - a[0]) * (x - c[0]) / ((b[0] - a[0]) * (b[0] - c[0]))
    lc = (x - a[0]) * (x - b[0]) / ((c[0] - a[0]) * (c[0] - b[0]))
    return a[1] * la + b[1] * lb + c[1] * lc


def _box(px, py, x0, x1, y0, y1):
    cols = np.nonzero((px[0] >= x0) & (px[0] <= x1))[0]
    rows = np.nonzero((py[:, 0] >= y0) & (py[:, 0] <= y1))[0]
    if not len(cols) or not len(rows):
        return None
    return slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)


class Portrait:
    """Renders Kaia at (w, h) pixels, showing the part of the photograph inside `crop` (uv)."""

    def __init__(self, w, h, crop=(0.16, 0.10, 0.84, 0.98)):
        self.w, self.h = w, h
        x0, y0, x1, y1 = crop
        im = Image.open(ASSETS / "kaia" / "kaia_codec.webp").convert("RGBA")
        sw = max(16, int(w / (x1 - x0) * 1.3))
        sh = max(16, int(h / (y1 - y0) * 1.3))
        src = np.asarray(im.resize((sw, sh), Image.LANCZOS), np.float32) / 255
        r, g, b, a = src[..., 0], src[..., 1], src[..., 2], src[..., 3]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        key = smoothstep(0.06, 0.28, g - np.maximum(r, b)) * smoothstep(0.3, 0.75, g)
        self.src = np.stack([luma, key, a], -1).astype(np.float32)
        self.sw, self.sh = sw, sh
        # exposure, as the codec sets it: the face's middle tones near the middle
        fx0, fx1 = int(P["cheekR"][0] * sw), int(P["cheekL"][0] * sw)
        fy0, fy1 = int(P["forehead"][1] * sh), int(P["chin"][1] * sh)
        face = luma[fy0:fy1, fx0:fx1]
        self.exposure = float(np.clip(0.46 / max(1e-3, np.median(face[a[fy0:fy1, fx0:fx1] > 0.5])), 0.7, 1.8))

        xs = x0 + (np.arange(w, dtype=np.float32) + 0.5) / w * (x1 - x0)
        ys = y0 + (np.arange(h, dtype=np.float32) + 0.5) / h * (y1 - y0)
        px, py = np.meshgrid(xs, ys)
        self.px, self.py = px, py
        chin, nose = P["chin"], P["nose_tip"]
        fc = np.array([nose[0], 0.5 * (P["forehead"][1] + chin[1])], np.float32)
        hc = np.array([fc[0], fc[1] - 0.12 * FACE_H], np.float32)
        neck = smoothstep(chin[1] - 0.15 * FACE_H, chin[1] + 0.1 * FACE_H, py)
        hd = np.hypot((px - hc[0]) / ((1.05 + (0.42 - 1.05) * neck) * FACE_W), (py - hc[1]) / FACE_H)
        self.w_head = 1 - smoothstep(1.0, 1.45 + (1.25 - 1.45) * neck, hd)
        self.w_face = gauss(px, py, fc, (0.52 * FACE_W, 0.54 * FACE_H)) * self.w_head
        self.w_core = gauss(px, py, nose, (0.32 * FACE_W, 0.35 * FACE_H))
        self.below = smoothstep(chin[1] + 0.2 * FACE_H, chin[1] + 0.5 * FACE_H, py)
        self.pivot = np.array([chin[0], chin[1] + 0.4 * FACE_H], np.float32)
        F = FS
        G = lambda c, r: gauss(px, py, c, (r[0] * F, r[1] * F))  # noqa: E731
        self.f_browR = G(P["browR_mid"], (0.075, 0.035))
        self.f_browL = G(P["browL_mid"], (0.075, 0.035))
        self.f_innerR = G(P["browR_inner"], (0.032, 0.03))
        self.f_innerL = G(P["browL_inner"], (0.032, 0.03))
        self.f_wide = G(P["eyeR_top"] - [0, 0.01 * F], (0.045, 0.02)) + G(P["eyeL_top"] - [0, 0.01 * F], (0.045, 0.02))
        self.f_under = G(P["eyeR_bot"] + [0, 0.014 * F], (0.05, 0.02)) + G(P["eyeL_bot"] + [0, 0.014 * F], (0.05, 0.02))
        self.f_cheeks = (G(P["eyeR_bot"] + [-0.01 * F, 0.06 * F], (0.06, 0.045))
                         + G(P["eyeL_bot"] + [0.01 * F, 0.06 * F], (0.06, 0.045)))
        self.f_mR = G(P["mouth_R"], (0.052, 0.044))
        self.f_mL = G(P["mouth_L"], (0.052, 0.044))
        m = 0.055
        self.eyes = []
        for side in "RL":
            o, i = P[f"eye{side}_outer"], P[f"eye{side}_inner"]
            bx = _box(px, py, min(o[0], i[0]) - m, max(o[0], i[0]) + m, P[f"eye{side}_top"][1] - 0.06,
                      P[f"eye{side}_bot"][1] + m)
            if bx is not None:
                self.eyes.append((side, bx))
        mR, mL = P["mouth_R"], P["mouth_L"]
        self.mouth_box = _box(px, py, mR[0] - 0.13, mL[0] + 0.13, P["lip_top"][1] - 0.065, chin[1] + 0.07)
        self.out_fade = smoothstep(1.0, 0.86, py)
        self.col_hash = None

    def render(self, s: dict, t: float) -> np.ndarray:
        """s holds the animator's values; returns float32 [h, w, 4]: green light and alpha."""
        px, py = self.px, self.py
        F = FS
        wh = self.w_head
        ang = -s["roll"] * wh
        ox, oy = px - self.pivot[0], py - self.pivot[1]
        ca, sa = np.cos(ang), np.sin(ang)
        qx = self.pivot[0] + ca * ox - sa * oy / ASPECT
        qy = self.pivot[1] + ASPECT * sa * ox + ca * oy
        qx = qx - s["yaw"] * F * (0.016 * self.w_core + 0.005 * wh)
        qy = qy - s["pitch"] * F * (0.013 * self.w_face + 0.006 * wh)
        br = s["breath"]
        qy = qy + br * 0.0045 * F * (0.55 + 0.45 * wh) - br * 0.0015 * F * self.below
        # features move: q is where each pixel reads the photograph from, so moving content by d is q -= d
        raise_, inner, asym = s["browRaise"], s["browInner"], s["browAsym"]
        dy = -(raise_ - asym) * 0.024 * F * self.f_browR - (raise_ + asym) * 0.024 * F * self.f_browL
        dy -= inner * 0.018 * F * (self.f_innerR + self.f_innerL)
        dx = min(inner, 0.0) * -0.009 * F * (self.f_innerR - self.f_innerL)
        dy -= s["wide"] * 0.008 * F * self.f_wide
        dy -= s["squint"] * 0.009 * F * self.f_under
        # Round/spread act on width without turning each vowel into a smile.
        smile = np.clip(s["smile"], -1.0, 1.0)
        dy -= max(smile, 0.0) * 0.009 * F * self.f_cheeks
        smR, smL = np.clip([smile - s["smileAsym"], smile + s["smileAsym"]], -1.0, 1.0)
        rnd, spread = s.get("round", 0.0), s.get("spread", 0.0)
        smR *= 1 - 0.40 * rnd
        smL *= 1 - 0.40 * rnd
        bias = 0.008 * spread - 0.013 * rnd
        horizontal = F * ((max(smL, 0.0) * 0.009 + bias) * self.f_mL - (max(smR, 0.0) * 0.009 + bias) * self.f_mR)
        vertical = -0.021 * F * (smR * self.f_mR + smL * self.f_mL)
        if twitch := s.get("twitch", 0):
            r = gauss(qx, qy, P["nose_R"], (.021 * F, .023 * F))
            lft = gauss(qx, qy, P["nose_L"], (.021 * F, .023 * F))
            bridge = gauss(qx, qy, P["nose_tip"], (.048 * F, .046 * F))
            lip = gauss(qx, qy, P["lip_top"], (.033 * F, .024 * F))
            horizontal += F * twitch * (.003 * lft - .004 * r - .002 * bridge)
            vertical -= F * twitch * (.005 * r + .003 * lft + .004 * bridge + .003 * lip)
        dx += ACROSS[0] * horizontal + DOWN[0] * vertical
        dy += ACROSS[1] * horizontal + DOWN[1] * vertical
        qx = qx - dx
        qy = qy - dy
        interior = np.zeros_like(px)
        cavity = np.zeros_like(px)
        open_ = s["mouthOpen"]
        if open_ > 0.001 and self.mouth_box is not None:
            rs, cs = self.mouth_box
            x0, y0 = qx[rs, cs] - CENTER[0], (qy[rs, cs] - CENTER[1]) / ASPECT
            u, y = (TX * x0 + TY * y0) / WIDTH, TX * y0 - TY * x0
            shape = np.maximum(0.0, 1 - (u / (0.94 - 0.21 * rnd + 0.04 * spread)) ** 2)
            arch = shape * (1.55 - 0.55 * shape)
            curve = np.maximum(0, 1 - u * u)
            lip = UPPER[1] * curve / (1 - UPPER[0] ** 2)
            gap = np.maximum(0, LOWER[1] * curve / (1 - LOWER[0] ** 2) - lip)
            part = open_ * np.clip(LIP_HEIGHT * 0.88, 0.042 * F, 0.059 * F)
            lift = part * arch * (0.18 + 0.09 * spread)
            drop = part * arch - lift
            top, bottom = lip - lift, lip + gap + drop
            # The lips take most of the motion. Fall off to the jaw, then to zero at the neck.
            depth = smoothstep(0.0, 0.090 * F, y - bottom)
            jaw = part * 0.18 * np.exp(-(u / 1.55) ** 2) * (1 - smoothstep(1.6, 2.5, np.abs(u)))
            lower = (drop + (jaw - drop) * depth) * (1 - smoothstep(P["chin"][1] - 0.012 * F, P["chin"][1] + 0.047 * F, qy[rs, cs]))
            upper = lift * (1 - smoothstep(0.0, 0.044 * F, top - y))
            h = np.maximum(0.0001, bottom - top)
            t = np.clip((y - top) / h, 0, 1)
            aa = 0.0024 * F
            interior[rs, cs] = (smoothstep(0, aa, np.minimum(y - top, bottom - y)) * smoothstep(0, 0.16, arch)
                                * smoothstep(0, 0.11, open_))
            edge = np.minimum(0.009 * F, h * 0.45) * (1 - 0.44 * u * u)
            enamel = (smoothstep(0, aa, y - top) * (1 - smoothstep(edge - aa, edge + aa, y - top))
                      * (1 - smoothstep(0.34, 0.79, np.abs(u))) * (1 - 0.62 * rnd))
            tongue = np.exp(-((t - .79 - .18 * u * u) / .19) ** 2 - (u / .51) ** 2)
            rim = np.exp(-((bottom - y) / (.0035 * F)) ** 2 - (u / .60) ** 2)
            cavity[rs, cs] = .038 + .174 * tongue + .080 * rim + (.36 + .17 * spread) * enamel
            shift = np.where(y < top, upper, np.where(y > bottom, -lower, lip + gap * t - y))
            qx[rs, cs] += DOWN[0] * shift
            qy[rs, cs] += DOWN[1] * shift

        # Reconstruct the lid from the local socket before shifting the gaze.
        lids = []
        for side, (rs, cs) in self.eyes:
            closure = s["lid" + side]
            outer, inner = P[f"eye{side}_outer"], P[f"eye{side}_inner"]
            top, bot = P[f"eye{side}_top"], P[f"eye{side}_bot"]
            x, y = qx[rs, cs], qy[rs, cs]
            xmin, xmax = sorted((outer[0], inner[0]))
            edge = np.minimum(x - xmin, xmax - x) / (xmax - xmin)
            ends = smoothstep(-0.075, 0.115, edge)
            topy = quad3(x, outer, top, inner) - 0.003 * F
            boty = np.maximum(topy, quad3(x, outer, bot, inner) + 0.002 * F)
            travel = closure * (boty - topy)
            hi, lo = topy + 0.84 * travel, boty - 0.16 * travel
            aa = 0.0026 * F
            visible = ends * smoothstep(0.0, aa * 1.6, np.minimum(y - hi, lo - y))
            coverage = smoothstep(-0.024 * F, -0.003 * F, y - topy) * (1 - smoothstep(0.001 * F, 0.009 * F, y - boty))
            blend = ends * coverage * smoothstep(0.0, 0.36, closure) * (1 - visible)
            shade = 0.70 + 0.28 * np.exp(-((y - hi + 0.011 * F) / (0.008 * F)) ** 2)
            shade *= 1 - 0.22 * np.exp(-((y - hi + 0.022 * F) / (0.0045 * F)) ** 2)
            lash = np.exp(-((y - hi) / (0.0042 * F)) ** 2) * ends * smoothstep(0, 0.22, closure)
            light = self.sample(x, topy - 0.016 * F)[..., 0] * 0.46 + self.sample(x, boty + 0.019 * F)[..., 0] * 0.54
            lids.append((rs, cs, blend, light * shade, lash, visible))
            reach = smoothstep(0.0, 0.28, edge) * smoothstep(-aa, aa * 1.7, np.minimum(y - topy, boty - y))
            reach *= 1 - smoothstep(0.82, 1.0, closure)
            radius = IRIS[side]
            qx[rs, cs] -= s["gazeX"] * radius * 0.56 * reach
            qy[rs, cs] -= s["gazeY"] * radius * 0.31 * ASPECT * reach

        smp = self.sample(qx, qy)
        for rs, cs, blend, skin, lash, visible in lids:
            patch = smp[rs, cs]
            patch[..., 0] += (skin - patch[..., 0]) * blend
            patch[..., 1] *= (1 - smoothstep(0.0, 0.3, visible) * 0.85) * (1 - blend)
        L = smp[..., 0] * self.exposure
        L = np.clip((np.power(np.maximum(L, 0), 0.85) - 0.1) * 1.38, 0, 1.25)
        for rs, cs, _, _, lash, _ in lids:
            L[rs, cs] *= 1 - 0.86 * lash
        L += (cavity - L) * interior
        key = smp[..., 1] * (1 - interior)
        if self.col_hash is None:
            col = np.floor(qx * 150)
            self.col_hash = (np.sin(col * 12.9898) * 43758.5453) % 1.0
        ph = self.col_hash
        pulse = np.maximum(0.0, np.sin(qy * 26 + s["flowDir"] * s["flowPhase"] * (0.7 + ph) + ph * 6.283)) ** 14
        emission = key * (0.1 + pulse * 0.9) * s["glow"]
        alpha = smp[..., 2] * self.out_fade
        out = np.empty((self.h, self.w, 4), np.float32)
        out[..., 0] = L
        out[..., 1] = emission
        out[..., 2] = interior
        out[..., 3] = alpha
        return out

    def sample(self, qx, qy):
        """Bilinear reads of luma, strand key and alpha at uv positions."""
        x = np.clip(qx * self.sw - 0.5, 0, self.sw - 1.001)
        y = np.clip(qy * self.sh - 0.5, 0, self.sh - 1.001)
        x0 = x.astype(np.int32)
        y0 = y.astype(np.int32)
        fx = (x - x0)[..., None]
        fy = (y - y0)[..., None]
        s = self.src
        a = s[y0, x0]
        b = s[y0, x0 + 1]
        c = s[y0 + 1, x0]
        d = s[y0 + 1, x0 + 1]
        return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ═══ What moves her ═══════════════════════════════════════════════════

NEUTRAL = dict(browRaise=0.0, browInner=0.0, browAsym=0.0, lid=0.06, lidAsym=0.0, wide=0.0, squint=0.0, smile=0.0,
               smileAsym=0.0, mouthOpen=0.0, gazeX=0.0, gazeY=0.0, roll=0.0, yaw=0.0, pitch=0.0, glow=1.0,
               flowSpeed=1.0, flowDir=1.0, breathRate=0.24, breathAmp=1.0, blinkMin=2.4, blinkMax=5.5, blinkSpeed=1.0,
               energy=1.0, saccade=1.0)
MOODS = {
    "neutral": {},
    "happy": dict(smile=1.0, squint=0.55, browRaise=0.3, roll=0.035, pitch=-0.1, glow=1.4, flowSpeed=2.6, energy=1.2),
    "warm": dict(smile=0.45, squint=0.25, browRaise=0.15, roll=0.02, glow=1.2, flowSpeed=1.5),
    "curious": dict(wide=0.85, browRaise=0.7, browAsym=0.22, lid=0.0, roll=-0.05, yaw=0.25, pitch=0.12, mouthOpen=0.08,
                    glow=1.2, flowSpeed=2.0, saccade=1.6, energy=1.3),
    "sad": dict(browInner=0.9, browRaise=-0.1, lid=0.3, gazeY=0.55, gazeX=-0.12, smile=-0.5, pitch=0.55, roll=0.03,
                glow=0.55, flowSpeed=0.7, flowDir=-1.0, breathRate=0.17, breathAmp=1.25, blinkSpeed=0.75, energy=0.5),
    "frustrated": dict(browInner=-0.75, lid=0.18, squint=0.2, smile=-0.35, smileAsym=0.12, pitch=0.1, glow=0.95,
                       flowSpeed=1.4, breathRate=0.32, saccade=1.4),
    "confident": dict(smile=0.35, smileAsym=0.4, lid=0.16, browAsym=0.15, pitch=-0.18, roll=-0.03, glow=1.6,
                      flowSpeed=1.6, saccade=0.45, energy=0.9),
    "angry": dict(browInner=-1.0, browRaise=-0.3, lid=0.24, squint=0.35, smile=-0.55, pitch=0.18, glow=1.5,
                  flowSpeed=2.5, breathRate=0.34, breathAmp=1.2, saccade=0.5, energy=1.3),
    # New for the tower: the operator at work.
    "serious": dict(browInner=-0.3, lid=0.14, squint=0.1, smile=-0.12, pitch=0.06, glow=1.1, saccade=0.7, energy=0.8),
    "worried": dict(browInner=0.7, browRaise=0.2, wide=0.3, smile=-0.3, gazeY=0.1, glow=0.9, saccade=1.5,
                    breathRate=0.3, energy=1.1),
    "grim": dict(browInner=-0.55, browRaise=-0.15, lid=0.22, squint=0.25, smile=-0.25, pitch=0.12, glow=1.2,
                 saccade=0.4, energy=0.7),
    "smirk": dict(smile=0.3, smileAsym=0.55, lid=0.12, browAsym=-0.2, roll=-0.03, glow=1.3, saccade=0.6),
}
SPRING_GROUP = dict(browRaise="face", browInner="face", browAsym="face", lid="face", lidAsym="face", wide="face",
                    squint="face", smile="face", smileAsym="face", mouthOpen="face", gazeX="gaze", gazeY="gaze",
                    roll="head", yaw="head", pitch="head", glow="fx", flowSpeed="fx", flowDir="fx")
OMEGA = dict(face=9.0, gaze=14.0, head=4.0, fx=3.0)

# Talking opens her mouth this far at most: a speaking mouth, not a shout.
TALK_MAX = 0.7

# A mouth shape for each sound: (open, round, spread).
SHAPES = {
    "a": (0.78, 0.0, 0.12), "e": (0.48, 0.0, 0.38), "i": (0.36, 0.0, 0.48), "o": (0.6, 0.7, 0.0),
    "u": (0.34, 0.9, 0.0), "y": (0.32, 0.0, 0.36), "w": (0.16, 1.0, 0.0), "oo": (0.3, 1.0, 0.0),
    "ee": (0.32, 0.0, 0.6), "ou": (0.55, 0.8, 0.0), "ow": (0.65, 0.6, 0.0), "ai": (0.6, 0.0, 0.3),
    "m": (0.0, 0.0, 0.0), "b": (0.0, 0.0, 0.0), "p": (0.0, 0.0, 0.0), "f": (0.1, 0.0, 0.18), "v": (0.1, 0.0, 0.18),
    "th": (0.2, 0.0, 0.12), "sh": (0.22, 0.55, 0.0), "ch": (0.24, 0.5, 0.0), "j": (0.24, 0.5, 0.0),
    "l": (0.3, 0.0, 0.1), "n": (0.22, 0.0, 0.1), "t": (0.22, 0.0, 0.14), "d": (0.24, 0.0, 0.12),
    "s": (0.14, 0.0, 0.32), "z": (0.14, 0.0, 0.32), "c": (0.2, 0.0, 0.25), "x": (0.22, 0.0, 0.25),
    "r": (0.26, 0.45, 0.0), "k": (0.36, 0.0, 0.08), "g": (0.36, 0.0, 0.08), "q": (0.3, 0.6, 0.0),
    "h": (0.4, 0.0, 0.08),
}
REST = (0.0, 0.0, 0.0)
DIGRAPHS = ("oo", "ee", "ou", "ow", "ai", "th", "sh", "ch")


def visemes(text: str) -> list:
    """One mouth shape per character of `text` (so they line up with typing), and a pause after it."""
    out = []
    low = text.lower()
    i = 0
    while i < len(low):
        ch = low[i]
        two = low[i:i + 2]
        if two in DIGRAPHS:
            shape = SHAPES[two]
            out += [(shape, 0.0), (shape, 0.0)]
            i += 2
            continue
        if ch in SHAPES:
            out.append((SHAPES[ch], 0.0))
        elif ch.isdigit():
            out.append((SHAPES["e"], 0.0))
        elif ch in ",;:-":
            out.append((REST, 0.2))
        elif ch in ".!?":
            out.append((REST, 0.42))
        elif ch == "\n":
            out.append((REST, 0.3))
        elif ch == " ":
            out.append((None, 0.0))          # between words the mouth keeps moving toward its last shape
        else:
            out.append((REST, 0.0))
        i += 1
    return out


class Spring:
    __slots__ = ("x", "v", "t")

    def __init__(self, x=0.0):
        self.x = self.t = x
        self.v = 0.0

    def step(self, w, dt):
        # Exact critically damped update, independent of the render cadence.
        x0 = self.x - self.t
        k = self.v + w * x0
        decay = math.exp(-w * dt)
        self.x = self.t + (x0 + k * dt) * decay
        self.v = (self.v - w * k * dt) * decay


GESTURES = {"wink": 1.24, "twitch": .88, "nod": 1.14, "yawn": 3.65}


def gesture_pose(kind, t):
    """Timing and amplitudes match kaia-animator.js."""
    def ease(a, b):
        u = max(0., min(1., (t - a) / (b - a)))
        return u * u * (3 - 2 * u)

    def pulse(a, b, c, d):
        return ease(a, b) * (1 - ease(c, d))

    if kind == "twitch":
        nose = pulse(0, .12, .16, .34) + .72 * pulse(.32, .43, .49, .70)
        cheek = pulse(.03, .19, .44, .88)
        return dict(twitch=nose, squint=.35*cheek, lidR=.26*cheek, lidL=.12*cheek,
                    browInner=-.25*cheek, smileAsym=-.15*cheek, pitch=-.06*nose)
    if kind == "wink":
        eye, grin = pulse(.09, .24, .46, .72), pulse(0, .34, .58, 1.24)
        return dict(lidR=eye, squint=.19*grin, browAsym=.30*grin, smile=.33*grin,
                    smileAsym=-.26*grin, roll=-.037*grin, pitch=.08*eye)
    if kind == "yawn":
        inhale, jaw = pulse(0, .68, 1.84, 2.98), pulse(.22, 1.43, 1.87, 2.94)
        squeeze, exhale = pulse(.46, 1.25, 2.08, 3.22), pulse(2.16, 2.93, 3.03, 3.65)
        return dict(mouthOpen=.91*jaw, round=.77*inhale, lidR=squeeze, lidL=squeeze, squint=.34*squeeze,
                    browInner=.31*inhale, browRaise=.22*inhale, pitch=-.35*inhale+.17*exhale,
                    breath=.86*inhale, smile=.15*exhale)
    dip, lift = pulse(.08, .39, .43, .95), pulse(.50, .81, .86, 1.14)
    return dict(pitch=.31*dip-.09*lift, lidR=.33*dip, lidL=.33*dip, smile=.21*pulse(.12, .53, .70, 1.14))


class Animator:
    """Kaia's moods, blinks, glances and breath; her mouth, when she speaks."""

    def __init__(self, seed=None, mood="neutral"):
        self.rng = random.Random(seed)
        self.time = 0.0
        self.springs = {k: Spring(NEUTRAL[k]) for k in SPRING_GROUP}
        self.mouth = {k: Spring() for k in ("open", "round", "spread")}
        self.preset = dict(NEUTRAL)
        self.set_mood(mood, snap=True)
        self.blink_start = -1.0
        self.blink_next = self.rng.uniform(1.0, 3.0)
        self.blink_double = False
        self.sacc = [0.0, 0.0]
        self.sacc_next = 0.5
        self.fixation = [Spring(), Spring()]
        self.breath = 0.0
        self.flow = 0.0
        self.reactions: list = []
        self.look = None
        self.talking = 0.0
        self.gesture = None

    def set_mood(self, name, snap=False):
        self.mood = name
        self.preset = {**NEUTRAL, **MOODS.get(name, {})}
        for k, s in self.springs.items():
            s.t = self.preset[k]
            if snap:
                s.x = s.t
                s.v = 0.0

    def react(self, kind, strength=1.0):
        if kind in GESTURES:
            if not self.gesture and self.talking <= 0:
                self.gesture = (kind, self.time, strength)
                if kind == "wink":
                    self.blink_next = max(self.blink_next, self.time + 1)
            return
        R = {"hit": dict(dur=0.45, squint=0.8, browInner=-0.8, smile=-0.4, yaw_kick=0.6),
             "smile": dict(dur=1.2, smile=0.8, squint=0.4, browRaise=0.2),
             "surprise": dict(dur=1.0, wide=0.9, browRaise=0.8, mouthOpen=0.2),
             "wince": dict(dur=0.7, squint=0.9, browInner=0.6, smile=-0.5)}[kind]
        R = dict(R)
        R["t"] = 0.0
        R["k"] = strength
        if "yaw_kick" in R:
            self.springs["yaw"].v += self.rng.choice((-1, 1)) * R["yaw_kick"] * strength
            self.springs["roll"].v += self.rng.uniform(-0.15, 0.15) * strength
        self.reactions.append(R)

    def look_at(self, x, y=0.0, hold=0.4):
        self.look = (max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y)), self.time + hold)

    def speak_char(self, shape, pause=0.0):
        """Called as each character is typed: shape is (open, round, spread), None to hold, REST to close."""
        self.talking = 0.25 + pause
        if shape is None:
            for s in self.mouth.values():
                s.t *= 0.6
            if self.rng.random() < 0.25:
                self.springs["pitch"].v += self.rng.uniform(0.04, 0.1)
            return
        o, r, sp = shape
        self.shape_open = o
        self.mouth["open"].t = o
        self.mouth["round"].t = r
        self.mouth["spread"].t = sp

    def voice(self, level):
        """Her recorded voice, this loud (0 to 1), opens the mouth; the letters being said shape it."""
        self.talking = 0.2
        shape = min(1.0, getattr(self, "shape_open", 0.4) / 0.6)
        self.mouth["open"].t = min(1.0, level * 1.1) ** 0.8 * (0.4 + 0.6 * shape) * 0.95

    def hush(self):
        for s in self.mouth.values():
            s.t = 0.0

    def _blink(self):
        if self.blink_start < 0:
            return 0.0
        sp = self.preset["blinkSpeed"]
        close, hold, open_ = 0.092 / sp, 0.044 / sp, 0.172 / sp
        t = self.time - self.blink_start
        if t <= 0:
            return 0.0
        if t < close:
            return smoothstep(0, close, t)
        if t < close + hold:
            return 1.0
        if t < close + hold + open_:
            return 1 - smoothstep(0, open_, t - close - hold)
        if self.blink_double:
            self.blink_double = False
            self.blink_start = self.time + 0.095
            return 0.0
        self.blink_start = -1.0
        return 0.0

    def update(self, dt) -> dict:
        dt = max(0.0, min(dt, 0.1))
        self.time += dt
        P_ = self.preset
        for k, s in self.springs.items():
            s.step(OMEGA[SPRING_GROUP[k]], dt)
        for key, s in self.mouth.items():
            s.step(54.0 if key == "open" and s.t == 0 else 30.0, dt)
        if self.talking > 0:
            self.talking -= dt
            if self.talking <= 0:
                self.hush()
        add: dict = {}
        keep = []
        for r in self.reactions:
            r["t"] += dt
            env = max(0.0, min(1.0, r["t"] / 0.12) * (1 - max(0.0, (r["t"] - r["dur"] * 0.35) / (r["dur"] * 0.65))))
            for k, v in r.items():
                if k not in ("t", "dur", "k", "yaw_kick"):
                    add[k] = add.get(k, 0.0) + v * env * r["k"]
            if r["t"] < r["dur"]:
                keep.append(r)
        self.reactions = keep
        if self.gesture:
            kind, start, strength = self.gesture
            if self.talking > 0:
                strength = max(0, strength - dt / .15)
                self.gesture = (kind, start, strength)
            if not strength or self.time - start >= GESTURES[kind]:
                self.gesture = None
            else:
                for k, v in gesture_pose(kind, self.time - start).items():
                    add[k] = add.get(k, 0) + strength * v
        A = lambda k: add.get(k, 0.0)  # noqa: E731
        S = lambda k: self.springs[k].x  # noqa: E731
        self.breath += dt * math.pi * 2 * P_["breathRate"]
        breath = (math.sin(self.breath) + 0.22 * math.sin(self.breath * 2 - 0.6)) * P_["breathAmp"]
        tt, e = self.time, P_["energy"]
        sway_yaw = (math.sin(tt * 0.31) * 0.6 + math.sin(tt * 0.73 + 1.3) * 0.4) * 0.09 * e
        sway_roll = (math.sin(tt * 0.23 + 2.1) * 0.6 + math.sin(tt * 0.57) * 0.4) * 0.018 * e
        sway_pitch = math.sin(tt * 0.19 + 0.7) * 0.07 * e
        if self.time >= self.sacc_next:
            glance = self.rng.random() < 0.18 * P_["saccade"]
            r = (0.37 if glance else 0.09) * min(1.0, P_["saccade"])
            self.sacc = [self.rng.uniform(-r, r), self.rng.uniform(-r * 0.5, r * 0.5)]
            self.sacc_next = self.time + (self.rng.uniform(0.6, 1.4) if glance else self.rng.uniform(0.4, 2.6)) / max(0.3, P_["saccade"])
        if self.time >= self.blink_next and self.blink_start < 0:
            self.blink_start = self.time
            self.blink_double = self.rng.random() < 0.18
            self.blink_next = self.time + self.rng.uniform(P_["blinkMin"], P_["blinkMax"])
        blink = self._blink()
        gx, gy = S("gazeX") + self.sacc[0], S("gazeY") + self.sacc[1]
        if self.look and self.time < self.look[2]:
            gx, gy = self.look[0], self.look[1]
        for spring, target in zip(self.fixation, (gx, gy)):
            spring.t = max(-1.0, min(1.0, target))
            spring.step(20.0, dt)
        gx, gy = (spring.x for spring in self.fixation)
        base_lid = max(0.0, min(1.0, S("lid") + gy * 0.17 - A("wide") * 0.1 + S("squint") * 0.12))
        lid = base_lid + (1 - base_lid) * blink
        asym = S("lidAsym") * (1 - blink)
        lid_r = lid + asym + (1 - lid - asym) * A("lidR")
        lid_l = lid - asym + (1 - lid + asym) * A("lidL")
        talk = self.mouth["open"].x
        self.flow += dt * 6 * (S("flowSpeed") + A("flowSpeed"))
        return dict(
            browRaise=S("browRaise") + A("browRaise"), browInner=S("browInner") + A("browInner"),
            browAsym=S("browAsym") + A("browAsym"), twitch=A("twitch"), lidR=min(1.0, max(0.0, lid_r)),
            lidL=min(1.0, max(0.0, lid_l)), wide=S("wide") + A("wide"), squint=S("squint") + A("squint"),
            smile=S("smile") + A("smile"), spread=self.mouth["spread"].x,
            smileAsym=S("smileAsym") + A("smileAsym"), mouthOpen=max(0.0, min(1.0, S("mouthOpen") + A("mouthOpen") + min(TALK_MAX, talk * 0.8))),
            round=max(0.0, min(1.0, max(A("round"), self.mouth["round"].x))),
            gazeX=gx, gazeY=gy, roll=S("roll") + sway_roll + A("roll"), yaw=S("yaw") + sway_yaw, pitch=S("pitch") + sway_pitch + A("pitch"),
            breath=breath + A("breath"), glow=max(0.0, S("glow") + A("glow")), flowPhase=self.flow, flowDir=S("flowDir"))
