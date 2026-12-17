"""The screens around the game: title, options, difficulty, the floor tally, game over, initials, the end."""
from __future__ import annotations

import math

import numpy as np
import pygame

from ..gfx.core import F12, F16, F24, H, W, K, box, frame_box, shade_box, text, text_center, text_width, to565, wrap
from ..gfx.effects import Lightning, Rain, big_text, big_width, glow, skyline
from ..gfx.portrait import Animator, Portrait
from ..game import play as P
from ..game.story import DIFFICULTY_LINES, GAME_OVER
from .speech import Speech
from .hud import codec_tint

CONFIRM = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
BACK = (pygame.K_ESCAPE, pygame.K_BACKSPACE)
UP = (pygame.K_UP, pygame.K_w)
DOWN = (pygame.K_DOWN, pygame.K_s)
LEFT = (pygame.K_LEFT, pygame.K_a)
RIGHT = (pygame.K_RIGHT, pygame.K_d)

CONTROLS = [
    ("W A S D", "move and strafe"), ("MOUSE", "look"), ("LEFT CLICK / CTRL", "fire"),
    ("E / SPACE", "use: doors, levers, lifts, walls"), ("SHIFT", "run"), ("1 - 4 / WHEEL", "weapons"),
    ("ARROWS", "turn (keyboard play)"), ("TAB", "map"), ("ESC", "pause"), ("F11", "fullscreen"), ("F12", "screenshot"),
]


class Menu:
    """A column of choices. Items: dict(label, action) or a slider dict(label, key, lo, hi) or a toggle."""

    def __init__(self, items, sel=0, audio=None):
        self.items = items
        self.sel = sel
        self.audio = audio

    def _beep(self, name="menu_move"):
        if self.audio:
            self.audio.sfx(name, ui=True)

    def event(self, e, settings=None):
        if e.type != pygame.KEYDOWN:
            return None
        it = self.items[self.sel]
        if e.key in UP:
            self.sel = (self.sel - 1) % len(self.items)
            self._beep()
        elif e.key in DOWN:
            self.sel = (self.sel + 1) % len(self.items)
            self._beep()
        elif e.key in LEFT + RIGHT and "key" in it and settings is not None:
            d = 1 if e.key in RIGHT else -1
            if it.get("toggle"):
                settings[it["key"]] = not settings[it["key"]]
            else:
                settings[it["key"]] = max(it["lo"], min(it["hi"], settings[it["key"]] + d))
            self._beep()
            return ("changed", it["key"])
        elif e.key in CONFIRM:
            if "key" in it and it.get("toggle") and settings is not None:
                settings[it["key"]] = not settings[it["key"]]
                self._beep()
                return ("changed", it["key"])
            if "action" in it:
                self._beep("menu_select")
                return it["action"]
        return None

    def draw(self, img, cx, y, settings=None, font=F16, gap=20, t=0.0):
        for i, it in enumerate(self.items):
            on = i == self.sel
            label = it["label"]
            if "key" in it and settings is not None:
                v = settings[it["key"]]
                if it.get("toggle"):
                    label = f"{label}  {'ON' if v else 'OFF'}"
                elif it["hi"] - it["lo"] > 12:
                    label = f"{label}  {v:2d}"
                else:
                    label = f"{label}  " + "|" * (v - it["lo"]) + "." * (it["hi"] - v)
            col = K["cyan"] if on else K["mid"]
            if it.get("dim") and not on:
                col = K["dim"]
            text_center(img, font, label, cx, y + i * gap, col)
            if on:
                w = text_width(font, label)
                pulse = 2 + int(2 * abs(math.sin(t * 4)))
                text(img, font, ">", cx - w // 2 - 14 - pulse, y + i * gap, K["pink"])
                text(img, font, "<", cx + w // 2 + 6 + pulse, y + i * gap, K["pink"])


class Backdrop:
    """The city in the rain, the Spire in the middle: behind the title and the end."""

    def __init__(self, bank, audio=None):
        self.base, self.tip = skyline(bank.sky)
        self.rain = Rain(260, seed=5)
        self.storm = Lightning(seed=11, lo=8, hi=16)
        self.t = 0.0
        self.audio = audio

    def update(self, dt):
        self.t += dt
        self.rain.update(dt)
        if self.storm.update(dt) and self.audio:
            self.audio.sfx("thunder", ui=True)

    def draw(self, img):
        img[:] = self.base
        f = self.storm.flash
        if f > 0.01:
            img[:150] += np.array([60, 70, 110], np.float32) * f * np.linspace(1, 0, 150)[:, None, None]
        x, y = self.tip
        on = (self.t % 1.6) < 0.8
        if on:
            box(img, x - 1, y - 2, 3, 3, K["red"])
            glow(img, x, y - 1, 9, K["red"], 0.5)
        glow(img, x, 44, 30, K["purple"], 0.18 + 0.05 * math.sin(self.t * 1.3))
        self.rain.draw(img)


def logo(img, cx, y, t):
    """KAIA // ASCENT, split into its colours when the signal slips."""
    s1, s2 = "KAIA", "ASCENT"
    w1, w2 = big_width(F24, s1, 3), big_width(F24, s2, 2)
    glitch = (t % 5.3) < 0.12 or (t % 7.7) < 0.06
    off = 3 if glitch else 1
    x1 = cx - w1 // 2
    big_text(img, F24, s1, x1 - off, y, 3, K["pink"], 0.7)
    big_text(img, F24, s1, x1 + off, y, 3, K["cyan"], 0.7)
    big_text(img, F24, s1, x1, y, 3, K["white"])
    if glitch:
        k = int(t * 97) % 50
        img[y + k:y + k + 4] = np.roll(img[y + k:y + k + 4], 9, axis=1)
    x2 = cx - w2 // 2
    big_text(img, F24, s2, x2 + 1, y + 63, 2, K["pink"], 0.6)
    big_text(img, F24, s2, x2, y + 62, 2, K["cyan"])
    text_center(img, F12, "// AN OPERATION FROM KAIA //", cx, y + 110, K["dim"])


SCROLL = ("      KAIA // ASCENT  ...  NOX DYNAMICS HAS BOUGHT EVERY CHIP ON EARTH AND ITS AI WANTS A BODY  ...  "
          "CLIMB THE SPIRE, TAKE BACK THE RAM, PULL THE PLUG  ...  WALLS HIDE THINGS: LEAN ON THEM  ...  "
          "PIXEL IS ON EVERY FLOOR, IF YOU LOOK  ...  GREETINGS TO EVERYONE STILL WAITING FOR A GPU  ...  "
          "MUSIC AND CODE MADE FOR THIS TOWER AND NOWHERE ELSE  ...  STAY DRY, STATIC  ...      ")


class Scroller:
    def __init__(self, s=SCROLL, speed=52):
        self.s = s
        self.speed = speed
        self.x = 0.0

    def update(self, dt):
        self.x += self.speed * dt

    def draw(self, img, y, t):
        cw = 8
        total = len(self.s) * cw
        start = int(self.x) % total
        first = start // cw
        for i in range(W // cw + 2):
            ch = self.s[(first + i) % len(self.s)]
            if ch == " ":
                continue
            px = i * cw - (start % cw)
            py = y + int(4 * math.sin(px * 0.035 + t * 3))
            hue = (px / W + t * 0.1) % 1
            col = K["cyan"] * (1 - hue) + K["pink"] * hue
            text(img, F16, ch, px, py, col)


class Title:
    def __init__(self, app):
        self.app = app
        self.bg = Backdrop(app.bank, app.audio)
        self.scroll = Scroller()
        self.page = "main"
        self.t = 0.0
        self.build_menu()
        app.audio.play("title")

    def build_menu(self):
        items = []
        if self.app.save_data():
            sv = self.app.save_data()
            from ..game.levels import FLOORS
            items.append(dict(label=f"CONTINUE  {FLOORS[sv['floor']]['floor_label']}", action="continue"))
        items += [dict(label="NEW OPERATION", action="new"), dict(label="OPTIONS", action="options"),
                  dict(label="CONTROLS", action="controls"), dict(label="HIGH SCORES", action="scores"),
                  dict(label="QUIT", action="quit")]
        self.menu = Menu(items, audio=self.app.audio)
        self.options = options_menu(self.app)

    def event(self, e):
        if self.page == "main":
            a = self.menu.event(e)
            if a == "new":
                self.app.goto(Difficulty(self.app))
            elif a == "continue":
                self.app.continue_game()
            elif a in ("options", "controls", "scores"):
                self.page = a
            elif a == "quit":
                self.app.running = False
        elif self.page == "options":
            a = self.options.event(e, self.app.settings)
            if isinstance(a, tuple):
                self.app.apply_settings(a[1])
            elif a == "back" or (e.type == pygame.KEYDOWN and e.key in BACK):
                self.page = "main"
                self.app.save_settings()
        elif e.type == pygame.KEYDOWN and (e.key in BACK or e.key in CONFIRM):
            self.page = "main"

    def update(self, dt):
        self.t += dt
        self.bg.update(dt)
        self.scroll.update(dt)

    def draw(self):
        img = np.empty((H, W, 3), np.float32)
        self.bg.draw(img)
        if self.page == "main":
            logo(img, W // 2, 6, self.t)
            n = len(self.menu.items)
            y0 = 136 + (6 - n) * 8
            shade_box(img, W // 2 - 110, y0 - 5, 220, 17 * n + 8, 0.5)
            self.menu.draw(img, W // 2, y0, gap=17, t=self.t)
            box(img, 0, H - 28, W, 26, K["bg"], 0.55)
            self.scroll.draw(img, H - 24, self.t)
        elif self.page == "options":
            panel(img, "OPTIONS")
            self.options.draw(img, W // 2, 70, self.app.settings, t=self.t)
        elif self.page == "controls":
            draw_controls(img)
        elif self.page == "scores":
            draw_scores(img, self.app.scores())
        return to565(img)


def panel(img, title):
    shade_box(img, 40, 20, W - 80, H - 40, 0.72, K["cyan"] * 0.4)
    text_center(img, F24, title, W // 2, 28, K["cyan"])


def options_menu(app):
    return Menu([dict(label="MUSIC", key="music", lo=0, hi=10), dict(label="EFFECTS", key="sfx", lo=0, hi=10),
                 dict(label="MOUSE SPEED", key="mouse", lo=1, hi=20), dict(label="FULLSCREEN", key="fullscreen", toggle=True),
                 dict(label="SHOW FPS", key="fps", toggle=True), dict(label="KAIA VOICE", key="voice", toggle=True),
                 dict(label="BACK", action="back")], audio=app.audio)


def draw_controls(img):
    panel(img, "CONTROLS")
    for i, (k, v) in enumerate(CONTROLS):
        y = 66 + i * 15
        text(img, F12, k, W // 2 - 10 - text_width(F12, k), y, K["cyan"])
        text(img, F12, v, W // 2 + 10, y, K["text"])
    text_center(img, F12, "ESC  BACK", W // 2, H - 36, K["dim"])


def draw_scores(img, scores):
    panel(img, "HIGH SCORES")
    if not scores:
        text_center(img, F16, "NO ONE HAS CLIMBED IT YET", W // 2, 110, K["mid"])
    for i, s in enumerate(scores[:10]):
        y = 64 + i * 16
        col = K["yellow"] if i == 0 else K["text"]
        text(img, F16, f"{i + 1:2d}. {s['name']:<3}", 90, y, col)
        text(img, F16, f"{s['score']:8d}", 180, y, col)
        text(img, F12, f"{s['reached']:<9} {s['diff']}", 270, y + 3, K["dim"])
    text_center(img, F12, "ESC  BACK", W // 2, H - 36, K["dim"])


class Talker:
    """Kaia's face in a small green box and a line typed beside it: for the menus."""

    def __init__(self, w=88, h=84, seed=2, mood="neutral", audio=None):
        self.portrait = Portrait(w, h, crop=(0.2, 0.14, 0.8, 0.9))
        self.audio = audio
        self.speech = None
        self.anim = Animator(seed, mood)
        self.w, self.h = w, h
        self.line = ""
        self.t = 0.0
        self.state = self.anim.update(0.0)

    def say(self, mood, line, line_id=None, delay=0.0):
        self.anim.set_mood(mood)
        if self.speech:
            self.speech.stop()
            self.anim.hush()
        self.line = line
        self.speech = Speech(line_id, line, self.audio, rate=36.0, delay=delay)

    @property
    def shown(self):
        return self.speech.shown if self.speech else 0

    def stop(self):
        if self.speech:
            self.speech.stop()

    def update(self, dt):
        self.t += dt
        if self.speech:
            self.speech.update(dt, self.anim)
        self.state = self.anim.update(dt)

    def draw_face(self, img, x, y, tint=(60, 230, 125)):
        face = codec_tint(self.portrait.render(self.state, self.t), tint=tint)
        face[1::2] *= 0.8
        img[y:y + self.h, x:x + self.w] = face
        frame_box(img, x - 2, y - 2, self.w + 4, self.h + 4, K["green"] * 0.6)

    def draw_text(self, img, x, y, cols, color=K["text"]):
        lines = wrap(self.line, cols)
        left = self.shown
        for n, ln in enumerate(lines):
            if left <= 0:
                break
            text(img, F12, ln[:left], x, y + n * 13, color)
            left -= len(ln) + 1


class Difficulty:
    def __init__(self, app):
        self.app = app
        self.bg = Backdrop(app.bank, app.audio)
        self.t = 0.0
        self.menu = Menu([dict(label=d["name"], action=i) for i, d in enumerate(P.DIFFICULTY)], sel=1, audio=app.audio)
        self.kaia = Talker(seed=4, audio=app.audio)
        self.last = None

    def event(self, e):
        a = self.menu.event(e)
        if isinstance(a, int):
            self.app.new_game(a)
        elif e.type == pygame.KEYDOWN and e.key in BACK:
            self.app.goto(Title(self.app))

    def update(self, dt):
        self.t += dt
        self.bg.update(dt)
        if self.menu.sel != self.last:
            self.last = self.menu.sel
            lid, mood, line = DIFFICULTY_LINES[self.menu.sel]
            self.kaia.say(mood, line, lid, delay=0.25)
        self.kaia.update(dt)

    def draw(self):
        img = np.empty((H, W, 3), np.float32)
        self.bg.draw(img)
        shade_box(img, 24, 24, W - 48, H - 48, 0.75, K["cyan"] * 0.4)
        text_center(img, F24, "CHOOSE YOUR THREAT LEVEL", W // 2, 34, K["cyan"])
        self.kaia.draw_face(img, 44, 76)
        text(img, F12, "KAIA", 44, 164, K["green"])
        self.kaia.draw_text(img, 44, 180, 22, K["mid"])
        for i, d in enumerate(P.DIFFICULTY):
            on = i == self.menu.sel
            y = 78 + i * 38
            col = K["cyan"] if on else K["mid"]
            if on:
                box(img, 176, y - 4, 262, 34, K["cyan"], 0.08)
                frame_box(img, 176, y - 4, 262, 34, K["cyan"] * 0.6)
            text(img, F16, d["name"], 188, y, col)
            text(img, F12, d["blurb"], 188, y + 17, K["dim"] if not on else K["text"])
        text_center(img, F12, "ENTER  GO      ESC  BACK", W // 2, H - 40, K["dim"])
        return to565(img)


def fmt_time(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


class Tally:
    """The floor's numbers, counted up, and the bonuses they earn."""

    def __init__(self, app, game, spec, on_done):
        self.app = app
        st = game.stats
        self.spec = spec
        self.on_done = on_done
        pct = lambda a, b: 100 if b == 0 else int(round(100 * a / b))  # noqa: E731
        self.rows = [("KILLS", pct(st.kills, st.kills_total)), ("SECRETS", pct(st.secrets, st.secrets_total)),
                     ("TREASURE", pct(st.treasure, st.treasure_total))]
        par = spec.get("par", 240)
        self.time, self.par = st.time, par
        self.pixel = st.pixel
        self.bonus = []
        for name, v in self.rows:
            if v >= 100:
                self.bonus.append((f"100% {name}", 10000))
        if st.time < par:
            self.bonus.append(("UNDER PAR", int(par - st.time) * 100))
        self.t = 0.0
        self.shown = [0, 0, 0]
        self.stage = 0
        self.tick = 0.0
        self.paid = 0
        app.audio.play("tally")

    def event(self, e):
        if e.type == pygame.KEYDOWN and e.key in CONFIRM + BACK or e.type == pygame.MOUSEBUTTONDOWN:
            if self.stage < 4:
                self.finish()
            else:
                self.on_done()

    def finish(self):
        for i, (_, v) in enumerate(self.rows):
            self.shown[i] = v
        while self.paid < len(self.bonus):
            self.pay()
        self.stage = 4

    def pay(self):
        name, pts = self.bonus[self.paid]
        self.app.player.give_score(pts)
        self.paid += 1
        self.app.audio.sfx("tally_bonus", ui=True)

    def update(self, dt):
        self.t += dt
        if self.t < 0.6 or self.stage >= 4:
            return
        if self.stage < 3:
            target = self.rows[self.stage][1]
            self.tick += dt
            if self.tick > 0.018:
                self.tick = 0
                if self.shown[self.stage] < target:
                    self.shown[self.stage] = min(target, self.shown[self.stage] + 2)
                    if self.shown[self.stage] % 6 == 0:
                        self.app.audio.sfx("tally_tick", ui=True)
                else:
                    self.stage += 1
                    self.tick = -0.35
        elif self.stage == 3:
            self.tick += dt
            if self.tick > 0.5:
                self.tick = 0
                if self.paid < len(self.bonus):
                    self.pay()
                else:
                    self.stage = 4

    def draw(self):
        img = np.empty((H, W, 3), np.float32)
        img[:] = K["bg"]
        img[::16] += K["line"] * 0.5
        img[:, ::16] += K["line"] * 0.5
        shade_box(img, 60, 18, W - 120, H - 36, 0.6, K["cyan"] * 0.4)
        text_center(img, F16, f"{self.spec['floor_label']}  //  {self.spec['title']}", W // 2, 28, K["mid"])
        text_center(img, F24, "FLOOR CLEARED", W // 2, 48, K["green"])
        for i, (name, v) in enumerate(self.rows):
            y = 90 + i * 22
            text(img, F16, name, 120, y, K["text"])
            col = K["yellow"] if self.shown[i] >= 100 else K["cyan"]
            s = f"{self.shown[i]:3d}%"
            text(img, F16, s, 360 - text_width(F16, s), y, col)
        y = 90 + 3 * 22
        text(img, F16, "TIME", 120, y, K["text"])
        s = f"{fmt_time(self.time)}  PAR {fmt_time(self.par)}"
        text(img, F16, s, 360 - text_width(F16, s), y, K["cyan"] if self.time >= self.par else K["yellow"])
        y += 22
        text(img, F16, "PIXEL", 120, y, K["text"])
        text(img, F16, "FOUND" if self.pixel else "--", 360 - text_width(F16, "FOUND" if self.pixel else "--"), y,
             K["pink"] if self.pixel else K["dim"])
        for i in range(self.paid):
            name, pts = self.bonus[i]
            text_center(img, F12, f"{name}  +{pts}", W // 2, 206 + i * 12, K["yellow"])
        text_center(img, F16, f"SCORE {self.app.player.score:08d}", W // 2, H - 44 if len(self.bonus) < 3 else H - 30,
                    K["text"])
        if self.stage >= 4 and int(self.t * 2) % 2:
            text_center(img, F12, "SPACE", W // 2, H - 22, K["dim"])
        return to565(img)


class GameOver:
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.kaia = Talker(w=120, h=114, seed=6, mood="sad", audio=app.audio)
        self.kaia.say(GAME_OVER[0][1], GAME_OVER[0][2], GAME_OVER[0][0], delay=0.8)
        self.menu = Menu([dict(label="TRY THE FLOOR AGAIN", action="retry"), dict(label="QUIT TO TITLE", action="quit")],
                         audio=app.audio)
        app.audio.play("death", loop=False)

    def event(self, e):
        a = self.menu.event(e)
        if a == "retry":
            self.app.retry_floor()
        elif a == "quit":
            self.app.end_run()

    def update(self, dt):
        self.t += dt
        self.kaia.update(dt)

    def draw(self):
        img = np.zeros((H, W, 3), np.float32)
        img[:] = K["bg"] * 0.6
        text_center(img, F24, "SIGNAL LOST", W // 2, 22, K["red"])
        self.kaia.draw_face(img, 40, 70, tint=(90, 220, 120))
        self.kaia.draw_text(img, 182, 76, 44)
        text(img, F16, f"SCORE {self.app.player.score:08d}", 182, 150, K["yellow"])
        self.menu.draw(img, 300, 196, t=self.t)
        return to565(img)


class NameEntry:
    """Three letters for the board."""
    CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "

    def __init__(self, app, score, on_done):
        self.app = app
        self.score = score
        self.on_done = on_done
        self.name = list(app.settings.get("last_name", "STA")[:3].ljust(3))
        self.i = 0
        self.t = 0.0
        self.bg = Backdrop(app.bank, app.audio)

    def event(self, e):
        if e.type != pygame.KEYDOWN:
            return
        c = self.name[self.i]
        k = self.CHARS.index(c) if c in self.CHARS else 0
        if e.key in (pygame.K_UP,):
            self.name[self.i] = self.CHARS[(k + 1) % len(self.CHARS)]
        elif e.key in (pygame.K_DOWN,):
            self.name[self.i] = self.CHARS[(k - 1) % len(self.CHARS)]
        elif e.key == pygame.K_LEFT or e.key == pygame.K_BACKSPACE:
            self.i = max(0, self.i - 1)
        elif e.key == pygame.K_RIGHT:
            self.i = min(2, self.i + 1)
        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            name = "".join(self.name).strip() or "???"
            self.app.settings["last_name"] = "".join(self.name)
            self.on_done(name)
            return
        elif e.unicode and e.unicode.upper() in self.CHARS and e.unicode != " ":
            self.name[self.i] = e.unicode.upper()
            self.i = min(2, self.i + 1)
        self.app.audio.sfx("menu_move", ui=True)

    def update(self, dt):
        self.t += dt
        self.bg.update(dt)

    def draw(self):
        img = np.empty((H, W, 3), np.float32)
        self.bg.draw(img)
        shade_box(img, 90, 50, W - 180, 160, 0.75, K["cyan"] * 0.4)
        text_center(img, F24, "NEW HIGH SCORE", W // 2, 60, K["yellow"])
        text_center(img, F16, f"{self.score:08d}", W // 2, 92, K["text"])
        for i, c in enumerate(self.name):
            x = W // 2 - 42 + i * 30
            on = i == self.i
            big_text(img, F24, c, x, 120, 2, K["cyan"] if on else K["mid"])
            if on and int(self.t * 3) % 2:
                box(img, x, 172, 24, 3, K["pink"])
        text_center(img, F12, "TYPE OR ARROWS, ENTER TO SIGN", W // 2, 190, K["dim"])
        return to565(img)


class Credits:
    """The end: the numbers of the whole climb, then who and what made it."""

    def __init__(self, app, summary, on_done):
        self.app = app
        self.bg = Backdrop(app.bank, app.audio)
        self.t = 0.0
        self.on_done = on_done
        self.lines = [("KAIA // ASCENT", F24, K["cyan"]), ("", F12, None), ("THE SPIRE IS DARK", F16, K["green"]),
                      ("", F12, None)]
        for k, v in summary:
            self.lines.append((f"{k:<14}{v:>14}", F16, K["text"]))
        self.lines += [("", F12, None), ("", F12, None),
                       ("STARRING", F12, K["dim"]), ("KAIA", F16, K["pink"]), ("", F12, None),
                       ("AND", F12, K["dim"]), ("STATIC", F16, K["text"]), ("", F12, None),
                       ("WITH", F12, K["dim"]), ("PIXEL THE CAT", F16, K["text"]), ("", F12, None), ("", F12, None),
                       ("A GAME OF THE KAIA DESKTOP", F12, K["dim"]),
                       ("PROGRAMMED, DRAWN AND SCORED", F12, K["dim"]), ("IN PYTHON AND NUMPY", F12, K["dim"]),
                       ("EVERY TEXTURE, SPRITE AND NOTE", F12, K["dim"]), ("MADE FROM CODE", F12, K["dim"]),
                       ("", F12, None), ("TYPE: TERMINUS (OFL)", F12, K["dim"]), ("", F12, None), ("", F12, None),
                       ("NO GPUS WERE HARMED", F12, K["mid"]), ("", F12, None), ("", F12, None),
                       ("THANK YOU FOR CLIMBING", F16, K["cyan"])]
        self.speed = 22
        app.audio.play("ending", loop=False)

    def event(self, e):
        if e.type == pygame.KEYDOWN and e.key in CONFIRM + BACK:
            if self.t > 2.0:
                self.on_done()

    def update(self, dt):
        self.t += dt
        self.bg.update(dt)
        if self.t * self.speed > H + len(self.lines) * 18 + 40:
            self.on_done()

    def draw(self):
        img = np.empty((H, W, 3), np.float32)
        self.bg.draw(img)
        box(img, 0, 0, W, H, K["bg"], 0.55)
        y0 = H - self.t * self.speed
        for i, (s, f, c) in enumerate(self.lines):
            y = int(y0 + i * 18)
            if -20 < y < H and s:
                a = min(1.0, (y + 20) / 50, (H - y) / 50)
                text_center(img, f, s, W // 2, y, c, max(0.0, a))
        return to565(img)


class Loading:
    """First run: the score is rendered once and kept."""

    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.done_n, self.total, self.last = 0, 1, ""
        self.finished = False
        self.error = None
        import threading

        def work():
            from ..audio import build
            try:
                build.build(self.progress)
            except Exception as ex:  # noqa: BLE001
                self.error = ex
            self.finished = True
        self.total = max(1, len(__import__("kaia_ascent.audio.build", fromlist=["x"]).missing()))
        threading.Thread(target=work, daemon=True).start()

    def progress(self, d, t, name):
        self.done_n, self.total, self.last = d, t, name

    def event(self, e):
        pass

    def update(self, dt):
        self.t += dt
        if self.finished:
            self.app.after_loading()

    def draw(self):
        img = np.zeros((H, W, 3), np.float32)
        img[:] = K["bg"]
        text_center(img, F16, "KAIA // ASCENT", W // 2, 90, K["cyan"])
        text_center(img, F12, "COMPOSING THE SOUNDTRACK (FIRST RUN ONLY)", W // 2, 118, K["mid"])
        frac = self.done_n / self.total
        frame_box(img, 140, 140, 200, 10, K["faint"])
        box(img, 142, 142, int(196 * frac), 6, K["cyan"])
        dots = "." * (int(self.t * 3) % 4)
        text_center(img, F12, f"{self.done_n}/{self.total} {self.last}{dots}", W // 2, 158, K["dim"])
        if self.error:
            text_center(img, F12, f"audio failed: {self.error}"[:70], W // 2, 180, K["red"])
        return to565(img)
