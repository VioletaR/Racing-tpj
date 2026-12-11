# `controls/` — remappable input

Input is a *command* layer: physical keys never touch physics directly
(GUIDELINES G-P4.1, Presentation 4 Command pattern).

| File | Role |
| --- | --- |
| `commands.py` | `Command` enum (accelerate, brake, left, right + menu: pause, confirm, restart, quit); `ControlScheme` maps one command → one key for players, many keys for menus; `default_schemes()` gives WASD, arrows, IJKL, numpad 8/5/4/6; `MENU` scheme and `MENU_KEYS` |
| `keyboard.py` | `KeyboardBrain` — the only code that samples `pygame.key.get_pressed()`; converts held bindings into an `Intent` and menu commands |
| `lineup.py` | `Lineup` / `PlayerSlot`: which of up to four players race, their schemes, enable/disable, uniqueness (a key belongs to at most one enabled player, menu keys reserved), and JSON persistence to `controls.json` |

The setup screen edits the `Lineup`; the race scene asks it for one `Brain` per
enabled player. Neural bots use the same `Brain` protocol from `ai/driver.py`,
so the rules never branch on "human or AI". A key that is re-bound in the
controls screen is validated before it is accepted and written back to
`controls.json` on successful save.
