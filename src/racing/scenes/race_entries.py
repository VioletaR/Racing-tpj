"""Race grid helpers: who lines up, and which trained brains drive the bots."""

from __future__ import annotations

from typing import TYPE_CHECKING

from racing.ai.driver import NeuralDriver
from racing.ai.network import Network
from racing.ai.track_field import RoadField
from racing.gameplay.race import Race
from racing.gameplay.race_types import RaceEntry

if TYPE_CHECKING:
    from racing.app import Game

PALETTES = ("blue", "green", "orange", "white")
BOT_PREFIX = "BOT"


def build_local_entries(game: Game) -> list[RaceEntry]:
    """Player slots plus however many trained bots fit on the grid."""
    active = game.lineup.enabled_indices()
    entries = [
        RaceEntry(label=f"P{slot + 1}", palette=PALETTES[order % len(PALETTES)])
        for order, slot in enumerate(active)
    ]
    trained = game.bots_network()
    if trained is None:
        return entries
    room = len(game.track.spawns) - len(entries)
    for index in range(min(game.bots, max(0, room))):
        entries.append(
            RaceEntry(
                label=f"{BOT_PREFIX}{index + 1}",
                palette=PALETTES[(len(active) + index) % len(PALETTES)],
            )
        )
    return entries


def bot_brains(race: Race, genome: list[float], layers: tuple[int, ...]) -> dict[int, NeuralDriver]:
    """One trained network driving every car labelled BOT."""
    field = RoadField(race.track)
    network = Network(genome, layers)
    return {
        car.car_id: NeuralDriver(network, car, race.track, field, race.powerups)
        for car in race.cars
        if car.label.startswith(BOT_PREFIX)
    }
