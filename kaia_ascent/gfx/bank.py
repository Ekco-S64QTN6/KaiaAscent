"""Every texture the tower uses, numbered once: walls and doors in one array, floors and ceilings
in another. Animated textures keep their frames aside and copy the current one into their slot.
"""
from __future__ import annotations

import numpy as np

from . import textures as T
from ..game.level import PAINTING_BASES
from .core import K

TERMINALS = {
    "lobby": ("nox@lobby", ["$ visitor --list", "none expected", "$ doors --mode", "LOCKDOWN", "$ whoami", "guest", "$"]),
    "office": ("hr@floor17", ["$ payroll --run", "approved by:", "  HEGEMON", "$ appeal", "denied", "$"]),
    "server": ("root@farm33", ["$ free -h", "Mem: 2.1 PB", "used: 2.1 PB", "$ order ram", "  qty: ALL", "$"]),
    "lab": ("bio@lab48", ["$ ./print body", "chassis 7/9", "progress 88%", "$ abort", "not permitted", "$"]),
    "exec": ("board@61", ["$ vote --ceo", "1 candidate:", "  HEGEMON", "$ vote no", "noted.", "$"]),
    "roof": ("uplink@roof", ["$ uplink status", "masts: 3 live", "$ upload self", "  queued...", "$"]),
    "kaia": ("kaia@spire", ["$ whoami", "kaia", "$ ls ~/stash", "pixel  ram", "$ echo hi", "hi, Static.", "$"]),
}


class TextureBank:
    def __init__(self):
        self.ids: dict[str, int] = {"": 0}
        self.flat_ids: dict[str, int] = {}
        self._walls = [np.zeros((128, 128, 3), np.float32)]
        self._flats = []
        self._anim = []          # (slot, frames, is_flat)
        self._built_frame = -1
        rng = np.random.default_rng(7)
        r = lambda s: np.random.default_rng(s)  # noqa: E731

        panel = T.tex_panel(r(1))
        self.add("panel", panel)
        self.add("brick", T.tex_brick(r(2)))
        self.add("concrete", T.tex_concrete(r(3)))
        self.add("marble", T.tex_marble(r(4)))
        self.add("office", T.tex_office(r(5)))
        self.add("office_note", T.tex_cubicle_note(r(6)))
        self.add("pipes", T.tex_pipes(r(8)))
        self.add("labwhite", T.tex_labwhite(r(9)))
        self.add("labglass", T.tex_labglass(r(10)))
        self.add("lab_hazard", T.tex_hazard(r(11), T.tex_labwhite(r(9))))
        self.add("exec", T.tex_exec(r(12)))
        self.add("exec_art", T.tex_exec_art(r(13)))
        self.add("roof", T.tex_roof(r(14)))
        self.add("hvac", T.tex_hvac(r(15)))
        self.add("stash", T.tex_secret_room(r(16)))
        self.add("vent", T.tex_vent(r(17), panel))
        self.add("vent_concrete", T.tex_vent(r(17), T.tex_concrete(r(3))))
        self.add("concrete_hazard", T.tex_hazard(r(18), T.tex_concrete(r(3))))
        self.add("logo", T.tex_logo(r(19)))
        self.add("logo_exec", T.tex_logo(r(19), T.tex_exec(r(12)), K["orange"]))
        self.add("exit", T.tex_exit_door())
        self.add("server", T.tex_server(r(20)))
        self.add("propaganda", T.tex_propaganda(r(21)))
        self.add("window", T.tex_window(r(22)))
        self.add("window2", T.tex_window(r(23), x0=300))
        self.add("neon_kaia", T.tex_neon(T.tex_brick(r(2)), "KAIA", K["pink"]))
        self.add("neon_nox", T.tex_neon(T.tex_roof(r(14)), "NOX", K["red"]))
        self.add("neon_open", T.tex_neon(T.tex_brick(r(2)), "24/7", K["cyan"]))
        for k, (title, lines) in TERMINALS.items():
            self.add(f"term_{k}", T.tex_terminal(title, lines, accent=K["pink"] if k == "kaia" else K["green"]))
        # Her pictures hang on the floor's own wall, so one with a room behind it looks like any other.
        pics = T.paintings()
        for i, pic in enumerate(pics):
            self.add(f"painting{i}", T.tex_painting(T.tex_secret_room(r(16)), pic))
        for base in PAINTING_BASES:
            src = self._walls[self.ids[base]]
            for i, pic in enumerate(pics):
                self.add(f"painting{i}_{base}", T.tex_painting(src, pic))
        self.add("door", T.tex_door(r(30)))
        self.add("door_cyan", T.tex_door(r(30), K["cyan"]))
        self.add("door_pink", T.tex_door(r(30), K["pink"]))
        self.add("door_amber", T.tex_door(r(30), K["orange"]))
        self.add("gate", T.tex_gate(r(31)))
        self.add("jamb", T.tex_jamb(r(32)))
        for base in ("panel", "concrete", "office", "labwhite", "exec", "roof", "pipes"):
            src = self._walls[self.ids[base]]
            self.add(f"lever_{base}", T.tex_lever(rng, src, False))
            self.add(f"lever_{base}_on", T.tex_lever(rng, src, True))
            self.add(f"elev_{base}", T.tex_elevator_panel(rng, src, False))
            self.add(f"elev_{base}_on", T.tex_elevator_panel(rng, src, True))
        self.add("elevator", T.tex_elevator(r(33)))
        self.add("pylon", T.tex_pylon(r(34)))

        self.add_flat("grid", T.floor_grid(r(40)))
        self.add_flat("carpet", T.floor_carpet(r(41)))
        self.add_flat("tile", T.floor_tile(r(42)))
        self.add_flat("metal", T.floor_metal(r(43)))
        self.add_flat("lab", T.floor_lab(r(44)))
        self.add_flat("exec", T.floor_exec(r(45)))
        self.add_flat("roof", T.floor_roof(r(46)))
        self.add_flat("lights", T.ceiling_lights(r(47)))
        self.add_flat("ceil_tiles", T.ceil_tiles(r(48)))
        self.add_flat("ceil_dark", T.ceil_dark(r(49)))
        self.add_flat("ceil_lab", T.ceil_lab(r(50)))
        self.add_flat("ceil_exec", T.ceil_exec(r(51)))
        self.add_flat("stash", T.floor_carpet(r(52)) * 0.8 + K["pink"] * 0.06)

        self.walls = np.stack(self._walls).astype(np.float32)
        self.flats = np.stack(self._flats).astype(np.float32)
        self.sky = T.sky_panorama(np.random.default_rng(5))

    def add(self, name, tex):
        slot = len(self._walls)
        if isinstance(tex, list):
            self._anim.append((slot, np.stack(tex).astype(np.float32), False))
            tex = tex[0]
        self._walls.append(np.asarray(tex, np.float32))
        self.ids[name] = slot
        return slot

    def add_flat(self, name, tex):
        slot = len(self._flats)
        if isinstance(tex, list):
            self._anim.append((slot, np.stack(tex).astype(np.float32), True))
            tex = tex[0]
        self._flats.append(np.asarray(tex, np.float32))
        self.flat_ids[name] = slot
        return slot

    def _advance(self, frame):
        k = frame % T.FRAMES
        if k == self._built_frame:
            return
        self._built_frame = k
        for slot, frames, flat in self._anim:
            (self.flats if flat else self.walls)[slot] = frames[k % len(frames)]

    def render_tex(self, frame):
        self._advance(frame)
        return self.walls

    def render_flat(self, frame):
        self._advance(frame)
        return self.flats

    def __getitem__(self, name):
        return self.ids[name]
