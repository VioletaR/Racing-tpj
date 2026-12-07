"""Synthetic fixtures: real closed loops built through the track builder."""

from __future__ import annotations

import math
import shutil
from pathlib import Path

from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import EventBus
from racing.core.vec2 import Vec2
from racing.gameplay.race import Race
from racing.gameplay.race_types import RACING, RaceEntry
from racing.world.loader import build_track
from racing.world.track import Track
from racing.world.track_builder import TrackDraft, build_payload

PALETTES = ("blue", "green", "orange", "white")


def circle_track(radius_x: float = 16.0, radius_y: float = 10.0) -> Track:
    """A proper closed circuit, generated the same way real maps are."""
    points = [
        (
            25.0 + radius_x * math.cos(math.tau * index / 8),
            16.5 + radius_y * math.sin(math.tau * index / 8),
        )
        for index in range(8)
    ]
    return build_track(build_payload(TrackDraft(name="test loop", control_points=points)))


def make_race(
    track: Track | None = None,
    rules: RaceRules | None = None,
    view: tuple[int, int] = (1280, 720),
    players: int = 2,
) -> Race:
    entries = [
        RaceEntry(label=f"P{index + 1}", palette=PALETTES[index % len(PALETTES)])
        for index in range(players)
    ]
    return Race(
        track or circle_track(),
        rules or RaceRules(countdown=0.0),
        CarTuning(),
        EventBus(),
        view[0],
        view[1],
        entries,
    )


def advance_to_racing(race: Race) -> None:
    race.update(1.0 / 60.0, {})
    assert race.phase_name == RACING


def place_car(race: Race, car_index: int, progress: float) -> None:
    """Teleport a car to a racing-line progress value (no lap credit)."""
    car = race.car(car_index)
    length = race.track.length
    position, heading = race.track.point_at(progress % length)
    car.body.position = position
    car.body.heading = heading
    car.body.velocity = Vec2()
    car.progress = progress
    car.last_distance = progress % length
    car.laps = max(0, math.floor(progress / length))


def drive_forward(race: Race, car_index: int, distance: float) -> None:
    """Move a car along the line in visible steps, so laps are detected."""
    car = race.car(car_index)
    length = race.track.length
    remaining = distance
    while remaining > 1e-6:
        step = min(remaining, length / 8)
        position, heading = race.track.point_at((car.last_distance + step) % length)
        car.body.position = position
        car.body.heading = heading
        car.body.velocity = Vec2()
        race.update(1.0 / 60.0, {})
        remaining -= step


def full_sound_folder(tmp_path) -> Path:
    """Synthesised cues plus the shipped engine loops: a complete sounds folder."""
    from racing.audio.audio import ENGINE_BANDS
    from racing.audio.synth import write_sounds
    from racing.config import settings

    write_sounds(tmp_path)
    for band in ENGINE_BANDS:
        shutil.copy(settings.sounds_dir() / f"{band}.wav", tmp_path / f"{band}.wav")
    return tmp_path
