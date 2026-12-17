#!/usr/bin/env bash
# Build the Windows installer on Linux, with Wine:  dist/KaiaAscent-Setup-<version>.exe
#
#   tools/windows/build.sh            # build
#   tools/windows/build.sh --test     # build, then install it under Wine and run the game's self-test
#
# Needs wine, curl, unzip and xvfb-run (Wine works on a virtual screen, so no window opens on yours), and the
# game's venv (./kaia-ascent makes it). Downloads, once, into KAIA_WINBUILD (default ~/.cache/kaia-ascent-winbuild):
# Python for Windows (the python.org NuGet package), its packages from PyPI, and Inno Setup.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/../.."
ROOT=$PWD
PY=3.12.10
INNO=6.7.4
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' kaia_ascent/__init__.py)
WORK=${KAIA_WINBUILD:-${XDG_CACHE_HOME:-$HOME/.cache}/kaia-ascent-winbuild}
export WINEPREFIX=$WORK/prefix WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
mkdir -p "$WORK/dl" "$ROOT/dist"

wine_() { xvfb-run -a -s "-screen 0 1280x720x24" wine "$@"; }
win() { winepath -w "$1" 2>/dev/null; }
say() { printf '\n== %s\n' "$*"; }

[ -x venv/bin/python ] || { echo "no venv: run ./kaia-ascent once first" >&2; exit 1; }
[ -d "$WINEPREFIX" ] || { say "Wine prefix"; wine_ wineboot -i >/dev/null 2>&1 || true; }

PYEXE=$WORK/python/tools/python.exe
if [ ! -f "$PYEXE" ]; then
    say "Python $PY for Windows"
    curl -fsSL -o "$WORK/dl/python.nupkg" "https://api.nuget.org/v3-flatcontainer/python/$PY/python.$PY.nupkg"
    rm -rf "$WORK/python" && unzip -q "$WORK/dl/python.nupkg" 'tools/*' -d "$WORK/python"
    wine_ "$PYEXE" -m ensurepip -q >/dev/null 2>&1 || true
fi

say "the game's packages, and PyInstaller, in the Windows Python"
wine_ "$PYEXE" -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller

say "the soundtrack"
venv/bin/python -m kaia_ascent.audio.build >/dev/null
AUDIO=$(venv/bin/python -c 'from kaia_ascent.audio import build; print(build.cache_dir())')

say "KaiaAscent.exe"
rm -rf "$WORK/dist" "$WORK/work"
KAIA_AUDIO=$(win "$AUDIO") wine_ "$PYEXE" -m PyInstaller --noconfirm --log-level WARN \
    --distpath "$(win "$WORK/dist")" --workpath "$(win "$WORK/work")" tools/windows/kaia-ascent.spec
[ -f "$WORK/dist/KaiaAscent/KaiaAscent.exe" ] || { echo "PyInstaller made no KaiaAscent.exe" >&2; exit 1; }

ISCC=$WORK/inno/ISCC.exe
if [ ! -f "$ISCC" ]; then
    say "Inno Setup $INNO"
    curl -fsSL -o "$WORK/dl/innosetup.exe" \
        "https://github.com/jrsoftware/issrc/releases/download/is-${INNO//./_}/innosetup-$INNO.exe"
    wine_ "$WORK/dl/innosetup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /DIR="$(win "$WORK/inno")"
fi

say "the installer"
venv/bin/python tools/windows/wizard.py "$WORK/art"
wine_ "$ISCC" /Qp "/DVersion=$VERSION" "/DDist=$(win "$WORK/dist/KaiaAscent")" "/DArt=$(win "$WORK/art")" \
    "/O$(win "$ROOT/dist")" "$(win "$ROOT/tools/windows/installer.iss")"
SETUP=$ROOT/dist/KaiaAscent-Setup-$VERSION.exe
ls -l "$SETUP"

if [ "${1:-}" = "--test" ]; then
    say "install it, and play a little"
    rm -rf "$WINEPREFIX/drive_c/KaiaTest" "$WORK/selftest"
    wine_ "$SETUP" /VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER /NOICONS '/DIR=C:\KaiaTest'
    mkdir -p "$WORK/selftest"
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy timeout 600 \
        xvfb-run -a wine 'C:\KaiaTest\KaiaAscent.exe' --selftest "$(win "$WORK/selftest/frame.png")" || true
    if [ -f "$WORK/selftest/frame.txt" ]; then
        cat "$WORK/selftest/frame.txt"
        echo "frame: $WORK/selftest/frame.png"
    else
        echo "the installed game didn't finish its self-test" >&2
        exit 1
    fi
fi
