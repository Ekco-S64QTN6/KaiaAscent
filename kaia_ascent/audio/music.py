"""The score: rain on glass and brass in the dark. Every piece is composed here as data and
rendered with synth.py; nothing is sampled or borrowed.

    title      NOX SPIRE          E minor, 68 BPM: the city from the outside, and the climb ahead
    codec      OPEN CHANNEL       E minor, 64 BPM: under Kaia's briefings
    floor_a    COLD LOBBY         A minor, 92 BPM: the lower floors
    floor_b    HEAT SINK          F# phrygian, 96 BPM: the servers and the labs
    floor_c    BOARD OF ONE       C minor, 84 BPM: the executive floor
    roof       ROOFTOP            B minor, 78 BPM: the maze in the rain
    boss       HEGEMON            G minor, 108 BPM: the war-frame
    tally      FLOOR CLEAR        a sting
    death      FLATLINE           a sting
    ending     DAWN, MAYBE        E minor to E major: after
"""
from __future__ import annotations

import numpy as np

from . import synth as S

LOOPED = {"title", "codec", "floor_a", "floor_b", "floor_c", "roof", "boss"}

# chord voicings (pad register) and roots (sub register)
CH = {
    "Em9": ([52, 55, 59, 62, 66], 28), "Cmaj7": ([48, 55, 59, 64], 36), "Am9": ([45, 52, 55, 59, 60], 33),
    "B7sus": ([47, 52, 54, 57], 35), "B7": ([47, 51, 54, 57], 35), "G": ([43, 50, 55, 59], 31),
    "D": ([50, 54, 57, 62], 38), "Emaj": ([52, 56, 59, 64, 68], 28), "Bsus": ([47, 52, 54, 59], 35),
    "Am": ([57, 60, 64, 67], 33), "Fmaj7": ([53, 57, 60, 64], 29), "Dm7": ([50, 57, 60, 65], 38), "E7": ([52, 56, 59, 62], 28),
    "F#m": ([54, 57, 61, 66], 30), "Gmaj": ([55, 59, 62, 67], 31), "Ema": ([52, 56, 59, 64], 28),
    "Dmaj": ([50, 54, 57, 62], 38), "C#": ([49, 53, 56, 61], 37),
    "Cm": ([48, 55, 60, 63], 36), "Ab": ([44, 51, 56, 60], 32), "Fm": ([53, 56, 60, 65], 29), "Gdom": ([55, 59, 62, 65], 31),
    "Bm": ([47, 54, 59, 62], 35), "Gm7": ([43, 50, 55, 58, 62], 31), "Em7": ([52, 55, 59, 62], 28), "F#7": ([54, 58, 61, 64], 30),
    "Gm": ([55, 58, 62, 67], 31), "Eb": ([51, 55, 58, 63], 39), "Cmin": ([48, 55, 60, 63], 36), "D7": ([50, 54, 57, 60], 38),
}


def _beat(bpm):
    return 60.0 / bpm


def chords(mix, prog, bars_each, bar, start_bar=0, end_bar=None, gain=0.5, cutoff=1300, rev=0.35, sub=0.55,
           ducked=False, octave=0):
    for k, name in enumerate(prog):
        b = start_bar + k * bars_each
        if end_bar is not None and b >= end_bar:
            break
        notes, root = CH[name]
        dur = bars_each * bar
        mix.add(S.pad([n + octave for n in notes], dur, cutoff=cutoff), b * bar, gain, 0.0, rev, ducked=ducked)
        if sub:
            mix.add(S.sub(root, dur * 0.98), b * bar, sub, 0.0, 0.02)


def melody(mix, notes, bar, beat, start_bar, gain=0.32, rev=0.4, echo=0.35, pan=0.15, cutoff=2600, transpose=0):
    """notes: (bar, beat, midi, beats) relative to start_bar."""
    step = beat / 4
    phrase = [(int(round((b * 4 * 4 + bt * 4))), n + transpose, max(1, int(round(ln * 4)))) for b, bt, n, ln in notes]
    mix.add(S.lead(phrase, step, cutoff=cutoff), start_bar * bar, gain, pan, rev, echo)


def drums(mix, bar, beat, bars, start, pattern, gain=1.0, kickv=0.9, snarev=0.55, hatv=0.12, snare_rev=0.6,
          k=None, sn=None):
    """pattern: dict of 16-step strings for 'k', 's', 'h', 'o' ('x' hits, '.' rests)."""
    k = S.kick() if k is None else k
    sn = S.snare() if sn is None else sn
    hc, ho = S.hat(), S.hat(True)
    st = beat / 4
    for b in range(start, start + bars):
        t0 = b * bar
        for i in range(16):
            t = t0 + i * st
            if pattern.get("k", "")[i:i + 1] == "x":
                mix.kick_at(t, k, kickv * gain)
            if pattern.get("s", "")[i:i + 1] == "x":
                mix.add(sn, t, snarev * gain, 0.0, snare_rev)
            if pattern.get("h", "")[i:i + 1] == "x":
                mix.add(hc, t, hatv * gain * (1.0 if i % 4 == 0 else 0.65), 0.25, 0.05)
            if pattern.get("o", "")[i:i + 1] == "x":
                mix.add(ho, t, hatv * 0.8 * gain, -0.25, 0.1)


def bells(mix, notes_by_bar, bar, beat, gain=0.17, seed=0):
    r = np.random.default_rng(seed)
    for b, notes in notes_by_bar:
        for k in range(3):
            n = int(r.choice(notes)) + 24
            mix.add(S.bell(n), b * bar + r.integers(0, 4) * beat + r.choice([0, beat / 2]), gain,
                    float(r.uniform(-0.6, 0.6)), 0.5, 0.35)


def brass_swells(mix, prog, bars_each, bar, bars, gain=0.42, attack=1.1, octave=12, every=1):
    for k, name in enumerate(prog):
        b = k * bars_each
        if b in bars:
            notes, _ = CH[name]
            mix.add(S.brass([n + octave for n in notes[:4]], bars_each * bar * 0.85, attack=attack), b * bar, gain,
                    0.0, 0.5)


def rain_bed(mix, seconds, gain=0.32):
    r = S.rain(seconds + 2.0)
    # loop: fold the faded ends over each other
    n = mix.n
    body = r[int(1.0 * S.SR):int(1.0 * S.SR) + n].copy()
    mix.add(body, 0.0, gain, 0.0, 0.05)


def thunder_at(mix, t, gain=0.6):
    mix.add(S.thunder(), t, gain, float(np.random.default_rng(int(t)).uniform(-0.5, 0.5)), 0.4)


# ═══ the pieces ═══════════════════════════════════════════════════════

TITLE_LEAD = [
    (0, 0, 64, 1), (0, 1, 67, 1), (0, 2, 71, 2), (1, 0, 74, 2.5), (1, 2.5, 72, 0.5), (1, 3, 71, 1),
    (2, 0, 76, 3), (2, 3, 74, 1), (3, 0, 71, 4),
    (4, 0, 72, 1.5), (4, 1.5, 71, 0.5), (4, 2, 69, 2), (5, 0, 64, 2), (5, 2, 69, 1), (5, 3, 71, 1),
    (6, 0, 69, 1.5), (6, 1.5, 67, 0.5), (6, 2, 66, 2), (7, 0, 71, 4),
    (8, 0, 71, 1), (8, 1, 76, 1), (8, 2, 78, 1), (8, 3, 79, 1), (9, 0, 78, 3), (9, 3, 76, 1),
    (10, 0, 79, 2), (10, 2, 76, 1), (10, 3, 74, 1), (11, 0, 76, 4),
    (12, 0, 72, 1), (12, 1, 76, 1), (12, 2, 81, 2), (13, 0, 79, 1.5), (13, 1.5, 78, 0.5), (13, 2, 76, 2),
    (14, 0, 75, 2), (14, 2, 78, 2), (15, 0, 71, 4),
]


def title():
    bpm = 68
    beat = _beat(bpm)
    bar = beat * 4
    bars = 24
    mix = S.Mix(bars * bar, bpm)
    prog = ["Em9", "Cmaj7", "Am9", "B7sus"] * 3
    rain_bed(mix, bars * bar, 0.3)
    chords(mix, prog, 2, bar, gain=0.55)
    brass_swells(mix, prog, 2, bar, {4, 8, 12, 16, 20}, gain=0.4)
    for b in range(0, bars, 2):
        if prog[b // 2] == "B7sus":
            mix.add(S.pad(CH["B7"][0], bar * 0.9, cutoff=1500), (b + 1) * bar, 0.4, 0.0, 0.35)
    bells(mix, [(b, CH[prog[b // 2]][0]) for b in range(0, bars, 2)], bar, beat, 0.15, seed=1)
    drums(mix, bar, beat, 16, 8, dict(k="x.....x...x.....", s="........x.......", h="..x...x...x...x."),
          kickv=0.85, snarev=0.5, snare_rev=0.9, hatv=0.09)
    melody(mix, TITLE_LEAD, bar, beat, 8, gain=0.3)
    mix.add(S.choir(CH["Em9"][0][:4], bar * 2), 16 * bar, 0.28, 0.0, 0.6)
    mix.add(S.choir(CH["Cmaj7"][0], bar * 2), 18 * bar, 0.28, 0.0, 0.6)
    mix.add(S.choir(CH["Am9"][0][:4], bar * 2), 20 * bar, 0.28, 0.0, 0.6)
    mix.add(S.choir(CH["B7"][0], bar * 2), 22 * bar, 0.28, 0.0, 0.6)
    thunder_at(mix, 0.5 * bar, 0.55)
    thunder_at(mix, 12.3 * bar, 0.5)
    return mix.render()


def codec():
    bpm = 64
    beat = _beat(bpm)
    bar = beat * 4
    bars = 16
    mix = S.Mix(bars * bar, bpm)
    prog = ["Em9", "Cmaj7", "Am9", "Bsus"] * 2
    chords(mix, prog, 2, bar, gain=0.5, cutoff=1000, sub=0.45)
    bells(mix, [(b, CH[prog[b // 2]][0]) for b in range(0, bars, 2)], bar, beat, 0.12, seed=5)
    k = S.kick(0.8)
    for b in range(bars):
        mix.kick_at(b * bar, k, 0.35)
        mix.kick_at(b * bar + beat * 0.6, k, 0.2)
    for b in (3, 11):
        mix.add(S.brass(CH["Cmaj7"][0], bar * 1.6, attack=1.6, bright=0.6), b * bar, 0.25, 0.0, 0.6)
    return mix.render(level=0.75)


FLOOR_A_LEAD = [
    (0, 0, 69, 1), (0, 1.5, 72, 0.5), (0, 2, 76, 1.5), (0, 3.5, 74, 0.5), (1, 0, 72, 2), (1, 2, 71, 2),
    (2, 0, 69, 1), (2, 1, 72, 1), (2, 2, 77, 2), (3, 0, 76, 3), (3, 3, 74, 1),
    (4, 0, 74, 1.5), (4, 1.5, 72, 0.5), (4, 2, 69, 2), (5, 0, 65, 2), (5, 2, 69, 2),
    (6, 0, 68, 2), (6, 2, 71, 2), (7, 0, 76, 4),
]


def seq_bass(mix, prog, bars_each, bar, beat, start, end, pattern=(0, 0, 12, 0, 0, 12, 0, 7), gain=0.5, cutoff=1400,
             div=2):
    st = beat / div
    per_bar = 4 * div
    for k, name in enumerate(prog):
        root = CH[name][1] + 12
        for bb in range(bars_each):
            b = k * bars_each + bb
            if not (start <= b < end):
                continue
            for i in range(per_bar):
                iv = pattern[i % len(pattern)]
                if iv is None:
                    continue
                note = root + iv
                mix.add(S.bass_pluck(note, st * 0.8, cutoff), b * bar + i * st, gain * (1.0 if i % 4 == 0 else 0.8),
                        0.0, 0.04, ducked=True)


def floor_a():
    bpm = 92
    beat = _beat(bpm)
    bar = beat * 4
    bars = 32
    mix = S.Mix(bars * bar, bpm)
    prog = ["Am", "Fmaj7", "Dm7", "E7"] * 4
    chords(mix, prog, 2, bar, gain=0.42, cutoff=1100, sub=0.5, ducked=True)
    seq_bass(mix, prog, 2, bar, beat, 4, 28, pattern=(0, 0, 12, 0, 0, 12, 0, 12, 0, 0, 12, 0, 7, 0, 12, 10),
             gain=0.42, div=4)
    beat_full = dict(k="x.....x...x.....", s="....x.......x...", h="xxxxxxxxxxxxxxxx", o="..x...x...x...x.")
    beat_half = dict(k="x.........x.....", s="........x.......", h="x.x.x.x.x.x.x.x.")
    drums(mix, bar, beat, 4, 0, dict(h="x...x...x...x..."), hatv=0.08)
    drums(mix, bar, beat, 8, 4, beat_half, kickv=0.9, snarev=0.5, hatv=0.09)
    drums(mix, bar, beat, 16, 12, beat_full, kickv=0.95, snarev=0.55, hatv=0.07)
    brass_swells(mix, prog, 2, bar, {8, 10, 12, 14, 20, 22, 24, 26}, gain=0.33, attack=0.35, octave=0)
    melody(mix, FLOOR_A_LEAD, bar, beat, 16, gain=0.24, cutoff=2200)
    bells(mix, [(b, CH[prog[b // 2]][0]) for b in range(12, 28, 2)], bar, beat, 0.1, seed=7)
    mix.add(S.riser(bar * 2), 26 * bar, 0.18, 0.0, 0.3)
    mix.add(S.impact(), 28 * bar, 0.35, 0.0, 0.4)
    return mix.render(level=0.85)


FLOOR_B_LEAD = [
    (0, 0, 66, 0.5), (0, 0.5, 67, 0.5), (0, 1, 69, 1), (0, 2, 73, 2), (1, 0, 71, 1), (1, 1, 69, 1), (1, 2, 67, 2),
    (2, 0, 66, 0.5), (2, 0.5, 67, 0.5), (2, 1, 69, 1), (2, 2, 74, 2), (3, 0, 73, 3), (3, 3, 66, 1),
]


def floor_b():
    bpm = 96
    beat = _beat(bpm)
    bar = beat * 4
    bars = 32
    mix = S.Mix(bars * bar, bpm)
    prog = ["F#m", "Gmaj", "F#m", "Ema", "Dmaj", "Ema", "F#m", "C#"] * 2
    chords(mix, prog, 2, bar, gain=0.36, cutoff=900, sub=0.45, ducked=True)
    for k, name in enumerate(prog):
        if 2 <= k * 2 < 30:
            mix.add(S.choir(CH[name][0], bar * 1.9, "oo"), k * 2 * bar, 0.22, 0.0, 0.5)
    seq_bass(mix, prog, 2, bar, beat, 2, 30, pattern=(0, 0, 12, 0, 1, 0, 12, 7), gain=0.46, cutoff=1000)
    drums(mix, bar, beat, 28, 2, dict(k="x...x...x...x...", s="....x.......x...", h="..x...x...x...x."),
          kickv=0.85, snarev=0.5, hatv=0.1)
    clank = S.metal_hit(58)
    for b in range(4, 30):
        mix.add(clank, b * bar + 3.5 * beat, 0.16, 0.5 if b % 2 else -0.5, 0.4)
    for b in range(8, 30, 4):
        for i, n in enumerate((50, 47, 45, 42)):
            mix.add(S.tom(n), (b + 1) * bar - beat + i * beat / 4, 0.4, -0.3 + 0.2 * i, 0.3)
    melody(mix, FLOOR_B_LEAD, bar, beat, 12, gain=0.22, cutoff=2000)
    melody(mix, FLOOR_B_LEAD, bar, beat, 20, gain=0.22, cutoff=2400, transpose=12)
    return mix.render(level=0.85)


FLOOR_C_LEAD = [
    (0, 0, 67, 1.5), (0, 1.5, 75, 0.5), (0, 2, 74, 1), (0, 3, 72, 1), (1, 0, 70, 3), (1, 3, 72, 1),
    (2, 0, 68, 1.5), (2, 1.5, 72, 0.5), (2, 2, 77, 2), (3, 0, 75, 2), (3, 2, 74, 2),
    (4, 0, 72, 1.5), (4, 1.5, 68, 0.5), (4, 2, 65, 2), (5, 0, 68, 2), (5, 2, 72, 2),
    (6, 0, 71, 2), (6, 2, 74, 2), (7, 0, 67, 4),
]


def floor_c():
    bpm = 84
    beat = _beat(bpm)
    bar = beat * 4
    bars = 32
    mix = S.Mix(bars * bar, bpm)
    prog = ["Cm", "Ab", "Fm", "Gdom"] * 4
    chords(mix, prog, 2, bar, gain=0.42, cutoff=1000, sub=0.55, ducked=True)
    brass_swells(mix, prog, 2, bar, {0, 4, 8, 12, 16, 20, 24, 28}, gain=0.36, attack=1.4, octave=0)
    drums(mix, bar, beat, 24, 4, dict(k="x.......x.x.....", s="........x.......", h="x...x...x...x..x"),
          kickv=0.85, snarev=0.5, snare_rev=0.8, hatv=0.08)
    bells(mix, [(b, CH[prog[b // 2]][0]) for b in range(0, bars, 2)], bar, beat, 0.14, seed=11)
    melody(mix, FLOOR_C_LEAD, bar, beat, 8, gain=0.25)
    melody(mix, FLOOR_C_LEAD, bar, beat, 20, gain=0.25, transpose=12, cutoff=3000)
    return mix.render(level=0.82)


def roof():
    bpm = 78
    beat = _beat(bpm)
    bar = beat * 4
    bars = 24
    mix = S.Mix(bars * bar, bpm)
    prog = ["Bm", "Gmaj", "Em7", "F#7"] * 3
    rain_bed(mix, bars * bar, 0.42)
    chords(mix, prog, 2, bar, gain=0.4, cutoff=900, sub=0.55)
    for b in range(4, bars):
        for i, n in enumerate((45, 45, 42)):
            mix.add(S.tom(n), b * bar + (0, 1.5, 3)[i] * beat, 0.42, -0.2 + 0.2 * i, 0.5)
    brass_swells(mix, prog, 2, bar, {6, 10, 14, 18, 22}, gain=0.32, attack=1.8, octave=0)
    for t in (1.3, 9.6, 17.2):
        thunder_at(mix, t * bar, 0.7)
    bells(mix, [(b, CH[prog[b // 2]][0]) for b in range(8, bars, 2)], bar, beat, 0.12, seed=13)
    return mix.render(level=0.85)


BOSS_LEAD = [
    (0, 0, 67, 1), (0, 1, 70, 1), (0, 2, 74, 2), (1, 0, 75, 1), (1, 1, 74, 1), (1, 2, 72, 1), (1, 3, 70, 1),
    (2, 0, 72, 1), (2, 1, 70, 1), (2, 2, 69, 1), (2, 3, 67, 1), (3, 0, 66, 2), (3, 2, 69, 1), (3, 3, 74, 1),
]


def boss():
    bpm = 108
    beat = _beat(bpm)
    bar = beat * 4
    bars = 32
    mix = S.Mix(bars * bar, bpm)
    prog = ["Gm", "Eb", "Cmin", "D7"] * 8
    for k, name in enumerate(prog):
        mix.add(S.choir(CH[name][0], bar * 0.95, "ah"), k * bar, 0.3, 0.0, 0.5, ducked=True)
        notes, root = CH[name]
        mix.add(S.sub(root, bar * 0.95), k * bar, 0.5, 0.0, 0.0)
        mix.add(S.brass([n for n in notes[:3]], beat * 0.9, attack=0.08, bright=1.4, release=0.4), k * bar, 0.4, 0.0, 0.4)
    for k, name in enumerate(prog):
        root = CH[name][1] + 12
        for i in range(8):
            n = root + (0, 0, 12, 0, 0, 12, 0, 7)[i]
            y = S.soft(S.bass_pluck(n, beat / 2 * 0.85, 2400) * 2.5, 2.0) * 0.4
            mix.add(y, k * bar + i * beat / 2, 0.5, 0.0, 0.03, ducked=True)
    pat = dict(k="x.....x.x.......", s="....x.......x...", h="x.xxx.xxx.xxx.xx", o="......x.......x.")
    drums(mix, bar, beat, bars, 0, pat, kickv=1.0, snarev=0.6, hatv=0.08, snare_rev=0.5)
    for b in range(3, bars, 4):
        for i, n in enumerate((52, 50, 47, 45, 43, 40, 38, 36)):
            mix.add(S.tom(n), b * bar + 2 * beat + i * beat / 4, 0.45, -0.4 + 0.1 * i, 0.3)
    melody(mix, BOSS_LEAD, bar, beat, 8, gain=0.26, cutoff=3200)
    melody(mix, BOSS_LEAD, bar, beat, 12, gain=0.26, cutoff=3200)
    melody(mix, BOSS_LEAD, bar, beat, 24, gain=0.28, cutoff=3600, transpose=12)
    melody(mix, BOSS_LEAD, bar, beat, 28, gain=0.28, cutoff=3600, transpose=12)
    return mix.render(level=0.9)


def tally():
    bpm = 70
    beat = _beat(bpm)
    mix = S.Mix(9.0, bpm)
    mix.add(S.brass(CH["Cmaj7"][0], 2.0, attack=0.6), 0.0, 0.5, 0.0, 0.5)
    mix.add(S.brass(CH["B7"][0], 1.9, attack=0.5), 2.1, 0.5, 0.0, 0.5)
    mix.add(S.pad(CH["Em9"][0], 3.5, cutoff=1500), 4.1, 0.55, 0.0, 0.5)
    mix.add(S.sub(28, 3.6), 4.1, 0.5, 0.0, 0.0)
    for i, n in enumerate((76, 79, 83, 86)):
        mix.add(S.bell(n), 4.1 + i * beat / 2, 0.15, -0.3 + 0.2 * i, 0.5, 0.3)
    return mix.render(loop=False, level=0.8)


def death():
    mix = S.Mix(7.0, 60)
    mix.add(S.impact(), 0.0, 0.8, 0.0, 0.3)
    mix.add(S.brass([40, 43, 47], 2.5, attack=0.2, bright=0.7), 0.05, 0.55, 0.0, 0.5)
    mix.add(S.brass([39, 42, 46], 2.5, attack=0.4, bright=0.5), 2.3, 0.45, 0.0, 0.6)
    mix.add(S.thunder(), 1.0, 0.45, 0.3, 0.3)
    return mix.render(loop=False, level=0.85)


def ending():
    bpm = 66
    beat = _beat(bpm)
    bar = beat * 4
    bars = 22
    mix = S.Mix(bars * bar + 4.0, bpm)
    prog = ["Cmaj7", "G", "D", "Em9"] * 4 + ["Cmaj7", "Am9", "Bsus", "Emaj"]
    for k, name in enumerate(prog[:20]):
        b = k if k < 16 else 16 + (k - 16) * 1.5
        each = 1 if k < 16 else 1.5
        notes, root = CH[name]
        mix.add(S.pad(notes, each * bar, cutoff=1500), b * bar, 0.5, 0.0, 0.4)
        mix.add(S.sub(root, each * bar), b * bar, 0.45, 0.0, 0.0)
    r = S.rain(12 * bar)
    mix.add(r * np.linspace(1, 0, len(r)) ** 1.5, 0.0, 0.32, 0.0, 0.05)
    melody(mix, TITLE_LEAD[:19], bar, beat, 4, gain=0.27)
    mix.add(S.choir(CH["Emaj"][0], 4 * bar, "ah", attack=2.0, release=4.0), 16 * bar + 4.5 * bar, 0.3, 0.0, 0.7)
    mix.add(S.brass(CH["Emaj"][0][:4], 3 * bar, attack=2.2, bright=0.8, release=3.0), 16 * bar + 4.5 * bar, 0.35, 0.0, 0.6)
    for i, n in enumerate((76, 80, 83, 88)):
        mix.add(S.bell(n, 4.0), (16 + 4.5) * bar + i * beat, 0.14, -0.3 + 0.2 * i, 0.6, 0.3)
    return mix.render(loop=False, level=0.85)


PIECES = dict(title=title, codec=codec, floor_a=floor_a, floor_b=floor_b, floor_c=floor_c, roof=roof, boss=boss,
              tally=tally, death=death, ending=ending)
