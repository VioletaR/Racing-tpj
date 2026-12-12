# `controls/`: remappable input

Part of the [racing package](../README.md); repository overview in the [root README](../../../README.md).

Input is a command layer: keys never change physics directly. The deck pattern behind this is
documented in [PATTERNS.md](../../../PATTERNS.md).

| File | Role |
| --- | --- |
| `commands.py` | `Command` enum, `ControlScheme` mapping one command to one key for players and to several for menus, `default_schemes()`, `MENU` and `MENU_KEYS`, plus `event_command`, `held_commands` and `to_intent` |
| `keyboard.py` | `KeyboardBrain`, the only code that samples `pygame.key.get_pressed()` |
| `lineup.py` | `Lineup` and `PlayerSlot`: which of up to four players race, their schemes, enable and disable, uniqueness checks and JSON persistence |

The eight driving commands are accelerate, brake, left and right; menus add pause, confirm, restart
and quit. The defaults:

| Player | Accelerate | Brake | Left | Right |
| --- | --- | --- | --- | --- |
| P1 | `W` | `S` | `A` | `D` |
| P2 | up arrow | down arrow | left arrow | right arrow |
| P3 | `I` | `K` | `J` | `L` |
| P4 | numpad 8 | numpad 5 | numpad 4 | numpad 6 |

`to_intent` converts the held commands to an `Intent`, so two players pressing accelerate both produce
the same request and the physics learns nothing about keyboards.

Remapping happens in the setup screen. `C` on a player row opens the rebinding screen, `UP` and
`DOWN` pick one of that player's four actions, `ENTER` listens for the new key and `R` restores the
defaults for that player.

`Lineup` enforces that a key belongs to at most one enabled player and refuses menu keys. Binding
changes are validated before they are accepted and written to `controls.json` on save, which the setup
screen reloads next launch.

```
keys held  -> held_commands(scheme) -> to_intent -> Intent
key down   -> event_command(scheme) -> Command   (menus)
```

Tests: `test_controls.py`.
