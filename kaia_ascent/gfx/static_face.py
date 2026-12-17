"""Static's face for the status bar: you, a hacker in a hood with AR glasses and Kaia in your ear.

Five stages of wear as health falls, from clean to bloodied with a swollen eye and a cracked lens, and each
in five poses: looking ahead, glancing left or right, flinching, grinning. Then one for when it's over.
Drawn large with smooth shapes and brought down to the status bar's 44 x 42.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FW, FH = 44, 42           # in the status bar
S = 4                     # drawn this many times larger
CW, CH = FW * S, FH * S
POSES = ("center", "left", "right", "grimace", "grin")

SKIN = np.array([196, 146, 116], np.float32)
SKIN_DARK = np.array([150, 102, 82], np.float32)
HAIR = np.array([34, 28, 30], np.float32)
HOOD = np.array([46, 50, 62], np.float32)
HOOD_IN = np.array([16, 17, 24], np.float32)
BLOOD = np.array([150, 18, 26], np.float32)
BRUISE = np.array([96, 60, 110], np.float32)
CYAN = np.array([0, 240, 255], np.float32)
IRIS = np.array([92, 120, 140], np.float32)


class _Solid:
    """ImageDraw, but shapes come filled unless told otherwise."""

    def __init__(self, d):
        self.d = d

    def __getattr__(self, name):
        f = getattr(self.d, name)
        if name in ("ellipse", "polygon", "rectangle", "rounded_rectangle", "chord", "pieslice"):
            def solid(*a, **kw):
                if "fill" not in kw and "outline" not in kw:
                    kw["fill"] = 255
                return f(*a, **kw)
            return solid
        if name in ("line", "arc"):
            def ink(*a, **kw):
                kw.setdefault("fill", 255)
                return f(*a, **kw)
            return ink
        return f


def _m(fn, blur=0.0):
    im = Image.new("L", (CW, CH))
    fn(_Solid(ImageDraw.Draw(im)))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im, np.float32)[..., None] / 255


def _over(img, mask, color, a=1.0):
    img[:] = img * (1 - mask * a) + np.asarray(color, np.float32) * mask * a


def draw(tier, pose, dead=False):
    """One face, drawn large: health stage 0 (fine) to 4 (barely standing), and a pose."""
    rng = np.random.default_rng(11)
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    img = np.zeros((CH, CW, 3), np.float32)
    img[:] = (np.array([10, 13, 24], np.float32) * (1.2 - yy / CH * 0.5)[..., None])
    _over(img, _m(lambda d: d.ellipse((20, 0, 156, 150)), blur=14), CYAN * 0.25, 0.5)     # the screen's glow behind
    look = {"left": -1, "right": 1}.get(pose, 0)
    fx = look * 7                     # features follow the turn of the head
    ex = look * 10                    # the eyes go further

    # the hood and the shoulders
    _over(img, _m(lambda d: d.polygon([(-4, CH), (6, 132), (46, 116), (130, 116), (170, 132), (CW + 4, CH)])), HOOD)
    _over(img, _m(lambda d: d.ellipse((30 + fx // 2, 6, 146 + fx // 2, 156))), HOOD)
    _over(img, _m(lambda d: d.arc((30 + fx // 2, 6, 146 + fx // 2, 156), 150, 260, width=4)), HOOD * 1.6)
    _over(img, _m(lambda d: d.ellipse((42 + fx // 2, 16, 134 + fx // 2, 150)), blur=3), HOOD_IN)
    _over(img, _m(lambda d: d.line([(60, 150), (66, CH)], width=3)), CYAN * 0.55)          # hood strings
    _over(img, _m(lambda d: d.line([(116, 150), (110, CH)], width=3)), CYAN * 0.55)
    # neck, ears, head
    skin = SKIN.copy()
    if tier >= 4 or dead:
        skin = skin * 0.8 + skin.mean() * 0.2                  # gone pale
    if dead:
        skin = skin * 0.55 + np.array([110, 120, 110], np.float32) * 0.45
    _over(img, _m(lambda d: d.rectangle((70 + fx // 2, 108, 106 + fx // 2, 150))), skin * 0.68)
    for x0 in (47, 119):
        _over(img, _m(lambda d, x0=x0: d.ellipse((x0 + fx // 2, 66, x0 + 11 + fx // 2, 94))), skin * 0.82)
    head = _m(lambda d: d.polygon([(54 + fx, 44), (62 + fx, 26), (88 + fx, 20), (114 + fx, 26), (122 + fx, 44),
                                   (124 + fx, 84), (114 + fx, 112), (98 + fx, 126), (78 + fx, 126),
                                   (62 + fx, 112), (52 + fx, 84)]), blur=1.2)
    light = np.clip(1.12 - (xx - (60 + fx)) / 110 * 0.32, 0.72, 1.12)[..., None]
    _over(img, head, skin * light)
    jaw = _m(lambda d: d.polygon([(56 + fx, 90), (64 + fx, 112), (78 + fx, 124), (98 + fx, 124), (112 + fx, 112),
                                  (120 + fx, 90), (108 + fx, 98), (68 + fx, 98)]), blur=1.0)
    dots = (rng.random((CH, CW)) < 0.33)[..., None].astype(np.float32)
    _over(img, jaw * dots, skin * 0.55, 0.85)                  # stubble
    _over(img, _m(lambda d: d.ellipse((62 + fx, 80, 76 + fx, 92)), blur=4), skin * 1.15, 0.5)   # cheek light
    # hair under the hood
    _over(img, _m(lambda d: d.polygon([(52 + fx, 46), (58 + fx, 26), (88 + fx, 16), (118 + fx, 26), (124 + fx, 46),
                                       (116 + fx, 36), (100 + fx, 31), (86 + fx, 36), (72 + fx, 31), (60 + fx, 40)])),
          HAIR)
    # an earpiece: Kaia, always in your ear
    _over(img, _m(lambda d: d.rectangle((121 + fx // 2, 78, 127 + fx // 2, 86))), np.array([30, 32, 40]))
    if not dead:
        _over(img, _m(lambda d: d.rectangle((123 + fx // 2, 80, 125 + fx // 2, 82))), CYAN)

    # brows
    brow_in = {"grimace": 8, "grin": -3}.get(pose, 0) + (3 if tier >= 3 else 0)
    if dead:
        brow_in = 2
    for side in (-1, 1):
        cx = 88 + fx + side * 15
        inner, outer = cx - side * 11, cx + side * 11
        _over(img, _m(lambda d, i=inner, o=outer: d.line([(i, 56 + brow_in), (o, 54 - brow_in // 3)], width=5)),
              HAIR * 1.2)

    # eyes, behind the glasses
    squint = {"grimace": 0.35, "grin": 0.7}.get(pose, 1.0)
    for side in (-1, 1):
        cx, cy = 88 + fx + side * 15, 70
        h = 6 * squint
        if side == 1 and tier >= 3:
            h *= 0.35 if tier >= 4 else 0.55                  # swollen half shut
        if dead:
            _over(img, _m(lambda d, cx=cx: d.line([(cx - 9, cy), (cx + 9, cy + 1)], width=3)), skin * 0.45)
            continue
        white = _m(lambda d, cx=cx, h=h: d.ellipse((cx - 9, cy - h, cx + 9, cy + h)))
        _over(img, white, np.array([214, 210, 204]))
        ix = cx + ex * 0.42
        iris = _m(lambda d, ix=ix: d.ellipse((ix - 5, cy - 5, ix + 5, cy + 5))) * white
        _over(img, iris, IRIS)
        pupil = _m(lambda d, ix=ix: d.ellipse((ix - 2.4, cy - 2.4, ix + 2.4, cy + 2.4))) * white
        _over(img, pupil, np.array([12, 12, 16]))
        _over(img, _m(lambda d, cx=cx, h=h: d.arc((cx - 10, cy - h - 1, cx + 10, cy + h + 1), 190, 350, width=3)),
              HAIR * 1.4)
        if side == 1 and tier >= 3:
            _over(img, _m(lambda d, cx=cx: d.ellipse((cx - 13, cy - 8, cx + 13, cy + 13)), blur=4), BRUISE, 0.55)
    if tier >= 2 and not dead:                                 # a bruise under the left eye
        _over(img, _m(lambda d: d.ellipse((62 + fx, 72, 86 + fx, 88)), blur=4), BRUISE, 0.6)

    # the AR glasses
    lens_a = 0.22
    for side in (-1, 1):
        cx = 88 + fx + side * 15
        box = (cx - 13, 60, cx + 13, 80)
        _over(img, _m(lambda d, b=box: d.rounded_rectangle(b, radius=4)), CYAN * 0.8, lens_a)
        _over(img, _m(lambda d, b=box: d.rounded_rectangle(b, radius=4, outline=255, width=3)), np.array([24, 26, 34]))
    _over(img, _m(lambda d: d.line([(83 + fx, 66), (93 + fx, 66)], width=3)), np.array([24, 26, 34]))
    if not dead:                                               # a readout on the left lens
        _over(img, _m(lambda d: d.line([(66 + fx, 64), (74 + fx, 64)], width=2)), CYAN, 0.9)
    if tier >= 3 or dead:                                      # a cracked lens
        cx = 103 + fx
        _over(img, _m(lambda d: d.line([(cx - 10, 62), (cx - 2, 70), (cx - 6, 74), (cx + 4, 79)], width=2)),
              np.array([230, 240, 255]), 0.9)
        _over(img, _m(lambda d: d.line([(cx - 2, 70), (cx + 9, 66)], width=2)), np.array([230, 240, 255]), 0.8)

    # nose
    _over(img, _m(lambda d: d.line([(90 + fx, 74), (92 + fx, 92), (88 + fx, 96)], width=3), blur=1), skin * 0.62)
    _over(img, _m(lambda d: d.ellipse((81 + fx, 93, 86 + fx, 97))), skin * 0.45)
    _over(img, _m(lambda d: d.ellipse((91 + fx, 93, 96 + fx, 97))), skin * 0.45)

    # mouth
    mx, my = 88 + fx, 108
    lip = skin * 0.5 + np.array([60, 10, 10])
    if dead:
        _over(img, _m(lambda d: d.ellipse((mx - 8, my - 2, mx + 8, my + 6))), np.array([40, 16, 18]))
    elif pose == "grimace":
        _over(img, _m(lambda d: d.rounded_rectangle((mx - 13, my - 5, mx + 13, my + 5), radius=3)), np.array([40, 16, 18]))
        _over(img, _m(lambda d: d.rectangle((mx - 11, my - 3, mx + 11, my + 3))), np.array([226, 222, 210]))
        _over(img, _m(lambda d: d.line([(mx - 11, my), (mx + 11, my)], width=1)), np.array([120, 110, 100]))
        for k in (-6, 0, 6):
            _over(img, _m(lambda d, k=k: d.line([(mx + k, my - 3), (mx + k, my + 3)], width=1)), np.array([150, 140, 130]))
    elif pose == "grin":
        _over(img, _m(lambda d: d.chord((mx - 14, my - 10, mx + 14, my + 8), 0, 180)), np.array([40, 16, 18]))
        _over(img, _m(lambda d: d.chord((mx - 11, my - 8, mx + 11, my + 2), 0, 180)), np.array([226, 222, 210]))
        _over(img, _m(lambda d: d.arc((mx - 15, my - 12, mx + 15, my + 8), 10, 170, width=3)), lip)
    else:
        down = 2 if tier >= 3 else 0
        _over(img, _m(lambda d: d.line([(mx - 11, my + down), (mx, my), (mx + 10, my + down - 1)], width=3)), lip)
    # the wear
    if tier >= 1 or dead:                                      # a split cheek, bleeding, a graze on the jaw
        _over(img, _m(lambda d: d.ellipse((102 + fx, 80, 118 + fx, 94)), blur=3), BLOOD * 1.1, 0.45)
        _over(img, _m(lambda d: d.line([(106 + fx, 90), (116 + fx, 83)], width=3)), BLOOD)
        _over(img, _m(lambda d: d.line([(112 + fx, 88), (113 + fx, 100), (111 + fx, 106)], width=2)), BLOOD * 0.9)
        _over(img, _m(lambda d: d.ellipse((64 + fx, 102, 76 + fx, 112)), blur=2), BLOOD * 0.9 + 30, 0.4)
    if tier >= 2 or dead:                                      # a cut brow, bleeding down the temple
        _over(img, _m(lambda d: d.line([(62 + fx, 50), (70 + fx, 54)], width=3)), BLOOD)
        _over(img, _m(lambda d: d.line([(60 + fx, 54), (58 + fx, 70), (60 + fx, 82)], width=2)), BLOOD * 0.9)
    if tier >= 3 or dead:                                      # a nosebleed
        _over(img, _m(lambda d: d.line([(84 + fx, 97), (83 + fx, 104), (85 + fx, 106)], width=3)), BLOOD)
        _over(img, _m(lambda d: d.line([(110 + fx, 46), (104 + fx, 40)], width=2)), BLOOD)
    if tier >= 4 or dead:                                      # blood across the brow, a split lip
        _over(img, _m(lambda d: d.polygon([(64 + fx, 40), (80 + fx, 34), (96 + fx, 40), (84 + fx, 46), (70 + fx, 48)]),
                      blur=2), BLOOD, 0.85)
        for x0, y1 in ((70, 64), (78, 58), (88, 56)):
            _over(img, _m(lambda d, x0=x0, y1=y1: d.line([(x0 + fx, 44), (x0 + fx + 1, y1)], width=2)), BLOOD, 0.9)
        _over(img, _m(lambda d: d.line([(mx + 4, my - 1), (mx + 6, my + 6)], width=2)), BLOOD)
    if dead:
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).rotate(-7, resample=Image.BICUBIC,
                                                                          center=(88, 150), fillcolor=(46, 50, 62))
        img = np.asarray(im, np.float32) * 0.8
    return img


def build():
    """Every face the status bar needs: {(stage, pose): 42 x 44 rgb, "dead": ...}."""
    out = {}
    for tier in range(5):
        for pose in POSES:
            out[(tier, pose)] = _small(draw(tier, pose))
    out["dead"] = _small(draw(4, "center", dead=True))
    return out


def _small(big):
    im = Image.fromarray(np.clip(big, 0, 255).astype(np.uint8)).resize((FW, FH), Image.LANCZOS)
    return np.asarray(im, np.float32)


def stage(hp):
    return 0 if hp >= 80 else 1 if hp >= 60 else 2 if hp >= 40 else 3 if hp >= 20 else 4


class StaticFace:
    """Picks the face: how hurt you are, where you're glancing, whether you just got hit or got lucky."""

    def __init__(self, seed=5):
        self.frames = build()
        self.rng = np.random.default_rng(seed)
        self.glance = "center"
        self.glance_t = 1.5
        self.react = None
        self.react_t = 0.0
        self.last_hp = 100
        self.last_score = 0
        self.last_weapons = 0

    def update(self, game, dt):
        p = game.player
        self.glance_t -= dt
        if self.glance_t <= 0:
            self.glance = self.rng.choice(["center", "center", "left", "right"])
            self.glance_t = self.rng.uniform(0.8, 2.2) if self.glance == "center" else self.rng.uniform(0.35, 0.8)
        if p.hp < self.last_hp:
            self.react, self.react_t = "grimace", 0.5
            d = game.hurt_dir
            if abs(d) > 0.35:                                  # a look toward whoever shot you, after the flinch
                self.glance, self.glance_t = ("right" if d > 0 else "left"), 1.2
        elif p.score - self.last_score >= 400 or len(p.weapons) > self.last_weapons:
            self.react, self.react_t = "grin", 1.2
        self.react_t -= dt
        if self.react_t <= 0:
            self.react = None
        self.last_hp, self.last_score, self.last_weapons = p.hp, p.score, len(p.weapons)
        self.dead = game.dead

    def frame(self, hp):
        if getattr(self, "dead", False) or hp <= 0:
            return self.frames["dead"]
        return self.frames[(stage(hp), self.react or self.glance)]


if __name__ == "__main__":
    import sys
    frames = build()
    rows = []
    for tier in range(5):
        rows.append(np.concatenate([frames[(tier, p)] for p in POSES] + [frames["dead"] * (tier == 4)], axis=1))
    sheet = np.concatenate(rows, axis=0)
    big = np.concatenate([draw(0, "center"), draw(2, "grimace"), draw(4, "center"), draw(4, "center", True)], axis=1)
    Image.fromarray(np.clip(sheet, 0, 255).astype(np.uint8)).resize((sheet.shape[1] * 6, sheet.shape[0] * 6),
                                                                     Image.NEAREST).save(sys.argv[1])
    Image.fromarray(np.clip(big, 0, 255).astype(np.uint8)).save(sys.argv[2])
