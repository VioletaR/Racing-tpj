"""Track selector state: maps plus a RANDOM entry, and one generated slot."""

from types import SimpleNamespace

from racing.app import Game
from racing.track_select import GENERATED_PREFIX, cycle_choice


def test_stepping_forward_through_maps():
    assert cycle_choice(4, 0, False, 1) == (1, False)
    assert cycle_choice(4, 2, False, 1) == (3, False)


def test_the_last_step_reaches_random():
    assert cycle_choice(4, 3, False, 1) == (3, True)


def test_random_wraps_forward_to_the_first_map():
    assert cycle_choice(4, 2, True, 1) == (0, False)


def test_random_wraps_backward_to_the_last_map():
    assert cycle_choice(4, 2, True, -1) == (3, False)


def test_stepping_back_from_the_first_map_reaches_random():
    assert cycle_choice(4, 0, False, -1) == (0, True)


def test_an_empty_game_has_no_random_entry():
    assert cycle_choice(0, 0, False, 1) == (0, False)


def test_a_generated_map_takes_one_slot():
    game = SimpleNamespace(tracks=[SimpleNamespace(name="Workbench Dumbbell")])
    first = SimpleNamespace(name=f"{GENERATED_PREFIX} 1")
    index = Game.add_generated_track(game, first)
    assert index == 1
    assert [track.name for track in game.tracks] == ["Workbench Dumbbell", f"{GENERATED_PREFIX} 1"]

    second = SimpleNamespace(name=GENERATED_PREFIX)
    again = Game.add_generated_track(game, second)
    assert again == 1
    assert len(game.tracks) == 2
    assert game.tracks[1] is second
