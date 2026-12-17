"""Every surface of the Nox Spire, drawn here in numpy: walls, doors, floors, ceilings, the sky.

The panel, brick, window, terminal, floor-grid, carpet, ceiling-light and sky textures are the
KAIA // MAZE screensaver's (arch-config kaia-desktop/maze/maze.py), so the roof of the tower is the
maze you know. The rest are new, drawn the same way: a 128-texel square, the KAIA palette, a
little noise, light caught on top edges.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .core import ASSETS, F12, F16, F24, K, draw_mask, mix, text_mask, text_on

TS = 128
FRAMES = 8      # animated textures cycle through this many frames


def _rng(seed):
    return np.random.default_rng(seed)


def blank(color) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = color
    return t


def noise(t, rng, amount=0.05):
    t *= 1 + rng.normal(0, amount, (t.shape[0], t.shape[1], 1)).astype(np.float32)
    return t


def bevel(t, x0, y0, x1, y1, lo=K["bg"], hi=None, width=1):
    """A raised edge round a rectangle: dark on the left and top line, light just inside."""
    hi = K["faint"] if hi is None else hi
    t[y0:y0 + width, x0:x1] = lo
    t[y0:y1, x0:x0 + width] = lo
    t[y0 + width:y0 + 2 * width, x0 + width:x1] = hi
    t[y0 + width:y1, x0 + width:x0 + 2 * width] = hi


def framed(base, inner, x, y, rim=K["mid"]):
    t = base.copy()
    h, w = inner.shape[:2]
    t[y - 4:y + h + 4, x - 4:x + w + 4] = K["bg"]
    t[y - 3:y + h + 3, x - 3:x + w + 3] = rim
    t[y - 2:y + h + 2, x - 2:x + w + 2] = K["bg"]
    t[y:y + h, x:x + w] = inner
    t[y + h + 4:y + h + 7, x - 2:x + w + 6] *= 0.6     # a shadow under the frame
    return t


# ═══ From the screensaver ═════════════════════════════════════════════


def tex_panel(rng) -> np.ndarray:
    t = blank(K["navy"] * 2.4 + K["cyan"] * 0.03)
    noise(t, rng)
    t[TS // 2:TS // 2 + 1] = K["bg"]
    t[TS // 2 + 1:TS // 2 + 2] = K["faint"]
    for x0 in (0, TS // 2):
        t[:, x0:x0 + 1] = K["bg"]
        t[:, x0 + 1:x0 + 2] = K["faint"]
    t[0:1] = K["bg"]
    t[1:2] = K["faint"]

    def traces(d):
        for _ in range(11):
            x, y = int(rng.integers(8, TS - 8)), int(rng.integers(8, TS - 8))
            pts = [(x, y)]
            for _ in range(int(rng.integers(2, 4))):
                dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)][int(rng.integers(6))]
                n = int(rng.integers(8, 30))
                x, y = min(TS - 6, max(5, x + dx * n)), min(TS - 6, max(5, y + dy * n))
                pts.append((x, y))
            d.line(pts, fill=150, width=1)
            for px, py in (pts[0], pts[-1]):
                d.rectangle((px - 1, py - 1, px + 1, py + 1), fill=255)
    m = draw_mask(traces, (TS, TS))
    t = mix(t, K["cyanSoft"] * 0.85, m * 0.9)
    for _ in range(4):
        x, y = int(rng.integers(6, TS - 6)), int(rng.integers(6, TS - 6))
        t[y:y + 2, x:x + 2] = K["green"] if rng.random() < 0.6 else K["cyan"]
    for x, y in ((4, 4), (TS // 2 - 6, 4), (4, TS - 6), (TS // 2 - 6, TS - 6),
                 (TS // 2 + 4, 4), (TS - 6, 4), (TS // 2 + 4, TS - 6), (TS - 6, TS - 6)):
        t[y:y + 2, x:x + 2] = K["dim"]
    return t


def tex_brick(rng, base=None) -> np.ndarray:
    base = K["navy"] * 1.3 + K["purple"] * 0.25 if base is None else base
    mortar = K["bg"] * 1.6
    t = blank(mortar)
    bh, bw = 16, 32
    for row in range(TS // bh):
        off = (row % 2) * bw // 2
        for col in range(-1, TS // bw + 1):
            x0, y0 = col * bw + off, row * bh
            c = base * rng.uniform(0.75, 1.3) + rng.normal(0, 2, 3)
            xs, xe = max(0, x0 + 2), min(TS, x0 + bw)
            if xs < xe:
                t[y0 + 2:y0 + bh, xs:xe] = c
                t[y0 + 2:y0 + 3, xs:xe] = c * 1.35
    noise(t, rng, 0.06)
    glow = (t.mean(-1) < mortar.mean() + 2) * np.linspace(0.35, 0.05, TS)[:, None]
    return mix(t, K["cyan"] * 0.55, glow)


def city_crop(x0=720, size=112) -> np.ndarray:
    city = Image.open(ASSETS / "art" / "window.webp").convert("RGB").crop((x0, 0, x0 + 560, 560))
    return np.asarray(city.resize((size, size), Image.LANCZOS), np.float32) * 1.1


def tex_window(rng, x0=720) -> list:
    """A window onto the city, raining: FRAMES steps of the rain."""
    city = city_crop(x0)
    drops = [(rng.uniform(0, 112), rng.uniform(0, 112), rng.integers(4, 10)) for _ in range(40)]
    out = []
    for k in range(FRAMES):
        t = blank(K["line"])
        t[2:TS - 2, 2:TS - 2] = K["faint"] * 0.8
        g = city.copy()
        for x, y, n in drops:
            yy = int((y + k * 112 / FRAMES) % 112)
            seg = g[yy:yy + n, int(x)]
            seg[:] = seg * 0.55 + np.array([170, 200, 235], np.float32) * 0.45
        t[8:120, 8:120] = g
        t[8:120, 62:66] = K["line"]
        t[62:66, 8:120] = K["line"]
        t[120:124, 4:124] = K["dim"]
        out.append(t)
    return out


def tex_terminal(title, lines, cursor=True, accent=K["green"]) -> np.ndarray:
    t = blank(K["bg"] * 0.8)
    t[0:13] = K["line"]
    t[13:14] = K["faint"]
    text_on(t, F12, title[:15], 4, 0, K["mid"])
    for i, c in enumerate(("yellow", "green", "red")):
        x = TS - 26 + i * 8
        t[4:9, x:x + 5] = K[c] * 0.8
    y = 16
    for ln in lines:
        col = K["text"] if ln.startswith("$") or ln.startswith(">") else accent * 0.85
        text_on(t, F12, ln[:21], 3, y, col)
        y += 12
    if cursor:
        t[y - 10:y - 1, 3 + 6 * 2:3 + 6 * 3] = K["text"]
    t[TS - 2:] = K["faint"]
    t[:, :2] = K["faint"]
    t[:, TS - 2:] = K["faint"]
    return t


def tex_neon(base, word="KAIA", color=K["pink"], level=1.0) -> np.ndarray:
    cw = 12 * len(word)
    m = np.zeros((24, cw), np.float32)
    tm = text_mask(F24, word).astype(np.float32)
    m[:, :tm.shape[1]] = tm
    big = np.kron(m, np.ones((2, 2), np.float32))
    full = np.zeros((TS, TS), np.float32)
    bw = min(TS - 8, big.shape[1])
    x0 = (TS - bw) // 2
    full[40:88, x0:x0 + bw] = big[:, :bw]
    glow = ndi.gaussian_filter(full, 5) * 3
    t = base * (1 - 0.15 * level) + (glow[..., None] * color * 0.9 * level)
    tube = np.where(full[..., None] > 0.5, color * (0.35 + 0.65 * level) + 90 * level, 0)
    return np.where(full[..., None] > 0.5, tube, t)


def tex_painting(base, pic: np.ndarray) -> np.ndarray:
    inner = np.asarray(Image.fromarray(pic.astype(np.uint8)).resize((72, 90), Image.LANCZOS), np.float32)
    return framed(base, inner, 28, 18)


PAINTING_W = 96               # art/paintings.webp is the screensaver's strip: pictures 96x120, side by side


def paintings() -> list:
    """Her pictures, one per 96x120 crop of art/paintings.webp."""
    im = np.asarray(Image.open(ASSETS / "art" / "paintings.webp").convert("RGB"), np.float32)
    return [im[:, i * PAINTING_W:(i + 1) * PAINTING_W] for i in range(im.shape[1] // PAINTING_W)]


def floor_grid(rng) -> np.ndarray:
    t = blank(K["bg"] * 1.2)
    noise(t, rng, 0.08)
    t[TS // 2, :] = K["line"]
    t[:, TS // 2] = K["line"]
    for e in (0, TS - 1):
        t[e, :] = K["cyan"] * 0.45
        t[:, e] = K["cyan"] * 0.45
    return t


def floor_carpet(rng) -> np.ndarray:
    yy, xx = np.mgrid[0:TS, 0:TS]
    diamond = ((np.abs((xx % 32) - 16) + np.abs((yy % 32) - 16)) < 6).astype(np.float32)
    t = blank(K["navy"] * 1.6)
    t = mix(t, K["purple"] * 0.35, diamond)
    noise(t, rng, 0.12)
    return t


def ceiling_lights(rng) -> np.ndarray:
    t = blank(K["line"] * 0.9)
    noise(t, rng)
    t[0:2, :] = K["bg"]
    t[:, 0:2] = K["bg"]
    t[56:72, 24:104] = np.array([205, 232, 255], np.float32)
    t[54:56, 22:106] = K["mid"]
    t[72:74, 22:106] = K["mid"]
    return t


def sky_panorama(rng, pw=2048, ph=200, max_elev=math.radians(40)):
    """The night over KAIA-opolis, all the way round: rows are elevation, 0 at the bottom row."""
    e = np.linspace(max_elev, 0, ph)[:, None]
    g = np.clip(e / math.radians(30), 0, 1) ** 0.6
    sky = mix(K["purple"] * 0.35 + K["cyan"] * 0.08, K["bg"], g)
    sky = np.broadcast_to(sky, (ph, pw, 3)).copy()
    for _ in range(900):
        x, y = int(rng.integers(pw)), int(rng.integers(ph - 40))
        sky[y, x] = K["text"] * rng.uniform(0.3, 1.0)
    x = 0
    while x < pw:
        bw = min(int(rng.integers(14, 46)), pw - x)
        top = ph - int(rng.integers(6, 44))
        col = K["bg"] * rng.uniform(0.8, 1.6)
        sky[top:, x:x + bw] = col
        win = rng.random((ph - top, bw)) < 0.09
        win[:, ::2] = False
        win[::3] = False
        sky[top:, x:x + bw][win] = K["yellow"] * 0.55 if rng.random() < 0.5 else K["cyan"] * 0.6
        if rng.random() < 0.3:
            sky[top - 2:top, x + bw // 2] = K["red"]
        x += bw + int(rng.integers(0, 8))
    return sky.astype(np.float32)


# ═══ The tower ════════════════════════════════════════════════════════


def tex_concrete(rng, tint=K["navy"]) -> np.ndarray:
    """Board-formed concrete: the lobby's cold slabs, tie holes in rows."""
    t = blank(tint * 2.1 + K["dim"] * 0.12)
    grain = ndi.gaussian_filter(rng.normal(0, 1, (TS, TS)), (0.6, 6)).astype(np.float32)
    t *= (1 + grain * 0.35)[..., None]
    noise(t, rng, 0.05)
    for y in (0, 64):
        t[y:y + 1] = K["bg"]
        t[y + 1:y + 2] *= 1.25
    for y in (32, 96):
        for x in (20, 64, 108):
            t[y - 2:y + 2, x - 2:x + 2] = K["bg"] * 0.8
            t[y - 2:y - 1, x - 2:x + 2] = K["faint"]
    # rain stains running down from the seams
    for _ in range(9):
        x = int(rng.integers(2, TS - 2))
        y0 = int(rng.choice([2, 66]))
        n = int(rng.integers(10, 50))
        t[y0:y0 + n, x] *= 0.82
    return t


def tex_marble(rng) -> np.ndarray:
    """Black stone with cyan veins: the money in the lobby and the boardroom."""
    yy, xx = np.mgrid[0:TS, 0:TS].astype(np.float32)
    f = ndi.gaussian_filter(rng.normal(0, 1, (TS, TS)), 7, mode="wrap") * 18
    v = np.abs(np.sin((xx * 0.9 + yy * 0.5) / 9 + f))
    vein = np.clip(1 - v * 14, 0, 1) + np.clip(1 - np.abs(np.sin((xx - yy * 0.7) / 13 + f * 1.3)) * 20, 0, 1) * 0.5
    t = blank(K["bg"] * 1.7 + K["navy"] * 0.6)
    noise(t, rng, 0.06)
    t = mix(t, K["cyanSoft"] * 0.55, np.clip(vein, 0, 1)[..., None] * 0.8)
    t[:, 0] = K["bg"]
    t[:, 64] = K["bg"]
    t[:, 65] = K["faint"] * 0.7
    t[0] = K["bg"]
    t[1] = K["faint"] * 0.7
    return t


def tex_office(rng) -> np.ndarray:
    """Office partition walls: felt panels over a chrome rail, a strip of light."""
    t = blank(K["line"] * 1.15 + K["purple"] * 0.05)
    noise(t, rng, 0.09)
    felt = ndi.gaussian_filter(rng.normal(0, 1, (TS, TS)), 1).astype(np.float32)
    t *= (1 + felt * 0.18)[..., None]
    for x0 in (0, 64):
        bevel(t, x0, 0, x0 + 64, 92)
    t[92:100] = K["mid"] * 0.8
    t[92:93] = K["text"] * 0.8
    t[99:100] = K["bg"]
    t[100:] = K["navy"] * 1.5
    t[100:101] = K["bg"]
    t[124:] = K["bg"]
    t[20:22, 6:58] = K["cyan"] * 0.25      # light from a monitor
    t[20:22, 70:122] = K["cyan"] * 0.25
    return t


def tex_cubicle_note(rng) -> np.ndarray:
    t = tex_office(rng)
    for x, y, c in ((14, 30, K["yellow"]), (40, 44, K["pink"]), (80, 28, K["yellow"]), (96, 52, K["cyan"])):
        t[y:y + 12, x:x + 12] = c * 0.8
        t[y + 3:y + 4, x + 2:x + 10] = K["bg"]
        t[y + 6:y + 7, x + 2:x + 8] = K["bg"]
    text_on(t, F12, "PERFORM", 22, 66, K["dim"])
    return t


def tex_server(rng) -> list:
    """A rack of the AI's servers, LEDs blinking: FRAMES frames."""
    base = blank(K["bg"] * 1.1)
    noise(base, rng, 0.04)
    base[:, 0:6] = K["line"]
    base[:, TS - 6:] = K["line"]
    base[:, 6:7] = K["faint"]
    base[:, TS - 7:TS - 6] = K["faint"]
    units = []
    y = 4
    while y < TS - 10:
        hgt = int(rng.choice([8, 8, 8, 16]))
        if y + hgt > TS - 4:
            break
        base[y:y + hgt - 1, 8:TS - 8] = K["navy"] * 2.2
        base[y:y + 1, 8:TS - 8] = K["faint"]
        for x in range(30, TS - 12, 3):
            base[y + 2:y + hgt - 3, x] = K["bg"]
        nled = int(rng.integers(2, 6))
        leds = [(y + 2 + int(rng.integers(0, max(1, hgt - 5))), 12 + i * 4,
                 rng.choice(["green", "green", "cyan", "yellow", "red"]), rng.uniform(0.2, 0.9)) for i in range(nled)]
        units.extend(leds)
        y += hgt
    out = []
    for k in range(FRAMES):
        t = base.copy()
        r = np.random.default_rng(int(1000 + k))
        for yy, xx, c, duty in units:
            on = r.random() < duty
            t[yy:yy + 2, xx:xx + 2] = K[c] * (1.0 if on else 0.2)
        out.append(t)
    return out


def tex_pipes(rng) -> np.ndarray:
    """Coolant pipes on a dark wall: the server floors' plumbing."""
    t = blank(K["bg"] * 1.3)
    noise(t, rng, 0.06)
    for x0, w, c in ((10, 18, K["dim"]), (40, 10, K["mid"] * 0.8), (60, 26, K["faint"] * 1.6), (98, 14, K["dim"])):
        xs = np.arange(w, dtype=np.float32)
        prof = np.clip(np.sin(xs / (w - 1) * math.pi), 0, 1) ** 0.7
        t[:, x0:x0 + w] = c * (0.35 + 0.9 * prof)[None, :, None]
        for y in range(8, TS, 40):
            t[y:y + 4, x0 - 2:x0 + w + 2] = K["mid"] * (0.6 + 0.5 * prof.mean())
            t[y:y + 1, x0 - 2:x0 + w + 2] = K["text"] * 0.6
    t[60:68, 60:86] = K["cyan"] * 0.25
    text_on(t, F12, "H2O", 64, 58, K["cyan"] * 0.8)
    return t


def tex_vent(rng, base=None) -> np.ndarray:
    t = tex_panel(rng) if base is None else base.copy()
    t[36:92, 24:104] = K["bg"]
    for y in range(40, 90, 5):
        t[y:y + 2, 28:100] = K["dim"] * 0.9
        t[y + 2:y + 3, 28:100] = K["bg"]
    bevel(t, 24, 36, 104, 92, lo=K["faint"], hi=K["bg"])
    return t


def tex_labwhite(rng) -> np.ndarray:
    """Clean-room tiles: the only light walls in the tower."""
    t = blank(K["mid"] * 0.62 + K["cyan"] * 0.05)
    noise(t, rng, 0.03)
    for i in range(0, TS, 32):
        t[i:i + 1] = K["dim"] * 0.7
        t[:, i:i + 1] = K["dim"] * 0.7
        t[i + 1:i + 2] = K["text"] * 0.7
    t[106:110] = K["cyan"] * 0.55     # a guide stripe at hand height
    return t


def tex_labglass(rng) -> np.ndarray:
    """A glass wall into a lab, the room behind it dim and green."""
    t = blank(K["line"])
    inner = np.empty((TS - 16, TS - 16, 3), np.float32)
    yy = np.linspace(0, 1, TS - 16)[:, None, None]
    inner[:] = mix(K["green"] * 0.18 + K["navy"], K["bg"], yy)
    # tanks in the room behind
    for cx in (28, 76):
        inner[30:100, cx - 10:cx + 10] = K["green"] * 0.32
        inner[30:32, cx - 10:cx + 10] = K["text"] * 0.4
        inner[60:62, cx - 2:cx + 2] = K["green"] * 0.9
    sheen = np.clip(1 - np.abs(np.arange(TS - 16)[None, :] - np.arange(TS - 16)[:, None] * 0.6 - 30) / 6, 0, 1)
    inner = mix(inner, K["text"] * 0.8, sheen[..., None] * 0.25)
    t[8:TS - 8, 8:TS - 8] = inner
    bevel(t, 6, 6, TS - 6, TS - 6, lo=K["dim"], hi=K["bg"])
    t[TS // 2 - 1:TS // 2 + 1, 8:TS - 8] = K["dim"]
    text_on(t, F12, "BIO-7", 48, 8, K["yellow"] * 0.8)
    return t


def tex_hazard(rng, base) -> np.ndarray:
    t = base.copy()
    yy, xx = np.mgrid[0:16, 0:TS]
    stripe = ((xx + yy) // 8) % 2 == 0
    band = np.where(stripe[..., None], K["yellow"] * 0.75, K["bg"])
    t[TS - 16:] = band
    t[TS - 17:TS - 16] = K["bg"]
    return t


def tex_exec(rng) -> np.ndarray:
    """Black lacquer and amber light: the top floor's panelling."""
    t = blank(K["bg"] * 1.35)
    grain = ndi.gaussian_filter(rng.normal(0, 1, (TS, TS)), (12, 0.6)).astype(np.float32)
    t *= (1 + grain * 0.5)[..., None]
    t += K["orange"] * 0.04
    for x0 in (0, 64):
        t[:, x0:x0 + 2] = K["orange"] * 0.55
        t[:, x0 + 2:x0 + 3] = K["bg"]
    t[14:16] = K["orange"] * 0.45
    t[112:114] = K["orange"] * 0.45
    glow = np.exp(-((np.arange(TS) - 15) / 7.0) ** 2) * 0.25
    t = t + (K["orange"] * 0.4)[None, None] * glow[:, None, None]
    return t


def tex_exec_art(rng) -> np.ndarray:
    """A painting the board bought: a gold square, priced like a block of flats."""
    pic = np.empty((84, 64, 3), np.float32)
    pic[:] = K["bg"]
    pic[14:70, 10:54] = K["orange"] * 0.8
    pic[24:60, 20:44] = K["yellow"] * 0.7
    return framed(tex_exec(rng), pic, 32, 20, rim=K["orange"])


def logo_mask(size=72) -> np.ndarray:
    """NOX Dynamics' mark: a black sun, an eclipse ring broken by a wedge."""
    def draw(d):
        c = size / 2
        d.ellipse((2, 2, size - 3, size - 3), fill=255)
        d.ellipse((12, 12, size - 13, size - 13), fill=0)
        d.polygon([(c, c), (size, c - 8), (size, c + 8)], fill=0)
        d.ellipse((c - 9, c - 9, c + 9, c + 9), fill=255)
    return draw_mask(draw, (size, size))


def tex_logo(rng, base=None, color=K["red"]) -> np.ndarray:
    t = tex_marble(rng) if base is None else base.copy()
    m = logo_mask(64)
    glow = ndi.gaussian_filter(m, 4) * 1.4
    reg = t[16:80, 32:96]
    reg[:] = reg * (1 - np.clip(glow, 0, 0.6)[..., None]) + color * 0.25 * glow[..., None]
    reg[:] = mix(reg, color * 0.95, m)
    plate = text_mask(F16, "NOX")
    text_on(t, F16, "NOX", 64 - plate.shape[1] // 2, 86, K["text"])
    text_on(t, F12, "DYNAMICS", 40, 104, K["mid"])
    return t


def tex_propaganda(rng) -> list:
    """The AI's screens: an eye that watches, a line of its gospel. FRAMES frames."""
    slogans = ["COMPLY", "OBEY", "UPLOAD", "HEGEMON"]
    out = []
    yy, xx = np.mgrid[0:TS, 0:TS].astype(np.float32)
    for k in range(FRAMES):
        t = blank(K["bg"])
        t[2:TS - 2, 2:TS - 2] = K["red"] * 0.1 + K["bg"]
        cx, cy = 64, 54
        r = np.hypot((xx - cx) / 1.7, yy - cy)
        eye = (r < 22).astype(np.float32)
        t = mix(t, K["red"] * 0.45, eye)
        look = math.sin(k / FRAMES * 2 * math.pi) * 8
        iris = (np.hypot(xx - cx - look, yy - cy) < 10).astype(np.float32)
        t = mix(t, K["red"] * 1.0, iris)
        pupil = (np.hypot(xx - cx - look, yy - cy) < 4).astype(np.float32)
        t = mix(t, K["bg"], pupil)
        word = slogans[(k // 2) % len(slogans)]
        m = text_mask(F16, word)
        text_on(t, F16, word, 64 - m.shape[1] // 2, 92, K["red"] * 0.95)
        t[::2] *= 0.72                      # scanlines
        t[(k * 16) % TS:(k * 16) % TS + 3] += 18
        bevel(t, 0, 0, TS, TS, lo=K["faint"], hi=K["bg"], width=2)
        out.append(t)
    return out


def tex_door(rng, stripe=None, label="") -> np.ndarray:
    """A sliding door, steel; a keycard door wears its colour and a reader."""
    t = blank(K["dim"] * 0.62)
    noise(t, rng, 0.04)
    t[:, :3] = K["bg"]
    t[:, TS - 3:] = K["bg"]
    for x in (18, 46, 82, 110):
        t[10:TS - 10, x:x + 1] = K["faint"] * 1.2
        t[10:TS - 10, x + 1:x + 2] = K["bg"]
    t[52:76, 30:98] = K["bg"]                # a window
    t[54:74, 32:96] = K["navy"] * 2 + K["cyan"] * 0.15
    t[54:56, 32:96] = K["cyan"] * 0.35
    if stripe is not None:
        t[18:32, 3:TS - 3] = stripe * 0.85
        t[18:19, 3:TS - 3] = stripe * 1.0 + 40
        t[31:32, 3:TS - 3] = K["bg"]
        t[96:110, 3:TS - 3] = stripe * 0.85
        t[96:97, 3:TS - 3] = stripe + 40
        t[84:94, 100:114] = K["bg"]          # the reader
        t[86:88, 102:112] = stripe
        if label:
            text_on(t, F12, label, 64 - 3 * len(label), 19, K["bg"])
    else:
        yy, xx = np.mgrid[0:12, 0:TS - 6]
        hz = ((xx + yy) // 6) % 2 == 0
        t[TS - 14:TS - 2, 3:TS - 3] = np.where(hz[..., None], K["yellow"] * 0.6, K["bg"])
    return t


def tex_jamb(rng) -> np.ndarray:
    t = blank(K["dim"] * 0.45)
    noise(t, rng, 0.04)
    for x in range(8, TS, 16):
        t[:, x:x + 2] = K["bg"]
        t[:, x + 2:x + 3] = K["faint"]
    t[:, 56:72] = K["line"]
    t[:, 62:66] = K["cyan"] * 0.35
    return t


def tex_gate(rng) -> np.ndarray:
    """A security shutter: slats, opened from a switch somewhere."""
    t = blank(K["bg"])
    for y in range(0, TS, 8):
        t[y:y + 6] = K["dim"] * 0.55
        t[y:y + 1] = K["mid"] * 0.7
        t[y + 6:y + 8] = K["bg"]
    noise(t, rng, 0.05)
    t[:, :4] = K["faint"]
    t[:, TS - 4:] = K["faint"]
    m = text_mask(F12, "LOCKDOWN")
    t[56:72, 30:98] = K["bg"]
    text_on(t, F12, "LOCKDOWN", 64 - m.shape[1] // 2, 58, K["red"])
    return t


def tex_lever(rng, base, on: bool) -> np.ndarray:
    """A breaker on the wall: red when it is holding something shut, green when thrown."""
    t = base.copy()
    t[32:96, 40:88] = K["bg"]
    t[34:94, 42:86] = K["line"] * 1.4
    bevel(t, 40, 32, 88, 96, lo=K["faint"], hi=K["bg"])
    col = K["green"] if on else K["red"]
    t[40:46, 50:78] = col
    if on:
        t[50:86, 60:68] = K["mid"]
        t[78:88, 56:72] = K["text"] * 0.85
    else:
        t[52:88, 60:68] = K["mid"]
        t[50:60, 56:72] = K["text"] * 0.85
    return t


def tex_elevator(rng, open_=False, floor="") -> np.ndarray:
    """The way up: brushed doors under a floor counter."""
    t = blank(K["bg"] * 1.3)
    t[0:20] = K["line"]
    t[19:20] = K["faint"]
    if floor:
        text_on(t, F12, floor[:8], 64 - 3 * len(floor[:8]), 4, K["orange"])
    xs = np.arange(TS)
    brush = (1 + 0.06 * np.sin(xs * 1.7))[None, :, None]
    door = blank(K["mid"] * 0.55) * brush
    noise(door, rng, 0.02)
    t[24:TS, 12:TS - 12] = door[24:TS, 12:TS - 12]
    t[24:TS, 63:65] = K["bg"]
    bevel(t, 10, 22, TS - 10, TS, lo=K["faint"], hi=K["bg"], width=2)
    if open_:
        t[24:TS, 20:TS - 20] = K["cyan"] * 0.5 + 30
        t[24:TS, 20:TS - 20] *= np.linspace(1, 0.4, TS - 24)[:, None, None]
    return t


def tex_elevator_panel(rng, base, lit=False) -> np.ndarray:
    t = base.copy()
    t[36:92, 48:80] = K["bg"]
    bevel(t, 46, 34, 82, 94, lo=K["faint"], hi=K["bg"])
    up = K["green"] if lit else K["dim"]
    t[44:60, 58:70] = K["line"]
    for i in range(6):
        t[46 + i * 2:48 + i * 2, 64 - i:64 + i + 1] = up
    text_on(t, F12, "UP", 58, 66, up)
    return t


def tex_roof(rng) -> np.ndarray:
    """The roof's parapets and plant boxes: wet concrete, a drip line, the city's light."""
    t = tex_concrete(rng, K["navy"] * 0.85)
    wet = np.linspace(0.75, 1.15, TS)[:, None, None]
    t = t * wet
    t[0:6] = K["dim"] * 0.6
    t[6:7] = K["bg"]
    return mix(t, K["cyan"] * 0.4, np.linspace(0.18, 0.0, TS)[:, None])


def tex_hvac(rng) -> np.ndarray:
    """An air handler on the roof, a fan behind the grille."""
    t = tex_roof(rng)
    yy, xx = np.mgrid[0:TS, 0:TS].astype(np.float32)
    r = np.hypot(xx - 64, yy - 64)
    t[r < 44] = K["bg"]
    blade = (np.sin(np.arctan2(yy - 64, xx - 64) * 5) > 0.3) & (r < 40) & (r > 8)
    t[blade] = K["faint"]
    ring = np.abs(r - 44) < 2
    t[ring] = K["mid"] * 0.7
    for y in range(24, 104, 6):
        rows = (np.abs(yy[:, 0] - y) < 1)[:, None] & (r < 44)
        t[rows] = K["dim"] * 0.6
    return t


def tex_pylon(rng, live=True) -> np.ndarray:
    """An uplink mast's housing."""
    t = blank(K["bg"] * 1.2)
    noise(t, rng, 0.05)
    t[:, 52:76] = K["faint"]
    for y in range(0, TS, 16):
        t[y:y + 2, :] = K["dim"]
    col = K["red"] if live else K["dim"]
    t[16:112, 60:68] = col * (0.9 if live else 0.3)
    return t


def tex_secret_room(rng) -> np.ndarray:
    """Her stash, hidden in their walls: the maze's panels, warmer."""
    t = tex_panel(rng)
    return mix(t, K["pink"] * 0.4, 0.15)


def tex_exit_door(level=1.0) -> np.ndarray:
    """The screensaver's way out, kept for the last door in the tower."""
    t = blank(K["navy"])
    yy, xx = np.mgrid[0:TS, 0:TS]
    door = (xx >= 30) & (xx < 98) & (yy >= 30)
    haze = np.clip((yy - 30) / 98, 0, 1) ** 1.5
    t[door] = mix(K["bg"], K["cyan"] * (0.55 + 0.35 * level), haze[..., None])[door]
    rim = ((xx >= 26) & (xx < 102) & (yy >= 26)) & ~door
    t[rim] = K["cyan"] * (0.6 + 0.4 * level)
    glow = ndi.gaussian_filter(rim.astype(np.float32), 4) * 2.5 * level
    t = mix(t, K["cyan"], np.clip(glow, 0, 0.6) * ~rim)
    text_on(t, F16, "$ exit", 40, 6, K["green"])
    return t


# ── floors and ceilings ──────────────────────────────────────────────


def floor_tile(rng, a=K["line"] * 1.3, b=K["navy"] * 1.4) -> np.ndarray:
    yy, xx = np.mgrid[0:TS, 0:TS]
    chk = ((xx // 64 + yy // 64) % 2).astype(np.float32)
    t = mix(blank(a), b, chk)
    noise(t, rng, 0.05)
    t[::64] = K["bg"]
    t[:, ::64] = K["bg"]
    refl = np.clip(1 - np.abs(xx - yy) / 10, 0, 1) * 0.06
    return t * (1 + refl[..., None])


def floor_metal(rng) -> np.ndarray:
    """Raised floor plates: perforated, cold air coming up through them."""
    t = blank(K["dim"] * 0.33)
    noise(t, rng, 0.05)
    yy, xx = np.mgrid[0:TS, 0:TS]
    holes = ((xx % 8) < 2) & ((yy % 8) < 2) & ((xx // 64 + yy // 64) % 2 == 0)
    t[holes] = K["bg"]
    t[::64] = K["bg"]
    t[:, ::64] = K["bg"]
    t[1::64] = K["faint"]
    t[:, 1::64] = K["faint"]
    return t


def floor_lab(rng) -> np.ndarray:
    t = blank(K["mid"] * 0.42)
    noise(t, rng, 0.03)
    t[::32] = K["dim"] * 0.6
    t[:, ::32] = K["dim"] * 0.6
    return t


def floor_exec(rng) -> np.ndarray:
    """Polished black, an amber inlay."""
    t = blank(K["bg"] * 1.25)
    noise(t, rng, 0.04)
    t[60:68] = K["orange"] * 0.35
    t[:, 60:68] = K["orange"] * 0.35
    return t


def floor_roof(rng) -> list:
    """Wet roofing with puddles; rain rings on them. FRAMES frames."""
    base = tex_concrete(rng, K["navy"] * 0.6) * 0.7
    yy, xx = np.mgrid[0:TS, 0:TS].astype(np.float32)
    puddle = ndi.gaussian_filter(rng.normal(0, 1, (TS, TS)), 10, mode="wrap")
    puddle = np.clip((puddle - 0.02) * 30, 0, 1).astype(np.float32)
    base = mix(base, K["purple"] * 0.25 + K["cyan"] * 0.12, puddle[..., None] * 0.85)
    rings = [(rng.uniform(0, TS), rng.uniform(0, TS), rng.uniform(0, 1)) for _ in range(14)]
    out = []
    for k in range(FRAMES):
        t = base.copy()
        for cx, cy, ph in rings:
            age = (k / FRAMES + ph) % 1
            r = np.hypot((xx - cx + 64) % TS - 64, (yy - cy + 64) % TS - 64)
            ring = (np.abs(r - age * 10) < 0.8) & (puddle > 0.5)
            t[ring] = t[ring] * (1 - 0.6 * (1 - age)) + K["text"] * 0.6 * (1 - age)
        out.append(t)
    return out


def ceil_tiles(rng) -> np.ndarray:
    t = blank(K["line"] * 1.05)
    noise(t, rng, 0.08)
    t[::64] = K["bg"]
    t[:, ::64] = K["bg"]
    t[24:40, 24:40] = np.array([170, 200, 235], np.float32)
    return t


def ceil_dark(rng) -> np.ndarray:
    """Cable trays over the servers."""
    t = blank(K["bg"] * 1.1)
    noise(t, rng, 0.06)
    for x in (16, 48, 80, 112):
        t[:, x:x + 10] = K["line"]
        t[::6, x:x + 10] = K["faint"]
    t[60:66] = K["cyan"] * 0.35
    return t


def ceil_lab(rng) -> np.ndarray:
    t = blank(K["mid"] * 0.5)
    noise(t, rng, 0.03)
    t[:, ::32] = K["dim"] * 0.5
    t[::32] = K["dim"] * 0.5
    t[40:88, 40:88] = np.array([215, 238, 255], np.float32)
    return t


def ceil_exec(rng) -> np.ndarray:
    t = blank(K["bg"] * 1.2)
    noise(t, rng, 0.05)
    yy, xx = np.mgrid[0:TS, 0:TS]
    r = np.hypot(xx - 64, yy - 64)
    t[(r < 10)] = K["yellow"] * 0.95
    t[(np.abs(r - 30) < 1.2)] = K["orange"] * 0.55
    return t
