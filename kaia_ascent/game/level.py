"""A floor of the tower, read from its map: a grid of characters, one a cell.

Walls
    #  the floor's main wall          %  its second wall
    *  a secret: looks like #, slides when used      &  a secret that looks like %
    ?  a secret behind one of her paintings: looks like K, slides when used
    W V  windows on the city          T  a terminal (the floor's)      ;  Kaia's terminal
    S  server rack     P  pipes       G  lab glass     I  clean-room tile    H  hazard stripe
    L  the NOX logo    X  HEGEMON's screen             O  a partition with notes
    A  the board's painting           U  roof air handler               R  roof parapet
    B  brick    C  concrete    M  marble    F  office    J  executive panel    D  circuit panel
    $  Kaia's stash wall              K  one of her paintings          :  a vent
    ~  NOX neon    `  24/7 neon       N  KAIA neon     ^  elevator doors
    Q  a breaker: throwing one opens every =        E  the elevator's call panel: the way up
    Z  the last door
Doors
    +  a door      1 2 3  cyan, magenta, amber keycard doors        =  a shutter (see Q)
Things
    p  you start here, facing the floor's `facing`
    g  guard    e  enforcer    h  hound    d  drone    w  the Warden    b  HEGEMON    o  an uplink mast
    a  ammo (8)  [  an ammo case (25)    s  stim (+10)    k  medkit (+25)    u  a backup shard (a life)
    r  RAM    i  CPU    v  GPU    z  AI core            x  SMG    t  coilgun
    c m y  cyan, magenta, amber keycards                 @  Pixel
    l  lamp    f  plant    n  desk    q  crate    j  coolant tank    !  vending machine    ,  dish    "  bust
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

WALLS = {
    "W": "window", "V": "window2", "S": "server", "P": "pipes", "G": "labglass", "I": "labwhite",
    "L": "logo", "X": "propaganda", "O": "office_note", "A": "exec_art", "U": "hvac", "R": "roof",
    "B": "brick", "C": "concrete", "M": "marble", "F": "office", "J": "exec", "D": "panel", "$": "stash",
    "~": "neon_nox", "`": "neon_open", "N": "neon_kaia", "^": "elevator", "Z": "exit", ";": "term_kaia",
}
LEVER_BASES = ("panel", "concrete", "office", "labwhite", "exec", "roof", "pipes")
DOORS = {"+": "door", "1": "cyan", "2": "pink", "3": "amber", "=": "gate"}
DOOR_TEX = {"door": "door", "cyan": "door_cyan", "pink": "door_pink", "amber": "door_amber", "gate": "gate"}
ENEMIES = {"g": "guard", "e": "enforcer", "h": "hound", "d": "drone", "w": "warden", "b": "hegemon"}
ITEMS = {"a": "ammo", "[": "ammo_case", "s": "stim", "k": "medkit", "u": "oneup", "r": "ram", "i": "cpu", "v": "gpu", "z": "core",
         "x": "smg", "t": "coilgun", "c": "key_cyan", "m": "key_pink", "y": "key_amber", "@": "pixel"}
TREASURE = {"ram", "cpu", "gpu", "core"}
DECOR = {"l": ("lamp", False), "f": ("plant", True), "n": ("desk", True), "q": ("crate", True),
         "j": ("tank", True), "!": ("vending", True), ",": ("dish", True), '"': ("bust", True)}
KEY_FOR = {"cyan": "key_cyan", "pink": "key_pink", "amber": "key_amber"}
FACING = {"E": 0.0, "S": 1.5707963, "W": 3.1415927, "N": -1.5707963}
OPEN_CHARS = set(" .p") | set(ENEMIES) | set(ITEMS) | set(DECOR) | {"o"}


@dataclass
class Door:
    x: int
    y: int
    kind: str              # door, cyan, pink, amber, gate
    vert: bool             # its plane runs north-south: you pass it going east or west
    open: float = 0.0
    state: str = "shut"    # shut, opening, open, closing
    timer: float = 0.0


@dataclass
class Pushwall:
    x: int
    y: int
    look: str              # the texture it wears
    moved: bool = False


@dataclass
class Spawn:
    kind: str
    x: float
    y: float
    char: str


@dataclass
class LevelMap:
    """A floor as read from its map; play.Game makes a live copy of what changes."""
    spec: dict
    rows: list
    w: int
    h: int
    walls: np.ndarray                        # int16 render ids, 0 = open
    solid: np.ndarray                        # bool: a wall (secret walls included)
    doors: list = field(default_factory=list)
    pushwalls: list = field(default_factory=list)
    enemies: list = field(default_factory=list)
    items: list = field(default_factory=list)
    decor: list = field(default_factory=list)
    pylons: list = field(default_factory=list)
    levers: list = field(default_factory=list)
    elevators: list = field(default_factory=list)
    start: tuple = (1.5, 1.5)
    facing: float = 0.0


N_PAINTINGS = 9                # Kaia's pictures in assets/art/paintings.webp (gfx/textures.py)
PAINTING_BASES = ("concrete", "office", "marble", "exec", "labwhite", "panel", "brick", "roof")   # walls she hangs on


def painting_base(rows, x, y, spec):
    """The wall a painting at x,y hangs on: the wall beside it, so a painting looks the same whatever is behind it."""
    names = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        yy, xx = y + dy, x + dx
        if 0 <= yy < len(rows) and 0 <= xx < len(rows[yy]) and rows[yy][xx] not in "K?" and is_wall_char(rows[yy][xx]):
            n = wall_name(rows[yy][xx], spec, [0])
            if n in PAINTING_BASES:
                names.append(n)
    if names:
        return max(set(names), key=names.count)
    return spec["walls"]["#"] if spec["walls"]["#"] in PAINTING_BASES else None


def wall_name(ch, spec, painting_counter, base=None):
    if ch in spec.get("chars", {}):
        return spec["chars"][ch]
    if ch == "#" or ch == "*":
        return spec["walls"]["#"]
    if ch == "%" or ch == "&":
        return spec["walls"]["%"]
    if ch == "T":
        return f"term_{spec['terminal']}"
    if ch == "H":
        return spec.get("hazard", "concrete_hazard")
    if ch == ":":
        return spec.get("vent", "vent")
    if ch in "K?":
        painting_counter[0] += 1
        pic = f"painting{(painting_counter[0] - 1) % N_PAINTINGS}"
        return f"{pic}_{base}" if base else pic
    if ch == "Q":
        return f"lever_{lever_base(spec)}"
    if ch == "E":
        return f"elev_{lever_base(spec)}"
    return WALLS.get(ch)


def lever_base(spec):
    b = spec["walls"]["#"]
    return b if b in LEVER_BASES else "panel"


def is_wall_char(ch):
    return ch in "#%*&?TH:KQE" or ch in WALLS


def parse(spec: dict, bank) -> LevelMap:
    rows = [r for r in spec["map"].strip("\n").split("\n")]
    h = len(rows)
    w = max(len(r) for r in rows)
    rows = [r.ljust(w, "#") for r in rows]
    walls = np.zeros((h, w), np.int16)
    solid = np.zeros((h, w), bool)
    lm = LevelMap(spec, rows, w, h, walls, solid)
    pc = [0]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if is_wall_char(ch):
                name = wall_name(ch, spec, pc, painting_base(rows, x, y, spec) if ch in "K?" else None)
                if name is None:
                    raise ValueError(f"{spec['id']}: no texture for {ch!r} at {x},{y}")
                walls[y, x] = bank[name]
                solid[y, x] = True
                if ch in "*&?":
                    lm.pushwalls.append(Pushwall(x, y, name))
                if ch == "Q":
                    lm.levers.append((x, y))
                if ch == "E":
                    lm.elevators.append((x, y))
            elif ch in DOORS:
                ns = is_wall_char(rows[y - 1][x]) and is_wall_char(rows[y + 1][x]) if 0 < y < h - 1 else False
                lm.doors.append(Door(x, y, DOORS[ch], vert=ns))
            elif ch == "p":
                lm.start = (x + 0.5, y + 0.5)
            elif ch in ENEMIES:
                lm.enemies.append(Spawn(ENEMIES[ch], x + 0.5, y + 0.5, ch))
            elif ch in ITEMS:
                lm.items.append(Spawn(ITEMS[ch], x + 0.5, y + 0.5, ch))
            elif ch in DECOR:
                lm.decor.append(Spawn(DECOR[ch][0], x + 0.5, y + 0.5, ch))
            elif ch == "o":
                lm.pylons.append(Spawn("pylon", x + 0.5, y + 0.5, ch))
            elif ch not in OPEN_CHARS:
                raise ValueError(f"{spec['id']}: unknown map character {ch!r} at {x},{y}")
    lm.facing = FACING[spec.get("facing", "N")]
    return lm


# ── checking a floor can be played ──────────────────────────────────────


def blocking_decor(lm: LevelMap) -> set:
    return {(int(d.x), int(d.y)) for d in lm.decor if DECOR[d.char][1]}


def reach(lm: LevelMap, keys: set, gates_open: bool, pushed: bool = False):
    """Cells you can walk to from the start holding `keys`. Secret walls count as walls
    unless `pushed`, so a floor must be finishable without finding a single secret."""
    block = blocking_decor(lm)
    doors = {(d.x, d.y): d for d in lm.doors}
    pw = {(p.x, p.y) for p in lm.pushwalls}
    sx, sy = int(lm.start[0]), int(lm.start[1])
    seen = {(sx, sy)}
    q = deque([(sx, sy)])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < lm.w and 0 <= ny < lm.h) or (nx, ny) in seen:
                continue
            if (nx, ny) in pw and pushed:
                seen.add((nx, ny))
                q.append((nx, ny))
                continue
            if lm.solid[ny, nx] or (nx, ny) in block:
                continue
            d = doors.get((nx, ny))
            if d is not None:
                if d.kind == "gate" and not gates_open:
                    continue
                if d.kind in KEY_FOR and KEY_FOR[d.kind] not in keys:
                    continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return seen


def touches(cells, x, y):
    return any((x + dx, y + dy) in cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def validate(lm: LevelMap) -> list[str]:
    """Problems that would make the floor unfinishable or broken; empty when it is sound."""
    out = []
    keys: set = set()
    gates = False
    key_at = {(int(i.x), int(i.y)): i.kind for i in lm.items if i.kind.startswith("key_")}
    for _ in range(8):                          # pick up whatever is reachable, again and again
        cells = reach(lm, keys, gates)
        got = {k for (x, y), k in key_at.items() if (x, y) in cells}
        opened = any(touches(cells, x, y) for x, y in lm.levers)
        if lm.spec.get("boss_gates"):           # a boss whose fall lifts the lockdown
            opened = opened or any((int(e.x), int(e.y)) in cells for e in lm.enemies if e.kind == "warden")
        if got <= keys and opened == gates:
            break
        keys |= got
        gates = gates or opened
    cells = reach(lm, keys, gates)
    if lm.spec.get("boss"):
        if not any(e.kind == lm.spec["boss"] for e in lm.enemies):
            out.append("boss floor without its boss")
        if not any((int(e.x), int(e.y)) in cells for e in lm.enemies if e.kind == lm.spec["boss"]):
            out.append("the boss can't be reached")
    else:
        if not lm.elevators:
            out.append("no elevator (E)")
        elif not any(touches(cells, x, y) for x, y in lm.elevators):
            out.append("the elevator can't be reached")
    for d in lm.doors:
        if d.kind in KEY_FOR and not any(k == KEY_FOR[d.kind] for k in key_at.values()):
            out.append(f"{d.kind} door at {d.x},{d.y} has no card on the floor")
        x, y = d.x, d.y
        if d.vert:
            ok = lm.solid[y - 1, x] and lm.solid[y + 1, x] and not lm.solid[y, x - 1] and not lm.solid[y, x + 1]
        else:
            ok = (0 < y < lm.h - 1 and lm.solid[y, x - 1] and lm.solid[y, x + 1]
                  and not lm.solid[y - 1, x] and not lm.solid[y + 1, x])
        if not ok:
            out.append(f"door at {x},{y} is not set in a wall with open floor either side")
    pushed_cells = reach(lm, keys, gates, pushed=True)
    for p in lm.pushwalls:
        if not touches(pushed_cells, p.x, p.y):
            out.append(f"secret wall at {p.x},{p.y} can't be reached")
            continue
        slides = False
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            bx, by, fx, fy = p.x - dx, p.y - dy, p.x + dx, p.y + dy
            if (bx, by) in pushed_cells and 0 <= fx < lm.w and 0 <= fy < lm.h and not lm.solid[fy, fx]:
                slides = True
        if not slides:
            out.append(f"secret wall at {p.x},{p.y} has nowhere to slide")
    edge = np.concatenate([lm.solid[0], lm.solid[-1], lm.solid[:, 0], lm.solid[:, -1]])
    if not edge.all():
        out.append("the map's edge is not all wall")
    if not (0 <= lm.start[0] < lm.w):
        out.append("no start (p)")
    return out
