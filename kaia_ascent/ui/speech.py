"""Kaia saying a line: her recorded voice if it's there, the words appearing as she says them, her lips
opening as loud as she is. With no recording (or the voice switched off) the line types at a steady pace.

tools/voice_build.py writes, for each line id, assets/voice/<id>.ogg and <id>.json: the length, where each
word sits in the text and when she says it, and how loud she is fifty times a second.
"""
from __future__ import annotations

import json

from ..gfx.core import ASSETS
from ..gfx.portrait import visemes

VOICE_DIR = ASSETS / "voice"
ENABLED = True            # the KAIA VOICE option


def timing(line_id):
    if not ENABLED or not line_id:
        return None
    js, ogg = VOICE_DIR / f"{line_id}.json", VOICE_DIR / f"{line_id}.ogg"
    if not ogg.exists():
        return None
    try:
        return json.loads(js.read_text())
    except (OSError, ValueError):
        pass
    try:                                    # a recording with no timings: type across its length
        import pygame
        return dict(dur=pygame.mixer.Sound(str(ogg)).get_length(), words=None, env=None)
    except Exception:  # noqa: BLE001
        return None


class Speech:
    """One line, from the first word to the last. Call update() every frame with her Animator."""

    def __init__(self, line_id, text, audio=None, rate=34.0, delay=0.0):
        self.id, self.text, self.rate, self.delay = line_id, text, rate, delay
        self.vis = visemes(text)
        self.shown = 0
        self.t = -delay
        self.acc = self.hold = 0.0
        self.audio = audio if audio is not None and getattr(audio, "ok", False) else None
        self.timing = timing(line_id) if self.audio else None
        self.started = False

    @property
    def voiced(self):
        return self.timing is not None

    def typing(self):
        return self.shown < len(self.text)

    def speaking(self):
        return self.voiced and 0 <= self.t < self.timing["dur"]

    def busy(self):
        return self.typing() or self.speaking()

    def finish(self):
        """Show the whole line now (she goes on talking if she's recorded)."""
        self.shown = len(self.text)

    def stop(self):
        self.shown = len(self.text)
        if self.voiced and self.started and self.audio:
            self.audio.hush()
        self.timing = None

    def said_by(self, t):
        """How many characters of the text she has said by time t."""
        words = self.timing["words"]
        if t >= self.timing["dur"] - 0.15:
            return len(self.text)
        if words is None:
            return min(len(self.text), int(len(self.text) * t / max(0.5, self.timing["dur"] - 0.3)))
        n = 0
        for i, (c0, c1, t0, t1) in enumerate(words):
            if t < t0:
                break
            if t >= t1:
                n = words[i + 1][0] if i + 1 < len(words) else len(self.text)
            else:
                n = c0 + 1 + int((c1 - c0 - 1) * (t - t0) / max(0.01, t1 - t0))
        return n

    def level(self):
        env = self.timing["env"]
        if env is None:
            return None
        x = self.t * 50
        i = int(x)
        if i < 0 or i >= len(env) - 1:
            return 0.0
        f = x - i
        return (env[i] * (1 - f) + env[i + 1] * f) / 100

    def update(self, dt, anim, fast=False):
        self.t += dt
        if self.t < 0:
            return
        if self.voiced:
            if not self.started:
                self.started = True
                self.audio.speak(VOICE_DIR / f"{self.id}.ogg")
            n = self.said_by(self.t)
            while self.shown < n:
                shape, pause = self.vis[self.shown]
                anim.speak_char(shape, 0.0 if self.timing["env"] is not None else pause)
                self.shown += 1
            if self.speaking():
                if self.level() is not None:
                    anim.voice(self.level())
            elif self.t - dt < self.timing["dur"]:          # she has just finished
                anim.hush()
            return
        if not self.typing():
            return
        self.acc += dt * self.rate * (3.0 if fast else 1.0)
        while self.acc >= 1 and self.typing():
            self.acc -= 1
            if self.hold > 0:
                self.hold -= 1 / self.rate
                continue
            shape, pause = self.vis[self.shown]
            anim.speak_char(shape, pause * (0.3 if fast else 1.0))
            self.hold = pause
            self.shown += 1
