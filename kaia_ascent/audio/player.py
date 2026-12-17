"""The game's ears: the score on pygame's music stream, effects on channels, placed left and right
and quieter with distance. Everything plays from the cache the build step renders.
"""
from __future__ import annotations

import math

import pygame

from . import build

VOLUME = {"title": 0.55, "codec": 0.32, "floor_a": 0.5, "floor_b": 0.5, "floor_c": 0.5, "roof": 0.55,
          "boss": 0.55, "tally": 0.5, "death": 0.5, "ending": 0.6}
SFX_VOLUME = {"pistol": 0.55, "smg": 0.45, "coilgun": 0.45, "enemy_shot": 0.5, "chaingun": 0.55, "door_open": 0.5,
              "door_close": 0.5, "meow": 0.8, "thunder": 0.7, "explode_big": 0.9, "tally_tick": 0.35, "menu_move": 0.4}


class Audio:
    def __init__(self, music=1.0, sfx=1.0):
        self.ok = pygame.mixer.get_init() is not None
        self.music_level = music
        self.sfx_level = sfx
        self.track = None
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.voice = None
        self.duck_k = 1.0         # lowered for the pause menu
        self.voice_k = 1.0        # lowered under Kaia's voice
        if self.ok:
            pygame.mixer.set_num_channels(32)
            pygame.mixer.set_reserved(2)              # 0: Kaia's voice, if there is one; 1: the UI
            d = build.cache_dir() / "sfx"
            for p in sorted(d.glob("*.wav")):
                try:
                    self.sounds[p.stem] = pygame.mixer.Sound(str(p))
                except pygame.error:
                    pass

    # ── music ────────────────────────────────────────────────────────

    def play(self, name, fade_ms=900, loop=None):
        if not self.ok or name == self.track:
            return
        path = build.track_path(name)
        self.track = name
        if path is None:
            pygame.mixer.music.fadeout(fade_ms)
            return
        from .music import LOOPED
        loops = -1 if (loop if loop is not None else name in LOOPED) else 0
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(VOLUME.get(name, 0.5) * self.music_level * self.duck_k * self.voice_k)
            pygame.mixer.music.play(loops, fade_ms=fade_ms)
        except pygame.error:
            self.track = None

    def stop(self, fade_ms=800):
        if self.ok:
            pygame.mixer.music.fadeout(fade_ms)
        self.track = None

    def duck(self, k):
        """Lower the music under something that matters (k = 1 is full)."""
        self.duck_k = k
        self._volume()

    def _volume(self):
        if self.ok and self.track:
            pygame.mixer.music.set_volume(VOLUME.get(self.track, 0.5) * self.music_level * self.duck_k * self.voice_k)

    def tick(self, dt):
        """Every frame: the music dips while Kaia talks and comes back up after."""
        target = 0.55 if self.speaking() else 1.0
        k = self.voice_k + (target - self.voice_k) * min(1.0, dt * (10.0 if target < self.voice_k else 2.5))
        if abs(k - self.voice_k) > 0.002 or (k != target and abs(k - target) < 0.002):
            self.voice_k = k if abs(k - target) > 0.002 else target
            self._volume()

    def set_levels(self, music=None, sfx=None):
        if music is not None:
            self.music_level = music
        if sfx is not None:
            self.sfx_level = sfx
        self._volume()

    # ── effects ──────────────────────────────────────────────────────

    def sfx(self, name, x=None, y=None, listener=None, ui=False):
        if not self.ok or name not in self.sounds:
            return
        s = self.sounds[name]
        vol = SFX_VOLUME.get(name, 0.7) * self.sfx_level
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
        ch = pygame.mixer.Channel(1) if ui else pygame.mixer.find_channel(True)
        if ch is None:
            return
        ch.set_volume(vol * left, vol * right)
        ch.play(s)

    def speak(self, path):
        """Kaia's recorded line, if someone has recorded it."""
        if not self.ok:
            return
        try:
            snd = pygame.mixer.Sound(str(path))
        except (pygame.error, FileNotFoundError):
            return
        ch = pygame.mixer.Channel(0)
        ch.set_volume(1.0 * self.sfx_level)
        ch.play(snd)
        self.voice = ch

    def hush(self):
        if self.ok:
            ch = pygame.mixer.Channel(0)
            ch.unpause()                # a paused line would otherwise wait, then finish later
            ch.fadeout(150)

    def pause_voice(self, on):
        if self.ok:
            (pygame.mixer.Channel(0).pause if on else pygame.mixer.Channel(0).unpause)()

    def speaking(self):
        return self.ok and pygame.mixer.Channel(0).get_busy()
