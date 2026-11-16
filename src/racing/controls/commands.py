"""Key bindings as data.

Each player owns a :class:`ControlScheme`: one key per driving command. Menus
use their own scheme, which may accept several keys per command (Enter or Space
to confirm, for instance).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum

import pygame

from racing.core.intent import Intent


class Command(StrEnum):
    ACCELERATE = "accelerate"
    BRAKE = "brake"
    LEFT = "left"
    RIGHT = "right"
    PAUSE = "pause"
    CONFIRM = "confirm"
    RESTART = "restart"
    QUIT = "quit"


DRIVING_COMMANDS: tuple[Command, ...] = (
    Command.ACCELERATE,
    Command.BRAKE,
    Command.LEFT,
    Command.RIGHT,
)


@dataclass(slots=True)
class ControlScheme:
    bindings: dict[Command, tuple[int, ...]] = field(default_factory=dict)

    def key(self, command: Command) -> int | None:
        codes = self.bindings.get(command)
        return codes[0] if codes else None

    def assign(self, command: Command, key: int) -> None:
        self.bindings[command] = (key,)

    def uses(self, key: int) -> Command | None:
        for command, codes in self.bindings.items():
            if key in codes:
                return command
        return None

    def describe(self) -> str:
        names = [pygame.key.name(self.key(command) or 0).upper() for command in DRIVING_COMMANDS]
        return "  ".join(names)

    def copy(self) -> ControlScheme:
        return ControlScheme(bindings=dict(self.bindings))


def _scheme(accelerate: int, brake: int, left: int, right: int) -> ControlScheme:
    return ControlScheme(
        bindings={
            Command.ACCELERATE: (accelerate,),
            Command.BRAKE: (brake,),
            Command.LEFT: (left,),
            Command.RIGHT: (right,),
        }
    )


def default_schemes() -> list[ControlScheme]:
    """Fresh default layouts for up to four local players."""
    return [
        _scheme(pygame.K_w, pygame.K_s, pygame.K_a, pygame.K_d),
        _scheme(pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT),
        _scheme(pygame.K_i, pygame.K_k, pygame.K_j, pygame.K_l),
        _scheme(pygame.K_KP8, pygame.K_KP5, pygame.K_KP4, pygame.K_KP6),
    ]


MENU = ControlScheme(
    bindings={
        Command.CONFIRM: (pygame.K_RETURN, pygame.K_SPACE),
        Command.RESTART: (pygame.K_r,),
        Command.PAUSE: (pygame.K_p,),
        Command.QUIT: (pygame.K_ESCAPE,),
    }
)

MENU_KEYS: frozenset[int] = frozenset(code for codes in MENU.bindings.values() for code in codes)


def event_command(event: pygame.event.Event, scheme: ControlScheme) -> Command | None:
    """Map a KEYDOWN event to a command; a key press is an occurrence, not a state."""
    if event.type != pygame.KEYDOWN:
        return None
    for command, codes in scheme.bindings.items():
        if event.key in codes:
            return command
    return None


def held_commands(pressed: Sequence[bool], scheme: ControlScheme) -> frozenset[Command]:
    """Commands whose key is currently down (level-triggered input)."""
    return frozenset(
        command
        for command, codes in scheme.bindings.items()
        if any(pressed[code] for code in codes)
    )


def to_intent(commands: frozenset[Command]) -> Intent:
    throttle = float(Command.ACCELERATE in commands) - float(Command.BRAKE in commands)
    steer = float(Command.RIGHT in commands) - float(Command.LEFT in commands)
    return Intent(throttle=throttle, steer=steer)
