"""Recording a generation's champion race and saving the generation's files.

A recording carries every car, the live power-ups and the champion's inputs, so
the preview can draw a real race from the file alone.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from racing.ai.driver import NeuralDriver
from racing.ai.evolution import EvolutionConfig, Genome
from racing.ai.heat import GenerationSummary, grid_spawns
from racing.ai.network import Network
from racing.ai.store import save_network, save_recording
from racing.ai.timing import FRAME
from racing.ai.track_field import RoadField
from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import CarCrashed, CarEliminated, EventBus, PowerUpCollected
from racing.gameplay.race import Race
from racing.gameplay.race_types import RaceEntry
from racing.world.track import Track

RECORD_EVERY = 2  # samples per second at 30 Hz
RECORD_RIVALS = 5  # other cars the champion is recorded racing against


def record_champion(
    track: Track,
    rules: RaceRules,
    config: EvolutionConfig,
    road_field: RoadField,
    view: tuple[int, int],
    powerups: bool,
    hot_potato: bool,
    scored: list[tuple[float, Genome]],
    genome: Genome,
) -> tuple[list[dict[str, Any]], float]:
    """Record the champion racing its rivals, so the preview shows a real race.

    Frames carry every car, the live power-ups and the champion's inputs, so
    the preview can draw rivals, puddles and the network without simulating.
    """
    rivals = [
        candidate
        for _score, candidate in sorted(scored, key=lambda item: item[0], reverse=True)
        if candidate is not genome
    ][:RECORD_RIVALS]
    genomes = [genome, *rivals]
    entries = [
        RaceEntry(
            label="BEST" if index == 0 else f"R{index}",
            palette="blue" if index == 0 else "red",
        )
        for index in range(len(genomes))
    ]
    race = Race(
        track,
        rules,
        CarTuning(),
        EventBus(),
        view[0],
        view[1],
        entries,
        spawns=grid_spawns(track, len(entries)),
    )
    if not powerups:
        race.powerups.zones.clear()
    race.hot_potato = hot_potato
    race.update(FRAME)
    drivers = {
        car.car_id: NeuralDriver(
            Network(candidate, config.layers), car, track, road_field, race.powerups
        )
        for car, candidate in zip(race.cars, genomes, strict=False)
    }
    kills = lives = pickups = 0
    frames: list[dict[str, Any]] = []
    for step in range(int(config.seconds * 60)):
        if step % RECORD_EVERY == 0:
            frames.append(sample_race(race, drivers[0], kills, lives, pickups))
        intents = {car_id: driver.control() for car_id, driver in drivers.items()}
        race.update(FRAME, intents)
        kills, lives, pickups = _record_events(race, kills, lives, pickups)
        if race.is_over or race.car(0).finished_at is not None:
            break
    return frames, race.elapsed


def _record_events(race: Race, kills: int, lives: int, pickups: int) -> tuple[int, int, int]:
    for event in race.bus.drain():
        if isinstance(event, PowerUpCollected):
            if event.car_id == 0:
                pickups += 1
            continue
        if not isinstance(event, CarCrashed | CarEliminated):
            continue
        if event.car_id == 0:
            lives += 1
        if event.by_car_id == 0:
            kills += 1
    return kills, lives, pickups


def sample_race(
    race: Race,
    champion: NeuralDriver,
    kills: int,
    lives: int,
    pickups: int,
) -> dict[str, Any]:
    return {
        "cars": [
            [
                round(car.position.x, 1),
                round(car.position.y, 1),
                round(car.body.heading, 3),
            ]
            for car in race.cars
        ],
        "fx": [
            [
                round(car.boost_timer, 2),
                round(car.slow_timer, 2),
                round(car.shield_timer, 2),
                round(car.ghost_timer, 2),
            ]
            for car in race.cars
        ],
        "zones": [round(zone.cooldown, 2) for zone in race.powerups.zones],
        "puddles": [
            [
                round(puddle.position.x, 1),
                round(puddle.position.y, 1),
                round(puddle.remaining, 2),
            ]
            for puddle in race.powerups.puddles
        ],
        "global": round(race.powerups.global_timer, 2),
        "inputs": [round(value, 3) for value in champion.inputs()],
        "kills": kills,
        "lives": lives,
        "powerups": pickups,
        "progress": round(race.car(0).progress, 1),
    }


def save_generation(
    genome: Genome,
    score: float,
    summary: GenerationSummary,
    config: EvolutionConfig,
    network_dir: Path | None,
    recording_dir: Path | None,
) -> tuple[Path | None, Path | None]:
    """Save the champion network and its recording, returning both paths."""
    meta = {
        "generation": summary.number,
        "score": round(score, 1),
        "track": summary.track_name,
        "population": config.population,
        "heat_size": config.heat_size,
        "goal": summary.goal,
    }
    network_path = recording_path = None
    if network_dir is not None:
        network_path = network_dir / f"gen_{summary.number:03d}.json"
        save_network(network_path, genome, meta, config.layers)
    if recording_dir is not None:
        recording_path = recording_dir / f"gen_{summary.number:03d}.json"
        save_recording(
            recording_path,
            {
                "version": 2,
                "track": summary.track_name,
                "fps": 60 / RECORD_EVERY,
                "seconds": summary.seconds,
                "meta": meta,
                "frames": summary.recording,
            },
        )
    return network_path, recording_path
