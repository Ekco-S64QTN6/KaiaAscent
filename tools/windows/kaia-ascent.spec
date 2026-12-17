# PyInstaller spec for KaiaAscent.exe (tools/windows/build.sh runs it, under Wine or on Windows).
# KAIA_AUDIO names the rendered soundtrack folder, shipped as assets/audio so the game never composes on Windows.
import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent.parent
A = ROOT / "assets"
datas = [(str(A / d), f"assets/{d}") for d in ("art", "fonts", "kaia", "voice", "icon")]
datas.append((os.environ["KAIA_AUDIO"], "assets/audio"))

a = Analysis(
    [str(ROOT / "tools" / "windows" / "launch.py")],
    pathex=[str(ROOT)],
    datas=datas,
    excludes=["tkinter", "pytest", "IPython", "matplotlib", "pandas"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="KaiaAscent", icon=str(A / "icon" / "kaia-ascent.ico"),
          console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="KaiaAscent", upx=False)
