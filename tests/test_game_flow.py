"""Smoke tests: a fresh game opens every main screen and draws a frame.

These exist because a missing attribute initialised only on a later code path
(`random_map`) broke the setup screen while the title screen still "started".
Every test here begins from a brand-new `Game`, exactly like launching it.
"""

import pygame
import pytest

from racing.app import Game
from racing.scenes.controls import ControlsScene
from racing.scenes.editor import EditorScene
from racing.scenes.lobby import LobbyScene
from racing.scenes.race_scene import RaceScene
from racing.scenes.setup import TRACK_ROW, SetupScene
from racing.scenes.training_setup import TrainingSetupScene

FRAME = 1.0 / 60.0


def press(game: Game, code: int) -> None:
    game.scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=code))


def draw(game: Game, frames: int = 1) -> None:
    for _ in range(frames):
        game.scene.update(FRAME)
        game.scene.draw(game.screen)


@pytest.fixture
def game(display) -> Game:
    instance = Game()
    return instance


def test_a_fresh_game_opens_the_setup_screen(game):
    press(game, pygame.K_RETURN)
    assert isinstance(game.scene, SetupScene)
    assert game.random_map is False
    draw(game)


def test_the_track_row_cycles_through_every_map_and_random(game):
    press(game, pygame.K_RETURN)
    game.scene._selection = TRACK_ROW
    seen_random = False
    for _ in range(len(game.tracks) + 1):
        draw(game)
        press(game, pygame.K_RIGHT)
        seen_random = seen_random or game.random_map
    assert seen_random
    press(game, pygame.K_LEFT)
    draw(game)


def test_a_race_starts_from_the_setup_screen(game):
    press(game, pygame.K_RETURN)
    game.scene._selection = TRACK_ROW
    for _ in range(len(game.tracks)):
        press(game, pygame.K_RIGHT)
    assert game.random_map
    press(game, pygame.K_RETURN)
    assert isinstance(game.scene, RaceScene)
    draw(game, frames=4)


def test_the_editor_opens_generates_and_returns(game):
    press(game, pygame.K_RETURN)
    press(game, pygame.K_m)
    assert isinstance(game.scene, EditorScene)
    press(game, pygame.K_g)
    assert len(game.scene._draft.control_points) >= 4
    draw(game)
    press(game, pygame.K_ESCAPE)
    assert isinstance(game.scene, SetupScene)


def test_the_controls_screen_opens_from_the_setup(game):
    press(game, pygame.K_RETURN)
    press(game, pygame.K_c)
    assert isinstance(game.scene, ControlsScene)
    draw(game)
    press(game, pygame.K_ESCAPE)
    assert isinstance(game.scene, SetupScene)


def test_the_training_setup_opens_and_draws(game):
    press(game, pygame.K_RETURN)
    press(game, pygame.K_t)
    assert isinstance(game.scene, TrainingSetupScene)
    draw(game)


def test_the_host_lobby_opens_and_draws(game):
    press(game, pygame.K_RETURN)
    game.network_mode = "host"
    press(game, pygame.K_RETURN)
    assert isinstance(game.scene, LobbyScene)
    draw(game)
    press(game, pygame.K_ESCAPE)
    assert isinstance(game.scene, SetupScene)
