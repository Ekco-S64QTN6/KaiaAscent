"""A bot that plays each floor to its end, headless: proof that every floor can be finished.

It walks grid paths, opens doors, fetches keycards, throws breakers, fights what it meets and rides the
lift (or, on the roof, brings HEGEMON down). With --god it can't die; without, it tests dying too.

    SDL_VIDEODRIVER=dummy venv/bin/python tools/autopilot.py [--floor lobby] [--shots DIR] [--difficulty 2]
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from collections import deque
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from kaia_ascent.game import level as L  # noqa: E402
from kaia_ascent.game import play as P  # noqa: E402
from kaia_ascent.game.levels import FLOORS  # noqa: E402
from kaia_ascent.gfx.bank import TextureBank  # noqa: E402
from kaia_ascent.gfx.core import angle_wrap, to565  # noqa: E402
from kaia_ascent.gfx.sprites import SpriteBank  # noqa: E402


class Bot:
    def __init__(self, game: P.Game, god=True):
        self.g = game
        self.god = god
        self.path = []
        self.goal = None
        self.stuck_t = 0.0
        self.last_pos = (game.px, game.py)
        self.log = []
        self.repath_t = 0.0
        self.goal_cell = None
        self.dodge = False

    # what the bot may walk through
    def passable(self, x, y):
        g = self.g
        if not (0 <= x < g.w and 0 <= y < g.h):
            return False
        if g.solid[y, x] or g.block[y, x]:
            return False
        d = g.door_at(x, y)
        if d is None:
            return True
        if d.kind == "gate":
            return d.open > 0.9
        if d.kind in L.KEY_FOR:
            return L.KEY_FOR[d.kind] in g.player_keys
        return True

    def bfs(self, start, goals):
        goals = set(goals)
        prev = {start: None}
        q = deque([start])
        while q:
            c = q.popleft()
            if c in goals:
                out = []
                while c is not None:
                    out.append(c)
                    c = prev[c]
                return out[::-1]
            x, y = c
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n not in prev and self.passable(*n):
                    prev[n] = c
                    q.append(n)
        return None

    def wall_goal(self, cells):
        """Floor cells next to any of `cells` (walls you use from beside them)."""
        out = {}
        for (x, y) in cells:
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if self.passable(*n):
                    out[n] = (x, y)
        return out

    def choose(self):
        """What to do next: the lift, else a key, else a breaker, else the boss."""
        g = self.g
        here = (int(g.px), int(g.py))
        lm = g.lm
        live_boss = [e for e in g.enemies if e.kind in P.BOSSES and e.state not in ("dying", "dead")]
        if g.boss_core is not None and g.boss_core.state not in ("dying", "dead", "rise"):
            live = [p for p in g.pylons if p.alive]
            tgt = live[0] if live else g.boss_core
            return ("hunt", tgt)
        if lm.spec.get("boss") == "hegemon" and live_boss:
            return ("hunt", live_boss[0])
        exits = self.wall_goal(lm.elevators)
        if exits:
            p = self.bfs(here, exits)
            if p:
                return ("use", p, exits[p[-1]])
        for it in g.items:
            if it.kind.startswith("key_") and not it.taken and it.kind not in g.player_keys:
                p = self.bfs(here, [(int(it.x), int(it.y))])
                if p:
                    return ("walk", p)
        if not g.levers_on and lm.levers:
            goals = self.wall_goal(lm.levers)
            p = self.bfs(here, goals)
            if p:
                return ("use", p, goals[p[-1]])
        if live_boss:
            return ("hunt", live_boss[0])
        return None

    def target_enemy(self):
        g = self.g
        best, bd = None, 1e9
        cands = [e for e in g.enemies if e.state not in ("dying", "dead")]
        cands += [p for p in g.pylons if p.alive]
        if g.boss_core is not None and g.boss_core.state not in ("dying", "dead", "rise") and not any(
                p.alive for p in g.pylons):
            cands.append(g.boss_core)
        for e in cands:
            d = math.hypot(e.x - g.px, e.y - g.py)
            if d < 11 and d < bd and g.los(g.px, g.py, e.x, e.y):
                best, bd = e, d
        return best

    def step(self, dt):
        g = self.g
        p = g.player
        if self.god:
            p.hp = 100
        p.ammo = 99
        for w in ("smg", "coilgun"):
            if w in p.weapons:
                p.weapon = w
        inp = dict(forward=0.0, strafe=0.0, turn=0.0, run=False, fire=False, use=False, weapon=None)
        foe = self.target_enemy()
        if foe is not None:
            want = math.atan2(foe.y - g.py, foe.x - g.px)
            inp["turn"] = angle_wrap(want - g.a)
            inp["fire"] = abs(angle_wrap(want - g.a)) < 0.25
            if math.hypot(foe.x - g.px, foe.y - g.py) > 4:
                inp["forward"] = 0.4
            if self.dodge:                     # strafe back and forth, as a person would
                inp["strafe"] = 1.0 if math.sin(g.t * 1.7) > 0 else -1.0
                inp["run"] = True
            return inp
        self.repath_t -= dt
        if self.repath_t <= 0 or not self.path:
            self.repath_t = 0.5
            plan = self.choose()
            self.goal = plan
            if plan is None:
                return inp
            if plan[0] == "hunt":
                e = plan[1]
                pth = self.bfs((int(g.px), int(g.py)), [(int(e.x), int(e.y))] + [
                    (int(e.x) + dx, int(e.y) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
                self.path = pth or []
            else:
                self.path = list(plan[1])
            self.goal_cell = self.path[-1] if self.path else None
        here = (int(g.px), int(g.py))
        while self.path and self.path[0] == here:
            self.path.pop(0)
        if not self.path and self.goal and self.goal[0] == "walk":
            if self.goal_cell is None:
                return inp
            gx, gy = self.goal_cell
            want = math.atan2(gy + 0.5 - g.py, gx + 0.5 - g.px)
            inp["turn"] = angle_wrap(want - g.a)
            inp["forward"] = 0.6
            return inp
        if not self.path:
            if self.goal and self.goal[0] == "use":
                wx, wy = self.goal[2]
                want = math.atan2(wy + 0.5 - g.py, wx + 0.5 - g.px)
                inp["turn"] = angle_wrap(want - g.a)
                inp["use"] = abs(angle_wrap(want - g.a)) < 0.1
                if inp["use"]:
                    self.repath_t = 0
            return inp
        nx, ny = self.path[0]
        d = g.door_at(nx, ny)
        want = math.atan2(ny + 0.5 - g.py, nx + 0.5 - g.px)
        inp["turn"] = angle_wrap(want - g.a)
        if d is not None and d.open < 0.9 and d.state in ("shut", "closing"):
            inp["use"] = abs(inp["turn"]) < 0.15
            return inp
        if abs(inp["turn"]) < 0.6:
            inp["forward"] = 1.0
        # nudge toward the middle of the corridor, so corners don't snag
        ca, sa = math.cos(g.a), math.sin(g.a)
        cx, cy = int(g.px) + 0.5, int(g.py) + 0.5
        lat = -(cx - g.px) * sa + (cy - g.py) * ca
        inp["strafe"] = max(-1, min(1, lat * 3))
        moved = math.hypot(g.px - self.last_pos[0], g.py - self.last_pos[1])
        self.last_pos = (g.px, g.py)
        if moved < 0.002:
            self.stuck_t += dt
            if self.stuck_t > 1.5:
                self.stuck_t = 0
                self.path = []
                inp["strafe"] = 1.0
        else:
            self.stuck_t = 0
        return inp


def play_floor(spec, bank, sprites, difficulty=2, god=True, limit=900.0, shots=None, renderer=None, dodge=False):
    player = P.Player()
    player.weapons |= {"smg"}
    g = P.Game(spec, bank, sprites, player, difficulty, seed=1)
    bot = Bot(g, god)
    bot.dodge = dodge
    dt = 1 / 30
    t = 0.0
    snap_every = float(os.environ.get("SNAP_EVERY", 60))
    next_snap = 8.0
    while t < limit:
        inp = bot.step(dt)
        g.update(dt, inp)
        t += dt
        if renderer is not None and shots and t >= next_snap:
            next_snap += snap_every
            from PIL import Image
            img = renderer.render(g.view(), g.px, g.py, g.a, g.sprites(), g.frame)
            Image.fromarray(to565(img)).save(Path(shots) / f"{spec['id']}_{int(t):04d}.png")
        if g.done or g.dead:
            break
    st = g.stats
    return dict(floor=spec["id"], done=g.done, won=g.won, dead=g.dead, time=round(t, 1), kills=f"{st.kills}/{st.kills_total}",
                treasure=f"{st.treasure}/{st.treasure_total}", hp=round(player.hp), score=player.score,
                pos=(round(g.px, 1), round(g.py, 1)), goal=(bot.goal[0] if bot.goal else None))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--floor")
    ap.add_argument("--difficulty", type=int, default=2)
    ap.add_argument("--mortal", action="store_true")
    ap.add_argument("--shots")
    ap.add_argument("--dodge", action="store_true")
    a = ap.parse_args()
    bank, sprites = TextureBank(), SpriteBank()
    renderer = None
    if a.shots:
        from kaia_ascent.world.raycast import Renderer
        renderer = Renderer(bank)
        Path(a.shots).mkdir(parents=True, exist_ok=True)
    ok = True
    for spec in FLOORS:
        if a.floor and spec["id"] != a.floor:
            continue
        t0 = time.time()
        if renderer is not None:
            renderer.sky = bank.sky if spec.get("sky") else None
            renderer.fog_color = np.array(spec.get("fog", (4, 6, 12)), np.float32)
        r = play_floor(spec, bank, sprites, a.difficulty, not a.mortal, shots=a.shots, renderer=renderer, dodge=a.dodge)
        r["wall"] = round(time.time() - t0, 1)
        print(r, flush=True)
        ok &= r["done"]
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
