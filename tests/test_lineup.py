import pygame
import pytest

from racing.controls.commands import (
    DRIVING_COMMANDS,
    Command,
    default_schemes,
)
from racing.controls.lineup import Lineup, load_lineup, save_lineup

PLAYER_ONE, PLAYER_TWO, _, _ = default_schemes()


def test_default_lineup_has_two_players():
    lineup = Lineup()
    assert lineup.enabled_indices() == [0, 1]
    assert lineup.enabled_count() == 2


def test_toggle_adds_and_removes_a_player():
    lineup = Lineup()
    lineup.toggle(2)
    assert 2 in lineup.enabled_indices()
    lineup.toggle(2)
    assert 2 not in lineup.enabled_indices()


def test_cannot_remove_the_last_player():
    lineup = Lineup()
    lineup.toggle(1)
    assert lineup.enabled_indices() == [0]
    assert lineup.toggle(0) is False
    assert lineup.enabled_indices() == [0]


def test_assign_rebinds_one_action():
    lineup = Lineup()
    assert lineup.assign(0, Command.BRAKE, pygame.K_q) is None
    assert lineup.slots[0].scheme.key(Command.BRAKE) == pygame.K_q
    # everything else keeps its default
    assert lineup.slots[0].scheme.key(Command.ACCELERATE) == pygame.K_w


def test_assign_rejects_a_key_used_by_another_player():
    lineup = Lineup()
    error = lineup.assign(0, Command.BRAKE, pygame.K_UP)  # P2 accelerates with UP
    assert error == "already used by P2"
    assert lineup.slots[0].scheme.key(Command.BRAKE) == pygame.K_s


def test_assign_rejects_a_key_used_by_another_action():
    lineup = Lineup()
    error = lineup.assign(0, Command.BRAKE, pygame.K_a)  # P1 steers left with A
    assert error == "already used for LEFT"
    assert lineup.slots[0].scheme.key(Command.BRAKE) == pygame.K_s


def test_assign_rejects_menu_keys():
    lineup = Lineup()
    assert lineup.assign(0, Command.BRAKE, pygame.K_p) == "that key is used by the menus"
    assert lineup.assign(0, Command.BRAKE, pygame.K_ESCAPE) == "that key is used by the menus"


def test_disabled_players_do_not_reserve_keys():
    lineup = Lineup()
    lineup.toggle(0)  # only P2 races now
    assert lineup.assign(1, Command.BRAKE, pygame.K_w) is None


def test_reset_restores_the_default_layout():
    lineup = Lineup()
    lineup.assign(0, Command.ACCELERATE, pygame.K_q)
    lineup.reset(0)
    assert lineup.slots[0].scheme.key(Command.ACCELERATE) == pygame.K_w


def test_bindings_round_trip_through_disk(tmp_path):
    lineup = Lineup()
    lineup.assign(0, Command.ACCELERATE, pygame.K_q)
    lineup.toggle(2)
    path = tmp_path / "controls.json"
    save_lineup(lineup, path)

    restored = load_lineup(path)
    assert restored.enabled_indices() == [0, 1, 2]
    assert restored.slots[0].scheme.key(Command.ACCELERATE) == pygame.K_q
    assert restored.slots[1].scheme.key(Command.ACCELERATE) == pygame.K_UP


def test_missing_file_falls_back_to_defaults(tmp_path):
    lineup = load_lineup(tmp_path / "nope.json")
    assert lineup.enabled_indices() == [0, 1]
    for command in DRIVING_COMMANDS:
        assert lineup.slots[0].scheme.key(command) == PLAYER_ONE.key(command)


def test_corrupt_file_falls_back_to_defaults(tmp_path):
    path = tmp_path / "controls.json"
    path.write_text("{ not json", encoding="utf-8")
    assert load_lineup(path).enabled_indices() == [0, 1]


def test_partial_file_keeps_defaults_for_missing_keys(tmp_path):
    path = tmp_path / "controls.json"
    path.write_text('{"players": [{"enabled": true, "keys": {"brake": 113}}]}', encoding="utf-8")
    lineup = load_lineup(path)
    assert lineup.slots[0].scheme.key(Command.BRAKE) == 113
    assert lineup.slots[0].scheme.key(Command.ACCELERATE) == pygame.K_w
    assert lineup.enabled_count() >= 1


def test_a_lineup_with_everyone_removed_still_has_a_player():
    payload = {"players": [{"enabled": False, "keys": {}} for _ in range(4)]}
    lineup = Lineup.from_dict(payload)
    assert lineup.enabled_count() == 1


@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_every_slot_has_a_full_default_layout(index):
    lineup = Lineup()
    for command in DRIVING_COMMANDS:
        assert lineup.slots[index].scheme.key(command) is not None
