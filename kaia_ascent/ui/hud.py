"""What you see over the view: the weapon in your hands, your face and numbers, Kaia's voice in your ear.

Laid out in the KAIA desktop widgets' look: dark glass panels with a thin rim, the KAIA palette,
Terminus type. Drawn into the 480 x 270 frame before it goes to 16 bits.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from ..gfx.core import ASSETS, F12, F16, F24, H, W, K, blit_rgba, box, frame_box, shade_box, text, text_center, text_width, wrap
from ..gfx.portrait import Animator, Portrait
from .speech import Speech
from ..gfx.static_face import StaticFace
from ..game import play as P
from ..game.story import RADIO

VOICE_DIR = ASSETS / "voice"
KEY_COL = {"key_cyan": K["cyan"], "key_pink": K["pink"], "key_amber": K["orange"]}


def scale_rgba(rgba, k):
    im = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8))
    im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    a = np.asarray(im, np.float32).copy()
    a[..., 3] = np.where(a[..., 3] > 110, 255, 0)
    return a


def codec_tint(o, tint=(60, 230, 125), bg=(3, 12, 8)):
    """Kaia's light (luma, strands, alpha) in codec green over a dark screen."""
    L, em, a = o[..., 0], o[..., 1], o[..., 3]
    rgb = L[..., None] * np.array(tint, np.float32) * 0.85 + em[..., None] * np.array([120, 255, 170], np.float32)
    bgc = np.array(bg, np.float32)
    return rgb * a[..., None] + bgc * (1 - a[..., None])


class Radio:
    """A line from Kaia in your ear: her face small in a box, the words typed, her lips keeping time."""

    def __init__(self, audio=None):
        self.audio = audio
        self.portrait = Portrait(40, 38, crop=(0.25, 0.2, 0.75, 0.82))
        self.anim = Animator(3, "serious")
        self.queue: list = []
        self.cur = None
        self.height = 46

    def say(self, line_id):
        if line_id in RADIO:
            mood, text_ = RADIO[line_id]
            self.queue.append((line_id, mood, text_))

    def update(self, dt):
        if self.cur is None and self.queue:
            lid, mood, txt = self.queue.pop(0)
            self.cur = dict(id=lid, text=txt, t=0.0, shown=0, speech=Speech(lid, txt, self.audio, rate=30.0))
            self.anim.set_mood(mood)
        c = self.cur
        st = self.anim.update(dt)
        if c is None:
            return st
        c["t"] += dt
        sp = c["speech"]
        if sp.busy():
            sp.update(dt, self.anim)
            c["shown"] = sp.shown
        else:
            c["linger"] = c.get("linger", 0.0) + dt
            if c["linger"] > 2.6 + len(c["text"]) * 0.015:
                self.cur = None
                self.anim.hush()
        return st

    def draw(self, img, st):
        c = self.cur
        if c is None:
            return
        x, y, w = 8, 30, 300
        lines = wrap(c["text"][:c["shown"]], 40)
        full = wrap(c["text"], 40)
        h = max(46, 16 + 12 * len(full))
        self.height = h
        fade = min(1.0, c["t"] / 0.15)
        shade_box(img, x, y, w, h, 0.7 * fade, K["green"] * 0.5)
        face = codec_tint(self.portrait.render(st, c["t"]))
        face[::2] *= 0.8
        img[y + 4:y + 42, x + 4:x + 44] = face
        frame_box(img, x + 3, y + 3, 42, 40, K["green"] * 0.45)
        text(img, F12, "KAIA", x + 50, y + 3, K["green"])
        for i, ln in enumerate(lines):
            text(img, F12, ln, x + 50, y + 16 + i * 12, K["text"])


class Hud:
    def __init__(self, sprites, audio=None):
        self.face = StaticFace()
        self.weapons = {k: [scale_rgba(f, 0.6) for f in v] for k, v in sprites.weapons.items()}
        self.radio = Radio(audio)
        self.t = 0.0
        self.map_on = False
        self.radio_state = self.radio.update(0.0)

    def update(self, game, dt):
        self.t += dt
        self.face.update(game, dt)
        for lid in game.radio:
            self.radio.say(lid)
        self.radio_state = self.radio.update(dt)

    def draw_weapon(self, img, game: P.Game):
        p = game.player
        frames = self.weapons[p.weapon]
        wp = P.WEAPONS[p.weapon]
        t = game.weapon_t
        k = 0
        if t < wp["cool"]:
            k = min(len(frames) - 1, 1 + int(t / max(wp["cool"], 0.05) * (len(frames) - 1)))
            if p.weapon != "baton" and t > 0.07:
                k = 0
        f = frames[k]
        sway = min(1.0, game.moving_speed / 3.0)
        bx = math.sin(game.bob) * 7 * sway
        by = abs(math.cos(game.bob)) * 6 * sway
        if game.dead:
            by += min(120, game.death_t * 160)
        x = W // 2 - f.shape[1] // 2 + bx + (12 if p.weapon == "baton" else 0)
        y = H - f.shape[0] + 8 + by
        light = 1.0 + (0.35 if (t < 0.06 and p.weapon != "baton") else 0.0)
        blit_rgba(img, f, x, y, tint=light)

    def draw(self, img, game: P.Game, level_title: str, floor_label: str, drawn=()):
        p = game.player
        # flashes: hurt red, pickups gold, secrets pink
        for col, s in game.flashes:
            self.flash = (col, s, self.t)
        fl = getattr(self, "flash", None)
        if fl is not None:
            age = self.t - fl[2]
            a = fl[1] * 0.55 * max(0.0, 1 - age / 0.3)
            if a > 0:
                img[:] = img * (1 - a) + fl[0] * a
        if game.hurt_t < 0.6 or p.hp < 25:
            v = max(0.0, 0.6 - game.hurt_t) + (0.25 + 0.1 * math.sin(self.t * 6) if p.hp < 25 else 0)
            yy, xx = np.ogrid[0:H, 0:W]
            edge = np.clip((np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) - 0.55) * 1.6, 0, 1)
            img[:] = img * (1 - edge[..., None] * v * 0.8) + K["red"] * 0.5 * edge[..., None] * v * 0.8
        if not game.done:
            self.draw_weapon(img, game)
        # crosshair
        cx, cy = W // 2, H // 2
        for dx, dy in ((-4, 0), (3, 0), (0, -4), (0, 3)):
            box(img, cx + dx, cy + dy, 2 if dx else 1, 2 if dy else 1, K["cyan"], 0.7)
        # you, bottom left: Static, wearing the fight
        px, py = 6, H - 54
        shade_box(img, px, py, 50, 48, 0.65, K["faint"])
        face = self.face.frame(p.hp)
        if game.hurt_t < 0.15 and not game.dead:
            face = face * 0.7 + K["red"] * 0.3
        img[py + 3:py + 45, px + 3:px + 47] = face
        # health
        hx, hy = px + 56, H - 54
        shade_box(img, hx, hy, 92, 48, 0.65)
        text(img, F12, "HEALTH", hx + 6, hy + 3, K["dim"])
        col = K["green"] if p.hp > 50 else K["yellow"] if p.hp > 25 else K["red"]
        text(img, F24, f"{int(p.hp):3d}", hx + 4, hy + 15, col)
        bw = int(40 * max(0, p.hp) / 100)
        box(img, hx + 46, hy + 22, 40, 6, K["line"])
        box(img, hx + 46, hy + 22, bw, 6, col)
        text(img, F12, f"BACKUPS {p.lives}", hx + 46, hy + 31, K["mid"])
        # weapon and ammo, bottom right
        ax = W - 112
        shade_box(img, ax, H - 54, 106, 48, 0.65)
        wp = P.WEAPONS[p.weapon]
        text(img, F12, wp["name"], ax + 6, H - 51, K["cyan"] * 0.9)
        if wp["ammo"]:
            text(img, F24, f"{p.ammo:3d}", ax + 4, H - 39, K["text"] if p.ammo > 5 else K["red"])
            text(img, F12, "AMMO", ax + 46, H - 32, K["dim"])
        else:
            text(img, F16, "SILENT", ax + 6, H - 34, K["mid"])
        for i, key in enumerate(("key_cyan", "key_pink", "key_amber")):
            kx = ax + 80 + (i % 3) * 8
            have = key in game.player_keys
            box(img, kx, H - 30, 6, 10, KEY_COL[key] * (1.0 if have else 0.18))
            if have:
                box(img, kx, H - 30, 6, 2, K["white"], 0.6)
        owned = [w for w in P.ORDER if w in p.weapons]
        for i, w in enumerate(P.ORDER):
            c = K["cyan"] if w == p.weapon else K["mid"] * 0.8 if w in owned else K["faint"]
            text(img, F12, str(i + 1), ax + 80 + i * 6, H - 18, c, shadow=False)
        # score, top left; the floor, top right
        shade_box(img, 6, 6, 122, 20, 0.55)
        text(img, F16, f"{p.score:08d}", 12, 8, K["yellow"])
        lbl = f"{floor_label} / {level_title}"
        tw = text_width(F12, lbl)
        shade_box(img, W - tw - 18, 6, tw + 12, 18, 0.55)
        text(img, F12, lbl, W - tw - 12, 9, K["mid"])
        # messages: pickups and alarms at the top, under Kaia's box when she's talking; lessons low in the middle
        hint = [m for m in game.messages if m[1] is K["cyanSoft"]][-1:]
        rest = [m for m in game.messages if m[1] is not K["cyanSoft"]][-3:]
        y = 34 if self.radio.cur is None else 30 + self.radio.height + 6
        for msg, colr, t0, dur in rest:
            age = game.t - t0
            a = 1.0 if age < dur - 0.4 else max(0.0, (dur - age) / 0.4)
            text_center(img, F12, msg, W // 2, y, colr, a)
            y += 13
        for msg, colr, t0, dur in hint:
            age = game.t - t0
            a = min(1.0, age / 0.25) if age < dur - 0.5 else max(0.0, (dur - age) / 0.5)
            tw = text_width(F12, msg)
            box(img, W // 2 - tw // 2 - 8, H - 82, tw + 16, 18, K["bg"], 0.6 * a)
            text_center(img, F12, msg, W // 2, H - 79, K["cyan"], a)
        # Pixel says hello when she's near
        for s, dist, r in drawn:
            it = s.key
            if isinstance(it, P.Item) and it.kind == "pixel" and dist < 3.2 and game.t - game.cat_said < 1.6:
                self.draw_bubble(img, r[1], r[2])
        self.radio.draw(img, self.radio_state)
        if self.map_on:
            self.draw_map(img, game)

    def draw_bubble(self, img, sx, sy):
        s = "MRRP!"
        w = 6 * len(s) + 6
        x, y = int(sx) + 6, int(sy) - 18
        if x + w >= W or y < 2:
            return
        box(img, x - 3, y - 1, w, 14, K["text"])
        box(img, x, y + 13, 3, 3, K["text"])
        text(img, F12, s, x, y, K["bg"], shadow=False)

    def draw_map(self, img, game: P.Game):
        """Where you've been, from above: what you've seen of the floor."""
        seen = getattr(game, "seen", None)
        if seen is None:
            return
        k = max(2, min(5, int(min((W - 40) / game.w, (H - 80) / game.h))))
        mw, mh = game.w * k, game.h * k
        ox, oy = (W - mw) // 2, (H - mh) // 2 - 10
        shade_box(img, ox - 6, oy - 6, mw + 12, mh + 12, 0.8, K["cyan"] * 0.4)
        near = np.zeros_like(seen)
        near[1:] |= seen[:-1]
        near[:-1] |= seen[1:]
        near[:, 1:] |= seen[:, :-1]
        near[:, :-1] |= seen[:, 1:]
        walls = game.solid & near
        cell = np.zeros((game.h, game.w, 3), np.float32)
        cell[seen & ~game.solid] = K["line"] * 1.6
        cell[walls] = K["dim"]
        for d in game.doors:
            if seen[d.y, d.x] or near[d.y, d.x]:
                cell[d.y, d.x] = {"door": K["mid"], "cyan": K["cyan"], "pink": K["pink"], "amber": K["orange"],
                                  "gate": K["yellow"]}[d.kind]
        for (x, y) in game.lm.elevators:
            if near[y, x]:
                cell[y, x] = K["green"]
        big = np.kron(cell, np.ones((k, k, 1), np.float32))
        reg = img[oy:oy + mh, ox:ox + mw]
        m = big.sum(-1, keepdims=True) > 0
        reg[:] = np.where(m, big, reg)
        ppx, ppy = ox + game.px * k, oy + game.py * k
        box(img, ppx - 1, ppy - 1, 3, 3, K["yellow"])
        box(img, ppx + math.cos(game.a) * 4, ppy + math.sin(game.a) * 4, 2, 2, K["yellow"])
        text_center(img, F12, "TAB  CLOSE MAP", W // 2, oy + mh + 8, K["dim"])
