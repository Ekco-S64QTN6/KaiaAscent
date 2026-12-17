"""Render the score and the sound effects once, into the cache: `python -m kaia_ascent.audio.build`.

Music goes to Ogg Vorbis when ffmpeg is there (WAV otherwise); effects stay WAV, they are short.
The cache is keyed by a hash of the audio code, so changing a note renders it again.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import wave
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if sys.platform == "win32":
    CACHE_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "KaiaAscent" / "cache"
else:
    CACHE_ROOT = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "kaia-ascent"
# A packaged build (the Windows installer) ships the soundtrack already rendered, here.
BUNDLED = HERE.parent.parent / "assets" / "audio"


def version() -> str:
    h = hashlib.sha1()
    for f in sorted(HERE.glob("*.py")):
        if f.name in ("synth.py", "music.py", "sfx.py"):
            h.update(f.read_bytes())
    return h.hexdigest()[:10]


def cache_dir() -> Path:
    if (BUNDLED / "sfx").is_dir():
        return BUNDLED
    return CACHE_ROOT / f"audio-{version()}"


def write_wav(path: Path, y: np.ndarray, sr: int):
    y = np.asarray(y, np.float32)
    if y.ndim == 1:
        y = np.stack([y, y])
    pcm = (np.clip(y.T, -1, 1) * 32767).astype("<i2")
    tmp = path.with_suffix(".part")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    tmp.replace(path)


def _render_music(name: str, out: str) -> str:
    os.nice(5)
    from . import music, synth
    y = music.PIECES[name]()
    out_dir = Path(out)
    wav = out_dir / f"{name}.wav"
    write_wav(wav, y, synth.SR)
    if shutil.which("ffmpeg"):
        ogg = out_dir / f"{name}.ogg"
        tmp = out_dir / f"{name}.part.ogg"
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "6",
                            str(tmp)], capture_output=True)
        if r.returncode == 0:
            tmp.replace(ogg)
            wav.unlink()
            return str(ogg)
    return str(wav)


def _render_sfx(out: str) -> int:
    from . import sfx, synth
    out_dir = Path(out) / "sfx"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in sfx.EFFECTS:
        p = out_dir / f"{name}.wav"
        if not p.exists():
            write_wav(p, sfx.render(name), synth.SR)
    return len(sfx.EFFECTS)


def missing() -> list[str]:
    from .music import PIECES
    d = cache_dir()
    have = {p.stem for p in d.glob("*.ogg")} | {p.stem for p in d.glob("*.wav")}
    out = [n for n in PIECES if n not in have]
    from .sfx import EFFECTS
    if not (d / "sfx").exists() or len(list((d / "sfx").glob("*.wav"))) < len(EFFECTS):
        out.append("sfx")
    return out


def build(progress=None, workers=None):
    """Render whatever is missing; `progress(done, total, name)` is called as each piece lands."""
    d = cache_dir()
    d.mkdir(parents=True, exist_ok=True)
    todo = missing()
    if not todo:
        return d
    # the order matters a little: the title is wanted first
    order = sorted(todo, key=lambda n: (n != "title", n != "codec", n))
    total = len(order)
    done = 0
    workers = workers or max(1, min(len(order), (os.cpu_count() or 2) - 2))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {}
        for name in order:
            if name == "sfx":
                futs[ex.submit(_render_sfx, str(d))] = name
            else:
                futs[ex.submit(_render_music, name, str(d))] = name
        for f in as_completed(futs):
            f.result()
            done += 1
            if progress:
                progress(done, total, futs[f])
    for old in CACHE_ROOT.glob("audio-*"):
        if old != d and old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
    return d


def track_path(name: str) -> Path | None:
    d = cache_dir()
    for ext in (".ogg", ".wav"):
        p = d / f"{name}{ext}"
        if p.exists():
            return p
    return None


if __name__ == "__main__":
    import time
    t0 = time.time()
    build(lambda d, t, n: print(f"  [{d}/{t}] {n}  {time.time() - t0:.1f}s", flush=True))
    print("audio in", cache_dir(), file=sys.stderr)
