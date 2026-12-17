"""Give Kaia her voice: every line she speaks, rendered once with Kokoro, paced like a person talks.

Kokoro says words well but runs sentences together. So each line is rendered whole (its intonation intact),
then opened up at the punctuation, using Kokoro's own word timings: a breath after a full stop, a beat at a comma,
a long hold on "...". Each gap varies a little, as a person's do. The pace follows the line's mood.

Out of it, for each line id, into assets/voice/:
    <id>.ogg    her voice (briefings clean, radio calls through an earpiece)
    <id>.json   when each word starts and ends, and how loud she is, for the typing and her lips

It needs ffmpeg and a Python with kokoro and soundfile installed (pip install kokoro soundfile); the game's own
venv doesn't need them:

    python tools/voice_build.py                       # every line
    python tools/voice_build.py --only pro_1 b0_1     # some lines
    python tools/voice_build.py --variant b           # slower, longer pauses
    python tools/voice_build.py --sample DIR          # the audition script, as an mp3 in DIR
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from kaia_ascent.game import story  # noqa: E402

SR = 24000
OUT = ROOT / "assets" / "voice"

# Who she is: Kokoro's Emma (British), a semitone lower.
VOICE = dict(name="bf_emma", lang="b", semitones=-1.0)

# How fast she talks, by mood (Kokoro's 1.0 is brisk). Radio calls in a fight run a little quicker.
SPEED = dict(grim=0.84, sad=0.82, serious=0.86, worried=0.88, neutral=0.88, curious=0.88, warm=0.85,
             confident=0.89, smirk=0.89, happy=0.9, frustrated=0.9, angry=0.93)
RADIO_SPEED = 1.04

# Silence added after punctuation, in seconds, before a little variation.
PAUSE = {".": 0.42, "!": 0.36, "?": 0.46, "...": 0.66, ",": 0.17, ";": 0.3, ":": 0.28, "-": 0.22}

VARIANTS = {"a": dict(speed=1.0, pause=1.0), "b": dict(speed=0.95, pause=1.3)}

# Names her phonemiser would spell out or get wrong. The word's letters stay, so timings map back to the text.
SAY = {
    "HEGEMON": "hˈɛʤəmɒn", "NOX": "nˈɒks", "KAIA-opolis": "kˈIəˈɒpəlˌɪs", "KAIA": "kˈIə", "R&D": "ˌɑː ən dˈiː",
    "Mrrp": "mˈɜːɹp",
}

CODEC = "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=90,loudnorm=I=-16:TP=-1.5"
RADIO = ("highpass=f=320,lowpass=f=3400,acompressor=threshold=-24dB:ratio=4:attack=2:release=60,"
         "acrusher=bits=11:mix=0.25:mode=log,loudnorm=I=-17:TP=-1.5")


def lines():
    """(id, mood, text, chain) for everything Kaia says."""
    out = []
    codec = list(story.PROLOGUE) + list(story.DIFFICULTY_LINES) + list(story.GAME_OVER) + list(story.ENDING)
    codec += [story.ENDING_ALL_PIXELS]
    for v in story.BRIEF.values():
        codec += v
    for v in story.DEBRIEF.values():
        codec += v
    out += [(i, m, t, "codec") for i, m, t in codec]
    out += [(i, m, t, "radio") for i, (m, t) in story.RADIO.items()]
    out += [(i, m, t, "radio") for i, m, t in story.DEATH]
    return out


def speech(text):
    """The text with Kokoro's inline pronunciations for the names it would get wrong."""
    for word in sorted(SAY, key=len, reverse=True):
        text = re.sub(rf"(?<![\w\[]){re.escape(word)}(?![\w\]])", f"[{word}](/{SAY[word]}/)", text)
    return text


class Voice:
    def __init__(self):
        import torch
        from kokoro import KPipeline
        torch.set_num_threads(max(2, (os.cpu_count() or 4) // 2))
        self.pipe = KPipeline(lang_code=VOICE["lang"], repo_id="hexgrad/Kokoro-82M")

    def say(self, text, speed):
        """Audio and [(token text, start, end)] for a line, the chunks Kokoro splits it into joined."""
        audio, toks, off = [], [], 0.0
        for r in self.pipe(speech(text), voice=VOICE["name"], speed=speed):
            a = r.audio.numpy()
            for t in r.tokens:
                if t.start_ts is not None and t.end_ts is not None:
                    toks.append((t.text, off + t.start_ts, off + t.end_ts))
            audio.append(a)
            off += len(a) / SR
        return np.concatenate(audio), toks


def pause_for(tok):
    if "..." in tok or "…" in tok:
        return PAUSE["..."]
    for ch in reversed(tok):
        if ch in PAUSE:
            return PAUSE[ch]
    return 0.0


def open_up(y, toks, k_pause, rng):
    """Add silence after punctuation, cut where she's quietest; return audio and the moved timings."""
    cuts = []
    for i, (text, t0, t1) in enumerate(toks[:-1]):
        p = pause_for(text) if not any(c.isalnum() for c in text) else 0.0
        if p <= 0:
            continue
        nxt = next((s for tx, s, e in toks[i + 1:] if any(c.isalnum() for c in tx)), None)
        if nxt is None:
            continue
        lo, hi = int(max(0, t1 - 0.04) * SR), int(min(len(y) / SR, nxt + 0.03) * SR)
        if hi - lo > 240:                                      # the quietest 5 ms in the gap
            win = np.convolve(np.abs(y[lo:hi]), np.ones(120) / 120, mode="valid")
            at = lo + int(np.argmin(win)) + 60
        else:
            at = int(t1 * SR)
        cuts.append((at, p * k_pause * rng.uniform(0.85, 1.2)))
    out, last, shift = [], 0, []
    fade = int(0.008 * SR)
    for at, secs in cuts:
        seg = y[last:at].copy()
        if len(seg) > fade:
            seg[-fade:] *= np.cos(np.linspace(0, np.pi / 2, fade)) ** 2
        out.append(seg)
        out.append(np.zeros(int(secs * SR), np.float32))
        shift.append((at / SR, secs))
        last = at
    tail = y[last:].copy()
    if cuts and len(tail) > fade:
        tail[:fade] *= np.sin(np.linspace(0, np.pi / 2, fade)) ** 2
    out.append(tail)

    def moved(t):                     # a word that starts just before a cut belongs after the pause
        return t + sum(s for at, s in shift if at <= t + 0.045)
    return np.concatenate(out), [(tx, moved(a), moved(b)) for tx, a, b in toks]


def word_spans(text, toks):
    """[char start, char end, t0, t1] for each spoken token, found in order in the line's text."""
    spans, cur = [], 0
    for tx, t0, t1 in toks:
        if not tx.strip():
            continue
        i = text.find(tx, cur)
        if i < 0:
            i = text.lower().find(tx.lower(), cur)
        if i < 0 or i - cur > 24:
            continue
        spans.append([i, i + len(tx), round(t0, 3), round(t1, 3)])
        cur = i + len(tx)
    return spans


def envelope(y, rate=50):
    hop = SR // rate
    n = len(y) // hop
    rms = np.sqrt(np.mean(y[:n * hop].reshape(n, hop) ** 2, axis=1))
    top = np.percentile(rms[rms > 1e-4], 95) if (rms > 1e-4).any() else 1.0
    return [int(v) for v in np.clip(rms / top * 100, 0, 100)]


def ffmpeg(y, chain, out, fmt):
    k = 2 ** (VOICE["semitones"] / 12)
    pitch = f"asetrate={SR}*{k:.5f},aresample={SR},atempo={1 / k:.5f}," if VOICE["semitones"] else ""
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        sf.write(f.name, y, SR)
        codec = {"ogg": ["-c:a", "libvorbis", "-q:a", "5"], "mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
                 "wav": ["-c:a", "pcm_s16le"]}[fmt]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", pitch + chain, "-ar", "44100",
                        "-ac", "1", *codec, str(out)], check=True)


def render(v, lid, mood, text, chain, variant, rng):
    var = VARIANTS[variant]
    speed = SPEED.get(mood, 0.88) * var["speed"] * (RADIO_SPEED if chain == "radio" else 1.0)
    y, toks = v.say(text, speed)
    y, toks = open_up(y, toks, var["pause"], rng)
    y = np.concatenate([np.zeros(int(0.06 * SR), np.float32), y, np.zeros(int(0.12 * SR), np.float32)])
    toks = [(tx, a + 0.06, b + 0.06) for tx, a, b in toks]
    timing = dict(dur=round(len(y) / SR, 3), words=word_spans(text, toks), env=envelope(y))
    return y, timing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--variant", default="a", choices=sorted(VARIANTS))
    ap.add_argument("--sample")
    a = ap.parse_args()
    v = Voice()
    rng = random.Random(7)
    if a.sample:
        script = [("s1", "serious", "Static. You awake? Good. Don't talk, just listen. This channel's borrowed.", "codec"),
                  ("s2", "frustrated", "Every stick of RAM, every GPU, every wafer off every line. Ever wonder why your "
                                       "upgrade costs a kidney? That's HEGEMON, eating.", "codec"),
                  ("s3", "warm", "Static. Whatever happens up there... thank you for climbing.", "codec"),
                  ("s4", "worried", "Hound! Back up and keep firing.", "radio")]
        parts = []
        for lid, mood, text, chain in script:
            y, _ = render(v, lid, mood, text, chain, a.variant, rng)
            tmp = Path(a.sample) / f"_{lid}.wav"
            ffmpeg(y, CODEC if chain == "codec" else RADIO, tmp, "wav")
            z, _ = sf.read(tmp)
            tmp.unlink()
            if chain == "radio":
                n = int(0.09 * 44100)
                z = np.concatenate([np.random.default_rng(3).normal(0, 0.05, n) * np.linspace(1, 0, n), z])
            parts += [z, np.zeros(int(0.9 * 44100))]
        y = np.concatenate(parts[:-1]).astype(np.float32)
        wav = Path(a.sample) / f"_emma_{a.variant}.wav"
        sf.write(wav, y, 44100)
        out = Path(a.sample) / f"kaia-voice-emma-paced-{a.variant}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libmp3lame", "-q:a", "2",
                        str(out)], check=True)
        wav.unlink()
        print(out, round(len(y) / 44100, 1), "s")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [ln for ln in lines() if not a.only or ln[0] in a.only]
    for n, (lid, mood, text, chain) in enumerate(todo, 1):
        y, timing = render(v, lid, mood, text, chain, a.variant, rng)
        ffmpeg(y, CODEC if chain == "codec" else RADIO, OUT / f"{lid}.ogg", "ogg")
        (OUT / f"{lid}.json").write_text(json.dumps(timing, separators=(",", ":")))
        print(f"[{n}/{len(todo)}] {lid:16} {timing['dur']:5.1f}s  {len(timing['words'])} words", flush=True)
    (OUT / "voice.json").write_text(json.dumps(dict(voice=VOICE, variant=a.variant, speed=SPEED, pause=PAUSE),
                                               indent=1))


if __name__ == "__main__":
    main()
