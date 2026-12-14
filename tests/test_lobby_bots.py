"""Host games line up the host's trained bots in the free grid slots."""

from __future__ import annotations

import random

from racing.ai.evolution import LAYERS
from racing.ai.network import random_genome
from racing.app import Game
from racing.scenes.lobby import LobbyScene
from racing.scenes.race_entries import BOT_PREFIX
from racing.scenes.setup import BOTS_ROW, SetupScene
from tests.helpers import circle_track
from tests.stub_game import StubGame


def lobby(game) -> LobbyScene:
    scene = LobbyScene.__new__(LobbyScene)  # no sockets: only the grid is tested
    scene._game = game
    return scene


def labelled(entries) -> list[str]:
    return [entry.label for entry in entries]


def make_game(bots: int = 0, trained: bool = True) -> StubGame:
    game = StubGame(track=circle_track(), bots=bots)
    if trained:
        game.network = random_genome(random.Random(4), LAYERS)
    return game


def test_a_host_without_a_trained_driver_has_no_bots():
    assert labelled(lobby(make_game(bots=2, trained=False))._host_entries(0)) == ["P1"]


def test_bots_fill_the_spawns_left_by_the_joining_clients():
    game = make_game(bots=2)
    assert labelled(lobby(game)._host_entries(0)) == ["P1", "BOT1", "BOT2"]


def test_joined_clients_take_their_place_before_the_bots():
    game = make_game(bots=2)
    assert labelled(lobby(game)._host_entries(2)) == ["P1", "P2", "P3", "BOT1"]


def test_a_full_grid_leaves_no_room_for_bots():
    game = make_game(bots=2)
    assert labelled(lobby(game)._host_entries(3)) == ["P1", "P2", "P3", "P4"]


def test_bot_entries_survive_the_start_payload():
    from racing.net.match import read_entries

    entries = lobby(make_game(bots=1))._host_entries(0)
    payload = {"entries": [{"label": e.label, "palette": e.palette} for e in entries]}
    read = read_entries(payload)
    assert labelled(read) == ["P1", "BOT1"]
    assert read[1].label.startswith(BOT_PREFIX)


def test_setup_changes_the_bot_count_in_host_mode(display):
    game = Game()
    game.network_mode = "host"
    scene = SetupScene(game)
    scene._selection = BOTS_ROW
    scene._adjust(1)
    assert game.bots == 1
    game.network_mode = "join"
    scene._adjust(1)
    assert game.bots == 1  # a joining client does not choose the grid
