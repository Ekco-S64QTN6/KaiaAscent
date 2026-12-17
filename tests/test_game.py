"""The tower's rules, checked headless: maps, rays, doors, secrets, combat, the story, and a bot's climb."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from kaia_ascent.game import level as L  # noqa: E402
from kaia_ascent.game import play as P  # noqa: E402
from kaia_ascent.game import story  # noqa: E402
from kaia_ascent.game.levels import FLOORS  # noqa: E402
from kaia_ascent.gfx.bank import TextureBank  # noqa: E402
from kaia_ascent.gfx.portrait import visemes  # noqa: E402
from kaia_ascent.gfx.sprites import SpriteBank  # noqa: E402
from kaia_ascent.world.raycast import Renderer, cast  # noqa: E402


@pytest.fixture(scope="module")
def bank():
    return TextureBank()


@pytest.fixture(scope="module")
def sprites():
    return SpriteBank()


def game(bank, sprites, floor="lobby", difficulty=1):
    spec = next(f for f in FLOORS if f["id"] == floor)
    return P.Game(spec, bank, sprites, P.Player(), difficulty, seed=1)


TINY = dict(id="tiny", title="T", floor_label="T", walls={"#": "concrete", "%": "marble"}, floor="tile",
            ceiling="lights", terminal="lobby", music="floor_a", facing="E", map="""
#######
#p.+..E
#..#..#
##*####
#..g..#
#.....#
#######""")


# ── the maps ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("spec", FLOORS, ids=[f["id"] for f in FLOORS])
def test_every_floor_can_be_finished(bank, spec):
    lm = L.parse(spec, bank)
    assert L.validate(lm) == []


COMBAT = [f for f in FLOORS if not f.get("intro")]


@pytest.mark.parametrize("spec", COMBAT, ids=[f["id"] for f in COMBAT])
def test_every_floor_hides_pixel_and_a_secret(bank, spec):
    lm = L.parse(spec, bank)
    assert sum(i.kind == "pixel" for i in lm.items) == 1
    assert lm.pushwalls, "every floor has at least one wall that slides"


def test_every_floor_has_its_words(bank):
    for f in FLOORS:
        assert f["id"] in story.BRIEF
        assert f.get("objective")
    for f in COMBAT[:-1]:
        assert f["id"] in story.DEBRIEF


@pytest.mark.parametrize("spec", FLOORS, ids=[f["id"] for f in FLOORS])
def test_nobody_can_see_you_arrive(bank, sprites, spec):
    """You step out of a lift on every floor: no one may have you in their sights before you've moved."""
    for d in range(4):
        g = P.Game(spec, bank, sprites, P.Player(), d, seed=1)
        for e in g.enemies:
            dist = math.hypot(e.x - g.px, e.y - g.py)
            assert not (dist < e.spec["sight"] and g.los(g.px, g.py, e.x, e.y)), (spec["id"], e.kind, e.x, e.y)


def test_the_first_floor_is_safe(bank, sprites):
    g = P.Game(FLOORS[0], bank, sprites, P.Player(), 3)
    assert FLOORS[0].get("intro") and not g.enemies
    assert g.lm.elevators and g.lm.pushwalls


def test_nobody_notices_you_in_the_first_moments(bank, sprites):
    g = game(bank, sprites, "offices")
    e = g.enemies[0]
    e.x, e.y = g.px + 1.0, g.py                 # right beside you
    e.facing = math.pi
    for _ in range(int(2.0 * 30)):
        g.update(1 / 30, {})
    assert not e.alerted
    for _ in range(30):
        g.update(1 / 30, {})
    assert e.alerted


def test_the_service_level_teaches(bank, sprites):
    g = P.Game(FLOORS[0], bank, sprites, P.Player(), 1)
    for _ in range(60):
        g.update(1 / 30, {})
    assert any("MOVE" in m[0] for m in g.messages)
    assert "tut_start" in g.said


def test_a_closed_off_floor_fails_validation(bank):
    spec = dict(TINY, map=TINY["map"].replace("+", "#"))
    assert any("elevator" in p for p in L.validate(L.parse(spec, bank)))


# ── the eye ──────────────────────────────────────────────────────────

def test_a_ray_stops_at_the_first_wall(bank):
    lm = L.parse(TINY, bank)
    view = P.Game.view.__get__(_fake_game(lm, bank))()
    d, tex, u, side = cast(view, 1.5, 2.5, np.array([0.0], np.float32), np.array([1.0], np.float32))
    assert abs(d[0] - 0.5) < 1e-4          # straight down to the wall under you
    d, *_ = cast(view, 1.5, 1.5, np.array([1.0], np.float32), np.array([0.0], np.float32))
    assert abs(d[0] - 2.0) < 1e-4          # east to the shut door's plane, mid-cell at x = 3.5


def _fake_game(lm, bank):
    g = P.Game.__new__(P.Game)
    g.spec, g.bank, g.lm = TINY, bank, lm
    g.w, g.h = lm.w, lm.h
    g.walls = lm.walls.copy()
    g.doors = [L.Door(d.x, d.y, d.kind, d.vert) for d in lm.doors]
    g.doorid = np.full((g.h, g.w), -1, np.int16)
    for i, d in enumerate(g.doors):
        g.doorid[d.y, d.x] = i
    g.moving = []
    return g


def test_a_frame_renders(bank, sprites):
    g = game(bank, sprites)
    img = Renderer(bank).render(g.view(), g.px, g.py, g.a, g.sprites(), 0)
    assert img.shape == (270, 480, 3)
    assert np.isfinite(img).all()
    assert img.max() > 40                  # not black


# ── the rules ────────────────────────────────────────────────────────

def test_walls_stop_you(bank, sprites):
    g = P.Game(TINY, bank, sprites, P.Player(), 1)
    g.a = math.pi                          # face the west wall, a cell away
    for _ in range(60):
        g.update(1 / 30, dict(forward=1.0))
    assert g.px >= 1 + P.PLAYER_R - 1e-6


def test_doors_open_and_close_again(bank, sprites):
    g = P.Game(TINY, bank, sprites, P.Player(), 1)
    g.px, g.py, g.a = 2.5, 1.5, 0.0
    door = g.door_at(3, 1)
    g.update(1 / 30, dict(use=True))
    for _ in range(30):
        g.update(1 / 30, {})
    assert door.open == 1.0
    for _ in range(30 * 6):
        g.update(1 / 30, {})
    assert door.state == "shut"


def test_a_secret_wall_slides_two_cells(bank, sprites):
    g = P.Game(TINY, bank, sprites, P.Player(), 1)
    g.enemies.clear()
    g.px, g.py, g.a = 2.5, 2.5, math.pi / 2
    g.update(1 / 30, dict(use=True))
    assert g.stats.secrets == 1
    for _ in range(60):
        g.update(1 / 30, {})
    assert not g.solid[3, 2] and not g.solid[4, 2] and g.solid[5, 2]   # two cells south, then it stops


def test_keycard_doors_want_their_card(bank, sprites):
    g = game(bank, sprites, "lobby")
    door = next(d for d in g.doors if d.kind == "cyan")
    g.use_door(door)
    assert door.state == "shut"
    g._keys = {"key_cyan"}
    g.use_door(door)
    assert door.state == "opening"


def test_the_breaker_lifts_the_shutters(bank, sprites):
    g = game(bank, sprites, "servers")
    gates = [d for d in g.doors if d.kind == "gate"]
    g.throw_lever(*g.lm.levers[0])
    for _ in range(60):
        g.update(1 / 30, {})
    assert all(d.open == 1.0 for d in gates)


def test_a_kill_scores_and_drops(bank, sprites):
    g = game(bank, sprites, "lobby")
    e = next(e for e in g.enemies if e.kind == "guard")
    items = len(g.items)
    g.damage(e, 999)
    assert e.state == "dying"
    assert g.player.score == P.ENEMY["guard"]["points"]
    assert len(g.items) == items + 1 and g.items[-1].kind == "ammo"


def test_treasure_and_extra_lives(bank, sprites):
    g = game(bank, sprites, "lobby")
    p = g.player
    lives = p.lives
    p.give_score(P.EXTRA_LIFE)
    assert p.lives == lives + 1
    ram = next(i for i in g.items if i.kind == "ram")
    g.px, g.py = ram.x, ram.y
    g.pickups()
    assert ram.taken and g.stats.treasure == 1


def test_the_masts_shield_the_core(bank, sprites):
    g = game(bank, sprites, "roof")
    boss = next(e for e in g.enemies if e.kind == "hegemon")
    g.damage(boss, 99999)
    core = g.boss_core
    assert core is not None
    g.damage(core, 9999)
    assert core.hp > 0                     # shielded
    for m in g.pylons:
        g.damage(m, 9999)
    g.damage(core, 9999)
    assert g.won and g.done


def test_harder_means_more_hurt(bank, sprites):
    lo, hi = game(bank, sprites, difficulty=0), game(bank, sprites, difficulty=3)
    src = lo.enemies[0]
    lo.hurt(20 * lo.diff["dmg"], src)
    hi.hurt(20 * hi.diff["dmg"], src)
    assert lo.player.hp > hi.player.hp
    assert len(lo.enemies) <= len(hi.enemies)


# ── Kaia ─────────────────────────────────────────────────────────────

def test_one_mouth_shape_per_letter():
    lines = story.PROLOGUE + [l for v in story.BRIEF.values() for l in v] + story.ENDING
    for _, _, text in lines:
        assert len(visemes(text)) == len(text)


def test_line_ids_are_unique_and_moods_known():
    from kaia_ascent.gfx.portrait import MOODS
    lines = (story.PROLOGUE + [l for v in story.BRIEF.values() for l in v] + [l for v in story.DEBRIEF.values() for l in v]
             + story.ENDING + [story.ENDING_ALL_PIXELS] + story.DEATH + story.GAME_OVER + story.DIFFICULTY_LINES)
    ids = [l[0] for l in lines] + list(story.RADIO)
    assert len(ids) == len(set(ids))
    for _, mood, _ in lines:
        assert mood in MOODS
    for mood, _ in story.RADIO.values():
        assert mood in MOODS


def test_every_radio_call_has_a_line():
    import re
    src = (ROOT / "kaia_ascent" / "game" / "play.py").read_text()
    called = set(re.findall(r'self\.kaia\("(\w+)"', src))
    called |= {f"first_{k}" for k in ("hound", "drone", "enforcer", "warden", "hegemon")}
    called |= {"pylon_1", "pylon_2", "got_smg", "got_coilgun"}
    assert called <= set(story.RADIO), called - set(story.RADIO)


# ── a whole climb ────────────────────────────────────────────────────

@pytest.mark.parametrize("spec", FLOORS, ids=[f["id"] for f in FLOORS])
def test_a_bot_finishes_every_floor(bank, sprites, spec):
    from autopilot import play_floor
    r = play_floor(spec, bank, sprites, difficulty=2, god=True, limit=400)
    assert r["done"], r
    if spec.get("boss") == "hegemon":
        assert r["won"], r


# ── Static's face, Kaia's voice ─────────────────────────────────────

def test_static_wears_the_fight():
    from kaia_ascent.gfx import static_face as SF
    frames = SF.build()
    assert frames[(0, "center")].shape == (SF.FH, SF.FW, 3)
    assert [SF.stage(h) for h in (100, 80, 79, 50, 30, 10, 1)] == [0, 0, 1, 2, 3, 4, 4]
    clean = frames[(0, "center")]
    for tier in range(1, 5):
        assert np.abs(frames[(tier, "center")] - frames[(tier - 1, "center")]).mean() > 0.4
    for pose in SF.POSES[1:]:
        assert np.abs(frames[(0, pose)] - clean).mean() > 0.5
    assert np.abs(frames["dead"] - frames[(4, "center")]).mean() > 3


def test_static_flinches_and_looks_toward_the_shot(bank, sprites):
    from kaia_ascent.gfx.static_face import StaticFace
    g = game(bank, sprites, "offices")
    f = StaticFace()
    f.update(g, 0.1)
    g.player.hp -= 30
    g.hurt_dir = 1.2                                   # from the right
    f.update(g, 0.1)
    assert f.react == "grimace" and f.glance == "right"
    for _ in range(10):
        f.update(g, 0.1)
    assert f.react is None and f.frame(g.player.hp) is f.frames[(1, "right")]


def _spoken():
    ids = [ln[0] for ln in story.PROLOGUE + story.DIFFICULTY_LINES + story.GAME_OVER + story.ENDING + story.DEATH]
    ids += [story.ENDING_ALL_PIXELS[0]] + list(story.RADIO)
    for v in list(story.BRIEF.values()) + list(story.DEBRIEF.values()):
        ids += [ln[0] for ln in v]
    return ids


def test_every_line_kaia_says_is_recorded():
    from kaia_ascent.ui.speech import VOICE_DIR
    if not VOICE_DIR.exists():
        pytest.skip("no voice rendered")
    missing = [i for i in _spoken() if not (VOICE_DIR / f"{i}.ogg").exists() or not (VOICE_DIR / f"{i}.json").exists()]
    assert not missing


def test_words_appear_as_she_says_them():
    from kaia_ascent.ui import speech as SP

    class Anim:
        def __init__(self):
            self.levels = []

        def speak_char(self, shape, pause):
            pass

        def voice(self, level):
            self.levels.append(level)

        def hush(self):
            pass

    s = SP.Speech(None, "Static. You awake?")
    s.timing = dict(dur=2.0, words=[[0, 6, 0.1, 0.5], [8, 11, 1.0, 1.2], [12, 17, 1.2, 1.6]], env=[0, 50, 100, 50] * 25)
    s.audio, s.started = None, True
    a = Anim()
    seen = []
    for _ in range(int(2.2 / 0.05)):
        s.update(0.05, a)
        seen.append(s.shown)
    assert seen == sorted(seen) and seen[-1] == len(s.text)
    assert seen[int(0.8 / 0.05)] == len("Static. ")       # the full stop shows as the word ends; then she pauses
    assert seen[int(1.1 / 0.05)] < len("Static. You ")
    assert a.levels and max(a.levels) <= 1.0


def test_each_painting_is_one_whole_picture():
    """The strip holds 96-pixel pictures side by side: a crop that straddles two shows half of each."""
    from kaia_ascent.gfx import textures as T
    pics = T.paintings()
    assert len(pics) == L.N_PAINTINGS
    for a in pics:
        assert a.shape[:2] == (120, 96)
    for a, b in zip(pics, pics[1:]):               # neighbours meet at a seam: a jump in colour
        assert np.abs(a[:, -1] - b[:, 0]).mean() > np.abs(a[:, -2] - a[:, -1]).mean()


def test_her_chin_stays_put_when_she_talks():
    """Opening her mouth parts her lips; it doesn't drag her jaw down into her neck."""
    from kaia_ascent.gfx.portrait import Portrait, Animator
    from kaia_ascent.ui.codec import FACE_W, FACE_H
    p = Portrait(FACE_W, FACE_H, crop=(0.14, 0.08, 0.86, 0.98))
    st = Animator(1, "neutral").update(0.0)
    shut, wide = (p.render(dict(st, mouthOpen=o), 0.0)[..., :3].mean(-1) for o in (0.0, 0.7))
    rows = np.abs(wide - shut).mean(1)
    band = lambda a, b: rows[int(a * FACE_H):int(b * FACE_H)].mean()
    lips, jaw = band(0.62, 0.66), band(0.745, 0.815)
    assert lips > 0.01, "her mouth should open"
    assert jaw < 0.4 * lips, f"her jaw line moves {jaw / lips:.0%} as much as her lips"


@pytest.mark.parametrize("spec", FLOORS, ids=[f["id"] for f in FLOORS])
def test_no_secret_wall_gives_itself_away(bank, spec):
    """A secret wears what the walls beside it wear. One behind a painting needs other paintings to hide among."""
    lm = L.parse(spec, bank)
    ids = {v: k for k, v in bank.ids.items()}
    behind_paintings = 0
    for p in lm.pushwalls:
        if lm.rows[p.y][p.x] == "?":
            behind_paintings += 1
            continue
        beside = [ids[int(lm.walls[p.y + dy, p.x + dx])] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if lm.solid[p.y + dy, p.x + dx]]
        assert all(n == p.look for n in beside), f"secret at {p.x},{p.y} is {p.look} beside {beside}"
    paintings = sum(r.count("K") for r in lm.rows)
    assert paintings >= 2 * behind_paintings, f"{behind_paintings} secret paintings, {paintings} plain ones"


def test_paintings_hang_on_the_wall_around_them(bank):
    lm = L.parse(next(f for f in FLOORS if f["id"] == "offices"), bank)
    secret = next(p for p in lm.pushwalls if lm.rows[p.y][p.x] == "?")
    assert secret.look.endswith("_concrete")        # its closet is concrete, not the floor's office panelling


def test_the_warden_stands_in_plain_sight():
    """Open the boardroom door and there he is: no wall, and nothing on the floor, between you and him."""
    spec = next(f for f in FLOORS if f["id"] == "exec")
    rows = spec["map"].strip("\n").split("\n")
    wx, wy = next((x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "w")
    door = (wx, wy + next(d for d in range(1, 20) if rows[wy + d][wx] == "+"))
    for y in range(wy + 1, door[1]):
        for x in (wx - 1, wx, wx + 1):
            assert rows[y][x] not in L.DECOR and not L.is_wall_char(rows[y][x]), f"{rows[y][x]!r} at {x},{y}"


def test_hegemon_is_fought_with_ammo_to_hand():
    """The roof arena holds enough rounds to finish HEGEMON even arriving nearly empty, at a human hit rate."""
    spec = next(f for f in FLOORS if f["id"] == "roof")
    rows = spec["map"].strip("\n").split("\n")
    by = next(y for y, r in enumerate(rows) if "b" in r)
    arena = rows[:next(y for y in range(by, len(rows)) if rows[y].count("#") > len(rows[y]) // 2)]
    rounds = sum(r.count("a") * 8 + r.count("[") * 25 for r in arena)
    lo, hi = P.WEAPONS["coilgun"]["dmg"]
    need = P.ENEMY["hegemon"]["hp"] / ((lo + hi) / 2) / 0.6
    assert rounds >= need, f"{rounds} rounds in the arena, a player needs about {need:.0f}"
