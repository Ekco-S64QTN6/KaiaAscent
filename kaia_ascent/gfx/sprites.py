"""The things in the tower, drawn as pixel art: NOX's people and machines, HEGEMON, the hardware
you take back, Pixel, the furniture, and the weapons in your hands.

Every sprite is drawn flat in the KAIA palette on a small canvas, then shaded top to bottom and
outlined, so they sit in the screensaver's world. They face the camera.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .core import F12, K, text_mask


def c8(c, k=1.0):
    a = np.clip(np.asarray(c, np.float32) * k, 0, 255)
    return tuple(int(v) for v in a) + (255,)


class _Scaled:
    """An ImageDraw whose coordinates and widths are all multiplied by `k`."""

    def __init__(self, d, k):
        self.d, self.k = d, k

    def _p(self, xy):
        k = self.k
        if isinstance(xy, (list, tuple)) and xy and isinstance(xy[0], (list, tuple)):
            return [(x * k, y * k) for x, y in xy]
        return [v * k for v in xy]

    def rectangle(self, xy, **kw):
        x0, y0, x1, y1 = self._p(xy)
        self.d.rectangle((x0, y0, x1 + self.k - 1, y1 + self.k - 1), **kw)

    def ellipse(self, xy, **kw):
        self.d.ellipse(self._p(xy), **kw)

    def polygon(self, xy, **kw):
        self.d.polygon(self._p(xy), **kw)

    def line(self, xy, fill=None, width=1):
        self.d.line(self._p(xy), fill=fill, width=max(1, int(round(width * self.k))))

    def point(self, xy, fill=None):
        x, y = xy
        self.rectangle((x, y, x, y), fill=fill)


class Canvas:
    def __init__(self, w, h, k=1):
        self.w, self.h = w, h
        self.k = k
        self.im = Image.new("RGBA", (int(w * k), int(h * k)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im) if k == 1 else _Scaled(ImageDraw.Draw(self.im), k)

    def rect(self, x0, y0, x1, y1, c, shade=True):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        self.d.rectangle((x0, y0, x1, y1), fill=c8(c))
        if shade and x1 - x0 >= 2 and y1 - y0 >= 2:
            self.d.line((x0, y0, x1, y0), fill=c8(c, 1.35))
            self.d.line((x0, y0, x0, y1), fill=c8(c, 1.15))
            self.d.line((x0, y1, x1, y1), fill=c8(c, 0.6))
            self.d.line((x1, y0, x1, y1), fill=c8(c, 0.7))

    def poly(self, pts, c, edge=None):
        self.d.polygon([(float(x), float(y)) for x, y in pts], fill=c8(c),
                       outline=c8(edge) if edge is not None else None)

    def ellipse(self, x0, y0, x1, y1, c, edge=None):
        self.d.ellipse((x0, y0, x1, y1), fill=c8(c), outline=c8(edge) if edge is not None else None)

    def line(self, pts, c, w=1):
        self.d.line([(float(x), float(y)) for x, y in pts], fill=c8(c), width=w)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.d.point((x, y), fill=c8(c))

    def limb(self, x0, y0, x1, y1, width, c):
        """A limb from joint to joint: a thick line, rounded off at each end."""
        self.line([(x0, y0), (x1, y1)], c, width)
        r = width / 2 - 0.5
        for x, y in ((x0, y0), (x1, y1)):
            self.ellipse(x - r, y - r, x + r, y + r, c)

    def text(self, s, x, y, c):
        m = text_mask(F12, s)
        a = np.asarray(self.im).copy()
        h, w = m.shape
        reg = a[y:y + h, x:x + w]
        mm = m[:reg.shape[0], :reg.shape[1]]
        reg[mm] = c8(c)
        self.im = Image.fromarray(a)
        self.d = ImageDraw.Draw(self.im) if self.k == 1 else _Scaled(ImageDraw.Draw(self.im), self.k)

    def array(self, outline=True, light=True) -> np.ndarray:
        return finish(np.asarray(self.im, np.float32), outline, light)


def finish(a, outline=True, light=True):
    a = a.copy()
    alpha = a[..., 3] > 127
    a[..., 3] = np.where(alpha, 255, 0)
    if light:
        h = a.shape[0]
        a[..., :3] *= np.linspace(1.12, 0.82, h)[:, None, None]
    if outline:
        ring = ndi.binary_dilation(alpha) & ~alpha
        a[ring, :3] = K["bg"]
        a[ring, 3] = 255
    return a


def rotate(rgba, deg, pivot):
    im = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8))
    return np.asarray(im.rotate(deg, resample=Image.NEAREST, center=pivot), np.float32)


def squash(rgba, ky, anchor_bottom=True):
    h, w = rgba.shape[:2]
    nh = max(1, int(h * ky))
    im = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8)).resize((w, nh), Image.NEAREST)
    out = np.zeros_like(rgba)
    out[h - nh:] = np.asarray(im, np.float32)
    return out


def sparks(rgba, rng, n=10, color=K["cyan"], box=None):
    a = rgba.copy()
    h, w = a.shape[:2]
    x0, y0, x1, y1 = box or (w // 4, h // 4, 3 * w // 4, 3 * h // 4)
    for _ in range(n):
        x, y = int(rng.integers(x0, x1)), int(rng.integers(y0, y1))
        a[y, x] = [*(color * 1.2 + 40), 255]
        if x + 1 < w:
            a[y, x + 1] = [*color, 255]
    return np.clip(a, 0, 255)


def flash(c: Canvas, x, y, r, col=K["yellow"]):
    """A muzzle flash: a star, white in the middle."""
    pts = []
    for i in range(16):
        a = i * math.pi / 8
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    c.poly(pts, col)
    c.ellipse(x - r * 0.35, y - r * 0.35, x + r * 0.35, y + r * 0.35, K["white"])


# ═══ People ═══════════════════════════════════════════════════════════

GUARD = dict(suit=K["line"] * 1.5 + K["dim"] * 0.25, vest=K["dim"] * 0.75, trim=K["red"], skin=None,
             helmet=K["mid"] * 0.8, visor=K["red"], boots=K["bg"] * 1.6, gun=K["bg"] * 1.8, bulk=0)
ENFORCER = dict(suit=K["bg"] * 2.0, vest=K["line"] * 1.6, trim=K["orange"], helmet=K["line"] * 1.9,
                visor=K["orange"], boots=K["bg"] * 1.2, gun=K["bg"] * 1.5, bulk=3)


def humanoid(p, pose="stand", step=0.0, size=64) -> np.ndarray:
    """A NOX security officer facing you. pose: stand, walk, aim, fire, pain."""
    c = Canvas(size, size)
    cx = size // 2
    b = p["bulk"]
    bob = 1 if pose == "walk" and abs(step) > 0.5 else 0
    top = 3 + bob
    # legs
    for side in (-1, 1):
        lift = max(0.0, step * side) if pose == "walk" else 0.0
        hip_x = cx + side * (4 + b // 2)
        foot_y = 62 - int(lift * 5)
        knee_x = hip_x + side * (1 + int(lift * 2))
        c.limb(hip_x, 42 + bob, knee_x, 52 + bob - int(lift * 3), 6 + b // 2, p["suit"])
        c.limb(knee_x, 52 + bob - int(lift * 3), hip_x, foot_y - 3, 6 + b // 2, p["suit"])
        c.rect(hip_x - 3 - b // 2, foot_y - 4, hip_x + 3 + b // 2, foot_y, p["boots"])
    # torso
    sh = 11 + b
    c.poly([(cx - sh, top + 15), (cx + sh, top + 15), (cx + 8 + b // 2, top + 36), (cx - 8 - b // 2, top + 36)], p["vest"])
    c.rect(cx - 8 - b // 2, top + 34, cx + 8 + b // 2, top + 39, p["suit"])
    c.rect(cx - 9 - b // 2, top + 34, cx + 9 + b // 2, top + 35, p["trim"] * 0.8, shade=False)
    c.rect(cx - 5, top + 19, cx + 5, top + 28, p["vest"] * 1.25)                # chest plate
    c.rect(cx - 3, top + 21, cx + 3, top + 22, p["trim"], shade=False)           # NOX flash
    if b:
        for side in (-1, 1):                                                     # pauldrons
            c.ellipse(cx + side * (sh - 1) - 5, top + 13, cx + side * (sh - 1) + 5, top + 21, p["helmet"])
            c.rect(cx + side * (sh - 1) - 4, top + 17, cx + side * (sh - 1) + 4, top + 18, p["trim"], shade=False)
    # arms and the gun
    if pose in ("aim", "fire"):
        for side in (-1, 1):
            c.limb(cx + side * sh, top + 17, cx + side * 6, top + 27, 5 + b // 2, p["suit"])
            c.limb(cx + side * 6, top + 27, cx + side * 2, top + 24, 5, p["suit"])
        c.rect(cx - 4, top + 18, cx + 4, top + 26, p["gun"])
        c.ellipse(cx - 3, top + 20, cx + 3, top + 26, K["bg"])
        c.ellipse(cx - 1, top + 22, cx + 1, top + 24, K["bg"] * 0.5)
        if pose == "fire":
            flash(c, cx, top + 23, 9)
    elif pose == "pain":
        c.limb(cx - sh, top + 17, cx - sh - 6, top + 8, 5 + b // 2, p["suit"])
        c.limb(cx + sh, top + 17, cx + sh + 5, top + 27, 5 + b // 2, p["suit"])
        c.rect(cx + sh + 2, top + 26, cx + sh + 12, top + 30, p["gun"])
    else:
        swing = int(step * 2) if pose == "walk" else 0
        for side in (-1, 1):
            c.limb(cx + side * sh, top + 17, cx + side * (sh + 1), top + 30 + side * swing, 5 + b // 2, p["suit"])
        c.poly([(cx + sh - 2, top + 30), (cx - 6, top + 25), (cx - 4, top + 22), (cx + sh + 1, top + 27)], p["gun"])
        c.rect(cx + sh - 3, top + 28, cx + sh + 2, top + 33, p["suit"] * 1.2)
    # head
    hw = 6 + b // 2
    c.rect(cx - 2, top + 12, cx + 2, top + 16, p["suit"])
    c.ellipse(cx - hw, top, cx + hw, top + 14, p["helmet"])
    c.rect(cx - hw + 1, top + 5, cx + hw - 1, top + 8, p["visor"], shade=False)
    c.rect(cx - hw + 2, top + 5, cx - hw + 4, top + 5, K["white"], shade=False)
    if b:
        c.rect(cx - 1, top + 8, cx + 1, top + 12, p["visor"] * 0.7, shade=False)
    if pose == "pain":
        c.rect(cx - hw + 1, top + 5, cx + hw - 1, top + 8, K["white"], shade=False)
    return c.array()


def deaths(stand: np.ndarray, rng, color=K["cyan"]):
    """Falling: hit, buckling, going over, down."""
    h, w = stand.shape[:2]
    pivot = (w // 2, h - 2)
    d0 = sparks(rotate(stand, -6, pivot), rng, 12, color)
    d1 = sparks(rotate(squash(stand, 0.86), -24, pivot), rng, 8, color)
    d2 = rotate(squash(stand, 0.8), -62, pivot)
    lying = rotate(stand, -88, pivot)
    # settle what is lying onto the floor
    ys = np.nonzero(lying[..., 3].max(1) > 0)[0]
    dead = np.zeros_like(lying)
    if len(ys):
        shift = h - 1 - ys.max()
        dead[shift:] = lying[:h - shift] if shift > 0 else lying
    return [d0, d1, d2, dead]


def person_frames(p, seed):
    rng = np.random.default_rng(seed)
    f = {"stand": humanoid(p, "stand"), "aim": humanoid(p, "aim"), "fire": humanoid(p, "fire"),
         "pain": humanoid(p, "pain")}
    f["walk"] = [humanoid(p, "walk", s) for s in (1.0, 0.0, -1.0, 0.0)]
    f["die"] = deaths(f["stand"], rng)
    return f


# ═══ Machines ═════════════════════════════════════════════════════════


def hound(pose="stand", step=0.0) -> np.ndarray:
    """A NOX patrol hound: a four-legged chassis, a jaw, one red lens."""
    c = Canvas(48, 40)
    body, dark, lens = K["dim"] * 0.9, K["line"] * 1.8, K["red"]
    for i, (lx, side) in enumerate(((12, -1), (36, 1), (16, -1), (32, 1))):
        back = i >= 2
        lift = max(0.0, step * side * (-1 if back else 1)) if pose == "walk" else 0
        y1 = 38 - int(lift * 4) - (3 if back else 0)
        c.limb(lx, 22, lx + side * 2, y1, 4 if not back else 3, dark if back else body)
        c.rect(lx + side * 2 - 2, y1 - 1, lx + side * 2 + 2, y1 + 1, K["bg"] * 1.6)
    c.ellipse(8, 14, 40, 28, dark)                      # the body behind the head
    c.rect(14, 15, 34, 18, body * 1.2)
    open_ = pose in ("bite", "pain")
    c.poly([(16, 8), (32, 8), (35, 22), (13, 22)], body)
    c.rect(18, 4, 21, 9, body)                           # ears
    c.rect(27, 4, 30, 9, body)
    c.ellipse(20, 11, 28, 19, K["bg"])
    c.ellipse(21, 12, 27, 18, lens * (1.2 if pose == "bite" else 1.0))
    c.ellipse(23, 14, 25, 16, K["white"])
    jaw = 30 if open_ else 26
    c.poly([(15, 22), (33, 22), (30, jaw), (18, jaw)], dark)
    if open_:
        c.rect(17, 23, 31, 26, K["bg"])
        for x in range(18, 31, 3):
            c.rect(x, 23, x + 1, 24, K["text"], shade=False)
    if pose == "pain":
        c.ellipse(21, 12, 27, 18, K["white"])
    return c.array()


def hound_frames(seed):
    rng = np.random.default_rng(seed)
    stand = hound("stand")
    f = {"stand": stand, "aim": hound("bite"), "fire": hound("bite"), "pain": hound("pain"),
         "walk": [hound("walk", s) for s in (1.0, 0.0, -1.0, 0.0)]}
    d0 = sparks(rotate(stand, -10, (24, 38)), rng, 12, K["orange"])
    d1 = sparks(squash(stand, 0.7), rng, 10, K["orange"])
    d2 = squash(stand, 0.45)
    dead = squash(rotate(stand, -20, (24, 38)), 0.35)
    f["die"] = [d0, d1, d2, dead]
    return f


def drone(pose="fly", phase=0) -> np.ndarray:
    """A security drone: a lens in a ring, two rotors, a gun pod under it."""
    c = Canvas(48, 40)
    shell, dark = K["mid"] * 0.7, K["line"] * 1.8
    for side in (-1, 1):
        c.rect(24 + side * 10, 15, 24 + side * 19, 17, dark)
        rx = 24 + side * 19
        span = 9 if phase % 2 == 0 else 5
        c.rect(rx - span, 11, rx + span, 12, K["text"] * 0.55, shade=False)
        c.rect(rx - 1, 12, rx + 1, 18, dark)
    c.ellipse(12, 8, 36, 30, shell)
    c.ellipse(15, 11, 33, 27, dark)
    lens = K["white"] if pose == "fire" else K["red"]
    c.ellipse(19, 14, 29, 24, K["bg"])
    c.ellipse(21, 16, 27, 22, lens)
    c.ellipse(23, 17, 24, 18, K["white"])
    c.rect(21, 29, 27, 33, dark)
    c.rect(23, 33, 25, 36, K["bg"])
    if pose == "fire":
        flash(c, 24, 36, 6, K["red"] * 0.6 + K["pink"] * 0.5)
    if pose == "pain":
        c.ellipse(15, 11, 33, 27, K["white"] * 0.8)
    return c.array()


def drone_frames(seed):
    rng = np.random.default_rng(seed)
    fly = [drone("fly", i) for i in range(2)]
    f = {"stand": fly[0], "walk": [fly[0], fly[1], fly[0], fly[1]], "aim": drone("aim"), "fire": drone("fire"),
         "pain": drone("pain")}
    f["die"] = [sparks(rotate(fly[0], 15, (24, 20)), rng, 14, K["orange"]),
                sparks(rotate(fly[0], 40, (24, 20)), rng, 10, K["yellow"]),
                rotate(squash(fly[0], 0.6), 70, (24, 30)), squash(rotate(fly[0], 90, (24, 20)), 0.5)]
    return f


def warden(pose="stand", step=0.0) -> np.ndarray:
    """The Warden: HEGEMON's bodyguard, an exo-frame with a gun on each arm."""
    c = Canvas(80, 96)
    frame, plate, amber, dark = K["dim"] * 0.65, K["line"] * 2.2, K["orange"], K["bg"] * 1.7
    cx = 40
    for side in (-1, 1):
        lift = max(0.0, step * side) if pose == "walk" else 0.0
        hx = cx + side * 10
        fy = 94 - int(lift * 6)
        c.limb(hx, 58, hx + side * 4, 74 - int(lift * 3), 10, frame)
        c.limb(hx + side * 4, 74 - int(lift * 3), hx, fy - 6, 9, plate)
        c.rect(hx - 8, fy - 6, hx + 8, fy, dark)
        c.rect(hx - 2, 66, hx + 2, 70, amber, shade=False)
    c.poly([(cx - 22, 22), (cx + 22, 22), (cx + 14, 60), (cx - 14, 60)], plate)
    c.rect(cx - 10, 28, cx + 10, 46, frame)
    c.ellipse(cx - 6, 31, cx + 6, 43, K["bg"])
    c.ellipse(cx - 4, 33, cx + 4, 41, amber)
    for side in (-1, 1):
        sx = cx + side * 26
        c.ellipse(sx - 9, 16, sx + 9, 32, plate)
        up = pose in ("aim", "fire")
        c.limb(sx, 26, sx + side * 2, 44 if not up else 40, 9, frame)
        gy = 50 if not up else 42
        c.rect(sx - 7 + side * 2, gy - 8, sx + 7 + side * 2, gy + 10, dark)
        for k in (-3, 3):
            c.ellipse(sx + side * 2 + k - 2, gy + 4, sx + side * 2 + k + 2, gy + 8, K["bg"] * 0.4)
        if pose == "fire":
            flash(c, sx + side * 2, gy + 6, 11, K["orange"])
    c.rect(cx - 9, 8, cx + 9, 22, plate)
    c.rect(cx - 7, 13, cx + 7, 16, amber, shade=False)
    if pose == "pain":
        c.rect(cx - 7, 13, cx + 7, 16, K["white"], shade=False)
        c.ellipse(cx - 4, 33, cx + 4, 41, K["white"])
    return c.array()


def boom(size, phase, rng, col=K["orange"]) -> np.ndarray:
    """An explosion's frame: a ball of fire, smoke at its edge."""
    c = Canvas(size, size)
    s = size / 2
    r = s * (0.35 + 0.6 * phase)
    for i in range(10):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0, r * 0.6)
        rr = r * rng.uniform(0.35, 0.6)
        x, y = s + d * math.cos(a), s + d * math.sin(a)
        c.ellipse(x - rr, y - rr, x + rr, y + rr, K["faint"] * 1.6 if phase > 0.6 else col)
    c.ellipse(s - r * 0.55, s - r * 0.55, s + r * 0.55, s + r * 0.55, K["yellow"] if phase < 0.7 else K["orange"] * 0.7)
    if phase < 0.4:
        c.ellipse(s - r * 0.3, s - r * 0.3, s + r * 0.3, s + r * 0.3, K["white"])
    return c.array(outline=False, light=False)


def warden_frames(seed):
    rng = np.random.default_rng(seed)
    stand = warden("stand")
    f = {"stand": stand, "aim": warden("aim"), "fire": warden("fire"), "pain": warden("pain"),
         "walk": [warden("walk", s) for s in (1.0, 0.0, -1.0, 0.0)]}
    die = []
    for k in range(3):
        fr = sparks(squash(stand, 1 - 0.15 * k), rng, 18, K["orange"])
        b = boom(48, 0.3 + 0.3 * k, rng)
        y0, x0 = 20 + 10 * k, 16
        reg = fr[y0:y0 + 48, x0:x0 + 48]
        al = b[..., 3:4] / 255
        reg[:] = reg * (1 - al) + b * al
        die.append(fr)
    wreck = squash(rotate(stand, -12, (40, 94)), 0.35)
    die.append(wreck)
    f["die"] = die
    return f


def hegemon(pose="stand", step=0.0) -> np.ndarray:
    """HEGEMON's war-frame: legs like pillars, missile pods, rotary guns, its eye in its chest."""
    c = Canvas(128, 128)
    hull, armor, dark, red = K["line"] * 2.0, K["dim"] * 0.7, K["bg"] * 1.6, K["red"]
    cx = 64
    for side in (-1, 1):
        lift = max(0.0, step * side) if pose == "walk" else 0.0
        hx = cx + side * 20
        fy = 127 - int(lift * 8)
        c.limb(hx, 80, hx + side * 8, 100 - int(lift * 4), 16, armor)
        c.limb(hx + side * 8, 100 - int(lift * 4), hx + side * 2, fy - 8, 14, hull)
        c.poly([(hx - 14 + side * 2, fy), (hx + 14 + side * 2, fy), (hx + 10 + side * 2, fy - 9), (hx - 10 + side * 2, fy - 9)], dark)
        c.rect(hx + side * 8 - 3, 96 - int(lift * 4), hx + side * 8 + 3, 102 - int(lift * 4), red, shade=False)
    c.poly([(cx - 36, 30), (cx + 36, 30), (cx + 26, 84), (cx - 26, 84)], hull)
    c.poly([(cx - 30, 34), (cx + 30, 34), (cx + 22, 80), (cx - 22, 80)], armor)
    # the eye
    c.ellipse(cx - 16, 40, cx + 16, 66, dark)
    eye = K["white"] if pose == "pain" else red
    c.ellipse(cx - 12, 44, cx + 12, 62, eye * 0.55)
    c.ellipse(cx - 7, 47, cx + 7, 59, eye)
    c.ellipse(cx - 2, 51, cx + 2, 55, K["bg"])
    for y in range(70, 80, 3):
        c.rect(cx - 18, y, cx + 18, y + 1, dark, shade=False)
    # missile pods on the shoulders
    for side in (-1, 1):
        px = cx + side * 40
        c.rect(px - 14, 14, px + 14, 36, armor)
        for i in range(3):
            for j in range(2):
                hx = px - 9 + i * 9
                hy = 19 + j * 9
                col = K["yellow"] if pose == "rocket" else K["bg"]
                c.ellipse(hx - 3, hy - 3, hx + 3, hy + 3, col)
        if pose == "rocket":
            flash(c, px, 25, 12, K["orange"])
    # rotary guns under the pods
    up = pose in ("aim", "fire")
    for side in (-1, 1):
        gx = cx + side * 46
        gy = 56 if up else 66
        c.limb(cx + side * 34, 40, gx, gy - 8, 12, hull)
        c.rect(gx - 9, gy - 10, gx + 9, gy + 14, dark)
        for k in range(6):
            a = k * math.pi / 3 + (0.5 if pose == "fire" else 0)
            c.ellipse(gx + 5 * math.cos(a) - 2, gy + 5 + 5 * math.sin(a) - 2,
                      gx + 5 * math.cos(a) + 2, gy + 5 + 5 * math.sin(a) + 2, K["bg"] * 0.4)
        if pose == "fire":
            flash(c, gx, gy + 5, 14, K["yellow"])
    # its head: a sensor mast
    c.rect(cx - 10, 16, cx + 10, 30, armor)
    c.rect(cx - 8, 21, cx + 8, 24, red, shade=False)
    c.line([(cx + 6, 16), (cx + 12, 2)], K["mid"], 2)
    c.px(cx + 12, 1, red)
    return c.array()


def hegemon_frames(seed):
    rng = np.random.default_rng(seed)
    stand = hegemon("stand")
    f = {"stand": stand, "aim": hegemon("aim"), "fire": hegemon("fire"), "rocket": hegemon("rocket"),
         "pain": hegemon("pain"), "walk": [hegemon("walk", s) for s in (1.0, 0.0, -1.0, 0.0)]}
    die = []
    for k in range(4):
        fr = sparks(squash(stand, 1 - 0.1 * k), rng, 30, K["orange"], (16, 16, 112, 112))
        for _ in range(2 + k):
            b = boom(48, rng.uniform(0.2, 0.8), rng)
            y0, x0 = int(rng.integers(10, 70)), int(rng.integers(10, 70))
            reg = fr[y0:y0 + 48, x0:x0 + 48]
            al = b[..., 3:4] / 255
            reg[:] = reg * (1 - al) + b * al
        die.append(fr)
    f["die"] = die
    f["wreck"] = squash(rotate(stand, 8, (64, 126)), 0.4)
    return f


def core(shield=True, phase=0) -> np.ndarray:
    """HEGEMON with its body gone: the eye, loose, in a shield while its masts stand."""
    c = Canvas(64, 64)
    c.ellipse(16, 16, 48, 48, K["bg"] * 1.6)
    c.ellipse(20, 20, 44, 44, K["red"] * 0.6)
    look = [0, 2, 0, -2][phase % 4]
    c.ellipse(25 + look, 25, 39 + look, 39, K["red"])
    c.ellipse(30 + look, 30, 34 + look, 34, K["bg"])
    for k in range(6):
        a = k * math.pi / 3 + phase * 0.3
        x, y = 32 + 20 * math.cos(a), 32 + 20 * math.sin(a)
        c.line([(32 + 15 * math.cos(a), 32 + 15 * math.sin(a)), (x, y)], K["dim"], 2)
    out = c.array()
    if shield:
        yy, xx = np.mgrid[0:64, 0:64]
        r = np.hypot(xx - 31.5, yy - 31.5)
        hexes = ((np.floor(xx / 6) + np.floor(yy / 6) + phase) % 3 == 0)
        ring = (r < 31) & (r > 26) | ((r < 31) & hexes & (r > 20))
        al = np.where(ring, 150, 0)
        sh = np.zeros_like(out)
        sh[..., :3] = K["cyan"]
        sh[..., 3] = al
        a = sh[..., 3:4] / 255
        out[..., :3] = out[..., :3] * (1 - a) + sh[..., :3] * a
        out[..., 3] = np.maximum(out[..., 3], al)
    return out


def pylon(live=True, phase=0) -> np.ndarray:
    """An uplink mast: what HEGEMON climbs out through."""
    c = Canvas(32, 96)
    c.rect(6, 70, 26, 95, K["line"] * 2)
    c.rect(9, 74, 23, 78, K["red"] if live else K["dim"] * 0.5, shade=False)
    c.line([(16, 70), (16, 6)], K["mid"] * 0.8, 3)
    for y in range(14, 70, 10):
        c.line([(9, y + 8), (16, y), (23, y + 8)], K["dim"], 1)
    if live:
        on = phase % 2 == 0
        c.ellipse(12, 2, 20, 10, K["red"] if on else K["red"] * 0.5)
        if on:
            c.ellipse(14, 4, 18, 8, K["white"])
    else:
        c.line([(16, 30), (22, 18)], K["bg"], 2)
    return c.array()


# ═══ Things to pick up ════════════════════════════════════════════════


def item(kind) -> np.ndarray:
    c = Canvas(32, 32)
    if kind == "ammo":
        c.rect(8, 18, 24, 31, K["line"] * 2)
        for x in (11, 15, 19):
            c.rect(x, 12, x + 2, 18, K["orange"] * 0.9)
            c.rect(x, 12, x + 2, 13, K["yellow"], shade=False)
        c.rect(10, 22, 22, 24, K["orange"] * 0.6, shade=False)
    elif kind == "ammo_case":
        c.rect(3, 16, 29, 31, K["line"] * 1.6)
        c.rect(3, 16, 29, 18, K["mid"] * 0.9)
        c.rect(12, 12, 20, 16, K["dim"])
        c.rect(14, 13, 18, 15, K["bg"], shade=False)
        c.rect(5, 21, 27, 25, K["orange"] * 0.75, shade=False)
        for x in (7, 11, 15, 19, 23):
            c.rect(x, 22, x + 2, 24, K["yellow"], shade=False)
        c.rect(3, 29, 29, 31, K["bg"] * 0.6)
    elif kind == "stim":
        c.rect(14, 8, 18, 30, K["mid"] * 0.8)
        c.rect(15, 14, 17, 26, K["cyan"], shade=False)
        c.rect(13, 6, 19, 9, K["dim"])
        c.rect(15, 28, 17, 31, K["text"])
    elif kind == "medkit":
        c.rect(5, 14, 27, 31, K["text"] * 0.85)
        c.rect(12, 11, 20, 14, K["dim"])
        c.rect(14, 17, 18, 28, K["green"], shade=False)
        c.rect(10, 21, 22, 24, K["green"], shade=False)
    elif kind == "oneup":
        c.poly([(16, 2), (24, 14), (16, 31), (8, 14)], K["green"] * 0.8)
        c.poly([(16, 2), (24, 14), (16, 18)], K["green"] * 1.2)
        c.rect(15, 10, 17, 22, K["white"], shade=False)
    elif kind == "ram":
        c.rect(2, 20, 29, 29, K["green"] * 0.45)
        for x in range(4, 28, 5):
            c.rect(x, 22, x + 3, 26, K["bg"], shade=False)
        for x in range(3, 29, 2):
            c.px(x, 29, K["yellow"])
        c.rect(14, 28, 15, 29, K["bg"], shade=False)
    elif kind == "cpu":
        c.rect(7, 15, 25, 31, K["line"] * 1.8)
        for x in range(8, 25, 2):
            c.px(x, 31, K["yellow"])
        c.rect(10, 18, 22, 28, K["mid"] * 0.9)
        c.rect(12, 21, 20, 22, K["text"], shade=False)
    elif kind == "gpu":
        c.rect(1, 16, 30, 31, K["bg"] * 1.8)
        for fx in (8, 23):
            c.ellipse(fx - 6, 18, fx + 6, 30, K["line"] * 1.6)
            c.ellipse(fx - 2, 22, fx + 2, 26, K["dim"])
        c.rect(1, 16, 30, 17, K["green"], shade=False)
        c.rect(13, 20, 18, 28, K["cyan"] * 0.6, shade=False)
    elif kind == "core":
        c.poly([(16, 6), (28, 14), (28, 26), (16, 31), (4, 26), (4, 14)], K["purple"] * 0.8)
        c.poly([(16, 6), (28, 14), (16, 20), (4, 14)], K["pink"] * 0.9)
        c.ellipse(12, 16, 20, 24, K["white"])
    elif kind in ("key_cyan", "key_pink", "key_amber"):
        col = {"key_cyan": K["cyan"], "key_pink": K["pink"], "key_amber": K["orange"]}[kind]
        c.rect(6, 14, 26, 30, K["text"] * 0.8)
        c.rect(6, 14, 26, 18, col, shade=False)
        c.rect(9, 21, 15, 27, K["yellow"] * 0.7)
        c.rect(18, 22, 24, 23, K["dim"], shade=False)
        c.rect(18, 25, 22, 26, K["dim"], shade=False)
    elif kind == "smg":
        c.rect(3, 18, 26, 23, K["bg"] * 1.9)
        c.rect(26, 19, 31, 21, K["bg"] * 1.4)
        c.rect(10, 23, 13, 31, K["bg"] * 1.6)
        c.rect(17, 23, 20, 28, K["dim"])
        c.rect(3, 18, 10, 19, K["cyan"], shade=False)
    elif kind == "coilgun":
        c.rect(1, 17, 30, 23, K["line"] * 2)
        for x in range(8, 24, 4):
            c.rect(x, 16, x + 2, 24, K["cyan"] * 0.9, shade=False)
        c.rect(6, 23, 9, 31, K["bg"] * 1.6)
        c.rect(26, 18, 31, 22, K["dim"])
    return c.array()


CAT = {  # Pixel, the vintage-modded robot cat (from the KAIA intro), facing right; two steps.
    "a": ["................", "..........d.d...", "..........ddd...", ".........gggggg.", ".........gcggcg.",
          "r........gggggg.", ".d.......dggggd.", "..dgggggggggggg.", "..gwwwwwwwwwgg..", "..gggdgggdgggg..",
          "..g.g.....g.g...", "..g..g....g..g.."],
    "b": ["................", "..........d.d...", "..........ddd...", ".........gggggg.", ".........gcggcg.",
          "r........gggggg.", ".d.......dggggd.", "..dgggggggggggg.", "..gwwwwwwwwwgg..", "..gggdgggdgggg..",
          "...g.g...g.g....", "..g...g.g...g..."],
}
CAT_COLORS = {"g": K["mid"], "d": K["dim"], "w": K["text"], "c": K["cyan"], "r": K["red"]}


def pixel_cat(step="a") -> np.ndarray:
    rows = CAT[step]
    out = np.zeros((len(rows), len(rows[0]), 4), np.float32)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in CAT_COLORS:
                out[y, x] = [*CAT_COLORS[ch], 255]
    return out


# ═══ Furniture ════════════════════════════════════════════════════════


def decor(kind) -> np.ndarray:
    if kind == "lamp":
        c = Canvas(32, 32)
        c.line([(16, 0), (16, 10)], K["dim"], 1)
        c.poly([(8, 18), (24, 18), (20, 10), (12, 10)], K["line"] * 2)
        c.rect(10, 18, 22, 20, np.array([215, 238, 255], np.float32), shade=False)
        return c.array(outline=False)
    if kind == "plant":
        c = Canvas(32, 48)
        c.poly([(9, 34), (23, 34), (21, 47), (11, 47)], K["dim"] * 0.6)
        c.rect(8, 33, 24, 35, K["mid"] * 0.6)
        rng = np.random.default_rng(3)
        for i in range(11):
            a = -math.pi / 2 + rng.uniform(-1.2, 1.2)
            ln = rng.uniform(10, 26)
            c.line([(16, 33), (16 + ln * math.cos(a), 33 + ln * math.sin(a))], K["green"] * rng.uniform(0.3, 0.55), 3)
        return c.array()
    if kind == "desk":
        c = Canvas(48, 40)
        c.rect(2, 22, 45, 26, K["line"] * 2)
        c.rect(4, 26, 8, 39, K["bg"] * 1.8)
        c.rect(39, 26, 43, 39, K["bg"] * 1.8)
        c.rect(14, 4, 34, 18, K["bg"] * 1.6)
        c.rect(16, 6, 32, 16, K["cyan"] * 0.35)
        c.rect(17, 8, 26, 9, K["green"] * 0.8, shade=False)
        c.rect(17, 11, 29, 12, K["green"] * 0.6, shade=False)
        c.rect(22, 18, 26, 22, K["dim"])
        return c.array()
    if kind == "crate":
        c = Canvas(40, 40)
        c.rect(2, 8, 37, 39, K["dim"] * 0.55)
        c.rect(2, 8, 37, 12, K["dim"] * 0.75)
        for x in (10, 20, 30):
            c.rect(x, 12, x + 1, 39, K["bg"] * 1.5, shade=False)
        c.rect(12, 20, 28, 28, K["bg"] * 1.6)
        c.text("NOX", 11, 18, K["red"])
        return c.array()
    if kind == "tank":
        c = Canvas(32, 48)
        c.rect(6, 6, 26, 47, K["mid"] * 0.45)
        c.rect(6, 6, 26, 9, K["mid"] * 0.7)
        yy, xx = np.mgrid[0:6, 0:20]
        c.rect(6, 22, 26, 28, K["yellow"] * 0.7)
        c.rect(12, 30, 20, 40, K["cyan"] * 0.3)
        return c.array()
    if kind == "vending":
        c = Canvas(40, 64)
        c.rect(3, 2, 36, 63, K["line"] * 1.8)
        c.rect(6, 6, 26, 48, K["bg"])
        for y in range(9, 46, 9):
            for x in (8, 15, 21):
                c.rect(x, y, x + 3, y + 5, [K["pink"], K["cyan"], K["yellow"]][(x + y) % 3] * 0.8, shade=False)
        c.rect(28, 8, 33, 24, K["pink"] * 0.7, shade=False)
        c.rect(6, 52, 26, 58, K["bg"])
        return c.array()
    if kind == "dish":
        c = Canvas(48, 48)
        c.rect(21, 26, 27, 47, K["dim"] * 0.6)
        c.ellipse(4, 2, 44, 34, K["mid"] * 0.6)
        c.ellipse(9, 6, 39, 30, K["mid"] * 0.4)
        c.line([(24, 18), (30, 6)], K["dim"], 2)
        c.px(30, 5, K["red"])
        return c.array()
    if kind == "bust":
        c = Canvas(32, 56)
        c.rect(8, 34, 24, 55, K["bg"] * 1.6)
        c.rect(6, 34, 26, 36, K["orange"] * 0.5)
        c.ellipse(9, 6, 23, 22, K["mid"] * 0.8)
        c.poly([(6, 34), (26, 34), (22, 22), (10, 22)], K["mid"] * 0.7)
        c.rect(10, 12, 22, 14, K["red"], shade=False)
        return c.array()
    raise KeyError(kind)


def plasma(col=K["red"]) -> np.ndarray:
    c = Canvas(16, 16)
    c.ellipse(1, 1, 14, 14, col * 0.7)
    c.ellipse(4, 4, 11, 11, col * 1.2 + 40)
    c.ellipse(6, 6, 9, 9, K["white"])
    return c.array(outline=False, light=False)


def rocket() -> np.ndarray:
    c = Canvas(16, 16)
    c.ellipse(2, 2, 13, 13, K["orange"] * 0.8)
    c.ellipse(4, 4, 11, 11, K["yellow"])
    c.ellipse(5, 5, 10, 10, K["dim"])
    c.ellipse(6, 6, 9, 9, K["red"])
    return c.array(outline=False, light=False)


# ═══ In your hands ════════════════════════════════════════════════════

GLOVE = K["line"] * 1.6
GLOVE_TRIM = K["cyan"] * 0.7


def hand(c: Canvas, x, y, w=22, h=26, flip=False):
    """A gloved hand gripping something, seen from behind."""
    c.rect(x, y, x + w, y + h, GLOVE)
    for k in range(4):
        fx = x + 2 + k * (w - 4) // 4
        c.rect(fx, y - 4, fx + (w - 4) // 4 - 1, y + 2, GLOVE * 1.15)
    c.rect(x, y + h - 6, x + w, y + h - 4, GLOVE_TRIM, shade=False)
    c.rect(x + 2, y + h, x + w - 2, y + h + 40, K["bg"] * 1.8)      # the sleeve


def weapon(kind, frame=0) -> np.ndarray:
    """The weapon at the bottom of the screen, drawn on a 160 x 120 plan at twice that."""
    c = Canvas(160, 120, k=2)
    if kind == "baton":
        ang = [0.0, -0.5, -1.05][frame]
        bx, by = 104 - frame * 22, 92 - frame * 8
        ln = 70
        tipx, tipy = bx + ln * math.sin(ang - 0.35), by - ln * math.cos(ang - 0.35)
        c.line([(bx, by), (tipx, tipy)], K["bg"] * 2.2, 9)
        c.line([(bx + (tipx - bx) * 0.45, by + (tipy - by) * 0.45), (tipx, tipy)], K["cyan"] * (1.2 if frame == 2 else 0.8), 3)
        if frame == 2:
            flash(c, tipx, tipy, 10, K["cyan"])
        hand(c, bx - 12, by - 4, 24, 24)
    elif kind == "pistol":
        recoil = 6 if frame == 1 else 0
        cx, top = 84, 44 + recoil
        c.poly([(cx - 9, top), (cx + 9, top), (cx + 15, top + 44), (cx - 15, top + 44)], K["bg"] * 2.0)
        c.poly([(cx - 7, top + 2), (cx + 7, top + 2), (cx + 11, top + 30), (cx - 11, top + 30)], K["dim"] * 0.55)
        c.rect(cx - 2, top - 3, cx + 2, top + 1, K["cyan"], shade=False)
        c.rect(cx - 4, top + 36, cx + 4, top + 38, K["cyan"] * 0.6, shade=False)
        hand(c, cx - 18, top + 42, 36, 30)
        if frame == 1:
            flash(c, cx, top - 10, 16)
    elif kind == "smg":
        recoil = [0, 5, 3][frame]
        cx, top = 82, 40 + recoil
        c.poly([(cx - 12, top), (cx + 12, top), (cx + 22, top + 52), (cx - 22, top + 52)], K["bg"] * 1.9)
        c.rect(cx - 4, top - 8, cx + 4, top + 2, K["bg"] * 1.4)
        c.poly([(cx - 9, top + 6), (cx + 9, top + 6), (cx + 14, top + 34), (cx - 14, top + 34)], K["line"] * 2.2)
        c.rect(cx - 12, top + 18, cx + 12, top + 20, K["cyan"] * 0.7, shade=False)
        c.rect(cx - 3, top + 52, cx + 7, top + 74, K["bg"] * 1.6)       # the magazine
        hand(c, cx - 46, top + 40, 28, 26)
        hand(c, cx + 12, top + 48, 30, 28)
        if frame in (1, 2):
            flash(c, cx, top - 14, 14 if frame == 1 else 10)
    elif kind == "coilgun":
        recoil = [0, 7, 4][frame]
        cx, top = 80, 30 + recoil
        c.poly([(cx - 14, top), (cx + 14, top), (cx + 30, top + 66), (cx - 30, top + 66)], K["line"] * 1.9)
        c.rect(cx - 5, top - 10, cx + 5, top + 4, K["bg"] * 1.5)
        for k in range(5):
            y = top + 8 + k * 11
            wdt = 15 + k * 3
            lit = (k + frame) % 2 == 0
            c.rect(cx - wdt, y, cx + wdt, y + 4, K["cyan"] * (1.1 if lit else 0.45), shade=False)
        hand(c, cx - 56, top + 52, 30, 28)
        hand(c, cx + 24, top + 58, 30, 28)
        if frame in (1, 2):
            flash(c, cx, top - 16, 20 if frame == 1 else 13, K["cyan"] * 0.6 + K["white"] * 0.4)
    return c.array(light=False)


# ═══ The whole cast, built once ═══════════════════════════════════════


class SpriteBank:
    def __init__(self):
        self.enemy = {
            "guard": person_frames(GUARD, 1),
            "enforcer": person_frames(ENFORCER, 2),
            "hound": hound_frames(3),
            "drone": drone_frames(4),
            "warden": warden_frames(5),
            "hegemon": hegemon_frames(6),
        }
        self.items = {k: item(k) for k in ("ammo", "ammo_case", "stim", "medkit", "oneup", "ram", "cpu", "gpu", "core",
                                           "key_cyan", "key_pink", "key_amber", "smg", "coilgun")}
        self.decor = {k: decor(k) for k in ("lamp", "plant", "desk", "crate", "tank", "vending", "dish", "bust")}
        self.cat = {"a": pixel_cat("a"), "b": pixel_cat("b")}
        self.core = [core(True, i) for i in range(4)] + [core(False, i) for i in range(4)]
        self.pylon = [pylon(True, 0), pylon(True, 1), pylon(False)]
        self.plasma = plasma()
        self.plasma_amber = plasma(K["orange"])
        self.rocket = rocket()
        rng = np.random.default_rng(9)
        self.boom = [boom(48, p, rng) for p in (0.1, 0.35, 0.6, 0.85)]
        self.weapons = {"baton": [weapon("baton", i) for i in range(3)],
                        "pistol": [weapon("pistol", i) for i in range(2)],
                        "smg": [weapon("smg", i) for i in range(3)],
                        "coilgun": [weapon("coilgun", i) for i in range(3)]}
