"""Generate the bundled tracks under ``assets/tracks/``.

The heavy lifting lives in :mod:`racing.world.track_builder`, which the in-game
editor also uses; this script just declares the three built-in layouts.

Run with::

    uv run python scripts/gen_track.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from racing.world.spline import obstacle_tile, sample_curve
from racing.world.track_builder import TrackDraft, build_payload

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "assets" / "tracks"

RING_POINTS = [
    (9.0, 9.0),
    (17.0, 5.5),
    (28.0, 6.0),
    (40.0, 9.5),
    (44.0, 17.0),
    (38.5, 25.5),
    (27.0, 28.0),
    (15.0, 26.5),
    (7.0, 20.0),
]

DUMBBELL_POINTS = [
    (12.0, 6.0),
    (20.0, 8.0),
    (24.0, 13.0),
    (28.0, 8.0),
    (36.0, 6.0),
    (43.0, 12.0),
    (43.0, 21.0),
    (36.0, 27.0),
    (28.0, 25.0),
    (24.0, 21.0),
    (20.0, 25.0),
    (12.0, 27.0),
    (5.0, 21.0),
    (5.0, 12.0),
]

TRACKS = (
    {
        "file": "ring",
        "name": "Kitchen Counter Ring",
        "points": RING_POINTS,
        "obstacles": ((0.12, 1.7), (0.37, -1.6), (0.62, 1.8), (0.86, -1.7)),
    },
    {
        "file": "oval",
        "name": "Dining Table Oval",
        "ellipse": (25.0, 16.5, 15.0, 9.5),
        "obstacles": ((0.18, 1.7), (0.43, -1.7), (0.68, 1.6), (0.90, -1.6)),
    },
    {
        "file": "dumbbell",
        "name": "Workbench Dumbbell",
        "points": DUMBBELL_POINTS,
        "obstacles": ((0.10, 1.6), (0.30, -1.7), (0.52, 1.7), (0.74, -1.6), (0.88, 1.6)),
    },
)


def ellipse_points(
    cx: float, cy: float, rx: float, ry: float, count: int = 8
) -> list[tuple[float, float]]:
    return [
        (cx + rx * math.cos(math.tau * index / count), cy + ry * math.sin(math.tau * index / count))
        for index in range(count)
    ]


def main() -> None:
    for spec in TRACKS:
        control = spec.get("points") or ellipse_points(*spec["ellipse"])
        sampled = sample_curve(control)
        obstacles = {
            obstacle_tile(sampled, fraction, lateral) for fraction, lateral in spec["obstacles"]
        }
        draft = TrackDraft(name=spec["name"], control_points=list(control), obstacles=obstacles)
        payload = build_payload(draft)
        path = OUTPUT_DIR / f"{spec['file']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {path.name}: {spec['name']}")


if __name__ == "__main__":
    main()
