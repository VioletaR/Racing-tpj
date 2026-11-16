"""Which players are racing, and the keys each one uses.

Bindings are per player and per command, so two people sharing a keyboard can
lay their controls out however they like. A key may only belong to one enabled
player — otherwise one press would drive two cars — and keys used by the menus
are reserved.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from racing.controls.commands import (
    DRIVING_COMMANDS,
    MENU_KEYS,
    Command,
    ControlScheme,
    default_schemes,
)

MAX_PLAYERS = 4


@dataclass(slots=True)
class PlayerSlot:
    scheme: ControlScheme
    enabled: bool = False


@dataclass(slots=True)
class Lineup:
    slots: list[PlayerSlot] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.slots:
            self.slots = [
                PlayerSlot(scheme=scheme, enabled=index < 2)
                for index, scheme in enumerate(default_schemes())
            ]

    @property
    def max_players(self) -> int:
        return len(self.slots)

    def enabled_indices(self) -> list[int]:
        return [index for index, slot in enumerate(self.slots) if slot.enabled]

    def enabled_count(self) -> int:
        return len(self.enabled_indices())

    def toggle(self, index: int) -> bool:
        """Add or remove a player. Refuses to remove the last one."""
        slot = self.slots[index]
        if slot.enabled:
            if self.enabled_count() <= 1:
                return False
            slot.enabled = False
            return True
        slot.enabled = True
        return True

    def key_owner(self, key: int, ignore: int | None = None) -> int | None:
        """Player index currently bound to ``key``, if any."""
        for index, slot in enumerate(self.slots):
            if not slot.enabled or index == ignore:
                continue
            if slot.scheme.uses(key) is not None:
                return index
        return None

    def assign(self, index: int, command: Command, key: int) -> str | None:
        """Bind ``key`` to ``command`` for a player; returns an error message or None."""
        if key in MENU_KEYS:
            return "that key is used by the menus"
        owner = self.key_owner(key, ignore=index)
        if owner is not None:
            return f"already used by P{owner + 1}"
        taken = self.slots[index].scheme.uses(key)
        if taken is not None and taken is not command:
            return f"already used for {taken.value.upper()}"
        self.slots[index].scheme.assign(command, key)
        return None

    def reset(self, index: int) -> None:
        self.slots[index].scheme = default_schemes()[index]

    def to_dict(self) -> dict[str, Any]:
        return {
            "players": [
                {
                    "enabled": slot.enabled,
                    "keys": {
                        command.value: slot.scheme.key(command) for command in DRIVING_COMMANDS
                    },
                }
                for slot in self.slots
            ]
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Lineup:
        players = payload.get("players")
        if not isinstance(players, list):
            return cls()
        defaults = default_schemes()
        slots: list[PlayerSlot] = []
        for index in range(MAX_PLAYERS):
            scheme = defaults[index]
            enabled = index < 2
            entry = players[index] if index < len(players) else None
            if isinstance(entry, dict):
                keys = entry.get("keys")
                if isinstance(keys, dict):
                    for command in DRIVING_COMMANDS:
                        code = keys.get(command.value)
                        if isinstance(code, int):
                            scheme.assign(command, code)
                enabled = bool(entry.get("enabled", enabled))
            slots.append(PlayerSlot(scheme=scheme, enabled=enabled))
        lineup = cls(slots=slots)
        if lineup.enabled_count() == 0:
            lineup.slots[0].enabled = True
        return lineup


def load_lineup(path: Path) -> Lineup:
    """Read saved bindings; anything unreadable falls back to the defaults."""
    try:
        return Lineup.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return Lineup()


def save_lineup(lineup: Lineup, path: Path) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(lineup.to_dict(), indent=1) + "\n", encoding="utf-8")
    except OSError:
        return  # a read-only checkout must not stop the game
