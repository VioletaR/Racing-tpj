"""Procedural circuits: a polar spline loop with a couple of harmonics.

A circuit is r(θ) = base · (1 + Σ aₖ·cos(kθ + φₖ)) sampled into waypoints. Since
r(θ) > 0 the loop never crosses itself, and because it goes through the same
`TrackDraft` → `build_payload` pipeline as the editor, a generated map is as
playable — and as editable — as a hand-drawn one.
"""

from __future__ import annotations

import math
import random

from racing.world.loader import build_track
from racing.world.spline import COLUMNS, ROWS, obstacle_tile, sample_curve
from racing.world.track import Track
from racing.world.track_builder import TrackDraft, build_payload

MARGIN = 4.0  # tiles kept free between the racing line and the map edge
MIN_POINTS = 12
MAX_POINTS = 18
HARMONICS = (2, 3, 4, 5)
MIN_LENGTH = 2200.0  # px; shorter loops feel like a car park, not a circuit
MAX_ATTEMPTS = 8
OBSTACLE_FRACTIONS = (0.12, 0.31, 0.5, 0.68, 0.86)


def random_draft(rng: random.Random | None = None, name: str = "Random Circuit") -> TrackDraft:
    """A fresh waypoint layout (tile space) with a few blocks to avoid."""
    rng = rng or random.Random()
    centre_x, centre_y = COLUMNS / 2.0, ROWS / 2.0
    radius_x = rng.uniform(0.58, 0.84) * (centre_x - MARGIN)
    radius_y = rng.uniform(0.55, 0.85) * (centre_y - MARGIN)
    terms = [
        (harmonic, rng.uniform(0.06, 0.16), rng.uniform(0.0, math.tau))
        for harmonic in rng.sample(HARMONICS, k=2)
    ]
    norm = 1.0 + sum(amplitude for _k, amplitude, _phase in terms)
    count = rng.randint(MIN_POINTS, MAX_POINTS)
    points: list[tuple[float, float]] = []
    for index in range(count):
        angle = math.tau * index / count
        wobble = sum(
            amplitude * math.cos(harmonic * angle + phase) for harmonic, amplitude, phase in terms
        )
        scale = (1.0 + wobble) / norm
        points.append(
            (
                round(centre_x + math.cos(angle) * radius_x * scale, 2),
                round(centre_y + math.sin(angle) * radius_y * scale, 2),
            )
        )
    draft = TrackDraft(name=name, control_points=points)
    samples = sample_curve(points)
    for fraction in rng.sample(OBSTACLE_FRACTIONS, k=rng.randint(1, 3)):
        lateral = rng.choice((-1.6, 1.6, -1.3, 1.3))
        draft.obstacles.add(obstacle_tile(samples, fraction, lateral))
    return draft


def generate_track(seed: int | None = None, name: str = "Random Circuit") -> Track:
    """Build a playable random circuit, retrying layouts that come out too small."""
    rng = random.Random(seed)
    track: Track | None = None
    for _ in range(MAX_ATTEMPTS):
        draft = random_draft(rng, name)
        try:
            track = build_track(build_payload(draft))
        except ValueError:
            continue
        if _playable(track):
            return track
    if track is not None:
        return track
    raise RuntimeError("could not generate a playable circuit")


def _playable(track: Track) -> bool:
    if track.length < MIN_LENGTH:
        return False
    if not all(track.is_on_road(spawn.position) for spawn in track.spawns):
        return False
    return all(track.is_on_road(point) for point in track.centerline)
