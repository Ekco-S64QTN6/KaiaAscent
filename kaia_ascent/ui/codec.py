"""Kaia on a secure channel: her face on a green screen, her words typed out, her lips keeping time.

The channel is drawn at 960 x 540, twice the game's resolution, so her face is big enough to read.
Each line has an id; if assets/voice/<id>.ogg exists it plays and the typing keeps pace with it.
"""
from __future__ import annotations

import math
import random

import numpy as np

from ..gfx.core import ASSETS, F16, F24, K, box, frame_box, text, text_width, to565, wrap
from ..gfx.portrait import Animator, Portrait
from .speech import Speech
from .hud import codec_tint

CW, CH = 960, 540
GREEN = np.array([61, 255, 138], np.float32)
GDIM = np.array([24, 110, 64], np.float32)
GFAINT = np.array([10, 44, 26], np.float32)
FACE_W, FACE_H = 300, 290
FX, FY = 56, 92
VOICE_DIR = ASSETS / "voice"


def _background():
    y = np.linspace(0, 1, CH, dtype=np.float32)[:, None, None]
    x = np.linspace(0, 1, CW, dtype=np.float32)[None, :, None]
    img = np.array([2, 9, 6], np.float32) * (1.15 - 0.4 * y) + np.zeros((1, CW, 3), np.float32)
    v = np.clip(1.25 - 1.1 * np.hypot(x - 0.5, (y - 0.5) * 0.8), 0.5, 1.0)
    img = img * v
    img[::24] += GFAINT * 0.55
    img[:, ::24] += GFAINT * 0.55
    img[1::2] *= 0.86
    return img


def brackets(img, x, y, w, h, color, n=14):
    for (cx, cy, dx, dy) in ((x, y, 1, 1), (x + w - 1, y, -1, 1), (x, y + h - 1, 1, -1), (x + w - 1, y + h - 1, -1, -1)):
        box(img, min(cx, cx + dx * n), cy, n, 2, color)
        box(img, cx if dx > 0 else cx - 1, min(cy, cy + dy * n), 2, n, color)


class Codec:
    """lines: [(id, mood, text)]. card: dict(label, title, objective) shown beside her, or None."""

    def __init__(self, lines, card=None, audio=None, seed=None):
        self.lines = list(lines)
        self.card = card
        self.audio = audio
        self.i = 0
        self.t = 0.0
        self.line_t = 0.0
        self.speech = None
        self.history: list[str] = []
        self.closing = -1.0
        self.done = False
        self.portrait = Portrait(FACE_W, FACE_H, crop=(0.14, 0.08, 0.86, 0.98))
        self.anim = Animator(seed, self.lines[0][1] if self.lines else "neutral")
        self.bg = _background()
        self.rng = random.Random(seed)
        self.wave = np.zeros(220, np.float32)
        self.state = self.anim.update(0.0)
        if audio:
            audio.sfx("codec_open", ui=True)
        self._start()

    def _start(self):
        if self.i >= len(self.lines):
            return
        lid, mood, txt = self.lines[self.i]
        self.anim.set_mood(mood)
        if mood in ("happy", "warm", "smirk"):
            self.anim.react("smile", 0.5)
        self.line_t = 0.0
        self.quiet = 0.0
        # the first line waits for the channel to open
        self.speech = Speech(lid, txt, self.audio, delay=max(0.0, 0.45 - self.t))

    @property
    def text(self):
        return self.lines[self.i][2] if self.i < len(self.lines) else ""

    @property
    def shown(self):
        return self.speech.shown if self.speech else 0

    def typing(self):
        return self.speech is not None and self.speech.typing()

    def next(self):
        """Space or a click: finish the line being typed, or go on to the next."""
        if self.closing >= 0:
            return
        if self.typing():
            self.speech.finish()
            if not self.speech.voiced:
                self.anim.hush()
            return
        self.history.append(self.text)
        self.i += 1
        self.speech.stop()
        self.anim.hush()
        if self.i >= len(self.lines):
            self.close()
        else:
            self._start()

    def close(self):
        if self.closing < 0:
            self.closing = 0.0
            self.anim.hush()
            if self.speech:
                self.speech.stop()
            if self.audio:
                self.audio.sfx("codec_close", ui=True)

    def update(self, dt, fast=False):
        self.t += dt
        self.line_t += dt
        if self.closing >= 0:
            self.closing += dt
            if self.closing > 0.45:
                self.done = True
        elif self.speech:
            self.speech.update(dt, self.anim, fast)
            # If the player lingers on a finished line, let the expression
            # follow her delivery once. Leave tense scenes alone.
            if not self.speech.busy() and not fast:
                if self.quiet < 1.8 <= self.quiet + dt:
                    cue = {"smirk": "wink", "curious": "twitch", "warm": "nod"}.get(self.anim.mood)
                    if cue:
                        self.anim.react(cue)
                self.quiet += dt
        self.state = self.anim.update(dt)
        amp = self.state["mouthOpen"]
        self.wave = np.roll(self.wave, -3)
        self.wave[-3:] = [amp * self.rng.uniform(0.3, 1.0) * (1 if k % 2 else -1) for k in range(3)]

    # ── drawing ──────────────────────────────────────────────────────

    def draw(self) -> np.ndarray:
        img = self.bg.copy()
        t = self.t
        open_k = min(1.0, t / 0.35)
        if self.closing >= 0:
            open_k = max(0.0, 1 - self.closing / 0.4)
        # her face, rolling in out of static
        o = self.portrait.render(self.state, t)
        face = codec_tint(o, tint=(60, 230, 125), bg=(2, 14, 8))
        flick = 0.94 + 0.06 * math.sin(t * 50) * math.sin(t * 7.3)
        face *= flick
        face[1::2] *= 0.72
        if open_k < 1:
            noise = np.random.default_rng(int(t * 60)).uniform(0, 255, (FACE_H, FACE_W, 1)).astype(np.float32)
            noise = noise * np.array([0.25, 0.9, 0.5], np.float32)
            face = face * open_k + noise * (1 - open_k)
            shift = int((1 - open_k) * 40 * math.sin(t * 40))
            face = np.roll(face, shift, axis=1)
        img[FY:FY + FACE_H, FX:FX + FACE_W] = face
        frame_box(img, FX - 6, FY - 6, FACE_W + 12, FACE_H + 12, GDIM)
        brackets(img, FX - 10, FY - 10, FACE_W + 20, FACE_H + 20, GREEN)
        text(img, F24, "KAIA", FX - 6, 40, GREEN)
        text(img, F16, "OPERATOR // ONLINE", FX + 60, 46, GDIM)
        # the voice line under her face
        wy = FY + FACE_H + 30
        frame_box(img, FX - 6, wy - 20, FACE_W + 12, 40, GFAINT * 2)
        xs = np.linspace(FX, FX + FACE_W - 1, len(self.wave)).astype(np.int32)
        for k in range(len(self.wave) - 1):
            y0 = int(wy + self.wave[k] * 17)
            y1 = int(wy + self.wave[k + 1] * 17)
            a, b = min(y0, y1), max(y0, y1)
            img[a:b + 1, xs[k]:xs[k + 1] + 1] = GREEN * 0.85
        bars = int(5 * (0.6 + 0.4 * abs(math.sin(t * 0.7))))
        for k in range(5):
            box(img, FX + FACE_W - 46 + k * 9, 52 - k * 3, 6, 6 + k * 3, GREEN if k < bars else GFAINT * 2)
        # the right side: where you're going, and what she says
        rx, rw = 410, 500
        text(img, F16, "SECURE CHANNEL", rx, 46, GDIM)
        stamp = f"{int(t // 60):02d}:{int(t % 60):02d}"
        text(img, F16, stamp, rx + rw - text_width(F16, stamp), 46, GDIM)
        y = 82
        if self.card:
            frame_box(img, rx, y, rw, 112, GDIM)
            brackets(img, rx - 3, y - 3, rw + 6, 118, GREEN, 10)
            text(img, F16, self.card.get("label", ""), rx + 16, y + 12, GDIM)
            text(img, F24, self.card.get("title", ""), rx + 16, y + 34, K["text"])
            obj = self.card.get("objective")
            if obj:
                text(img, F16, "OBJECTIVE", rx + 16, y + 72, GREEN)
                text(img, F16, obj, rx + 104, y + 72, K["mid"])
            y += 136
        cols = rw // 8 - 4
        # the line before this one, dimmed, for context
        if self.history:
            prev = wrap(self.history[-1], cols)[-2:]
            for ln in prev:
                text(img, F16, ln, rx + 16, y, GFAINT * 3.2, shadow=False)
                y += 18
            y += 10
        if self.i < len(self.lines):
            text(img, F16, "KAIA>", rx, y, GREEN)
            full = wrap(self.text, cols - 3)
            left = self.shown
            lines = []
            for ln in full:
                if left <= 0:
                    break
                lines.append(ln[:left])
                left -= len(ln) + 1
            for n, ln in enumerate(lines):
                text(img, F16, ln, rx + 52, y + n * 20, K["text"])
            if self.typing():
                cy = y + (len(lines) - 1) * 20
                cx = rx + 52 + text_width(F16, lines[-1] if lines else "")
                if int(t * 4) % 2:
                    box(img, cx + 2, cy + 2, 8, 14, GREEN)
            elif int(t * 2) % 2 and self.closing < 0:
                hint = "SPACE  NEXT" if self.i < len(self.lines) - 1 else "SPACE  GO"
                text(img, F16, hint, rx + rw - text_width(F16, hint), CH - 70, GREEN)
        text(img, F16, f"{min(self.i + 1, len(self.lines))}/{len(self.lines)}", rx, CH - 70, GDIM)
        text(img, F16, "ESC  SKIP", rx + 70, CH - 70, GFAINT * 3)
        out = to565(img)
        if open_k < 1 and self.closing >= 0:
            out = (out * open_k).astype(np.uint8)
        return out
