"""Write out every line Kaia speaks, with its id and mood: the script for whoever voices her.

    venv/bin/python tools/voice_lines.py > assets/voice/LINES.md

Recordings go in assets/voice/<id>.ogg. The game plays one if it's there and types the line at its pace.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kaia_ascent.game import story  # noqa: E402
from kaia_ascent.game.levels import FLOORS  # noqa: E402


def section(title, lines):
    print(f"\n## {title}\n")
    print("| id | mood | line |")
    print("|---|---|---|")
    for lid, mood, text in lines:
        print(f"| `{lid}` | {mood} | {text} |")


def main():
    print("# Kaia's lines\n")
    print("Every line Kaia speaks, in the order a climb hears them. `tools/voice_build.py` renders each one to "
          "`assets/voice/<id>.ogg`, with `<id>.json` holding when each word is said and how loud. To use a real "
          "recording of a line instead, save it as `<id>.ogg` and delete its `.json`: the line then types at a "
          "steady pace.")
    section("Prologue", story.PROLOGUE)
    section("Choosing the threat level", story.DIFFICULTY_LINES)
    for f in FLOORS:
        section(f"Briefing: {f['floor_label']} / {f['title']}", story.BRIEF[f["id"]])
        if f["id"] in story.DEBRIEF:
            section(f"After {f['floor_label']}", story.DEBRIEF[f["id"]])
    section("On the radio, in play", [(k, m, t) for k, (m, t) in story.RADIO.items()])
    section("Dying, and running out of backups", story.DEATH + story.GAME_OVER)
    section("The end", story.ENDING + [story.ENDING_ALL_PIXELS])


if __name__ == "__main__":
    main()
