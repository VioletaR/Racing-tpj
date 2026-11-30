from collections import defaultdict

import pygame

from racing.controls.commands import (
    MENU,
    Command,
    default_schemes,
    event_command,
    held_commands,
    to_intent,
)
from racing.core.intent import Intent

PLAYER_ONE, PLAYER_TWO, _, _ = default_schemes()


def keys_with(*codes: int) -> defaultdict[int, bool]:
    """Sparse stand-in for ``pygame.key.get_pressed()``; any key code works."""
    pressed: defaultdict[int, bool] = defaultdict(bool)
    for code in codes:
        pressed[code] = True
    return pressed


def test_wasd_accelerates_and_steers():
    intent = to_intent(held_commands(keys_with(pygame.K_w, pygame.K_d), PLAYER_ONE))
    assert intent == Intent(throttle=1.0, steer=1.0)


def test_opposite_keys_cancel_out():
    intent = to_intent(held_commands(keys_with(pygame.K_w, pygame.K_s), PLAYER_ONE))
    assert intent.throttle == 0.0
    assert intent.steer == 0.0


def test_each_player_has_an_independent_scheme():
    assert Command.ACCELERATE in held_commands(keys_with(pygame.K_UP), PLAYER_TWO)
    assert Command.ACCELERATE not in held_commands(keys_with(pygame.K_UP), PLAYER_ONE)


def test_no_keys_means_no_intent():
    assert to_intent(held_commands(keys_with(), PLAYER_ONE)) == Intent.neutral()


def test_rebinding_changes_what_drives_the_car():
    scheme = default_schemes()[0]
    scheme.assign(Command.ACCELERATE, pygame.K_q)
    assert Command.ACCELERATE in held_commands(keys_with(pygame.K_q), scheme)
    assert Command.ACCELERATE not in held_commands(keys_with(pygame.K_w), scheme)


def test_event_command_uses_the_binding_table():
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
    assert event_command(event, MENU) is Command.CONFIRM
    assert event_command(pygame.event.Event(pygame.KEYUP, key=pygame.K_RETURN), MENU) is None
    assert event_command(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F9), MENU) is None


def test_intent_clamps_out_of_range_values():
    clamped = Intent(throttle=5.0, steer=-9.0).clamped()
    assert clamped.throttle == 1.0
    assert clamped.steer == -1.0


def test_describe_lists_the_four_keys():
    assert PLAYER_ONE.describe().split() == ["W", "S", "A", "D"]
    assert PLAYER_TWO.describe().split() == ["UP", "DOWN", "LEFT", "RIGHT"]
