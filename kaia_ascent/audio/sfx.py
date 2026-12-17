"""Every sound effect, synthesized: guns, doors, pickups, NOX's people (radio, not voices) and machines."""
from __future__ import annotations

import numpy as np

from . import synth as S

SR = S.SR
r = np.random.default_rng(77)


def T(d):
    return np.arange(int(d * SR)) / SR


def mixs(*parts):
    """Sounds laid over each other from the same start, however long each is."""
    n = max(len(x) for x in parts)
    out = np.zeros(n)
    for x in parts:
        out[:len(x)] += x
    return out


def after(sec, x):
    return np.concatenate([np.zeros(int(sec * SR)), x])


def noise(d):
    return r.uniform(-1, 1, int(d * SR))


def gunshot(body=140, crack=0.8, tail=0.18, low=1.0):
    t = T(0.6)
    n = len(t)
    nz = r.uniform(-1, 1, n)
    crk = S.hp(nz, 2500) * np.exp(-t * 60) * crack
    bang = S.lp(nz, 1800) * np.exp(-t / tail) * 1.2
    thump = np.sin(2 * np.pi * body * t * (1 + 0.8 * np.exp(-t * 40))) * np.exp(-t * 25) * low
    return S.soft(crk + bang + thump, 1.8) * 0.8


def coil():
    t = T(0.45)
    zap = np.sin(2 * np.pi * (2200 * np.exp(-t * 9) + 300) * t) * np.exp(-t * 14)
    return S.soft(mixs(gunshot(110, 0.6, 0.12) * 0.7, zap * 0.5, S.hp(noise(0.45), 5000) * np.exp(-t * 30) * 0.3))


def swing():
    t = T(0.25)
    return S.bp(noise(0.25), 400, 2500) * np.sin(np.pi * np.clip(t / 0.25, 0, 1)) ** 2 * 0.5


def zap():
    t = T(0.3)
    buzz = S.pulse(120 + 40 * np.sin(2 * np.pi * 30 * t), 0.3, len(t)) * np.exp(-t * 12)
    return S.soft(buzz * 0.6 + S.hp(noise(0.3), 3000) * np.exp(-t * 25) * 0.5, 2.0) * 0.7


def plasma():
    t = T(0.4)
    f = 900 * np.exp(-t * 6) + 200
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7) * 0.6 + S.bp(noise(0.4), 1500, 4000) * np.exp(-t * 15) * 0.2


def rocket():
    t = T(0.9)
    return mixs(S.lp(noise(0.9), 900) * np.minimum(1, t / 0.05) * np.exp(-t * 2.5) * 1.2, gunshot(70, 0.2, 0.2) * 0.5)


def explode(big=False):
    d = 2.2 if big else 1.3
    t = T(d)
    nz = noise(d)
    y = S.lp(nz, 600 if big else 900) * np.exp(-t / (0.7 if big else 0.35)) * 2.0
    y += np.sin(2 * np.pi * (40 + 70 * np.exp(-t * 8)) * t) * np.exp(-t * (2 if big else 4)) * 1.2
    y += S.hp(nz, 3000) * np.exp(-t * 20) * 0.4
    return S.soft(y, 1.5) * 0.9


def door(open_=True):
    t = T(0.6)
    hiss = S.bp(noise(0.6), 800, 5000) * np.sin(np.pi * np.clip(t / 0.5, 0, 1)) * 0.35
    motor = S.pulse(90 if open_ else 70, 0.5, len(t)) * 0.12 * np.sin(np.pi * np.clip(t / 0.55, 0, 1))
    clunk = np.zeros(len(t))
    k = int((0.5 if open_ else 0.48) * SR)
    seg = T(0.1)
    clunk[k:k + len(seg)] = np.sin(2 * np.pi * 85 * seg) * np.exp(-seg * 40) * 0.6
    return S.lp(motor, 600) + hiss + clunk


def locked():
    t = T(0.35)
    y = S.pulse(220, 0.5, len(t)) * ((t < 0.12) | (t > 0.18)) * (t < 0.3) * 0.25
    return S.lp(y, 2500)


def bump():
    t = T(0.12)
    return np.sin(2 * np.pi * 80 * t) * np.exp(-t * 40) * 0.5


def pushwall():
    t = T(1.4)
    grind = S.bp(noise(1.4), 80, 600) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t)) * np.minimum(1, t / 0.1) * np.exp(-t * 0.9)
    return S.soft(grind * 1.6) * 0.8


def lever():
    t = T(0.5)
    y = np.sin(2 * np.pi * 140 * t) * np.exp(-t * 30) * 0.6
    return mixs(y, S.metal_hit(70)[:len(t)] * 0.3)


def gate():
    t = T(1.6)
    rattle = S.bp(noise(1.6), 300, 2500) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 22 * t))) * 0.25
    return rattle * np.minimum(1, t / 0.1) * np.clip((1.6 - t) / 0.3, 0, 1)


def elevator():
    t = T(1.4)
    ding = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 2.5) for f in (1318.5, 1318.5 * 2.01)) * 0.25
    hum = S.lp(noise(1.4), 200) * 0.3 * np.minimum(1, t / 0.4)
    return ding + hum


def chime(notes, step=0.07, dur=0.6, gain=0.35):
    out = np.zeros(int((step * len(notes) + dur) * SR))
    for i, n in enumerate(notes):
        b = S.bell(n, dur)
        k = int(i * step * SR)
        out[k:k + len(b)] += b
    return out * gain


def click(f=1800, d=0.05):
    t = T(d)
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 90) * 0.4


def radio_chirp(alert=True):
    """A guard's radio keying up: squelch, a burst of garbled comms, squelch."""
    t = T(0.55)
    sq = S.bp(noise(0.55), 1200, 3800) * 0.25
    gate = ((t < 0.05) | ((t > 0.47) & (t < 0.52))).astype(float)
    talk = S.bp(S.pulse(160 + 60 * np.sin(2 * np.pi * 7 * t), 0.4, len(t)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 11 * t))),
                400, 2600) * ((t > 0.07) & (t < 0.45)) * 0.35
    beep = np.sin(2 * np.pi * (1400 if alert else 900) * t) * (t < 0.04) * 0.3
    return S.soft(sq * gate + talk + beep, 1.5)


def dog_bark(pain=False):
    t = T(0.3)
    f = (420 if not pain else 600) * np.exp(-t * 4)
    y = S.pulse(f, 0.25, len(t)) * np.exp(-t * 9)
    y = np.round(y * 5) / 5
    return S.lp(y, 3000) * 0.5 + S.bp(noise(0.3), 500, 1500) * np.exp(-t * 14) * 0.2


def bot_beep(up=True):
    t = T(0.3)
    f = 700 + (900 if up else -400) * t / 0.3
    return S.pulse(f, 0.5, len(t)) * np.exp(-t * 6) * 0.25


def horn(low=40):
    t = T(1.6)
    y = S.brass([low, low + 7, low + 12], 1.1, attack=0.08, bright=1.6, release=0.5)
    return S.soft(y[:len(t)] * 3.0, 1.8) * 0.8


def body_fall(crackle=True):
    t = T(0.8)
    thud = np.sin(2 * np.pi * 70 * t) * np.exp(-t * 18) * 0.8 + S.lp(noise(0.8), 400) * np.exp(-t * 20) * 0.6
    spark = S.hp(noise(0.8), 4000) * (r.random(len(t)) < 0.02) * np.exp(-t * 4) * 1.5 if crackle else 0
    return thud + spark


def armor_hit():
    t = T(0.25)
    return S.metal_hit(76)[:len(t)] * np.exp(-t * 8) * 0.6 + S.hp(noise(0.25), 2000) * np.exp(-t * 40) * 0.3


def player_hurt():
    t = T(0.3)
    return S.lp(noise(0.3), 700) * np.exp(-t * 14) * 0.7 + np.sin(2 * np.pi * 90 * t) * np.exp(-t * 20) * 0.5


def player_die():
    t = T(2.0)
    f = 300 * np.exp(-t * 1.6) + 30
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.2) * 0.5 + S.lp(noise(2.0), 300) * np.exp(-t * 2) * 0.4


def shield():
    t = T(0.4)
    return np.sin(2 * np.pi * (500 + 300 * np.sin(2 * np.pi * 40 * t)) * t) * np.exp(-t * 9) * 0.35


def codec_open():
    t = T(0.6)
    y = np.zeros(len(t))
    for i, f in enumerate((1760, 1318.5, 2093)):
        k = int(i * 0.09 * SR)
        seg = T(0.08)
        y[k:k + len(seg)] += np.sin(2 * np.pi * f * seg) * 0.25 * np.minimum(1, (0.08 - seg) / 0.02)
    y += S.bp(noise(0.6), 2000, 6000) * np.exp(-t * 8) * 0.15
    return y


def codec_close():
    t = T(0.3)
    return np.sin(2 * np.pi * (1318.5 - 600 * t / 0.3) * t) * np.exp(-t * 10) * 0.25


def pickup_treasure(k):
    notes = {"ram": (84, 88), "cpu": (84, 88, 91), "gpu": (84, 88, 91, 96), "core": (79, 84, 88, 91, 96, 100)}[k]
    return chime(notes, 0.055, 0.5, 0.3)


EFFECTS = {
    "pistol": lambda: gunshot(150, 0.8, 0.14),
    "smg": lambda: gunshot(170, 0.6, 0.08, 0.8) * 0.85,
    "coilgun": coil,
    "swing": swing, "zap": zap,
    "enemy_shot": lambda: S.lp(gunshot(130, 0.7, 0.12), 5000) * 0.8,
    "chaingun": lambda: gunshot(100, 0.9, 0.06, 1.2),
    "plasma": plasma, "rocket": rocket,
    "explode": lambda: explode(False), "explode_big": lambda: explode(True),
    "fizzle": lambda: S.hp(noise(0.2), 2000) * np.exp(-T(0.2) * 20) * 0.4,
    "door_open": lambda: door(True), "door_close": lambda: door(False),
    "locked": locked, "bump": bump, "pushwall": pushwall, "lever": lever, "gate": gate, "elevator": elevator,
    "switch": lambda: mixs(click(900, 0.08), click(1400, 0.05) * 0.5),
    "ammo": lambda: mixs(click(1500), after(0.06, click(2200))),
    "health": lambda: chime((76, 83), 0.08, 0.5, 0.3),
    "oneup": lambda: chime((72, 76, 79, 84, 88, 91, 96), 0.06, 0.8, 0.3),
    "weapon": lambda: mixs(chime((60, 67, 72), 0.05, 0.4, 0.3), click(600, 0.1)),
    "key": lambda: chime((88, 93, 100), 0.07, 0.5, 0.3),
    "treasure_ram": lambda: pickup_treasure("ram"), "treasure_cpu": lambda: pickup_treasure("cpu"),
    "treasure_gpu": lambda: pickup_treasure("gpu"), "treasure_core": lambda: pickup_treasure("core"),
    "meow": lambda: S.meow() * 0.5,
    "player_hurt": player_hurt, "player_die": player_die,
    "alert_man": lambda: radio_chirp(True), "alert_dog": lambda: dog_bark(), "alert_bot": lambda: bot_beep(True),
    "alert_big": lambda: horn(36),
    "hurt_man": armor_hit, "hurt_dog": lambda: dog_bark(True), "hurt_bot": lambda: mixs(armor_hit() * 0.8, bot_beep(False) * 0.5),
    "hurt_big": armor_hit,
    "die_man": lambda: mixs(body_fall(), radio_chirp(False) * 0.4), "die_dog": lambda: mixs(body_fall(), dog_bark(True) * 0.6),
    "die_bot": lambda: explode(False) * 0.6, "die_big": lambda: explode(True),
    "bite": lambda: mixs(S.bp(noise(0.15), 300, 3000) * np.exp(-T(0.15) * 30), dog_bark() * 0.4),
    "snap": lambda: click(300, 0.08) * 0.8,
    "clang": lambda: S.metal_hit(64)[:int(0.6 * SR)] * 0.5,
    "shield": shield, "spawn": lambda: bot_beep(True) * 0.8,
    "codec_open": codec_open, "codec_close": codec_close,
    "menu_move": lambda: click(1200, 0.04), "menu_select": lambda: chime((76, 83), 0.06, 0.3, 0.25),
    "tally_tick": lambda: click(2400, 0.03) * 0.6, "tally_bonus": lambda: chime((83, 88, 95), 0.05, 0.4, 0.3),
    "thunder": lambda: S.thunder() * 0.5,
}


def render(name) -> np.ndarray:
    y = np.asarray(EFFECTS[name](), np.float64)
    peak = np.abs(y).max() + 1e-9
    if peak > 0.98:
        y = y / peak * 0.98
    return y.astype(np.float32)
