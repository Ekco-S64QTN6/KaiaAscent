"""A floor in play: you, NOX's people and machines, the doors, the secrets, the score.

Everything here is simulation: no pygame, no sound. What should be heard goes on `sounds`,
what Kaia should say on `radio`, what should be shown on `messages`; the app plays them.
"""
from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from ..gfx.core import K, angle_wrap
from ..world.raycast import Sprite, View, cast
from . import level as L

DIFFICULTY = [
    dict(name="SCRIPT KIDDIE", blurb="you've seen a terminal before", dmg=0.45, keep=0.6, acc=0.75, react=1.5,
         speed=0.85, mood="happy"),
    dict(name="OPERATOR", blurb="you know which end of a gun is which", dmg=0.75, keep=0.8, acc=0.9, react=1.2,
         speed=0.95, mood="confident"),
    dict(name="BLACK HAT", blurb="the tower as NOX built it", dmg=1.0, keep=1.0, acc=1.0, react=1.0, speed=1.0,
         mood="frustrated"),
    dict(name="ZERO DAY", blurb="no patch, no backup, no mercy", dmg=1.45, keep=1.0, acc=1.12, react=0.7,
         speed=1.15, mood="angry"),
]

ENEMY = {
    "guard": dict(hp=25, speed=1.5, run=2.7, hit_w=0.42, size=(1.0, 1.0), z=0.0, attack="shot", shots=1,
                  dmg=(4, 13), cool=1.4, range=13, points=100, drop="ammo", pain=0.75, sight=15, name="guard"),
    "enforcer": dict(hp=60, speed=1.4, run=2.5, hit_w=0.48, size=(1.0, 1.0), z=0.0, attack="shot", shots=3,
                     dmg=(3, 9), cool=1.7, range=13, points=400, drop="ammo", pain=0.4, sight=15, name="enforcer"),
    "hound": dict(hp=30, speed=2.2, run=4.6, hit_w=0.5, size=(0.72, 0.6), z=0.0, attack="bite", shots=1,
                  dmg=(5, 11), cool=0.75, range=1.0, points=200, drop=None, pain=0.5, sight=13, name="hound"),
    "drone": dict(hp=40, speed=1.6, run=2.6, hit_w=0.5, size=(0.6, 0.5), z=0.42, attack="bolt", shots=1,
                  dmg=(8, 16), cool=2.0, range=14, points=300, drop=None, pain=0.6, sight=16, name="drone"),
    "warden": dict(hp=950, speed=1.3, run=2.1, hit_w=0.8, size=(1.15, 1.38), z=0.0, attack="volley", shots=6,
                   dmg=(6, 13), cool=0.8, range=16, points=5000, drop="key", pain=0.06, sight=20, name="Warden"),
    "hegemon": dict(hp=1500, speed=1.1, run=1.6, hit_w=1.2, size=(2.1, 2.1), z=0.0, attack="hegemon", shots=6,
                    dmg=(3, 8), cool=1.1, range=20, points=20000, drop=None, pain=0.04, sight=30, name="HEGEMON"),
}
BOSSES = {"warden", "hegemon"}

WEAPONS = {
    "baton": dict(slot=1, cool=0.42, dmg=(14, 30), ammo=0, auto=True, spread=0.0, range=1.25, frames=3, name="SHOCK BATON"),
    "pistol": dict(slot=2, cool=0.34, dmg=(12, 24), ammo=1, auto=False, spread=0.012, range=40, frames=2, name="P-9 SIDEARM"),
    "smg": dict(slot=3, cool=0.105, dmg=(9, 18), ammo=1, auto=True, spread=0.03, range=40, frames=3, name="K-11 SMG"),
    "coilgun": dict(slot=4, cool=0.075, dmg=(13, 26), ammo=1, auto=True, spread=0.022, range=40, frames=3, name="COILGUN"),
}
ORDER = ["baton", "pistol", "smg", "coilgun"]

ITEM_SIZE = 0.4
TREASURE_POINTS = {"ram": 100, "cpu": 250, "gpu": 500, "core": 1000}
TREASURE_NAME = {"ram": "RAM STICK", "cpu": "CPU", "gpu": "GPU", "core": "AI CORE"}
DECOR_SIZE = {"lamp": (0.4, 0.4, 0.62), "plant": (0.5, 0.75, 0), "desk": (0.8, 0.67, 0), "crate": (0.62, 0.62, 0),
              "tank": (0.5, 0.75, 0), "vending": (0.6, 0.96, 0), "dish": (0.8, 0.8, 0), "bust": (0.45, 0.8, 0)}
EXTRA_LIFE = 40000
PLAYER_R = 0.24


@dataclass
class Enemy:
    id: int
    kind: str
    x: float
    y: float
    hp: float
    facing: float
    state: str = "idle"        # idle, patrol, notice, chase, aim, fire, pain, dying, dead
    t: float = 0.0
    cool: float = 0.0
    walk: float = 0.0
    alerted: bool = False
    patrol: tuple | None = None
    goal: tuple | None = None
    shots_left: int = 0
    look_t: float = 0.0
    seen_player: bool = False
    phase: int = 0             # the boss's stage
    spec: dict = field(default_factory=dict)


@dataclass
class Item:
    kind: str
    x: float
    y: float
    taken: bool = False
    dropped: bool = False


@dataclass
class Projectile:
    kind: str                  # bolt, amber, rocket
    x: float
    y: float
    dx: float
    dy: float
    dmg: float
    z: float = 0.45
    life: float = 6.0


@dataclass
class Effect:
    kind: str
    x: float
    y: float
    z: float = 0.2
    t: float = 0.0
    dur: float = 0.45
    size: float = 0.9


@dataclass
class Pylon:
    x: float
    y: float
    hp: float = 140
    alive: bool = True


@dataclass
class Stats:
    kills: int = 0
    kills_total: int = 0
    secrets: int = 0
    secrets_total: int = 0
    treasure: int = 0
    treasure_total: int = 0
    pixel: bool = False
    time: float = 0.0


class Player:
    def __init__(self):
        self.hp = 100
        self.lives = 3
        self.score = 0
        self.next_life = EXTRA_LIFE
        self.reset_loadout()

    def reset_loadout(self):
        self.ammo = 8
        self.weapons = {"baton", "pistol"}
        self.weapon = "pistol"

    def give_score(self, n, game=None):
        self.score += n
        while self.score >= self.next_life:
            self.next_life += EXTRA_LIFE
            self.lives += 1
            if game:
                game.say("EXTRA LIFE", K["green"])
                game.sound("oneup")


class Game:
    def __init__(self, spec, bank, sprites, player: Player, difficulty=1, seed=None):
        self.spec = spec
        self.bank = bank
        self.spr = sprites
        self.player = player
        self.diff = DIFFICULTY[difficulty]
        self.difficulty = difficulty
        self.rng = random.Random(seed)
        lm = L.parse(spec, bank)
        self.lm = lm
        self.w, self.h = lm.w, lm.h
        self.walls = lm.walls.copy()
        self.solid = lm.solid.copy()
        self.block = np.zeros_like(self.solid)          # furniture and masts
        self.doors = [L.Door(d.x, d.y, d.kind, d.vert) for d in lm.doors]
        self.doorid = np.full((self.h, self.w), -1, np.int16)
        for i, d in enumerate(self.doors):
            self.doorid[d.y, d.x] = i
        self.pushwalls = {(p.x, p.y): L.Pushwall(p.x, p.y, p.look) for p in lm.pushwalls}
        self.moving = []           # [x, y, dx, dy, progress, cells_left, tex]
        self._keys: set = set()    # keycards belong to the floor they were found on
        self.levers_on = False
        self.px, self.py = lm.start
        self.a = lm.facing
        player.hp = max(player.hp, 1)
        self.t = 0.0
        self.frame = 0
        self.stats = Stats()
        self.stats.secrets_total = len(self.pushwalls)
        self.sounds: list = []
        self.radio: list = []
        self.messages: list = []
        self.flashes: list = []    # (color, strength)
        self.done = False          # the floor is finished (elevator, or the boss is down)
        self.dead = False
        self.death_t = 0.0
        self.won = False
        self.fire_cd = 0.0
        self.weapon_t = 9.0        # time since the weapon was last fired (drives its frames)
        self.firing = False
        self.trigger_was = False
        self.bob = 0.0
        self.moving_speed = 0.0
        self.hurt_dir = 0.0
        self.hurt_t = 9.0
        self.said = set()
        self.cat_said = -99.0
        self.flow = None
        self.flow_cell = None
        self.flow_t = 0.0
        self.boss_core = None
        self.pylons = [Pylon(p.x, p.y) for p in lm.pylons]
        for (x, y) in [(int(p.x), int(p.y)) for p in lm.pylons]:
            self.block[y, x] = True
        self.decor = []
        for d in lm.decor:
            self.decor.append(d)
            if L.DECOR[d.char][1]:
                self.block[int(d.y), int(d.x)] = True
        self.items = [Item(i.kind, i.x, i.y) for i in lm.items]
        self.stats.treasure_total = sum(1 for i in self.items if i.kind in L.TREASURE)
        self.enemies: list[Enemy] = []
        for n, s in enumerate(lm.enemies):
            keep = s.kind in BOSSES or _hash01(int(s.x), int(s.y), spec["id"]) < self.diff["keep"]
            if keep:
                self.spawn(s.kind, s.x, s.y)
        self.stats.kills_total = len(self.enemies)
        self.projectiles: list[Projectile] = []
        self.effects: list[Effect] = []
        self.drone_t = 0.0
        self.grace = 2.5           # a moment to get your bearings: nobody notices you before this
        self.hints = list(spec.get("hints", ()))
        self.last_view = None
        self.view_sprites = []
        self.seen = np.zeros((self.h, self.w), bool)    # what you've laid eyes on, for the map

    # ── small helpers ────────────────────────────────────────────────

    def sound(self, name, x=None, y=None):
        self.sounds.append((name, x, y))

    def say(self, text, color=K["text"], dur=2.4):
        self.messages.append([text, color, self.t, dur])

    def kaia(self, line_id, once=True):
        if once and line_id in self.said:
            return
        self.said.add(line_id)
        self.radio.append(line_id)

    def flash(self, color, strength):
        self.flashes.append((color, strength))

    def spawn(self, kind, x, y):
        sp = ENEMY[kind]
        e = Enemy(len(self.enemies) + 1, kind, x, y, sp["hp"] * (1.0 if kind not in BOSSES else 0.8 + 0.2 * self.difficulty / 1.5),
                  self.open_direction(int(x), int(y)), spec=sp)
        if kind in ("guard", "hound") and (int(x) * 7 + int(y) * 13) % 3 == 0:
            e.state = "patrol"
            e.patrol = (round(math.cos(e.facing)), round(math.sin(e.facing)))
        self.enemies.append(e)
        return e

    def open_direction(self, x, y):
        best, ang = -1, 0.0
        for dx, dy, a in ((1, 0, 0.0), (0, 1, math.pi / 2), (-1, 0, math.pi), (0, -1, -math.pi / 2)):
            n = 0
            cx, cy = x + dx, y + dy
            while 0 <= cx < self.w and 0 <= cy < self.h and not self.solid[cy, cx] and n < 12:
                n += 1
                cx += dx
                cy += dy
            if n > best:
                best, ang = n, a
        return ang

    def door_at(self, x, y):
        i = self.doorid[y, x] if 0 <= x < self.w and 0 <= y < self.h else -1
        return self.doors[i] if i >= 0 else None

    def static_blocked(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return True
        if self.solid[y, x] or self.block[y, x]:
            return True
        d = self.door_at(x, y)
        return d is not None and d.open < 0.9

    def cell_blocked(self, x, y, for_enemy=False):
        if self.static_blocked(x, y):
            return True
        for m in self.moving:
            if (x, y) in ((m[0], m[1]), (m[0] + m[2], m[1] + m[3])):
                return True
        return False

    # ── the view ─────────────────────────────────────────────────────

    def view(self) -> View:
        n = max(1, len(self.doors))
        door_open = np.zeros(n, np.float32)
        door_vert = np.zeros(n, bool)
        door_tex = np.zeros(n, np.int16)
        for i, d in enumerate(self.doors):
            door_open[i] = d.open
            door_vert[i] = d.vert
            door_tex[i] = self.bank[L.DOOR_TEX[d.kind]]
        movers = [(m[0] + m[2] * m[4], m[1] + m[3] * m[4], self.bank[m[6]]) for m in self.moving]
        flats = self.bank.flat_ids
        floor = np.full((self.h, self.w), flats[self.spec["floor"]], np.int16)
        ceil = np.full((self.h, self.w), flats[self.spec.get("ceiling") or "lights"], np.int16)
        for (x, y) in self.spec.get("stash_cells", ()):
            floor[y, x] = flats["stash"]
        v = View(self.walls, self.doorid, door_open, door_vert, door_tex, self.bank["jamb"], floor, ceil, movers,
                 outside_tex=self.bank[self.spec["walls"]["#"]])
        self.last_view = v
        return v

    def sprites(self) -> list[Sprite]:
        out = []
        S = self.spr
        for d in self.decor:
            w, h, z = DECOR_SIZE[d.kind]
            out.append(Sprite(d.x, d.y, S.decor[d.kind], w, h, z, glow=d.kind == "lamp"))
        for it in self.items:
            if it.taken:
                continue
            if it.kind == "pixel":
                fr = S.cat["a" if int(self.t * 2) % 4 else "b"]
                out.append(Sprite(it.x, it.y, fr, 0.34, 0.255, 0.0, flip=math.cos(self.a) > 0, key=it))
                continue
            bob = 0.03 * math.sin(self.t * 3 + it.x) if it.kind in ("oneup", "core") else 0.0
            out.append(Sprite(it.x, it.y, S.items[it.kind], ITEM_SIZE, ITEM_SIZE, bob,
                              glow=it.kind in ("oneup", "core"), key=it))
        for p in self.pylons:
            fr = S.pylon[int(self.t * 3) % 2] if p.alive else S.pylon[2]
            out.append(Sprite(p.x, p.y, fr, 0.6, 1.8, 0.0, key=p))
        for e in self.enemies:
            out.append(self.enemy_sprite(e))
        if self.boss_core is not None:
            c = self.boss_core
            shield = any(p.alive for p in self.pylons)
            fr = S.core[(int(self.t * 6) % 4) + (0 if shield else 4)]
            if c.state != "dead":
                out.append(Sprite(c.x, c.y, fr, 0.9, 0.9, 0.5 + 0.06 * math.sin(self.t * 2), key=c,
                                  light=1.6 if c.state == "pain" else 1.0))
        for p in self.projectiles:
            img = {"bolt": S.plasma, "amber": S.plasma_amber, "rocket": S.rocket}[p.kind]
            out.append(Sprite(p.x, p.y, img, 0.26, 0.26, p.z, glow=True))
        for f in self.effects:
            k = min(3, int(f.t / f.dur * 4))
            out.append(Sprite(f.x, f.y, S.boom[k], f.size, f.size, f.z, glow=True))
        self.view_sprites = out
        return out

    def enemy_sprite(self, e: Enemy) -> Sprite:
        fr = self.spr.enemy[e.kind]
        sp = e.spec
        if e.state == "dead":
            img = fr.get("wreck", fr["die"][-1]) if e.kind == "hegemon" else fr["die"][-1]
        elif e.state == "dying":
            img = fr["die"][min(len(fr["die"]) - 2, int(e.t / 0.14))]
        elif e.state == "pain":
            img = fr["pain"]
        elif e.state == "aim":
            img = fr["aim"]
        elif e.state == "fire":
            img = fr["rocket"] if (e.kind == "hegemon" and e.phase == 1) else fr["fire"]
        elif e.state in ("chase", "patrol") and e.walk > 0:
            img = fr["walk"][int(e.walk * 4) % 4]
        else:
            img = fr["stand"]
        w, h = sp["size"]
        z = sp["z"]
        if e.kind == "drone" and e.state not in ("dead", "dying"):
            z += 0.05 * math.sin(self.t * 3 + e.id)
        if e.state == "dead":
            z = 0.0
        return Sprite(e.x, e.y, img, w, h, z, key=e)

    def mark_seen(self, rdx, rdy, zbuf, every=8):
        """Mark the floor cells the view's rays crossed, and the walls they stopped on."""
        rdx, rdy, z = rdx[::every], rdy[::every], zbuf[::every]
        ts = np.linspace(0.0, 1.0, 24, dtype=np.float32)[:, None] * np.minimum(z, 30.0)[None, :]
        xs = np.clip((self.px + rdx[None, :] * ts).astype(np.int32), 0, self.w - 1)
        ys = np.clip((self.py + rdy[None, :] * ts).astype(np.int32), 0, self.h - 1)
        self.seen[ys, xs] = True
        xe = np.clip((self.px + rdx * (z + 0.05)).astype(np.int32), 0, self.w - 1)
        ye = np.clip((self.py + rdy * (z + 0.05)).astype(np.int32), 0, self.h - 1)
        self.seen[ye, xe] = True

    # ── line of sight and paths ──────────────────────────────────────

    def see_through(self, x, y):
        if self.solid[y, x]:
            return False
        d = self.door_at(x, y)
        return d is None or d.open > 0.55

    def los(self, x0, y0, x1, y1):
        """Grid traversal from one point to another: True if nothing solid is in the way."""
        dx, dy = x1 - x0, y1 - y0
        cx, cy = int(x0), int(y0)
        ex, ey = int(x1), int(y1)
        sx = 1 if dx > 0 else -1
        sy = 1 if dy > 0 else -1
        tdx = abs(1 / dx) if dx else 1e9
        tdy = abs(1 / dy) if dy else 1e9
        tmx = ((cx + 1 - x0) if dx > 0 else (x0 - cx)) * tdx if dx else 1e9
        tmy = ((cy + 1 - y0) if dy > 0 else (y0 - cy)) * tdy if dy else 1e9
        for _ in range(200):
            if (cx, cy) == (ex, ey):
                return True
            if tmx < tmy:
                tmx += tdx
                cx += sx
            else:
                tmy += tdy
                cy += sy
            if not (0 <= cx < self.w and 0 <= cy < self.h):
                return False
            if (cx, cy) != (ex, ey) and not self.see_through(cx, cy):
                return False
        return False

    def update_flow(self):
        cell = (int(self.px), int(self.py))
        if cell == self.flow_cell and self.t - self.flow_t < 1.0:
            return
        self.flow_cell, self.flow_t = cell, self.t
        dist = np.full((self.h, self.w), -1, np.int32)
        dist[cell[1], cell[0]] = 0
        q = deque([cell])
        while q:
            x, y = q.popleft()
            dd = dist[y, x] + 1
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < self.w and 0 <= ny < self.h and dist[ny, nx] < 0:
                    if self.solid[ny, nx] or self.block[ny, nx]:
                        continue
                    d = self.door_at(nx, ny)
                    if d is not None and d.kind != "door" and d.open < 0.9:
                        continue
                    dist[ny, nx] = dd
                    q.append((nx, ny))
        self.flow = dist

    def hear(self, depth=26):
        """A shot rings through every room an open way connects; shut doors stop it."""
        start = (int(self.px), int(self.py))
        seen = {start: 0}
        q = deque([start])
        while q:
            x, y = q.popleft()
            if seen[(x, y)] >= depth:
                continue
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) in seen or not (0 <= nx < self.w and 0 <= ny < self.h):
                    continue
                if not self.see_through(nx, ny):
                    continue
                seen[(nx, ny)] = seen[(x, y)] + 1
                q.append((nx, ny))
        for e in self.enemies:
            if not e.alerted and e.state not in ("dying", "dead") and (int(e.x), int(e.y)) in seen:
                self.alert(e, delay=self.rng.uniform(0.1, 0.5))

    def alert(self, e: Enemy, delay=0.3):
        if e.alerted or e.state in ("dying", "dead"):
            return
        e.state = "notice"
        e.t = delay * self.diff["react"]
        e.alerted = True

    # ── the frame ────────────────────────────────────────────────────

    def update(self, dt, inp):
        """inp: forward, strafe, turn (radians), fire (bool), use (bool, this frame), weapon (slot or None)."""
        dt = min(dt, 0.05)
        self.t += dt
        self.hurt_t += dt
        self.frame = int(self.t * 8)
        self.sounds.clear()
        self.radio.clear()
        self.flashes.clear()
        self.messages = [m for m in self.messages if self.t - m[2] < m[3]]
        if self.dead:
            self.death_t += dt
            self.update_world(dt)
            return
        if self.done:                  # in the lift, or watching it burn: the world goes on, you don't
            self.update_world(dt)
            return
        self.stats.time += dt
        self.move_player(dt, inp)
        if inp.get("weapon"):
            self.switch(inp["weapon"])
        if inp.get("use"):
            self.use()
        self.weapon_t += dt
        self.fire_cd -= dt
        fire = bool(inp.get("fire"))
        wp = WEAPONS[self.player.weapon]
        if fire and self.fire_cd <= 0 and (wp["auto"] or not self.trigger_was):
            self.shoot()
        self.trigger_was = fire
        self.update_world(dt)
        self.pickups()
        self.check_cat()
        self.check_hints()
        if self.player.hp <= 25 and not self.done:
            self.kaia("low_health")

    def update_world(self, dt):
        self.update_doors(dt)
        self.update_pushwalls(dt)
        self.update_flow()
        for e in self.enemies:
            self.think(e, dt)
        if self.boss_core is not None:
            self.think_core(self.boss_core, dt)
        self.update_projectiles(dt)
        for f in self.effects:
            f.t += dt
        self.effects = [f for f in self.effects if f.t < f.dur]

    # ── you ──────────────────────────────────────────────────────────

    def move_player(self, dt, inp):
        self.a = angle_wrap(self.a + inp.get("turn", 0.0))
        speed = 5.2 if inp.get("run") else 3.4
        fw, st = inp.get("forward", 0.0), inp.get("strafe", 0.0)
        n = math.hypot(fw, st)
        if n > 1:
            fw, st = fw / n, st / n
        ca, sa = math.cos(self.a), math.sin(self.a)
        vx = (ca * fw - sa * st) * speed * dt
        vy = (sa * fw + ca * st) * speed * dt
        ox, oy = self.px, self.py
        self.px = self.slide(self.px, self.py, vx, 0)[0]
        self.py = self.slide(self.px, self.py, 0, vy)[1]
        for e in self.enemies:                       # bodies push back
            if e.state in ("dead", "dying") or e.kind == "drone":
                continue
            r = PLAYER_R + e.spec["hit_w"] * 0.5
            dx, dy = self.px - e.x, self.py - e.y
            d = math.hypot(dx, dy)
            if 1e-4 < d < r:
                push = (r - d)
                nx, ny = self.px + dx / d * push, self.py + dy / d * push
                if not self.hits_wall(nx, self.py):
                    self.px = nx
                if not self.hits_wall(self.px, ny):
                    self.py = ny
        moved = math.hypot(self.px - ox, self.py - oy) / max(dt, 1e-6)
        self.moving_speed = moved
        self.bob += moved * dt * 2.2

    def hits_wall(self, x, y, r=PLAYER_R):
        for cx in (int(math.floor(x - r)), int(math.floor(x + r))):
            for cy in (int(math.floor(y - r)), int(math.floor(y + r))):
                if self.cell_blocked(cx, cy):
                    return True
        return False

    def slide(self, x, y, vx, vy):
        nx, ny = x + vx, y + vy
        if not self.hits_wall(nx, ny):
            return nx, ny
        # step in small parts to stand flush against what stopped you
        steps = 6
        for k in range(steps, 0, -1):
            tx, ty = x + vx * k / steps, y + vy * k / steps
            if not self.hits_wall(tx, ty):
                return tx, ty
        return x, y

    def switch(self, slot):
        for name in ORDER:
            if WEAPONS[name]["slot"] == slot and name in self.player.weapons:
                if WEAPONS[name]["ammo"] and self.player.ammo <= 0:
                    self.say("NO AMMO", K["red"], 1.2)
                    return
                if self.player.weapon != name:
                    self.player.weapon = name
                    self.sound("switch")
                return

    def best_gun(self):
        for name in reversed(ORDER):
            if name in self.player.weapons and name != "baton":
                return name
        return "pistol"

    def shoot(self):
        p = self.player
        wp = WEAPONS[p.weapon]
        if wp["ammo"] and p.ammo <= 0:
            p.weapon = "baton"
            wp = WEAPONS["baton"]
        self.fire_cd = wp["cool"]
        self.weapon_t = 0.0
        if p.weapon == "baton":
            self.sound("swing")
            target, dist = self.aim(spread=0.0, rng=wp["range"], extra=0.2)
            if target is not None:
                self.damage(target, self.rng.randint(*wp["dmg"]), melee=True)
                self.sound("zap", target.x, target.y)
            return
        p.ammo -= wp["ammo"]
        self.sound(p.weapon)
        self.flash(K["yellow"] if p.weapon != "coilgun" else K["cyan"], 0.18)
        target, dist = self.aim(spread=wp["spread"], rng=wp["range"])
        if target is not None:
            dmg = self.rng.randint(*wp["dmg"])
            if dist > 4:
                dmg = dmg * max(0.45, 1 - (dist - 4) * 0.05)
            self.damage(target, dmg)
        self.hear()
        if p.ammo <= 0 and wp["ammo"]:
            self.say("OUT OF AMMO", K["red"], 1.5)

    def aim(self, spread, rng, extra=0.0):
        """What a shot along your view (give or take `spread`) hits first, and how far off it is."""
        a = self.a + (self.rng.gauss(0, spread) if spread else 0.0)
        ca, sa = math.cos(a), math.sin(a)
        view = self.view()                    # doors and sliding walls move: never aim through a stale map
        wd, _, _, _ = cast(view, self.px, self.py, np.array([ca], np.float32), np.array([sa], np.float32))
        wall = float(wd[0])
        best, bd = None, min(wall, rng)
        cands = [(e, e.spec["hit_w"]) for e in self.enemies if e.state not in ("dying", "dead")]
        cands += [(p, 0.5) for p in self.pylons if p.alive]
        if self.boss_core is not None and self.boss_core.state not in ("dying", "dead"):
            cands.append((self.boss_core, 0.8))
        for obj, wdt in cands:
            rx, ry = obj.x - self.px, obj.y - self.py
            dist = rx * ca + ry * sa
            lat = -rx * sa + ry * ca
            if 0.1 < dist < bd and abs(lat) < wdt * 0.5 + extra:
                best, bd = obj, dist
        return best, bd

    def damage(self, obj, dmg, melee=False):
        if isinstance(obj, Pylon):
            obj.hp -= dmg
            self.sound("clang", obj.x, obj.y)
            if obj.hp <= 0 and obj.alive:
                obj.alive = False
                self.effects.append(Effect("boom", obj.x, obj.y, 0.9, size=1.4, dur=0.6))
                self.sound("explode", obj.x, obj.y)
                left = sum(1 for p in self.pylons if p.alive)
                self.player.give_score(2000, self)
                self.kaia(f"pylon_{3 - left}" if left else "pylons_down")
            return
        e: Enemy = obj
        if e.kind == "core":
            if any(p.alive for p in self.pylons):
                self.sound("shield", e.x, e.y)
                self.kaia("core_shielded")
                return
        e.hp -= dmg * (1.0 if e.kind not in BOSSES else 1.0)
        if not e.alerted:
            self.alert(e, 0.0)
            if not melee:
                e.state = "notice"
            e.t = 0.0
        if e.hp <= 0:
            self.kill(e)
            return
        self.sound(f"hurt_{self.voice(e)}", e.x, e.y)
        if e.state not in ("aim", "fire") or self.rng.random() < e.spec["pain"] * 0.5:
            if self.rng.random() < e.spec["pain"]:
                e.state = "pain"
                e.t = 0.22

    def voice(self, e):
        return {"guard": "man", "enforcer": "man", "hound": "dog", "drone": "bot", "warden": "big", "hegemon": "big",
                "core": "bot"}[e.kind]

    def kill(self, e: Enemy):
        e.state = "dying"
        e.t = 0.0
        self.sound(f"die_{self.voice(e)}", e.x, e.y)
        if e.kind == "core":
            self.player.give_score(25000, self)
            self.effects.append(Effect("boom", e.x, e.y, 0.5, size=1.8, dur=0.9))
            self.sound("explode_big", e.x, e.y)
            self.won = True
            self.done = True
            self.kaia("hegemon_dead")
            return
        self.player.give_score(e.spec["points"], self)
        self.stats.kills += 1
        drop = e.spec["drop"]
        if drop == "ammo":
            self.items.append(Item("ammo", e.x, e.y, dropped=True))
            if e.kind == "enforcer" and "smg" not in self.player.weapons and not any(
                    i.kind == "smg" and not i.taken for i in self.items):
                self.items.append(Item("smg", e.x + 0.05, e.y + 0.05, dropped=True))
        if e.kind in BOSSES:
            self.effects.append(Effect("boom", e.x, e.y, 0.6, size=1.6, dur=0.8))
            self.sound("explode_big", e.x, e.y)
        if e.kind == "warden":
            self.kaia("warden_dead")
            self.open_gates("LOCKDOWN LIFTED")
        if e.kind == "hegemon":
            self.kaia("hegemon_phase2")
            core = Enemy(999, "core", e.x, e.y, 450, 0.0, state="rise", spec=dict(
                hp=450, speed=0.9, hit_w=0.8, size=(0.9, 0.9), z=0.5, points=25000, pain=0.3))
            core.t = 2.0
            core.alerted = True
            self.boss_core = core

    # ── using things ─────────────────────────────────────────────────

    def use(self):
        ca, sa = math.cos(self.a), math.sin(self.a)
        last = (int(self.px), int(self.py))
        for k in range(1, 15):
            d = k * 0.1
            x, y = self.px + ca * d, self.py + sa * d
            cx, cy = int(x), int(y)
            if (cx, cy) == last:
                continue
            last = (cx, cy)
            door = self.door_at(cx, cy)
            if door is not None:
                self.use_door(door)
                return
            if self.solid[cy, cx]:
                if (cx, cy) in self.pushwalls and not self.pushwalls[(cx, cy)].moved:
                    self.push(cx, cy, ca, sa)
                elif (cx, cy) in self.lm.levers:
                    self.throw_lever(cx, cy)
                elif (cx, cy) in self.lm.elevators:
                    self.ride(cx, cy)
                else:
                    self.sound("bump")
                return
        self.sound("bump")

    def use_door(self, d: L.Door, by_enemy=False):
        if d.kind == "gate":
            if not by_enemy:
                self.say("SHUTTER - FIND THE BREAKER", K["orange"])
                self.sound("locked")
                self.kaia("gate_hint")
            return
        if d.kind in L.KEY_FOR and not by_enemy and L.KEY_FOR[d.kind] not in self.player_keys:
            name = {"cyan": "CYAN", "pink": "MAGENTA", "amber": "AMBER"}[d.kind]
            self.say(f"{name} KEYCARD REQUIRED", {"cyan": K["cyan"], "pink": K["pink"], "amber": K["orange"]}[d.kind])
            self.sound("locked")
            return
        if d.state in ("shut", "closing"):
            d.state = "opening"
            self.sound("door_open", d.x + 0.5, d.y + 0.5)
        elif d.state == "open" and not by_enemy:
            if not self.cell_occupied(d.x, d.y):
                d.state = "closing"
                self.sound("door_close", d.x + 0.5, d.y + 0.5)

    @property
    def player_keys(self):
        return self._keys

    def cell_occupied(self, x, y):
        if int(self.px) == x and int(self.py) == y:
            return True
        if self.hits_wall_cell_player(x, y):
            return True
        for e in self.enemies:
            if e.state not in ("dead",) and int(e.x) == x and int(e.y) == y:
                return True
        return False

    def hits_wall_cell_player(self, x, y):
        r = PLAYER_R
        return (x - r < self.px < x + 1 + r) and (y - r < self.py < y + 1 + r)

    def enemy_in(self, x, y):
        return any(int(e.x) == x and int(e.y) == y and e.state != "dead" for e in self.enemies)

    def update_doors(self, dt):
        for d in self.doors:
            if d.kind == "gate":
                if d.state == "opening_gate":                # shutters roll up once a breaker is thrown
                    d.open = min(1.0, d.open + dt / 1.4)
                    if d.open >= 1:
                        d.state = "open_forever"
                continue
            if d.state == "opening":
                d.open = min(1.0, d.open + dt / 0.5)
                if d.open >= 1:
                    d.state, d.timer = "open", 4.5
            elif d.state == "open":
                d.timer -= dt
                if d.timer <= 0:
                    if self.cell_occupied(d.x, d.y):
                        d.timer = 0.8
                    else:
                        d.state = "closing"
                        self.sound("door_close", d.x + 0.5, d.y + 0.5)
            elif d.state == "closing":
                if self.cell_occupied(d.x, d.y):
                    d.state = "opening"
                    continue
                d.open = max(0.0, d.open - dt / 0.5)
                if d.open <= 0:
                    d.state = "shut"

    def push(self, x, y, ca, sa):
        if abs(ca) > abs(sa):
            dx, dy = (1 if ca > 0 else -1), 0
        else:
            dx, dy = 0, (1 if sa > 0 else -1)
        nx, ny = x + dx, y + dy
        if self.cell_blocked(nx, ny) or self.door_at(nx, ny) is not None or self.enemy_in(nx, ny):
            self.sound("bump")
            return
        pw = self.pushwalls[(x, y)]
        pw.moved = True
        self.solid[y, x] = False
        self.walls[y, x] = 0
        self.moving.append([x, y, dx, dy, 0.0, 2, pw.look])
        self.stats.secrets += 1
        self.sound("pushwall", x + 0.5, y + 0.5)
        self.say("SECRET FOUND", K["pink"])
        self.flash(K["pink"], 0.12)
        self.kaia("secret_first")

    def update_pushwalls(self, dt):
        keep = []
        for m in self.moving:
            m[4] += dt / 0.6
            if m[4] >= 1:
                m[0] += m[2]
                m[1] += m[3]
                m[4] = 0.0
                m[5] -= 1
                nx, ny = m[0] + m[2], m[1] + m[3]
                others = [o for o in self.moving if o is not m]
                busy = any((nx, ny) in ((o[0], o[1]), (o[0] + o[2], o[1] + o[3])) for o in others)
                if m[5] <= 0 or busy or self.static_blocked(nx, ny) or self.door_at(nx, ny) is not None \
                        or self.enemy_in(nx, ny):
                    self.solid[m[1], m[0]] = True
                    self.walls[m[1], m[0]] = self.bank[m[6]]
                    continue
            keep.append(m)
        self.moving = keep

    def throw_lever(self, x, y):
        if self.levers_on:
            self.sound("bump")
            return
        self.levers_on = True
        base = L.lever_base(self.spec)
        for lx, ly in self.lm.levers:
            self.walls[ly, lx] = self.bank[f"lever_{base}_on"]
        self.sound("lever", x + 0.5, y + 0.5)
        self.open_gates("SHUTTERS OPEN")
        self.kaia("lever")

    def open_gates(self, msg):
        opened = False
        for d in self.doors:
            if d.kind == "gate" and d.state == "shut":
                d.state = "opening_gate"
                opened = True
        if opened:
            self.say(msg, K["green"])
            self.sound("gate")

    def ride(self, x, y):
        base = L.lever_base(self.spec)
        self.walls[y, x] = self.bank[f"elev_{base}_on"]
        self.sound("elevator")
        self.done = True

    # ── pickups ──────────────────────────────────────────────────────

    def pickups(self):
        p = self.player
        for it in self.items:
            if it.taken or it.kind == "pixel":
                continue
            if (it.x - self.px) ** 2 + (it.y - self.py) ** 2 > 0.55 ** 2:
                continue
            k = it.kind
            if k in ("ammo", "ammo_case"):
                if p.ammo >= 99:
                    continue
                p.ammo = min(99, p.ammo + (25 if k == "ammo_case" else 4 if it.dropped else 8))
                if p.weapon == "baton":
                    p.weapon = self.best_gun()
                self.sound("ammo")
                self.say("AMMO CASE" if k == "ammo_case" else "AMMO", K["orange"], 1.2)
            elif k in ("stim", "medkit"):
                if p.hp >= 100:
                    continue
                p.hp = min(100, p.hp + (10 if k == "stim" else 25))
                self.sound("health")
                self.say("STIM +10" if k == "stim" else "MEDKIT +25", K["green"], 1.2)
            elif k == "oneup":
                p.hp = 100
                p.lives += 1
                p.ammo = min(99, p.ammo + 25)
                self.sound("oneup")
                self.say("BACKUP SHARD: +1 LIFE", K["green"])
                self.flash(K["green"], 0.3)
                self.kaia("oneup")
            elif k in L.TREASURE:
                pts = TREASURE_POINTS[k]
                p.give_score(pts, self)
                self.stats.treasure += 1
                self.sound(f"treasure_{k}")
                self.say(f"{TREASURE_NAME[k]} +{pts}", K["yellow"], 1.4)
                self.flash(K["yellow"], 0.12)
                if k == "gpu":
                    self.kaia("first_gpu")
            elif k in ("smg", "coilgun"):
                fresh = k not in p.weapons
                p.weapons.add(k)
                p.ammo = min(99, p.ammo + 6)
                if fresh or ORDER.index(k) > ORDER.index(p.weapon):
                    p.weapon = k
                self.sound("weapon")
                self.say(WEAPONS[k]["name"], K["cyan"])
                self.flash(K["cyan"], 0.2)
                self.kaia(f"got_{k}")
            elif k.startswith("key_"):
                self._keys = set(self._keys) | {k}
                self.sound("key")
                name = {"key_cyan": "CYAN", "key_pink": "MAGENTA", "key_amber": "AMBER"}[k]
                self.say(f"{name} KEYCARD", {"key_cyan": K["cyan"], "key_pink": K["pink"], "key_amber": K["orange"]}[k])
                self.kaia("first_key")
            it.taken = True

    def check_cat(self):
        for it in self.items:
            if it.kind != "pixel" or it.taken:
                continue
            d2 = (it.x - self.px) ** 2 + (it.y - self.py) ** 2
            if d2 < 2.6 ** 2 and self.t - self.cat_said > 20 and self.los(self.px, self.py, it.x, it.y):
                self.cat_said = self.t
                self.sound("meow", it.x, it.y)
            if d2 < 0.6 ** 2:
                it.taken = True
                self.stats.pixel = True
                self.player.give_score(5000, self)
                self.sound("meow")
                self.say("PIXEL FOUND +5000", K["pink"], 3.0)
                self.flash(K["pink"], 0.25)
                self.kaia("pixel")

    def check_hints(self):
        """The service level teaches: a line of help, and a word from Kaia, as you reach each place."""
        if not self.hints:
            return
        cx, cy = int(self.px), int(self.py)
        keep = []
        for h in self.hints:
            x0, y0, x1, y1 = h["rect"]
            if x0 <= cx <= x1 and y0 <= cy <= y1 and self.t >= h.get("delay", 0.0):
                self.say(h["text"], K["cyanSoft"], 5.0)
                if h.get("radio"):
                    self.kaia(h["radio"])
            else:
                keep.append(h)
        self.hints = keep

    # ── NOX's people and machines ────────────────────────────────────

    def think(self, e: Enemy, dt):
        if e.state == "dead":
            return
        sp = e.spec
        e.cool -= dt
        if e.state == "dying":
            e.t += dt
            if e.t >= 0.14 * (len(self.spr.enemy[e.kind]["die"]) - 1):
                e.state = "dead"
            return
        if e.state == "pain":
            e.t -= dt
            if e.t <= 0:
                e.state = "chase"
            return
        dx, dy = self.px - e.x, self.py - e.y
        dist = math.hypot(dx, dy)
        if not e.alerted:
            e.look_t -= dt
            if e.look_t <= 0:
                e.look_t = 0.15
                if dist < sp["sight"] and not self.dead and self.t >= self.grace:
                    off = abs(angle_wrap(math.atan2(dy, dx) - e.facing))
                    if (off < 1.75 or dist < 1.6) and self.los(e.x, e.y, self.px, self.py):
                        self.alert(e, self.rng.uniform(0.15, 0.5))
                        self.first_sight(e)
            if e.state == "patrol":
                self.patrol(e, dt)
            return
        if e.state == "notice":
            e.t -= dt
            e.facing = math.atan2(dy, dx)
            if e.t <= 0:
                e.state = "chase"
                self.sound(f"alert_{self.voice(e)}", e.x, e.y)
                self.first_sight(e)
            return
        if e.state == "aim":
            e.t -= dt
            e.facing = math.atan2(dy, dx)
            if e.t <= 0:
                e.state = "fire"
                e.t = 0.16
                self.attack(e, dist)
            return
        if e.state == "fire":
            e.t -= dt
            if e.t <= 0:
                if e.shots_left > 0 and self.los(e.x, e.y, self.px, self.py):
                    e.shots_left -= 1
                    e.state = "aim"
                    e.t = 0.09 if e.kind != "warden" else 0.14
                else:
                    e.state = "chase"
                    e.cool = sp["cool"] * self.diff["react"] * self.rng.uniform(0.7, 1.3)
            return
        if self.dead:
            e.walk = 0
            return
        # chase
        sees = dist < sp["sight"] * 1.5 and self.los(e.x, e.y, self.px, self.py)
        if sees and e.cool <= 0 and dist < sp["range"]:
            chance = 1.0 if sp["attack"] == "bite" else min(1.0, (3.2 / max(dist, 1.0))) * 0.9 + 0.25
            if e.kind in BOSSES or self.rng.random() < chance * dt * 6:
                e.state = "aim"
                e.t = (0.12 if sp["attack"] == "bite" else self.rng.uniform(0.28, 0.5)) * self.diff["react"]
                e.shots_left = sp["shots"] - 1
                if e.kind == "hegemon":
                    e.phase = 1 if self.rng.random() < 0.4 else 0
                    e.shots_left = 1 if e.phase == 1 else sp["shots"] - 1
                return
        keep_off = 0.0 if sp["attack"] == "bite" else (2.2 if e.kind in BOSSES else 1.4)
        if sees and dist < keep_off:
            e.walk = 0
            e.facing = math.atan2(dy, dx)
            return
        self.chase(e, dt, sp["run"] * self.diff["speed"])

    def first_sight(self, e):
        if e.kind in ("hound", "drone", "enforcer", "warden", "hegemon"):
            self.kaia(f"first_{e.kind}")

    def patrol(self, e: Enemy, dt):
        dx, dy = e.patrol
        sp = e.spec["speed"] * self.diff["speed"]
        nx, ny = e.x + dx * sp * dt, e.y + dy * sp * dt
        ahead = (int(e.x + dx * 0.55), int(e.y + dy * 0.55))
        door = self.door_at(*ahead)
        if door is not None and door.kind == "door" and door.open < 0.9:
            self.use_door(door, by_enemy=True)
            e.walk = 0
            return
        if self.cell_blocked(*ahead):
            dx, dy = -dy, dx                         # turn right
            e.patrol = (dx, dy)
            e.facing = math.atan2(dy, dx)
            e.x, e.y = int(e.x) + 0.5, int(e.y) + 0.5
            return
        e.x, e.y = nx, ny
        e.facing = math.atan2(dy, dx)
        e.walk += dt * 1.6

    def chase(self, e: Enemy, dt, speed):
        cx, cy = int(e.x), int(e.y)
        if self.flow is None or self.flow[cy, cx] < 0:
            e.walk = 0
            return
        if e.goal is None or (abs(e.x - e.goal[0] - 0.5) < 0.08 and abs(e.y - e.goal[1] - 0.5) < 0.08) \
                or self.flow[e.goal[1], e.goal[0]] < 0:
            best, bv = None, self.flow[cy, cx]
            opts = [(cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)]
            self.rng.shuffle(opts)
            for nx, ny in opts:
                if 0 <= nx < self.w and 0 <= ny < self.h:
                    v = self.flow[ny, nx]
                    if 0 <= v < bv:
                        best, bv = (nx, ny), v
            if best is None:
                e.walk = 0
                e.goal = None
                return
            e.goal = best
        gx, gy = e.goal
        door = self.door_at(gx, gy)
        if door is not None and door.open < 0.9:
            if door.kind == "door":
                self.use_door(door, by_enemy=True)
            e.walk = 0
            return
        if self.cell_blocked(gx, gy):
            e.goal = None
            e.walk = 0
            return
        tx, ty = gx + 0.5, gy + 0.5
        vx, vy = tx - e.x, ty - e.y
        d = math.hypot(vx, vy)
        step = min(d, speed * dt)
        if d > 1e-6:
            # stop short of walking into you
            nx, ny = e.x + vx / d * step, e.y + vy / d * step
            if math.hypot(nx - self.px, ny - self.py) > PLAYER_R + e.spec["hit_w"] * 0.5 or e.kind == "drone":
                e.x, e.y = nx, ny
                e.walk += dt * speed * 0.9
            e.facing = math.atan2(vy, vx)

    def attack(self, e: Enemy, dist):
        sp = e.spec
        kind = sp["attack"]
        dmg_k = self.diff["dmg"]
        if kind == "bite":
            if dist < sp["range"] + 0.2:
                self.hurt(self.rng.randint(*sp["dmg"]) * dmg_k, e)
                self.sound("bite", e.x, e.y)
            else:
                self.sound("snap", e.x, e.y)
            return
        if kind == "bolt":
            self.sound("plasma", e.x, e.y)
            self.fire_projectile(e, "bolt", sp["dmg"], speed=7.5)
            return
        if kind == "volley" and e.shots_left % 2 == 1:      # the Warden fans its bolts: stepping aside isn't enough
            self.sound("plasma", e.x, e.y)
            for s in (-0.16, 0.0, 0.16):
                self.fire_projectile(e, "amber", (8, 15), speed=8.5, spread=s)
            return
        if kind == "hegemon" and e.phase == 1:
            self.sound("rocket", e.x, e.y)
            for side in (-0.12, 0.12):
                self.fire_projectile(e, "rocket", (14, 26), speed=6.5, spread=side, z=1.25)
            return
        self.sound("enemy_shot" if e.kind != "hegemon" else "chaingun", e.x, e.y)
        acc = self.diff["acc"]
        p_hit = (0.95 - dist * 0.055 - min(0.3, self.moving_speed * 0.05)) * acc
        if e.kind in BOSSES:
            p_hit = max(p_hit, 0.45)
        if self.rng.random() < max(0.12, min(0.92, p_hit)):
            self.hurt(self.rng.randint(*sp["dmg"]) * dmg_k, e)

    def fire_projectile(self, e, kind, dmg, speed, spread=0.0, z=None):
        a = math.atan2(self.py - e.y, self.px - e.x) + spread + self.rng.gauss(0, 0.03)
        z = e.spec["z"] + 0.18 if z is None else z
        self.projectiles.append(Projectile(kind, e.x + math.cos(a) * 0.4, e.y + math.sin(a) * 0.4,
                                           math.cos(a) * speed, math.sin(a) * speed,
                                           self.rng.randint(*dmg) * self.diff["dmg"], z=z))

    def update_projectiles(self, dt):
        keep = []
        for p in self.projectiles:
            p.life -= dt
            p.x += p.dx * dt
            p.y += p.dy * dt
            if p.kind == "rocket":
                p.z = max(0.35, p.z - dt * 0.35)
            cx, cy = int(p.x), int(p.y)
            hit_wall = p.life <= 0 or self.cell_blocked(cx, cy) and not (self.block[cy, cx] and not self.solid[cy, cx])
            near = math.hypot(p.x - self.px, p.y - self.py) < 0.38 and not self.dead
            if near or hit_wall:
                if p.kind == "rocket":
                    self.effects.append(Effect("boom", p.x, p.y, 0.15, size=1.2, dur=0.5))
                    self.sound("explode", p.x, p.y)
                    d = math.hypot(p.x - self.px, p.y - self.py)
                    if d < 1.6 and not self.dead:
                        self.hurt(p.dmg * (1 - d / 1.6 * 0.7), p)
                else:
                    self.effects.append(Effect("spark", p.x, p.y, p.z, size=0.45, dur=0.25))
                    if near:
                        self.hurt(p.dmg, p)
                    else:
                        self.sound("fizzle", p.x, p.y)
                continue
            keep.append(p)
        self.projectiles = keep

    def hurt(self, dmg, source):
        if self.dead or self.done:
            return
        p = self.player
        p.hp -= dmg
        self.hurt_t = 0.0
        self.hurt_dir = angle_wrap(math.atan2(source.y - self.py, source.x - self.px) - self.a)
        self.flash(K["red"], min(0.5, 0.12 + dmg / 60))
        self.sound("player_hurt")
        if p.hp <= 0:
            p.hp = 0
            self.dead = True
            self.death_t = 0.0
            self.sound("player_die")

    # ── the boss's second stage ──────────────────────────────────────

    def think_core(self, c: Enemy, dt):
        if c.state == "dead":
            return
        if c.state == "dying":
            c.t += dt
            if c.t > 0.6:
                c.state = "dead"
            return
        if c.state == "rise":
            c.t -= dt
            if c.t <= 0:
                c.state = "chase"
                self.say("HEGEMON IS UPLOADING", K["red"], 3.0)
            return
        if c.state == "pain":
            c.t -= dt
            if c.t <= 0:
                c.state = "chase"
        c.cool -= dt
        # drift round you at a distance, firing
        ang = math.atan2(c.y - self.py, c.x - self.px) + dt * 0.35
        want = 4.2
        tx, ty = self.px + math.cos(ang) * want, self.py + math.sin(ang) * want
        vx, vy = tx - c.x, ty - c.y
        d = math.hypot(vx, vy)
        if d > 0.01:
            step = min(d, 1.4 * dt)
            nx, ny = c.x + vx / d * step, c.y + vy / d * step
            if not self.solid[int(ny), int(nx)]:
                c.x, c.y = nx, ny
        if c.cool <= 0 and not self.dead and self.los(c.x, c.y, self.px, self.py):
            c.cool = (1.1 if any(p.alive for p in self.pylons) else 0.75) * self.diff["react"]
            self.sound("plasma", c.x, c.y)
            fake = Enemy(0, "drone", c.x, c.y, 1, 0, spec=dict(z=0.45))
            for s in (-0.15, 0.0, 0.15):
                self.fire_projectile(fake, "bolt", (6, 12), speed=6.5, spread=s, z=0.6)
        self.drone_t -= dt
        live = sum(1 for e in self.enemies if e.kind == "drone" and e.state not in ("dying", "dead"))
        if self.drone_t <= 0 and live < 3 and any(p.alive for p in self.pylons):
            self.drone_t = 11.0
            for p in self.pylons:
                if p.alive:
                    e = self.spawn("drone", p.x + 0.6, p.y)
                    e.alerted = True
                    e.state = "chase"
                    self.stats.kills_total += 1
                    self.sound("spawn", p.x, p.y)
                    break


def _hash01(x, y, salt):
    h = (x * 73856093) ^ (y * 19349663) ^ (sum(map(ord, salt)) * 83492791)
    return (h % 1000) / 1000.0
