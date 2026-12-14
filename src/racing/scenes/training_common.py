"""Shared constants and setup helpers for the training screens."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from racing.ai.goals import GOALS, Goal
from racing.ai.store import load_network
from racing.config import settings

if TYPE_CHECKING:
    from racing.app import Game
    from racing.scenes.training_setup import TrainingSetupScene

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
OFF = (96, 96, 108)
PANEL = (18, 18, 26)

ROWS = (
    "map",
    "heat",
    "population",
    "generations",
    "seconds",
    "powerups",
    "mode",
    "vision",
    "goal",
    "resume",
)
SPEEDS = (2, 6, 18, 54)


def _score_formula(goal: Goal) -> str:
    parts = [f"distance x{goal.distance:g}"]
    if goal.front:
        parts.append(f"+ leading x{goal.front:g}/s")
    if goal.kill:
        parts.append(f"+ kills x{goal.kill:g}")
    if goal.life:
        parts.append(f"- lives lost x{goal.life:g}")
    if goal.survive:
        parts.append(f"+ lives held x{goal.survive:g}")
    if goal.close:
        parts.append(f"+ close x{goal.close:g}/s")
    if goal.powerup:
        parts.append(f"+ power-ups x{goal.powerup:g}")
    return "  ".join(parts)


def _newest_network() -> tuple[Path | None, tuple[int, ...] | None]:
    folder = settings.networks_dir()
    if not folder.is_dir():
        return None, None
    files = sorted(folder.glob("gen_*.json"))
    if not files:
        return None, None
    loaded = load_network(files[-1])
    if loaded is None:
        return None, None
    return files[-1], loaded[2]


def _add_random_maps(game: Game) -> None:
    from racing.world.generator import generate_track

    taken = sum(1 for track in game.tracks if track.name.startswith("Random Circuit"))
    for index in range(4):
        name = f"Random Circuit {taken + index + 1}"
        game.add_track(generate_track(name=name))


def _adjust_row(scene: TrainingSetupScene, step: int) -> None:
    row = ROWS[scene._selection]
    if row == "map":
        scene._map_index = (scene._map_index + step) % (len(scene._game.tracks) + 1)
    elif row == "heat":
        scene._heat = max(2, min(16, scene._heat + step * 2))
        scene._population = max(scene._population, scene._heat)
    elif row == "population":
        scene._population = max(4, min(64, scene._population + step * 8))
        scene._heat = min(scene._heat, scene._population)
    elif row == "generations":
        scene._generations = max(1, min(50, scene._generations + step * 2))
    elif row == "seconds":
        scene._seconds = max(20.0, min(180.0, scene._seconds + step * 10.0))
    elif row == "powerups":
        scene._powerups = not scene._powerups
    elif row == "mode":
        scene._hot_potato = not scene._hot_potato
    elif row == "vision":
        scene._perception = "powerups" if scene._perception == "road" else "road"
    elif row == "goal":
        index = GOALS.index(scene._goal)
        scene._goal = GOALS[(index + step) % len(GOALS)]
    elif row == "resume":
        if scene._resume is not None:
            scene._resume, scene._resume_layers = None, None
        else:
            scene._resume, scene._resume_layers = _newest_network()
