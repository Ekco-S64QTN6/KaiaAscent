#!/usr/bin/env python3
"""KAIA // ASCENT, the trailer: the game filming itself.

Every shot is the engine running: Kaia on the green channel, slow glides through the tower while she tells
you what HEGEMON did, then the autopilot fighting its way up (Static's face wearing more of it each floor), a wall
that slides, Pixel, the last mast, the end. The sound is the game's own: its score, its effects where they
happened and Kaia's recorded lines, mixed afterwards with the music dipping under her.

Frames are drawn at 960x540 (the view, 480x270, doubled) and scaled 4x, sharp, to 3840x2160 at 60 fps.

    venv/bin/python tools/trailer.py --sheet DIR      contact sheets and the mix, no video (quick)
    venv/bin/python tools/trailer.py --out FILE.mp4   the trailer
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="kaia-trailer-")     # never touch the real save
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from autopilot import Bot  # noqa: E402
from kaia_ascent import app as A  # noqa: E402
from kaia_ascent.audio import build  # noqa: E402
from kaia_ascent.audio.player import SFX_VOLUME, VOLUME  # noqa: E402
from kaia_ascent.game import play as P  # noqa: E402
from kaia_ascent.game import story  # noqa: E402
from kaia_ascent.game.levels import FLOORS  # noqa: E402
from kaia_ascent.gfx.core import F12, F24, H, K, W, text_center, to565  # noqa: E402
from kaia_ascent.gfx.effects import big_text, big_width  # noqa: E402
from kaia_ascent.ui import menus as M  # noqa: E402
from kaia_ascent.ui.codec import Codec  # noqa: E402
from kaia_ascent.ui.hud import Hud  # noqa: E402
from kaia_ascent.ui.speech import VOICE_DIR  # noqa: E402

FPS = 60
DT = 1.0 / FPS
OW, OH = 2 * W, 2 * H
SR = 44100
INDEX = {f["id"]: i for i, f in enumerate(FLOORS)}
IDLE = dict(forward=0.0, strafe=0.0, turn=0.0, run=False, fire=False, use=False, weapon=None)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def voice_len(lid):
    return json.loads((VOICE_DIR / f"{lid}.json").read_text())["dur"]


def word_at(lid, word, nth=0):
    """When Kaia starts saying `word` in a line (from the line's word timings)."""
    text = dict((i, t) for i, m, t in story.PROLOGUE + story.DEATH)
    text.update({k: v[1] for k, v in story.RADIO.items()})
    for seq in list(story.BRIEF.values()) + list(story.DEBRIEF.values()) + [story.ENDING]:
        text.update({i: t for i, m, t in seq})
    t = text[lid]
    hits = [s for a, b, s, e in json.loads((VOICE_DIR / f"{lid}.json").read_text())["words"] if t[a:b] == word]
    return hits[nth]


class Recorder:
    """Stands in for the game's ears: writes down what it would have played, and when."""
    ok = True

    def __init__(self):
        self.sounds = {p.stem for p in (build.cache_dir() / "sfx").glob("*.wav")}
        self.clock = 0.0
        self.local: list = []
        self.events: list = []
        self.track = None
        self.music_level = self.sfx_level = 1.0

    def play(self, name, fade_ms=900, loop=None):
        self.track = name

    def stop(self, *a, **k):
        pass

    duck = tick = set_levels = pause_voice = stop

    def speaking(self):
        return False

    def speak(self, path):
        self.local.append((self.clock, "voice", str(path)))

    def hush(self):
        self.local.append((self.clock, "hush", None))

    def sfx(self, name, x=None, y=None, listener=None, ui=False):
        if name not in self.sounds:
            return
        vol = SFX_VOLUME.get(name, 0.7)
        left = right = 1.0
        if x is not None and listener is not None:
            lx, ly, la = listener
            dx, dy = x - lx, y - ly
            d = math.hypot(dx, dy)
            if d > 22:
                return
            fall = 1.0 / (1.0 + 0.16 * d * d / 4)
            pan = math.sin(math.atan2(dy, dx) - la) if d > 0.4 else 0.0
            left = fall * min(1.0, 1.0 - pan * 0.75)
            right = fall * min(1.0, 1.0 + pan * 0.75)
        self.local.append((self.clock, "sfx", (name, vol * left, vol * right)))

    def flush(self, T, c0, c1, cuts=()):
        """Keep what happened between c0 and c1 (shot time), placed at T in the trailer; `cuts` are jumps."""
        for c, kind, data in self.local:
            if not (c0 - 0.03 <= c <= c1 + 0.01):
                continue
            t = T + max(0.0, c - c0)
            gone = False
            for a, b in cuts:                    # a jump cut from a to b (shot time) shifts what follows
                if a < c < b:
                    gone = True
                elif c >= b:
                    t -= b - a
            if not gone:
                self.events.append((t, kind, data))
        self.local = []


class Trailer:
    def __init__(self, sink):
        self.sink = sink          # called with each 960x540 frame
        self.n = 0
        self.rec = Recorder()
        self.app = A.App(headless=True)
        self.app.audio = self.rec
        self.app.difficulty = 1
        self.vo: list = []        # (time, line id): Kaia over the pictures
        self.music: list = []     # (start, end, track, offset, gain)
        self.marks: dict = {}

    @property
    def T(self):
        return self.n / FPS

    def emit(self, frame):
        if frame.shape[0] == H:
            frame = frame.repeat(2, 0).repeat(2, 1)
        self.sink(self.n, frame)
        self.n += 1

    # ── setting up a floor ───────────────────────────────────────────

    def floor(self, fid, hp=100, weapons=(), score=0, seed=3):
        app = self.app
        p = P.Player()
        p.hp, p.score, p.ammo = hp, score, 99
        p.weapons |= set(weapons)
        if weapons:
            p.weapon = list(weapons)[-1]
        app.player = p
        app.hud = Hud(app.sprites, self.rec)
        sc = A.PlayScene(app, INDEX[fid])
        sc.game = P.Game(sc.spec, app.bank, app.sprites, p, app.difficulty, seed=seed)
        sc.arrive_t = 9.0
        self.rec.local = []
        self.rec.clock = 0.0
        return sc

    def quiet_radio(self, sc, allow=()):
        say = sc.hud.radio.say
        sc.hud.radio.say = lambda lid: say(lid) if lid in allow else None
        return say

    def view(self, sc):
        """The view alone: no hands, no numbers."""
        g = sc.game
        if sc.storm:
            sc.r.flash = sc.storm.flash
        img = sc.r.render(g.view(), g.px, g.py, g.a, g.sprites(), g.frame)
        if sc.rain:
            sc.rain.draw(img, 0.9)
        return to565(img)

    def tick_world(self, sc, turn=0.0):
        """The floor goes on around a camera we're holding: idle guards, rain, lightning."""
        g = sc.game
        g.update(DT, IDLE)
        for name, x, y in g.sounds:
            self.rec.sfx(name, x, y, (g.px, g.py, g.a))
        if sc.rain:
            sc.rain.update(DT, turn)
        if sc.storm and sc.storm.update(DT):
            self.rec.sfx("thunder")

    # ── shots ────────────────────────────────────────────────────────

    def black(self, secs, thunder_at=None):
        T0 = self.T
        img = np.zeros((OH, OW, 3), np.uint8)
        for i in range(int(round(secs * FPS))):
            self.emit(img)
        if thunder_at is not None:
            self.rec.events.append((T0 + thunder_at, "sfx", ("thunder", 0.8, 0.8)))

    def codec(self, lines, secs=None, after=0.7):
        """Kaia on the channel, the lines played through, then the channel closes."""
        T0 = self.T
        self.rec.local, self.rec.clock = [], 0.0
        c = Codec(lines, None, self.rec, seed=4)
        quiet = 0.0
        t = 0.0
        while not c.done and (secs is None or t < secs):
            self.rec.clock = t
            c.update(DT)
            if c.closing < 0 and not c.typing() and not c.speech.speaking():
                quiet += DT
                if quiet > after:
                    quiet = 0.0
                    c.next()
            self.emit(c.draw())
            t += DT
        self.rec.flush(T0, 0.0, t)

    def glide(self, fid, path, secs, look=None, setup=None, hud=False, storm_at=None, **kw):
        """A slow camera move: path(u) -> (x, y, angle) for u from 0 to 1."""
        T0 = self.T
        sc = self.floor(fid, **kw)
        g = sc.game
        g.grace = 1e9
        self.quiet_radio(sc)
        if setup:
            setup(sc)
        if storm_at is not None and sc.storm:
            sc.storm.next = sc.storm.t + storm_at
        n = int(round(secs * FPS))
        last_a = None
        for i in range(n):
            self.rec.clock = i * DT
            x, y, a = path(i / max(1, n - 1))
            g.px, g.py, g.a = x, y, a
            self.tick_world(sc, 0.0 if last_a is None else wrap(a - last_a))
            g.px, g.py, g.a = x, y, a
            last_a = a
            if hud:
                sc.hud.update(g, DT)
                self.emit(sc.draw())
            else:
                self.emit(self.view(sc))
        self.rec.flush(T0, 0.0, secs)
        return sc

    def line(self, fid, x0, y0, x1, y1, a0, a1=None, sway=0.0):
        a1 = a0 if a1 is None else a1
        return lambda u: (x0 + (x1 - x0) * ease(u * 0.9 + 0.05), y0 + (y1 - y0) * ease(u * 0.9 + 0.05),
                          a0 + (a1 - a0) * ease(u) + sway * math.sin(u * math.pi * 1.3))

    def action(self, fid, pre, post, trigger, loose=None, allow=(), say=None, hp=100, weapons=(), score=0,
               floor_hp=None, limit=150.0, seed=3, finale=False):
        """The autopilot playing, filmed from `pre` seconds before `trigger` first holds to `post` after it.

        A dry run finds the moment (or, failing that, when `loose` first holds); the floor is seeded, so the
        second run, the one filmed, plays out the same."""
        floor_hp = floor_hp if floor_hp is not None else max(22, hp - 18)

        def start():
            sc = self.floor(fid, hp=hp, weapons=weapons, score=score, seed=seed)
            g = sc.game
            say_fn = self.quiet_radio(sc, allow)
            real_hurt = g.hurt

            def hurt(dmg, source):                   # the camera's hero takes it, but doesn't go down
                real_hurt(max(0, min(dmg, g.player.hp - floor_hp)), source)
            g.hurt = hurt
            return sc, g, say_fn, Bot(g, god=False), [0.0]

        def step(sc, g, bot, turn):
            inp = bot.step(DT)
            want = inp["turn"]
            turn[0] += (max(-4.0 * DT, min(4.0 * DT, want * min(1.0, DT * 9))) - turn[0]) * 0.5   # a hand, not a snap
            inp["turn"] = turn[0]
            g.player.weapon = (["pistol"] + [w for w in ("smg", "coilgun") if w in g.player.weapons])[-1]
            sc.update(DT, inp)

        sc, g, _, bot, turn = start()
        t, t_strict, t_loose, t_won = 0.0, None, None, None
        while t < limit and not g.dead and not (g.done and not g.won):
            self.rec.clock = t
            step(sc, g, bot, turn)
            t += DT
            if t_strict is None and trigger(g):
                t_strict = t
                if not finale:
                    break
            if t_loose is None and loose and loose(g):
                t_loose = t
            if g.won:
                t_won = t
                break
        t_on = t_strict if t_strict is not None else t_loose if t_loose is not None else max(0.0, t - post - pre)
        t_end = (t_won + post) if (finale and t_won is not None) else t_on + post
        cuts = []
        if finale and t_won is not None and t_won - 1.4 > t_on + 4.6:
            cuts = [(t_on + 4.6, t_won - 1.4)]          # the last mast, then straight to the kill
        print(f"  {fid}: {'trigger' if t_strict is not None else 'fallback'} at {t_on:.1f}s"
              + (f", won at {t_won:.1f}s" if t_won else ""), flush=True)

        T0 = self.T
        sc, g, say_fn, bot, turn = start()
        t = 0.0
        t0 = max(0.0, t_on - pre)
        said = False
        while t < t_end - DT / 2:
            self.rec.clock = t
            step(sc, g, bot, turn)
            t += DT
            if say and not said and t >= t_on:
                said = True
                say_fn(say)
            if t >= t0 and not any(a < t < b for a, b in cuts):
                self.emit(sc.draw())
        self.rec.flush(T0, t0, t_end, cuts)
        if finale and t_won is not None:
            self.marks["won"] = T0 + (t_won - t0) - sum(b - a for a, b in cuts)
        return sc

    def lift(self, fid):
        """In the lift: the doors close and the numbers count."""
        T0 = self.T
        sc = self.floor(fid)
        self.quiet_radio(sc)
        g = sc.game
        g.done = True
        self.rec.sfx("elevator", ui=True)
        t = 0.0
        while t < A.RIDE - DT:
            self.rec.clock = t
            sc.update(DT, IDLE)
            self.emit(sc.draw())
            t += DT
        self.rec.flush(T0, 0.0, t)

    def card(self, words, secs, sub=None, color=None):
        """Words on black, arriving with the signal slipping."""
        color = K["cyan"] if color is None else color
        scale = 3 if big_width(F24, words, 3) < W - 40 else 2
        w = big_width(F24, words, scale)
        h = 24 * scale
        T0 = self.T
        n = int(round(secs * FPS))
        for i in range(n):
            t = i * DT
            img = np.zeros((H, W, 3), np.float32)
            img[:] = K["bg"] * 0.35
            img[::2] *= 0.85
            x, y = W // 2 - w // 2, H // 2 - h // 2 - (8 if sub else 0)
            off = int(round(6 * max(0.0, 1 - t / 0.22)))
            jit = 1 if (i // 3) % 7 == 0 and t < 0.4 else 0
            k = min(1.0, t / 0.06) * min(1.0, (secs - t) / 0.08)
            big_text(img, F24, words, x - off - jit, y, scale, K["pink"], 0.7 * k)
            big_text(img, F24, words, x + off, y, scale, color, 0.7 * k)
            big_text(img, F24, words, x, y, scale, K["white"], k)
            if sub:
                text_center(img, F12, sub, W // 2, y + h + 10, K["dim"], k)
            self.emit(to565(img))
        self.rec.events.append((T0, "sfx", ("zap", 0.25, 0.25)))

    def end_card(self, secs, logo_at, line_at):
        T0 = self.T
        self.rec.local, self.rec.clock = [], 0.0
        bd = M.Backdrop(self.app.bank, self.rec)
        bd.storm.next = 2.2
        n = int(round(secs * FPS))
        for i in range(n):
            t = i * DT
            self.rec.clock = t
            bd.update(DT)
            img = np.empty((H, W, 3), np.float32)
            bd.draw(img)
            if t >= logo_at:
                k = ease((t - logo_at) / 0.6)
                over = img.copy()
                M.logo(over, W // 2, 62, t - logo_at + (0.0 if t - logo_at > 0.15 else 5.25))
                text_center(over, F12, "AN ORIGINAL SHOOTER. EVERY PIXEL, NOTE AND WORD MADE BY CODE.", W // 2,
                            206, K["mid"])
                img = img * (1 - k) + over * k
            fade = min(1.0, t / 0.5) * min(1.0, (secs - t) / 1.6)
            self.emit(to565(img * fade))
        self.rec.flush(T0, 0.0, secs)
        self.vo.append((T0 + line_at, "b6_3"))


# ── what the camera looks for ────────────────────────────────────────

def facing(g, kinds, dist, cone=0.45, near=2.5, clear=True):
    """An enemy of one of these kinds in front of you, in the open, between `near` and `dist` away."""
    for e in g.enemies:
        if e.state in ("dying", "dead") or not e.alerted or e.kind not in kinds:
            continue
        d = math.hypot(e.x - g.px, e.y - g.py)
        if not (near < d < dist) or abs(wrap(math.atan2(e.y - g.py, e.x - g.px) - g.a)) > cone:
            continue
        if not g.los(g.px, g.py, e.x, e.y):
            continue
        steps = int(d / 0.2)
        if clear and any(g.block[int(g.py + (e.y - g.py) * k / steps), int(g.px + (e.x - g.px) * k / steps)]
               for k in range(2, steps - 2)):
            continue                              # a desk or a rack in the way
        return True
    return False


def last_mast(g):
    """The moment the last uplink mast is down."""
    return bool(g.pylons) and not any(p.alive for p in g.pylons)


def treasure_view(g):
    """Where to stand, and which way to walk, to have the most chips in sight with room to walk at them."""
    from kaia_ascent.game import level as L
    items = [it for it in g.items if it.kind in L.TREASURE]
    best = None
    for y in range(g.h):
        for x in range(g.w):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cells = [(x + k * dx, y + k * dy) for k in range(5)]
                if any(not (0 <= cx < g.w and 0 <= cy < g.h) or g.solid[cy, cx] or g.block[cy, cx] or g.door_at(cx, cy)
                       for cx, cy in cells):
                    continue
                a = math.atan2(dy, dx)
                n = sum(1 for it in items if 1.0 < math.hypot(it.x - x - 0.5, it.y - y - 0.5) < 7.5
                        and abs(wrap(math.atan2(it.y - y - 0.5, it.x - x - 0.5) - a)) < 0.5
                        and g.los(x + 0.5, y + 0.5, it.x, it.y))
                if best is None or n > best[0]:
                    best = (n, x + 0.5, y + 0.5, a)
    return best


def pushwall_side(g, x, y):
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        bx, by = x + dx, y + dy                   # stand here, push away from you
        fx, fy = x - dx, y - dy
        if g.solid[by, bx] or not (0 <= fx < g.w and 0 <= fy < g.h) or g.solid[fy, fx]:
            continue
        return bx + 0.5, by + 0.5, math.atan2(-dy, -dx), dx, dy
    return None


# ── the cut ──────────────────────────────────────────────────────────

def shoot(tr: Trailer):
    tr.black(1.0, thunder_at=0.25)
    tr.music.append((0.0, None, "codec", 0.0, 0.55))
    tr.codec([story.PROLOGUE[0]])                                    # "Static. You awake?"

    # the story, told over the tower
    A2 = tr.T + 0.2
    tr.music[-1] = tr.music[-1][:1] + (tr.T,) + tr.music[-1][2:]
    tr.music.append((tr.T, None, "title", 8.6, 0.9))
    tr.vo.append((A2, "pro_2"))
    cut1 = A2 + word_at("pro_2", "It") - 0.25
    tr.glide("lobby", tr.line("lobby", 21.5, 17.6, 21.5, 11.8, -math.pi / 2, sway=0.05), cut1 - tr.T)
    B = A2 + voice_len("pro_2") + 0.15
    tr.glide("offices", offices_path(tr), B - tr.T)
    tr.vo.append((B, "pro_3"))
    tr.glide("servers", tr.line("servers", 3.0, 23.5, 8.5, 23.5, 0.08, -0.05), B + word_at("pro_3", "Every") - 0.15 - tr.T)
    chips(tr, B + word_at("pro_3", "Ever") - 0.2)
    tr.glide("labs", tr.line("labs", 4.5, 25.5, 7.5, 25.2, -0.3, -0.15), B + word_at("pro_3", "That's") - 0.1 - tr.T)
    reveal_end = B + voice_len("pro_3") + 0.5
    hz = B + word_at("pro_3", "HEGEMON")
    tr.glide("roof", tr.line("roof", 25.8, 15.8, 24.9, 13.9, -2.02, -1.95), reveal_end - tr.T, setup=hegemon_pose,
             storm_at=hz - tr.T)
    tr.lift("labs")
    tr.music[-1] = tr.music[-1][:1] + (tr.T + 0.2,) + tr.music[-1][2:]

    # the climb
    tr.music.append((tr.T, None, "boss", 0.0, 0.85))
    bar = 4 * 60 / 108
    tr.card("SIX FLOORS", bar / 2)
    tr.card("ONE WAY UP", bar / 2)
    def fight(kinds, dist, cone=0.45):
        return dict(trigger=lambda g: facing(g, kinds, dist, cone),
                    loose=lambda g: facing(g, kinds, dist + 2, cone + 0.1, near=1.2, clear=False))
    tr.action("lobby", 0.5, bar - 0.5, hp=100, trigger=lambda g: False,      # the guard rounding the desk
              loose=lambda g: g.t > 9.6 and facing(g, {"guard"}, 9.0, 0.35, clear=False))
    tr.action("offices", 0.5, bar - 0.5, hp=84, weapons=("smg",), score=4300, **fight({"enforcer"}, 8.0))
    tr.action("servers", 0.4, 1.5 * bar - 0.4, say="first_hound", hp=71, weapons=("smg",), score=11850,
              **fight({"hound"}, 7.0))
    tr.action("labs", 0.5, bar - 0.5, hp=58, weapons=("smg",), score=19300, **fight({"drone"}, 9.0))
    tr.card("LEAN ON THE WALLS", bar / 2, sub="SOME OF THEM MOVE")
    secret_and_cat(tr)
    tr.action("exec", 0.7, 2 * bar - 0.7, hp=46, weapons=("smg", "coilgun"), score=31900,
              **fight({"warden"}, 12.0, 0.5))
    tr.card("PULL THE PLUG", bar / 2, color=K["red"])
    tr.action("roof", 1.2, 2.6, last_mast, allow=("pylons_down",), hp=37, weapons=("smg", "coilgun"),
              score=46100, finale=True, limit=240)
    end = tr.T
    won = tr.marks.get("won", end - 2.6)
    tr.music[-1] = tr.music[-1][:1] + (won + 0.3,) + tr.music[-1][2:]
    tr.rec.events.append((won, "sfx", ("explode_big", 1.0, 1.0)))

    # the end
    tr.music.append((end + 0.3, None, "ending", 0.0, 0.75))
    tr.end_card(12.0, logo_at=6.6, line_at=0.9)
    tr.music[-1] = tr.music[-1][:1] + (tr.T,) + tr.music[-1][2:]


def offices_path(tr):
    g = P.Game(FLOORS[INDEX["offices"]], tr.app.bank, tr.app.sprites, P.Player(), 1, seed=3)
    best = None
    for y in range(g.h):
        for x in range(g.w):
            for dx, dy in ((1, 0), (0, -1)):
                k = 0
                while True:
                    cx, cy = x + k * dx, y + k * dy
                    if not (0 <= cx < g.w and 0 <= cy < g.h) or g.solid[cy, cx] or g.block[cy, cx] or g.door_at(cx, cy):
                        break
                    k += 1
                if best is None or k > best[0]:
                    best = (k, x, y, dx, dy)
    k, x, y, dx, dy = best
    a = math.atan2(dy, dx)
    return tr.line("offices", x + 0.5, y + 0.5, x + 0.5 + dx * min(5, k - 4), y + 0.5 + dy * min(5, k - 4), a + 0.12,
                   a - 0.1)


def hegemon_pose(sc):
    g = sc.game
    for e in g.enemies:
        if e.kind == "hegemon":
            e.x, e.y = 23.5, 10.5
            e.state, e.t = "aim", 99.0


def chips(tr, until):
    """From chip to chip on the Boardroom floor, the HUD counting them in."""
    from kaia_ascent.game import level as L
    T0 = tr.T
    sc = tr.floor("exec", hp=100, weapons=("smg",), score=2350)
    g = sc.game
    g.grace = 1e9
    tr.quiet_radio(sc)
    _, x0, y0, a = treasure_view(g)
    g.px, g.py, g.a = x0, y0, a
    todo = [it for it in g.items if it.kind in L.TREASURE and math.hypot(it.x - x0, it.y - y0) < 7.5
            and abs(wrap(math.atan2(it.y - y0, it.x - x0) - a)) < 0.6 and g.los(x0, y0, it.x, it.y)]
    order, px, py = [], x0, y0
    while todo:                                   # nearest next
        it = min(todo, key=lambda o: math.hypot(o.x - px, o.y - py))
        todo.remove(it)
        order.append(it)
        px, py = it.x, it.y
    secs = until - T0
    t = 0.0
    while t < secs - DT / 2:
        tr.rec.clock = t
        while order and (order[0].taken or math.hypot(order[0].x - g.px, order[0].y - g.py) < 0.3):
            order.pop(0)
        if order and t > 0.3:
            it = order[0]
            want = math.atan2(it.y - g.py, it.x - g.px)
            err = wrap(want - g.a)
            g.a += max(-2.6 * DT, min(2.6 * DT, err * 6 * DT))
            if abs(err) < 0.6:
                step = 1.9 * DT * (1 - abs(err) / 0.6)
                g.px += math.cos(g.a) * step
                g.py += math.sin(g.a) * step
        sc.update(DT, IDLE)
        tr.emit(sc.draw())
        t += DT
    tr.rec.flush(T0, 0.0, t)


def secret_and_cat(tr):
    """Lean on a wall in the Atrium's west wing; it slides; behind it, a cat."""
    T0 = tr.T
    sc = tr.floor("lobby", hp=64, weapons=("smg",), score=24750)
    g = sc.game
    g.grace = 1e9
    say = tr.quiet_radio(sc)
    g.enemies = [e for e in g.enemies if not (e.x < 9 and 5 < e.y < 20)]
    cat = next(it for it in g.items if it.kind == "pixel")
    wall = min(g.pushwalls, key=lambda c: (c[0] + 0.5 - cat.x) ** 2 + (c[1] + 0.5 - cat.y) ** 2)
    bx, by, a, dx, dy = pushwall_side(g, *wall)
    start = (bx + dx * 1.6, by + dy * 1.6)
    inside = (wall[0] + 0.5, wall[1] + 0.5 - dy * 0.0)
    to_cat = math.atan2(cat.y - inside[1], cat.x - inside[0])
    stop_at = 2.0
    aside = 0.28                                  # look a little past her, so the gun doesn't hide her
    plan = [(0.0, 0.9, "walk"), (0.9, 1.0, "use"), (1.0, 2.5, "wait"), (2.5, 3.6, "enter"), (3.6, 4.3, "turn"),
            (4.3, 5.6, "approach")]
    t = 0.0
    said = None
    while True:
        tr.rec.clock = t
        inp = dict(IDLE)
        phase = next((p for p in plan if p[0] <= t < p[1]), None)
        if phase and phase[2] == "walk":
            u = ease(t / 0.9)
            g.px, g.py, g.a = start[0] + (bx - start[0]) * u, start[1] + (by - start[1]) * u, a
        elif phase and phase[2] == "use":
            inp["use"] = True
        elif phase and phase[2] == "enter":
            u = ease((t - 2.5) / 1.1)
            g.px, g.py = bx + (inside[0] - bx) * u, by + (inside[1] - by) * u
        elif phase and phase[2] == "turn":
            g.a = a + wrap(to_cat + aside - a) * ease((t - 3.6) / 0.7)
        elif phase and phase[2] == "approach":
            u = ease((t - 4.3) / 1.3)
            d0 = math.hypot(cat.x - inside[0], cat.y - inside[1])
            d = d0 - (d0 - stop_at) * u
            g.px, g.py, g.a = cat.x - math.cos(to_cat) * d, cat.y - math.sin(to_cat) * d, to_cat + aside
        if said is None and t >= 4.9:
            said = t
            say("pixel")
        sc.update(DT, inp)
        tr.emit(sc.draw())
        t += DT
        if said is not None and t > said + voice_len("pixel") + 0.4:
            break
    tr.rec.flush(T0, 0.0, t)


# ── the sound ────────────────────────────────────────────────────────

def decode(path, channels):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", str(channels), "-ar",
                          str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, channels).copy()


def read_wav(path):
    with wave.open(str(path)) as w:
        y = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        y = y.reshape(-1, w.getnchannels())
    return y if y.shape[1] == 2 else np.repeat(y, 2, axis=1)


def mix(tr: Trailer, total):
    n = int(total * SR) + SR
    voice = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    music = np.zeros((n, 2), np.float32)
    cache = {}

    def add(buf, t, y, gl=1.0, gr=1.0, stop=None):
        i = int(t * SR)
        if i >= n:
            return
        y = y[:n - i]
        if stop is not None and stop > t:
            m = int((stop - t) * SR)
            if m < len(y):
                y = y[:m].copy()
                f = min(len(y), int(0.15 * SR))
                y[-f:] *= np.linspace(1, 0, f)[:, None]
        buf[i:i + len(y), 0] += y[:, 0] * gl
        buf[i:i + len(y), 1] += y[:, 1] * gr

    voices = [(t, Path(d).stem, True) for t, kind, d in tr.rec.events if kind == "voice"]
    voices += [(t, lid, False) for t, lid in tr.vo]
    hushes = sorted(t for t, kind, d in tr.rec.events if kind == "hush")
    for t, lid, live in voices:
        y = decode(VOICE_DIR / f"{lid}.ogg", 1)
        y = np.repeat(y, 2, axis=1)
        stop = next((h for h in hushes if h > t + 0.2), None) if live else None
        add(voice, t, y, 1.0, 1.0, stop)
    for t, kind, d in tr.rec.events:
        if kind != "sfx":
            continue
        name, gl, gr = d
        if name not in cache:
            cache[name] = read_wav(build.cache_dir() / "sfx" / f"{name}.wav")
        add(fx, t, cache[name], gl * 0.75, gr * 0.75)
    for start, end, track, offset, gain in tr.music:
        y = decode(build.track_path(track), 2)
        end = end if end is not None else total
        need = int((end - start + 1.0) * SR)
        y = np.concatenate([y[int(offset * SR):]] + [y] * 3)[:need]
        f_in, f_out = int(0.35 * SR), int(0.9 * SR)
        y[:f_in] *= np.linspace(0, 1, f_in)[:, None]
        cut = int((end - start) * SR)
        y = y[:cut + f_out]
        y[cut:] *= np.linspace(1, 0, len(y) - cut)[:, None]
        add(music, start, y, gain * VOLUME.get(track, 0.5) / 0.5, gain * VOLUME.get(track, 0.5) / 0.5)
    # the music dips under her voice
    hop = SR // 100
    env = np.sqrt(np.mean(voice[:len(voice) // hop * hop, 0].reshape(-1, hop) ** 2, axis=1))
    talk = (env > 0.01).astype(np.float32)
    sm = np.zeros_like(talk)
    s = 0.0
    for i, v in enumerate(talk):
        s += (v - s) * (0.25 if v > s else 0.025)
        sm[i] = s
    duck = 1.0 - 0.5 * np.repeat(sm, hop)
    music[:len(duck)] *= duck[:, None]
    out = music * 0.8 + fx * 0.9 + voice * 1.15
    peak = np.abs(out).max()
    if peak > 0.98:
        out *= 0.98 / peak
    return out[:int(total * SR)]


def write_wav(path, y):
    pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--sheet", type=Path)
    ap.add_argument("--crf", type=int, default=16)
    a = ap.parse_args()
    if not (a.out or a.sheet):
        ap.error("--out or --sheet")
    if a.sheet:
        a.sheet.mkdir(parents=True, exist_ok=True)
        thumbs = []

        def sink(i, f):
            if i % 30 == 0:
                thumbs.append((i, Image.fromarray(f).resize((320, 180), Image.BILINEAR)))
        tr = Trailer(sink)
        shoot(tr)
        per = 48
        for k in range(0, len(thumbs), per):
            chunk = thumbs[k:k + per]
            sheet = Image.new("RGB", (8 * 320, ((len(chunk) + 7) // 8) * 196), (0, 0, 0))
            from PIL import ImageDraw
            d = ImageDraw.Draw(sheet)
            for j, (i, im) in enumerate(chunk):
                x, y = (j % 8) * 320, (j // 8) * 196
                sheet.paste(im, (x, y))
                d.text((x + 4, y + 181), f"{i / FPS:5.1f}s", fill=(200, 200, 200))
            sheet.save(a.sheet / f"sheet_{k // per}.png")
        wav = a.sheet / "trailer.wav"
    else:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        video = a.out.with_suffix(".video.mp4")
        enc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
             "-i", "-", "-vf", "scale=3840:2160:flags=neighbor:out_color_matrix=bt709:out_range=tv,format=yuv420p",
             "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf), "-tune", "animation",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
             "-movflags", "+faststart", str(video)], stdin=subprocess.PIPE)
        tr = Trailer(lambda i, f: enc.stdin.write(np.ascontiguousarray(f).tobytes()))
        shoot(tr)
        enc.stdin.close()
        enc.wait()
        wav = a.out.with_suffix(".wav")
    total = tr.n / FPS
    write_wav(wav, mix(tr, total))
    print(f"{total:.1f} s, {tr.n} frames; events: {len(tr.rec.events)}; voice-over: {tr.vo}")
    print("music:", [(round(s, 2), round(e, 2), k) for s, e, k, o, g in tr.music])
    if a.out:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(wav), "-c:v", "copy",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "320k",
                        "-movflags", "+faststart", "-shortest", str(a.out)], check=True)
        video.unlink()
        print(a.out)


if __name__ == "__main__":
    main()
