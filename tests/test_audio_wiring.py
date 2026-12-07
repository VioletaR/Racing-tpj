"""The race screen turns game events into sound cues."""

import pygame
import pytest

from racing.app import Game
from racing.core.events import (
    CarBombed,
    CarCrashed,
    LapCompleted,
    PowerUpCollected,
    RaceFinished,
    ShieldBlocked,
)
from racing.gameplay.race_types import RACING
from racing.scenes.race_scene import RaceScene

FRAME = 1.0 / 60.0


class Recorder:
    """Stands in for the Audio service and records what the scene asks for."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.muted = False

    def play(self, name: str, volume: float = 0.8) -> None:
        self.calls.append(name)

    def ui_move(self) -> None:
        self.calls.append("ui_move")

    def ui_select(self) -> None:
        self.calls.append("ui_select")

    def ui_back(self) -> None:
        self.calls.append("ui_back")

    def pickup(self, kind: str) -> None:
        self.calls.append(f"pickup:{kind}")

    def crash(self, reason: str = "") -> None:
        self.calls.append(f"crash:{reason}")

    def engine(self, speed_fraction: float, dt: float = 0.0, active: bool = True) -> None:
        self.calls.append("engine")

    def stop_engine(self) -> None:
        self.calls.append("stop_engine")

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted


@pytest.fixture
def race_game(display):
    game = Game()
    game.audio = Recorder()
    game.scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    game.scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert isinstance(game.scene, RaceScene)
    return game, game.scene


def test_the_countdown_beeps_three_times_then_goes(race_game):
    game, scene = race_game
    while scene._race.phase_name != RACING:
        scene.update(FRAME)
    calls = game.audio.calls
    assert calls.count("countdown") == 3
    assert "go" in calls
    assert "engine" in calls


def test_engineless_race_after_the_flag(race_game):
    game, scene = race_game
    while scene._race.phase_name != RACING:
        scene.update(FRAME)
    scene._race._end_race()
    scene._consume_events()
    assert "finish" in game.audio.calls
    assert "stop_engine" in game.audio.calls


def test_crashes_pickups_and_laps_are_audible(race_game):
    game, scene = race_game
    bus = scene._bus
    bus.publish(LapCompleted(car_id=0, lap=1, race_time=10.0))
    bus.publish(CarCrashed(car_id=0, reason="off-screen"))
    bus.publish(CarCrashed(car_id=0, reason="bomb"))
    bus.publish(PowerUpCollected(car_id=0, kind="speed"))
    bus.publish(ShieldBlocked(car_id=0))
    bus.publish(CarBombed(car_id=0, by_car_id=1))
    bus.publish(RaceFinished(ranking=(0,), race_time=30.0))
    scene._consume_events()
    assert "lap" in game.audio.calls
    assert "crash:off-screen" in game.audio.calls
    assert "crash:bomb" in game.audio.calls
    assert "pickup:speed" in game.audio.calls
    assert "pickup_shield" in game.audio.calls
    assert "explosion" in game.audio.calls
    assert "finish" in game.audio.calls


def test_m_mutes_and_the_hud_says_so(race_game):
    game, scene = race_game
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m))
    assert game.audio.muted is True
    assert "MUTED" in (scene._hud_note() or "")
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m))
    assert "MUTED" not in (scene._hud_note() or "")


def test_pausing_stops_the_engine(race_game):
    game, scene = race_game
    while scene._race.phase_name != RACING:
        scene.update(FRAME)
    before = len(game.audio.calls)
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
    scene.update(FRAME)
    assert "stop_engine" in game.audio.calls[before:]
