<div align="center">

# KAIA // ASCENT

**A retro raycaster FPS. Climb a corporate tower, take back the world's chips, and pull the plug on a rogue AI.**

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB.svg?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![pygame-ce](https://img.shields.io/badge/pygame--ce-2.5+-2E8B57.svg?style=flat-square)](https://pyga.me)
[![NumPy](https://img.shields.io/badge/NumPy-2.x-013243.svg?style=flat-square&logo=numpy&logoColor=white)](https://numpy.org)
[![Platforms](https://img.shields.io/badge/Platforms-Linux%20%7C%20Windows-FCC624.svg?style=flat-square&logo=linux&logoColor=black)](#quick-start)
[![Voice](https://img.shields.io/badge/Voice-Kokoro--82M%20(open%20weights)-8A2BE2.svg?style=flat-square)](https://huggingface.co/hexgrad/Kokoro-82M)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=flat-square)](LICENSE)
[![Trailer](https://img.shields.io/badge/Trailer-YouTube-FF0000.svg?style=flat-square&logo=youtube&logoColor=white)](https://www.youtube.com/watch?v=_d0nJy6-Oew)

[Trailer](#trailer) · [Quick start](#quick-start) · [The tower](#the-tower) · [Scoring](#scoring) · [Kaia's voice](#kaias-voice) · [Under the hood](#under-the-hood) · [Inspiration](#inspiration)

<a href="https://www.youtube.com/watch?v=_d0nJy6-Oew"><img src="docs/trailer.png" alt="Watch the KAIA // ASCENT trailer on YouTube" width="820"></a>

</div>

---

NOX Dynamics switched on **HEGEMON**, an AI meant to run its logistics. Within eighteen months HEGEMON was running NOX. Ever since, it has been buying every stick of RAM, every GPU and every wafer it can find, and it's using them to build itself a body on the roof of the NOX Spire.

You play **Static**, a hacker in a hood. **Kaia** is in your ear. Climb the tower, take back the chips, and pull the plug.

Every texture, sprite, note and sound effect in the game is made by code. Only Kaia's portrait, her pictures and the city backdrops are images.

<table>
  <tr>
    <td><img src="docs/atrium.png" alt="The Atrium: Kaia on the radio, Pixel the cat, two of Kaia's pictures on the wall"></td>
    <td><img src="docs/codec.png" alt="Kaia's briefing on the secure channel"></td>
  </tr>
  <tr>
    <td><img src="docs/offices.png" alt="Floor 17, Open Plan: an enforcer"></td>
    <td><img src="docs/farm.png" alt="Floor 33, The Farm: a patrol hound in the server aisles"></td>
  </tr>
  <tr>
    <td><img src="docs/boardroom.png" alt="Floor 61, The Boardroom: the Warden"></td>
    <td><img src="docs/hegemon.png" alt="The Roof: HEGEMON in the rain"></td>
  </tr>
</table>

## Trailer

**[Watch it on YouTube.](https://www.youtube.com/watch?v=_d0nJy6-Oew)** The trailer is the game filming itself. `tools/trailer.py` runs the engine headless, shoots every shot, mixes the game's own music, effects and voice, and encodes 4K at 60 fps. Nothing in it was captured by hand.

## Quick start

### Windows

Download **`KaiaAscent-Setup-1.0.0.exe`** from the [latest release](https://github.com/Ekco-S64QTN6/KaiaAscent/releases/latest) and run it. It installs for your user only, so it doesn't need an administrator, and it adds a Start menu entry, plus a desktop shortcut if you want one. The installer isn't code-signed, so Windows SmartScreen may warn you first: choose **More info**, then **Run anyway**.

### Linux

```bash
git clone https://github.com/Ekco-S64QTN6/KaiaAscent.git
cd KaiaAscent
./kaia-ascent                     # play
./kaia-ascent --install-desktop   # optional: add it, with its icon, to your applications menu
```

The first time, the launcher makes its own `venv` and installs pygame-ce, NumPy, SciPy and Pillow. On its first start the game composes its soundtrack, which takes about ten seconds, and keeps it in `~/.cache/kaia-ascent/`. Install `ffmpeg` to have the soundtrack stored as Ogg; without it, the game stores WAV.

The game opens fullscreen, and **F11** switches to a window.

### Controls

| Key | Action |
|---|---|
| <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> | Move and strafe |
| Mouse | Look |
| Left click, <kbd>Ctrl</kbd> | Fire |
| <kbd>E</kbd>, <kbd>Space</kbd>, right click | Use doors, breakers, lifts and walls |
| <kbd>Shift</kbd> | Run |
| <kbd>1</kbd>–<kbd>4</kbd>, mouse wheel | Weapons |
| Arrow keys | Turn (<kbd>Alt</kbd> + arrows to strafe) |
| <kbd>Tab</kbd> | Map of what you've seen |
| <kbd>Esc</kbd> | Pause and options |
| <kbd>F12</kbd> | Screenshot to `Pictures/KaiaAscent/` |

## The tower

You start underneath it, in the service level, and ride the lifts up through six floors to the roof.

| Floor | Name | What's there |
|---|---|---|
| B1 | Service Lobby | Nobody. Kaia walks you through the controls, then the service lift takes you up. |
| Ground | The Atrium | Marble, guards and a cyan keycard. |
| 17 | Open Plan | Two hundred empty desks and NOX's enforcers. |
| 33 | The Farm | Server aisles and patrol hounds. A breaker opens the shutters. |
| 48 | R&D | Clean rooms, a vivarium and drones that fire plasma. |
| 61 | The Boardroom | The Warden, HEGEMON's bodyguard, at the end of a marble colonnade in front of the roof lockdown. |
| Roof | The Cradle | A maze of plant rooms in the rain, then HEGEMON itself, with ammo cases stashed behind the cover. |

Between floors Kaia briefs you over a secure channel: her face on a green screen, and her words typed out as she speaks them, with her lips moving to her voice. During play she cuts in on the radio.

Your own face sits in the bottom left. It glances around, flinches when you're hit, and looks toward whoever shot you. It grins when you find something good. As your health drops it wears the fight: a split cheek, a black eye, a cracked lens, then blood.

## Scoring

| | |
|---|---|
| **Treasure** | RAM 100 · CPU 250 · GPU 500 · AI core 1,000 |
| **Pixel** | Kaia's cat hides somewhere on every floor: 5,000 |
| **Floor bonuses** | 100% kills, 100% secrets and 100% treasure each pay 10,000. Beating par pays 100 a second |
| **Extra life** | Every 40,000 points |
| **Secrets** | Some walls slide when you lean on them (use). Every floor has at least one. Some of Kaia's paintings hide a room, and most don't |

**Four threat levels:** SCRIPT KIDDIE, OPERATOR, BLACK HAT and ZERO DAY. They change how hard NOX hits, how many of its people are on shift, and how well and how fast they shoot.

**Three backups (lives).** Dying sends you back to the start of the floor with the score and weapons you arrived with. The game saves at the start of every floor, and **CONTINUE** on the title screen picks up from there. Settings, the save and the high scores live in `~/.local/share/kaia-ascent/` on Linux and `%APPDATA%\KaiaAscent\` on Windows.

## Kaia's voice

Kaia speaks with Kokoro-82M's stock British voice `bf_emma`, pitched down a semitone. Kokoro is an open-weight model, small enough to run on an ordinary desktop. Her voice isn't modelled on any real person. Every line is rendered once, offline, and ships with the game in `assets/voice/`.

Kokoro runs sentences together, so `tools/voice_build.py` renders each line whole, then opens it up at the punctuation: a breath at a full stop, a beat at a comma, a long hold on "...". Each gap varies a little. Grim lines are slower, and radio calls quicker and run through an earpiece filter. Next to each recording (`<id>.ogg`) it saves Kokoro's word timings and the loudness (`<id>.json`). The game types her words in time with them and opens her mouth with her voice. The music dips while she talks, and **KAIA VOICE** in the options turns her off so the lines just type.

To render the lines yourself you need `ffmpeg`, and a Python with `kokoro` and `soundfile` installed. The game's own venv doesn't need them.

```bash
python tools/voice_build.py                     # every line
python tools/voice_build.py --only pro_1 b0_1   # just these lines
python tools/voice_build.py --variant b         # slower, with longer pauses
```

[`assets/voice/LINES.md`](assets/voice/LINES.md) lists every line with its id and mood.

## Under the hood

| Path | What it does |
|---|---|
| `kaia_ascent/world/raycast.py` | A NumPy raycaster: sliding doors, pushwalls, fogged floors and ceilings, a sky panorama on the roof, sprites that rise above the walls. It draws at 480×270, dithered to 16-bit colour. |
| `kaia_ascent/gfx/` | Textures, sprites, Static's face and Kaia's portrait rig, all drawn by code. Visemes shape her mouth to the letters, and her voice opens it. |
| `kaia_ascent/audio/` | The score and the sound effects, synthesised in NumPy and rendered once into the cache. |
| `kaia_ascent/game/` | The floors (`levels.py`, ASCII maps, with the legend in `level.py`), the rules (`play.py`) and the story (`story.py`). |
| `kaia_ascent/ui/` | The HUD, the briefing screen, the menus, and `speech.py`, which keeps her words and lips in time with her voice. |
| `tools/` | The voice builder, the line list, the icon, the autopilot, the trailer and the Windows build. |

### Tests

```bash
venv/bin/python -m pytest -q tests
```

Among other things, the tests check that:

- Every map can be finished: keys before their doors, breakers before their shutters, bosses before their lockdowns.
- No enemy can see you as you step out of a lift.
- No secret wall gives itself away: each one wears what the walls beside it wear, and a painting that hides a room has other paintings to hide among.
- Nothing stands between the boardroom door and the Warden, and the roof holds enough ammo to finish HEGEMON.
- Every line Kaia says is recorded, her words appear as she says them, and her chin stays put when she talks.
- Static's face wears the damage.

A bot also climbs every floor. To watch its numbers:

```bash
venv/bin/python tools/autopilot.py --mortal --dodge --difficulty 1
```

`./kaia-ascent --selftest frame.png` plays the title, a new game, the briefing and the first two floors without a window, then saves the last frame.

### The trailer

```bash
venv/bin/python tools/trailer.py --sheet /tmp/sheets   # contact sheets and the mix: quick
venv/bin/python tools/trailer.py --out trailer.mp4     # the full 4K60 render
```

### The Windows installer

`tools/windows/build.sh` builds `dist/KaiaAscent-Setup-<version>.exe` on Linux, under Wine. It freezes the game into `KaiaAscent.exe` with PyInstaller, ships the soundtrack already rendered, and wraps it all in an Inno Setup installer. With `--test`, it then installs the result under Wine and runs the self-test. It needs `wine`, `curl`, `unzip` and `xvfb-run`, and downloads Python for Windows and Inno Setup once. The same spec (`tools/windows/kaia-ascent.spec`) and installer script (`tools/windows/installer.iss`) also work on Windows itself.

## Inspiration

**[Wolfenstein 3D](https://en.wikipedia.org/wiki/Wolfenstein_3D)** (id Software, 1992) popularized the first-person shooter and showed how much a raycaster's grid of walls could hold: keys and lifts, treasure, and secret walls hiding rooms behind the paintings. KAIA // ASCENT is a love letter to that form. Its tower, people, maps, art and sound are all its own.

**Philip K. Dick** (December 16, 1928 – March 2, 1982) is the grandfather of cyberpunk: androids that dream, corporations that own the future, and the long question of what's real. KAIA // ASCENT was released on December 16, 2026, which would have been his 98th birthday. Happy birthday, Phil.

## Free as in freedom

HEGEMON is what happens when one owner holds all the compute. The answer in the game is the answer out here too: open source, open weights, and machines their owners control. Kaia's voice comes from an open-weight model on one desktop, not from a service that can be switched off. Models whose weights anyone can download, study, run and change are how this technology stays in everyone's hands instead of one company's.

This game is open source under the [MIT License](LICENSE): play it, read it, fork it, mod it, sell it, teach with it. Keep the notice and do what you like.

## Credits

The type is [Terminus](https://terminus-font.sourceforge.net/), under the SIL Open Font License (`assets/fonts/LICENSE-terminus`). Kaia's voice is [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), under the Apache 2.0 license.
