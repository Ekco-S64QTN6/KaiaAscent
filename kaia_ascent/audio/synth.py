"""Instruments for a city at night: brass that swells, a choir in the reverb, deep sub, slow heavy
drums, bells, a lonely lead with a long echo, rain. All numpy and scipy, mono voices placed into a
stereo mix with sends to one big hall.

A few helpers (polyBLEP saw and pulse, the rain, the thunder, the meow) come from the KAIA intro's
cracktro.py; the rest is new.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, fftconvolve, lfilter

SR = 44100
rng = np.random.default_rng(1986)


def n2f(n):
    return 440.0 * 2 ** ((np.asarray(n, np.float64) - 69) / 12)


def polyblep(t, dt):
    y = np.zeros_like(t)
    a = t < dt
    x = t[a] / dt[a]
    y[a] = x + x - x * x - 1
    b = t > 1 - dt
    x = (t[b] - 1) / dt[b]
    y[b] = x * x + x + x + 1
    return y


def saw(freq, n, phase0=0.0):
    dt = np.broadcast_to(np.asarray(freq, np.float64), (n,)) / SR
    ph = (phase0 + np.cumsum(dt)) % 1.0
    return 2 * ph - 1 - polyblep(ph, dt)


def pulse(freq, duty, n):
    dt = np.broadcast_to(np.asarray(freq, np.float64), (n,)) / SR
    ph = np.cumsum(dt) % 1.0
    y = np.where(ph < duty, 1.0, -1.0) + polyblep(ph, dt) - polyblep((ph - duty) % 1.0, dt)
    return y - (2 * duty - 1)


def sine(freq, n, phase0=0.0):
    f = np.broadcast_to(np.asarray(freq, np.float64), (n,))
    return np.sin(2 * np.pi * (np.cumsum(f) / SR) + phase0)


def lp(x, fc, order=2):
    b, a = butter(order, min(max(fc, 20), SR * 0.45) / (SR / 2))
    return lfilter(b, a, x)


def hp(x, fc, order=2):
    b, a = butter(order, min(fc, SR * 0.45) / (SR / 2), "high")
    return lfilter(b, a, x)


def bp(x, lo, hi, order=2):
    b, a = butter(order, [lo / (SR / 2), min(hi, SR * 0.45) / (SR / 2)], "band")
    return lfilter(b, a, x)


def env(n, a, r, curve=1.0):
    """Attack `a` seconds, hold, release `r` seconds at the end of n samples."""
    t = np.arange(n) / SR
    na = max(1e-4, a)
    e = np.minimum(1.0, t / na) ** curve
    tail = (n / SR - t)
    e *= np.clip(tail / max(r, 1e-4), 0, 1) ** 1.5
    return e


def decay(n, tau):
    return np.exp(-np.arange(n) / SR / tau)


def soft(x, k=1.5):
    return np.tanh(x * k) / np.tanh(k)


# ── voices ──────────────────────────────────────────────────────────────


def brass(notes, dur, attack=0.5, bright=1.0, release=1.4):
    """A big analogue brass swell: detuned saws, a filter that opens as the note grows, vibrato late."""
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    vib = 1 + 0.0045 * np.sin(2 * np.pi * 5.1 * t) * np.clip((t - 0.5) / 0.8, 0, 1)
    for note in notes:
        f = n2f(note)
        osc = saw(f * vib * 1.0025, n, rng.random()) + saw(f * vib * 0.9972, n, rng.random()) \
            + 0.5 * pulse(f * vib * 0.5, 0.42, n)
        dark = lp(osc, f * 1.6 + 180)
        lit = lp(osc, min(f * 7 * bright + 600, 7000))
        swell = np.clip(t / attack, 0, 1) ** 1.6 * (0.62 + 0.38 * np.exp(-np.maximum(t - attack, 0) / 0.9))
        y += dark * (1 - swell) + lit * swell
    amp = env(n, attack * 0.4, release)
    return y * amp / max(1, len(notes)) * 0.7


def pad(notes, dur, cutoff=1300, attack=1.4, release=2.2):
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for note in notes:
        for det, rate in ((-0.11, 0.37), (0.0, 0.51), (0.1, 0.29)):
            wob = 1 + 0.0016 * np.sin(2 * np.pi * rate * t + rng.random() * 6)
            y += saw(n2f(note + det) * wob, n, rng.random())
    y = lp(y, cutoff, order=2)
    return y * env(n, attack, release) / (len(notes) * 3) * 0.9


def choir(notes, dur, vowel="ah", attack=1.6, release=2.4):
    """Voices with no words: a buzz through three formants, a slow vibrato."""
    F = {"ah": ((700, 1.0), (1150, 0.55), (2700, 0.18)), "oo": ((330, 1.0), (850, 0.35), (2300, 0.08)),
         "eh": ((520, 1.0), (1700, 0.45), (2550, 0.2))}[vowel]
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    src = np.zeros(n)
    for note in notes:
        for det in (-0.07, 0.06):
            vib = 1 + 0.006 * np.sin(2 * np.pi * (4.6 + det * 3) * t + rng.random() * 6)
            src += pulse(n2f(note + det) * vib, 0.3, n)
    y = sum(g * bp(src, f * 0.88, f * 1.12) for f, g in F)
    return y * env(n, attack, release) / len(notes) * 0.8


def sub(note, dur, release=0.6):
    n = int((dur + release) * SR)
    y = sine(n2f(note), n) + 0.25 * sine(n2f(note + 12), n)
    return soft(y * env(n, 0.02, release), 1.4) * 0.9


def bass_pluck(note, dur=0.16, cutoff=1600):
    """A sequencer bass note: saw and square, a filter that snaps shut."""
    n = int((dur + 0.08) * SR)
    f = n2f(note)
    osc = saw(f, n) * 0.7 + pulse(f, 0.5, n) * 0.3
    e = np.exp(-np.arange(n) / SR / 0.06)
    y = lp(osc, 180 + f) * (1 - e) + lp(osc, cutoff) * e
    return (y + 0.6 * sine(f, n)) * env(n, 0.003, 0.05) * 0.6


def kick(boom=0.55):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = 42 + 85 * np.exp(-t * 22) + 160 * np.exp(-t * 160)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / boom * 2.2)
    c = int(0.004 * SR)
    y[:c] += rng.uniform(-1, 1, c) * np.linspace(0.5, 0, c)
    return soft(y, 2.0)


def snare():
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    nz = bp(rng.uniform(-1, 1, n), 900, 9000) * np.exp(-t * 11)
    body = np.sin(2 * np.pi * (175 + 40 * np.exp(-t * 30)) * t) * np.exp(-t * 22)
    return nz * 0.8 + body * 0.7


def clap_big():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    e = np.zeros(n)
    for off in (0.0, 0.011, 0.023):
        e += (t >= off) * np.exp(-np.maximum(t - off, 0) / 0.006)
    e += (t >= 0.034) * np.exp(-np.maximum(t - 0.034, 0) / 0.12) * 0.8
    return bp(rng.uniform(-1, 1, n) * e, 700, 3600) * 2.0


def hat(open_=False):
    n = int((0.3 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    return hp(rng.uniform(-1, 1, n), 8000) * np.exp(-t * (12 if open_ else 80))


def metal_hit(note=60):
    """A struck girder: inharmonic partials, a long ring."""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    f = n2f(note)
    y = sum(np.sin(2 * np.pi * f * r * t) * np.exp(-t * (2.5 + r)) for r in (1.0, 2.76, 5.4, 8.93))
    return y * 0.4 + hp(rng.uniform(-1, 1, n), 3000) * np.exp(-t * 30) * 0.3


def tom(note):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    f = n2f(note) * (1 + 0.6 * np.exp(-t * 25))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6)


def bell(note, dur=3.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = n2f(note)
    idx = 3.0 * np.exp(-t / 0.5)
    y = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * 3.5 * f * t))
    y += 0.3 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t / 0.6)
    return y * np.exp(-t / (dur * 0.33)) * np.minimum(1, t / 0.002) * 0.5


def lead(phrase, step, glide=0.07, cutoff=2600):
    """A lead line: [(start_step, note, length_steps)], gliding note to note, vibrato on held notes."""
    end = max(s + ln for s, _, ln in phrase)
    n = int((end * step + 1.5) * SR)
    t = np.arange(n) / SR
    freq = np.zeros(n)
    amp = np.zeros(n)
    prev = None
    for s, note, ln in phrase:
        i0, i1 = int(s * step * SR), int((s + ln) * step * SR)
        f = n2f(note)
        seg = np.full(i1 - i0, f)
        if prev is not None:
            g = min(int(glide * SR), i1 - i0)
            seg[:g] = prev + (f - prev) * (1 - np.exp(-np.arange(g) / (g / 4 + 1)))
        freq[i0:i1] = seg
        a = np.ones(i1 - i0)
        a[:int(0.015 * SR)] = np.linspace(0, 1, int(0.015 * SR))[:i1 - i0]
        r = min(len(a), int(0.08 * SR))
        a[-r:] *= np.linspace(1, 0.2, r)
        amp[i0:i1] = a
        prev = f
    held = uniform_filter1d((amp > 0.5).astype(np.float64), int(0.4 * SR))
    freq = np.where(freq > 0, freq, np.maximum.accumulate(freq))
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.4 * t) * np.clip(held * 1.6 - 0.6, 0, 1)
    f = np.maximum(freq, 20) * vib
    y = saw(f, n) * 0.55 + sine(f, n) * 0.5 + saw(f * 1.004, n) * 0.3
    y = lp(y, cutoff)
    amp = uniform_filter1d(amp, 200)
    return y * amp * 0.5


def rain(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    hiss = bp(rng.uniform(-1, 1, n), 2500, 9000) * 0.25
    drops = np.zeros(n)
    k = np.arange(400)
    for i in rng.integers(0, n - 400, int(dur * 70)):
        drops[i:i + 400] += rng.uniform(0.2, 1) * np.exp(-k / 45) * np.sin(k * rng.uniform(0.3, 0.9))
    return (hiss + hp(drops, 900) * 0.5) * np.minimum(1, np.minimum(t / 1.0, (dur - t) / 1.0))


def thunder(dur=4.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    e = np.minimum(1, t / 0.15) * np.exp(-t / 1.3)
    rumble = lp(lp(rng.normal(0, 1, n), 140), 140) * 6
    crack = hp(rng.uniform(-1, 1, n), 1800) * np.exp(-t * 12) * 0.3
    return rumble * e + crack


def riser(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = rng.uniform(-1, 1, n)
    parts = [bp(nz, 200 * (30 ** (k / 8)), 400 * (30 ** (k / 8))) for k in range(8)]
    w = t / dur * 7
    y = sum(p * np.clip(1 - np.abs(w - k), 0, 1) for k, p in enumerate(parts))
    return y * (t / dur) ** 2


def impact():
    """The floor dropping out: a sub boom and a long dark noise tail."""
    n = int(4.0 * SR)
    t = np.arange(n) / SR
    f = 30 + 60 * np.exp(-t * 6)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 1.2)
    tail = lp(rng.normal(0, 1, n), 400) * np.exp(-t / 1.0) * 0.6
    return soft(boom * 1.4 + tail, 1.3)


def meow():
    dur = 0.46
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 560 + 520 * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4
    y = pulse(f, 0.3, n) * (0.65 + 0.35 * np.sin(2 * np.pi * 34 * t))
    return np.round(y * 6) / 6 * np.minimum(1, np.minimum(t / 0.02, (dur - t) / 0.12))


# ── the mix ─────────────────────────────────────────────────────────────


def hall_ir(seconds=4.2, predelay=0.03, seed=3, damp=3500):
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = []
    for ch in range(2):
        nz = r.normal(0, 1, n) * np.exp(-t * 6.9 / seconds)
        nz = lp(nz, damp)
        nz = np.concatenate([np.zeros(int(predelay * SR)), nz])
        out.append(nz / np.sqrt(np.sum(nz ** 2)))
    return out


class Mix:
    """A stereo bed: dry, a hall send, an echo send, and a bus the kick ducks."""

    def __init__(self, seconds, bpm=90):
        self.n = int(seconds * SR)
        self.bpm = bpm
        self.dry = np.zeros((2, self.n))
        self.duck = np.zeros((2, self.n))
        self.rev = np.zeros((2, self.n))
        self.echo = np.zeros((2, self.n))
        self.kicks = np.zeros(self.n)

    def add(self, sig, t, gain=1.0, pan=0.0, rev=0.15, echo=0.0, ducked=False):
        i = int(t * SR)
        if i >= self.n or i + len(sig) <= 0:
            return
        j = min(self.n, i + len(sig))
        s = sig[:j - i] * gain
        lg, rg = math.cos((pan + 1) * math.pi / 4) * 1.414, math.sin((pan + 1) * math.pi / 4) * 1.414
        bus = self.duck if ducked else self.dry
        bus[0, i:j] += s * lg
        bus[1, i:j] += s * rg
        if rev:
            self.rev[0, i:j] += s * lg * rev
            self.rev[1, i:j] += s * rg * rev
        if echo:
            self.echo[0, i:j] += s * lg * echo
            self.echo[1, i:j] += s * rg * echo

    def kick_at(self, t, sig, gain=1.0, rev=0.08):
        self.add(sig, t, gain, 0.0, rev)
        i = int(t * SR)
        k = min(self.n - i, int(0.45 * SR))
        if k > 0:
            self.kicks[i:i + k] = np.maximum(self.kicks[i:i + k], np.exp(-np.arange(k) / SR / 0.16))

    def render(self, ir=None, echo_time=None, echo_fb=0.42, loop=True, level=0.9, hall=1.0):
        out = self.dry.copy()
        out += self.duck * (1 - 0.55 * self.kicks)
        if echo_time is None:
            echo_time = 60 / self.bpm * 0.75
        d = int(echo_time * SR)
        if self.echo.any():
            e = np.zeros_like(self.echo)
            g = 1.0
            for k in range(1, 9):
                g *= echo_fb
                sh = d * k
                if sh >= self.n:
                    break
                src = lp(self.echo[k % 2], 3200 - 250 * k)
                e[(k + 1) % 2, sh:] += src[:self.n - sh] * g
            out += e
            self.rev += e * 0.35
        if self.rev.any():
            ir = ir or hall_ir()
            for ch in range(2):
                wet = fftconvolve(self.rev[ch], ir[ch])
                if loop:      # the hall's tail wraps round to the start, so the loop is seamless
                    tail = wet[self.n:]
                    wet = wet[:self.n].copy()
                    k = min(len(tail), self.n)
                    wet[:k] += tail[:k]
                out[ch] += wet[:self.n] * hall
        out = hp(out, 28)
        peak = np.percentile(np.abs(out), 99.95) + 1e-9
        out = soft(out / peak * 0.95, 1.2) * level
        return out.astype(np.float32)
