"""Regenerate the synthesised cues in assets/sounds/ (not the engine loops).

The engine loops come from a real recording: scripts/make_engine_loops.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from racing.audio.synth import write_sounds

SOUNDS = Path(__file__).resolve().parent.parent / "assets" / "sounds"


def main() -> None:
    for path in write_sounds(SOUNDS):
        print(f"wrote {path.name} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
