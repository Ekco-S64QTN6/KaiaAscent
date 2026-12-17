"""The game's loop and the run of a climb: title, briefing, floor, tally, the next floor, the roof, the end."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pygame

from .audio import build
from .audio.player import Audio
from .gfx.bank import TextureBank
from .gfx.core import ASSETS, F12, H, W, K, box, frame_box, text, to565
from .gfx.effects import Lightning, Rain
from .gfx.sprites import SpriteBank
from .game import play as P
from .game import story
from .game.levels import FLOORS
from .ui import menus as M
from .ui.codec import CH, CW, Codec
from .ui import speech
from .ui.hud import Hud
from .world.raycast import Renderer

if sys.platform == "win32":
    DATA = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "KaiaAscent"
else:
    DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "kaia-ascent"
SHOTS = Path.home() / "Pictures" / "KaiaAscent"
PIXEL_FLOORS = sum(1 for f in FLOORS if not f.get("intro"))
RIDE = 2.8                 # seconds in the lift between floors


def smooth01(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


DEFAULTS = dict(music=7, sfx=8, mouse=8, fullscreen=True, fps=False, voice=True, last_name="STA")


def _load(name, default):
    try:
        return json.loads((DATA / name).read_text())
    except (OSError, ValueError):
        return default


def _store(name, value):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / f"{name}.part"
    tmp.write_text(json.dumps(value, indent=1))
    tmp.replace(DATA / name)


class CodecScene:
    big = True

    def __init__(self, app, lines, card, then, music="codec"):
        self.app = app
        self.codec = Codec(lines, card, app.audio)
        self.then = then
        self.fast = False
        if music:
            app.audio.play(music)

    def event(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in M.CONFIRM:
                self.codec.next()
            elif e.key == pygame.K_ESCAPE:
                self.codec.close()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.codec.next()

    def update(self, dt):
        keys = pygame.key.get_pressed()
        self.codec.update(dt, fast=keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL])
        if self.codec.done:
            self.then()

    def draw(self):
        return self.codec.draw()


class PlayScene:
    """A floor, live."""

    def __init__(self, app, index):
        self.app = app
        self.index = index
        self.spec = FLOORS[index]
        self.game = P.Game(self.spec, app.bank, app.sprites, app.player, app.difficulty)
        self.r = Renderer(app.bank)
        self.r.fog_color = np.array(self.spec.get("fog", (4, 6, 12)), np.float32)
        self.r.fog_density = self.spec.get("fog_density", 0.18)
        if self.spec.get("sky"):
            self.r.sky = app.bank.sky
        self.rain = Rain(300, seed=index) if self.spec.get("rain") else None
        self.storm = Lightning(seed=index + 20) if self.spec.get("rain") else None
        self.hud = app.hud
        self.hud.map_on = False
        self.hud.last_hp = app.player.hp
        self.hud.last_score = app.player.score
        self.paused = False
        self.pause_page = "main"
        self.pause_menu = M.Menu([dict(label="RESUME", action="resume"), dict(label="OPTIONS", action="options"),
                                  dict(label="CONTROLS", action="controls"), dict(label="QUIT TO TITLE", action="quit")],
                                 audio=app.audio)
        self.options = M.options_menu(app)
        self.use = False
        self.weapon = None
        self.turn_px = 0.0
        self.end_t = 0.0
        self.frame_img = None
        self.boss_music = False
        self.fps = 0.0
        app.audio.play(self.spec.get("music", "floor_a"))
        app.grab(True)
        self.title = self.spec["title"]
        self.arrive_t = 0.0
        tex = app.bank.walls[app.bank["elevator"]]
        rows = (np.arange(H) * 128 // H).clip(0, 127)
        cols = (np.arange(W) * 128 // (W // 2)) % 128
        self.door_img = tex[rows[:, None], cols[None, :]] * 0.9
        self.hud.radio.queue.clear()
        self.hud.radio.cur = None

    # ── input ────────────────────────────────────────────────────────

    def event(self, e):
        if self.paused:
            self.pause_event(e)
            return
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_ESCAPE, pygame.K_p):
                self.set_paused(True)
            elif e.key in (pygame.K_e, pygame.K_SPACE):
                self.use = True
            elif pygame.K_1 <= e.key <= pygame.K_4:
                self.weapon = e.key - pygame.K_0
            elif e.key == pygame.K_TAB:
                self.hud.map_on = not self.hud.map_on
        elif e.type == pygame.MOUSEMOTION:
            self.turn_px += e.rel[0]
        elif e.type == pygame.MOUSEWHEEL:
            self.cycle(-1 if e.y > 0 else 1)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            self.use = True
        elif e.type == pygame.WINDOWFOCUSLOST:
            self.set_paused(True)

    def cycle(self, d):
        p = self.app.player
        owned = [w for w in P.ORDER if w in p.weapons and (not P.WEAPONS[w]["ammo"] or p.ammo > 0)]
        if not owned:
            return
        i = owned.index(p.weapon) if p.weapon in owned else 0
        self.weapon = P.WEAPONS[owned[(i + d) % len(owned)]]["slot"]

    def set_paused(self, on):
        self.paused = on
        self.pause_page = "main"
        self.app.grab(not on)
        self.app.audio.duck(0.45 if on else 1.0)
        self.app.audio.pause_voice(on)

    def pause_event(self, e):
        if self.pause_page == "main":
            a = self.pause_menu.event(e)
            if a == "resume" or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                self.set_paused(False)
            elif a in ("options", "controls"):
                self.pause_page = a
            elif a == "quit":
                self.app.save_settings()
                self.app.end_run(quit_mid=True)
        elif self.pause_page == "options":
            a = self.options.event(e, self.app.settings)
            if isinstance(a, tuple):
                self.app.apply_settings(a[1])
            elif a == "back" or (e.type == pygame.KEYDOWN and e.key in M.BACK):
                self.pause_page = "main"
                self.app.save_settings()
        elif e.type == pygame.KEYDOWN and (e.key in M.BACK or e.key in M.CONFIRM):
            self.pause_page = "main"

    def gather(self, dt):
        keys = pygame.key.get_pressed()
        mods = pygame.key.get_mods()
        fw = (keys[pygame.K_w] or keys[pygame.K_UP]) - (keys[pygame.K_s] or keys[pygame.K_DOWN])
        st = keys[pygame.K_d] - keys[pygame.K_a]
        turn_keys = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        if mods & pygame.KMOD_ALT:
            st += turn_keys
            turn_keys = 0
        sens = 0.0026 * self.app.settings["mouse"] / 8
        turn = self.turn_px * sens + turn_keys * 2.7 * dt
        self.turn_px = 0.0
        fire = pygame.mouse.get_pressed()[0] or keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]
        inp = dict(forward=float(fw), strafe=float(st), turn=turn, run=bool(mods & pygame.KMOD_SHIFT),
                   fire=bool(fire), use=self.use, weapon=self.weapon)
        self.use = False
        self.weapon = None
        return inp

    # ── the frame ────────────────────────────────────────────────────

    def update(self, dt, inp=None):
        if self.paused:
            return
        g = self.game
        self.fps = 0.9 * self.fps + 0.1 / max(dt, 1e-3)
        if inp is None:
            inp = self.gather(dt)
        g.update(dt, inp)
        for name, x, y in g.sounds:
            self.app.audio.sfx(name, x, y, (g.px, g.py, g.a))
        self.hud.update(g, dt)
        if self.rain:
            self.rain.update(dt, inp.get("turn", 0.0) if not g.dead else 0.0)
        if self.storm and self.storm.update(dt):
            self.app.audio.sfx("thunder")
        if not self.boss_music and any(e.kind in P.BOSSES and e.alerted and e.state not in ("dying", "dead")
                                       for e in g.enemies):
            self.boss_music = True
            self.app.audio.play(self.spec.get("boss_music", "boss"), fade_ms=400)
        if self.boss_music and not g.won and self.spec.get("boss") != "hegemon" and not any(
                e.kind in P.BOSSES and e.state not in ("dying", "dead") for e in g.enemies):
            self.boss_music = False
            self.app.audio.play(self.spec.get("music", "floor_a"))
        if g.dead and g.death_t > 2.8:
            self.app.died(self)
        elif g.done:
            self.end_t += dt
            if self.end_t == dt:
                if g.won:
                    self.app.audio.stop(2500)
            if self.end_t > (4.0 if g.won else RIDE):
                self.app.grab(False)
                self.app.floor_done(self)
        self.arrive_t += dt

    def draw(self):
        g = self.game
        if self.paused and self.frame_img is not None:
            img = self.frame_img.astype(np.float32) * 0.35
            self.draw_pause(img)
            return to565(img)
        if self.storm:
            self.r.flash = self.storm.flash
        img = self.r.render(g.view(), g.px, g.py, g.a, g.sprites(), g.frame)
        if g.frame % 2 == 0:
            rdx, rdy = self.r.cam.rays(g.a)
            g.mark_seen(rdx, rdy, self.r.zbuf)
        if self.rain:
            self.rain.draw(img, 0.9)
        # the lift: doors part as you arrive, close as you leave
        shut = 0.0
        if self.arrive_t < 1.0:
            shut = 1.0 - smooth01((self.arrive_t - 0.25) / 0.75)
        if g.done and not g.won:
            shut = max(shut, smooth01(self.end_t / 0.8))
        if shut > 0:
            self.draw_doors(img, shut)
        self.hud.draw(img, g, self.title, self.spec["floor_label"], getattr(self.r, "drawn", ()))
        if g.done and not g.won:
            self.draw_floor_display(img, self.end_t)
        if g.dead:
            k = min(1.0, g.death_t / 1.6)
            img = img * (1 - k * 0.6) + K["red"] * 0.35 * k
            img *= max(0.0, 1 - max(0.0, g.death_t - 1.6) / 1.2)
        if g.done and g.won:
            fade = self.end_t / 4.0
            img = img * (1 - 0.6 * fade) + K["white"] * 0.6 * max(0.0, 1 - abs(self.end_t - 0.4) * 2) * 0.6
            img = img * max(0.0, 1 - fade)
        elif g.done:
            img = img * max(0.0, min(1.0, (RIDE - self.end_t) / 0.35))
        if self.app.settings.get("fps"):
            text(img, F12, f"{self.fps:4.0f} FPS", W - 60, 28, K["green"])
        out = to565(img)
        self.frame_img = out
        return out

    def draw_doors(self, img, shut):
        """The lift's two doors, closed by `shut` (0 open, 1 closed), over the view."""
        half = W // 2
        w = int(round(half * shut))
        if w <= 0:
            return
        img[:, :w] = self.door_img[:, half - w:half]
        img[:, W - w:] = self.door_img[:, half:half + w]
        if shut > 0.98:
            img[:, half - 1:half + 1] *= 0.35

    def draw_floor_display(self, img, t):
        """The indicator over the doors: where you were, counting up to where you're going."""
        nxt = FLOORS[self.index + 1]["floor_label"] if self.index + 1 < len(FLOORS) else ""
        cur = self.spec["floor_label"]
        a, b = re.search(r"\d+", cur), re.search(r"\d+", nxt)
        k = smooth01((t - 0.9) / (RIDE - 1.5))
        if a and b:
            n0, n1 = int(a.group()), int(b.group())
            label = f"{int(round(n0 + (n1 - n0) * k)):02d}"
        else:
            label = (cur if k < 0.5 else nxt).replace("FLOOR ", "")
        bw = max(70, M.text_width(M.F24, label) + 40)
        x, y = W // 2 - bw // 2, 26 if self.hud.radio.cur is None else 30 + self.hud.radio.height + 8
        box(img, x, y, bw, 34, K["bg"] * 0.6)
        frame_box(img, x, y, bw, 34, K["faint"])
        if t > 0.9:
            up = int(t * 3) % 2 == 0 or k >= 1
            col = K["orange"]
            if up:
                for i in range(6):
                    box(img, x + 10 + 5 - i, y + 10 + i, 2 * i + 1, 1, col)
            M.text(img, M.F24, label, x + 28, y + 5, col)

    def draw_pause(self, img):
        if self.pause_page == "main":
            M.shade_box(img, W // 2 - 90, 60, 180, 140, 0.6, K["cyan"] * 0.4)
            M.text_center(img, M.F24, "PAUSED", W // 2, 70, K["cyan"])
            self.pause_menu.draw(img, W // 2, 112, t=time.time())
            st = self.game.stats
            M.text_center(img, F12, f"KILLS {st.kills}/{st.kills_total}  SECRETS {st.secrets}/{st.secrets_total}  "
                                    f"TREASURE {st.treasure}/{st.treasure_total}", W // 2, 210, K["dim"])
        elif self.pause_page == "options":
            M.panel(img, "OPTIONS")
            self.options.draw(img, W // 2, 70, self.app.settings, t=time.time())
        else:
            M.draw_controls(img)


class App:
    def __init__(self, headless=False):
        self.settings = {**DEFAULTS, **_load("settings.json", {})}
        speech.ENABLED = self.settings["voice"]
        os.environ.setdefault("SDL_VIDEO_X11_WMCLASS", "kaia-ascent")      # so the desktop finds its icon
        os.environ.setdefault("SDL_VIDEO_WAYLAND_WMCLASS", "kaia-ascent")
        pygame.mixer.pre_init(44100, -16, 2, 1024)
        pygame.init()
        pygame.display.set_caption("KAIA // ASCENT")
        try:
            pygame.display.set_icon(pygame.image.load(str(ASSETS / "icon" / "kaia-ascent-64.png")))
        except (pygame.error, FileNotFoundError):
            pass
        flags = pygame.SCALED
        if self.settings["fullscreen"] and not headless:
            flags |= pygame.FULLSCREEN
        try:
            self.screen = pygame.display.set_mode((CW, CH), flags, vsync=1)
        except pygame.error:
            self.screen = pygame.display.set_mode((CW, CH), flags)
        self.small = pygame.Surface((W, H))
        self.big = pygame.Surface((CW, CH))
        self.clock = pygame.time.Clock()
        self.bank = TextureBank()
        self.sprites = SpriteBank()
        self.audio = Audio(self.settings["music"] / 10, self.settings["sfx"] / 10)
        self.hud = Hud(self.sprites, self.audio)
        self.player = P.Player()
        self.difficulty = 1
        self.floor = 0
        self.snapshot = None
        self.pixels = set()
        self.run_time = 0.0
        self.run_kills = 0
        self.run_secrets = 0
        self.running = True
        self.scene = None
        self.last_frame = None
        if build.missing():
            self.goto(M.Loading(self))
        else:
            self.goto(M.Title(self))

    def after_loading(self):
        self.audio = Audio(self.settings["music"] / 10, self.settings["sfx"] / 10)
        self.hud.radio.audio = self.audio
        self.goto(M.Title(self))

    # ── plumbing ─────────────────────────────────────────────────────

    def goto(self, scene):
        self.audio.duck(1.0)            # out of the pause menu's hush
        self.audio.hush()               # and whatever Kaia was saying belongs to the last scene
        self.scene = scene
        if not isinstance(scene, PlayScene):
            self.grab(False)

    def grab(self, on):
        pygame.event.set_grab(on)
        pygame.mouse.set_visible(not on)
        if hasattr(pygame.mouse, "set_relative_mode"):
            try:
                pygame.mouse.set_relative_mode(on)
            except pygame.error:
                pass
        pygame.mouse.get_rel()

    def apply_settings(self, key):
        s = self.settings
        if key in ("music", "sfx"):
            self.audio.set_levels(s["music"] / 10, s["sfx"] / 10)
            if key == "sfx":
                self.audio.sfx("ammo", ui=True)
        elif key == "fullscreen":
            pygame.display.toggle_fullscreen()
        elif key == "voice":
            speech.ENABLED = s["voice"]
            if not s["voice"]:
                self.audio.hush()

    def save_settings(self):
        _store("settings.json", self.settings)

    def save_data(self):
        return _load("save.json", None)

    def scores(self):
        return _load("scores.json", [])

    def present(self, arr):
        if arr.shape[0] == CH:
            pygame.surfarray.blit_array(self.big, arr.swapaxes(0, 1))
            self.screen.blit(self.big, (0, 0))
        else:
            pygame.surfarray.blit_array(self.small, arr.swapaxes(0, 1))
            pygame.transform.scale(self.small, (CW, CH), self.screen)
        pygame.display.flip()
        self.last_frame = arr

    def screenshot(self):
        if self.last_frame is None:
            return
        from PIL import Image
        SHOTS.mkdir(parents=True, exist_ok=True)
        im = Image.fromarray(self.last_frame)
        im = im.resize((1920, 1080), Image.NEAREST)
        im.save(SHOTS / f"kaia-ascent-{time.strftime('%Y%m%d-%H%M%S')}.png")
        self.audio.sfx("menu_select", ui=True)

    def run(self):
        while self.running:
            dt = self.clock.tick(144) / 1000.0
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    self.settings["fullscreen"] = not self.settings["fullscreen"]
                    self.apply_settings("fullscreen")
                    self.save_settings()
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F12:
                    self.screenshot()
                else:
                    self.scene.event(e)
            self.scene.update(min(dt, 0.05))
            self.audio.tick(dt)
            self.present(self.scene.draw())
        self.save_settings()
        pygame.quit()

    # ── the run ──────────────────────────────────────────────────────

    def card(self, i):
        f = FLOORS[i]
        return dict(label=f["floor_label"], title=f["title"], objective=f.get("objective"))

    def new_game(self, difficulty):
        self.difficulty = difficulty
        self.player = P.Player()
        self.pixels = set()
        self.run_time = 0.0
        self.run_kills = self.run_secrets = 0
        self.hud = Hud(self.sprites, self.audio)
        lines = story.PROLOGUE + story.BRIEF[FLOORS[0]["id"]]
        self.goto(CodecScene(self, lines, self.card(0), lambda: self.start_floor(0)))

    def continue_game(self):
        sv = self.save_data()
        if not sv:
            return
        self.difficulty = sv["difficulty"]
        self.player = P.Player()
        self.restore(sv["player"])
        self.pixels = set(sv.get("pixels", []))
        self.run_time = sv.get("time", 0.0)
        self.run_kills = sv.get("kills", 0)
        self.run_secrets = sv.get("secrets", 0)
        self.hud = Hud(self.sprites, self.audio)
        i = sv["floor"]
        self.goto(CodecScene(self, story.BRIEF[FLOORS[i]["id"]], self.card(i), lambda: self.start_floor(i)))

    def snap(self):
        p = self.player
        return dict(score=p.score, lives=p.lives, ammo=p.ammo, weapons=sorted(p.weapons), weapon=p.weapon,
                    next_life=p.next_life)

    def restore(self, s, lives=None):
        p = self.player
        p.score = s["score"]
        p.lives = s["lives"] if lives is None else lives
        p.ammo = max(8, s["ammo"])
        p.weapons = set(s["weapons"])
        p.weapon = s["weapon"] if s["weapon"] != "baton" else "pistol"
        p.next_life = s["next_life"]
        p.hp = 100

    def start_floor(self, i):
        self.floor = i
        self.player.hp = max(self.player.hp, 1)
        self.snapshot = self.snap()
        _store("save.json", dict(floor=i, difficulty=self.difficulty, player=self.snapshot,
                                 pixels=sorted(self.pixels), time=self.run_time, kills=self.run_kills,
                                 secrets=self.run_secrets))
        self.goto(PlayScene(self, i))

    def died(self, scene):
        p = self.player
        if p.lives > 0:
            self.restore(self.snapshot, lives=p.lives - 1)
            self.snapshot = self.snap()
            nxt = PlayScene(self, self.floor)
            self.goto(nxt)
            lid, mood, line = story.DEATH[0]
            self.hud.radio.queue.append((lid, mood, line))
        else:
            self.goto(M.GameOver(self))

    def retry_floor(self):
        self.restore(self.snapshot, lives=3)
        self.player.score = 0
        self.player.next_life = P.EXTRA_LIFE
        self.goto(CodecScene(self, story.BRIEF[FLOORS[self.floor]["id"]][-1:], self.card(self.floor),
                             lambda: self.start_floor(self.floor)))

    def floor_done(self, scene: PlayScene):
        g = scene.game
        self.run_time += g.stats.time
        self.run_kills += g.stats.kills
        self.run_secrets += g.stats.secrets
        if g.stats.pixel:
            self.pixels.add(scene.spec["id"])
        i = scene.index
        if scene.spec.get("intro"):
            nxt = i + 1
            self.goto(CodecScene(self, story.BRIEF[FLOORS[nxt]["id"]], self.card(nxt), lambda: self.start_floor(nxt)))
            return
        if g.won or i == len(FLOORS) - 1:
            self.player.give_score(self.player.lives * 5000)
            lines = list(story.ENDING)
            if len(self.pixels) == PIXEL_FLOORS:
                lines.insert(3, story.ENDING_ALL_PIXELS)
            self.goto(CodecScene(self, lines, None, self.credits, music=None))
            self.audio.play("ending", loop=False)
            try:
                (DATA / "save.json").unlink()
            except OSError:
                pass
            return
        nxt = i + 1

        def after_tally():
            lines = story.DEBRIEF.get(scene.spec["id"], []) + story.BRIEF[FLOORS[nxt]["id"]]
            self.goto(CodecScene(self, lines, self.card(nxt), lambda: self.start_floor(nxt)))
        self.goto(M.Tally(self, g, scene.spec, after_tally))

    def credits(self):
        p = self.player
        summary = [("SCORE", f"{p.score}"), ("THREAT LEVEL", P.DIFFICULTY[self.difficulty]["name"]),
                   ("TIME", M.fmt_time(self.run_time)), ("KILLS", f"{self.run_kills}"),
                   ("SECRETS", f"{self.run_secrets}"), ("PIXEL", f"{len(self.pixels)}/{PIXEL_FLOORS}")]
        self.goto(M.Credits(self, summary, lambda: self.end_run(reached="THE TOP")))

    def end_run(self, quit_mid=False, reached=None):
        p = self.player
        reached = reached or FLOORS[self.floor]["floor_label"]
        scores = self.scores()
        if p.score > 0 and (len(scores) < 10 or p.score > min(s["score"] for s in scores)):
            def sign(name):
                scores.append(dict(name=name, score=p.score, reached=reached,
                                   diff=P.DIFFICULTY[self.difficulty]["name"], date=str(date.today())))
                scores.sort(key=lambda s: -s["score"])
                _store("scores.json", scores[:10])
                self.save_settings()
                self.player = P.Player()
                self.goto(M.Title(self))
            self.goto(M.NameEntry(self, p.score, sign))
            self.audio.play("title")
        else:
            self.player = P.Player()
            self.goto(M.Title(self))


def selftest(out: Path):
    """Play a little without a window: the title, a new game, the briefing, the service level, a fight in the
    Atrium. Saves the last frame to `out` and writes `out`.txt; a frozen build is checked with it."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    app = App(headless=True)

    def key(k):
        app.scene.event(pygame.event.Event(pygame.KEYDOWN, key=k, unicode="", mod=0))

    def frames(n, inp=None):
        for i in range(n):
            if inp is None:
                app.scene.update(1 / 60)
            else:
                app.scene.update(1 / 60, inp(i))
            app.present(app.scene.draw())

    frames(60)
    key(pygame.K_RETURN)                         # NEW OPERATION
    frames(30)
    key(pygame.K_RETURN)                         # the first threat level
    frames(30)
    key(pygame.K_ESCAPE)                         # skip the briefing
    frames(40)
    assert isinstance(app.scene, PlayScene), type(app.scene).__name__
    walk = lambda i: dict(forward=1.0, strafe=0.0, turn=0.0, run=False, fire=False, use=False, weapon=None)
    frames(120, walk)
    app.start_floor(1)                           # the Atrium
    fight = lambda i: dict(forward=0.0, strafe=0.0, turn=0.02, run=False, fire=i % 20 == 0, use=False, weapon=None)
    frames(240, fight)
    out.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(app.screen, str(out))
    g = app.scene.game
    out.with_suffix(".txt").write_text(f"selftest ok: floor {g.spec['id']}, hp {app.player.hp}, "
                                       f"ammo {app.player.ammo}, data {DATA}, audio {build.cache_dir()}\n")
    pygame.quit()


def main():
    import argparse
    ap = argparse.ArgumentParser(prog="kaia-ascent", description="KAIA // ASCENT")
    ap.add_argument("--selftest", metavar="PNG", type=Path,
                    help="play a little without a window, save the last frame to PNG, and quit")
    a = ap.parse_args()
    if a.selftest:
        selftest(a.selftest)
        return
    App().run()
