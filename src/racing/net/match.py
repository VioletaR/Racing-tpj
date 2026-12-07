"""A networked match: build the authoritative race, announce it, adopt it.

The host creates the race and describes it in a START message; a client rebuilds
the same race from that description. The same path serves the first round, a
restart, and every round of a best-of-N series.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any

from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import EventBus
from racing.gameplay.race import Race
from racing.gameplay.race_types import RaceEntry
from racing.gameplay.series import SERIES_LENGTHS, Series
from racing.net.host_session import HostSession

if TYPE_CHECKING:
    from racing.app import Game
    from racing.world.track import Track


def build_race(
    game: Game,
    track: Track,
    entries: list[RaceEntry],
    rules: RaceRules,
    hot_potato: bool = False,
) -> Race:
    """A networked race on either side: same cars, same rules, same map."""
    race = Race(
        track,
        rules,
        CarTuning(),
        EventBus(),
        game.screen.get_width(),
        game.screen.get_height(),
        entries,
    )
    race.networked = True
    race.hot_potato = hot_potato
    return race


def host_race(game: Game, track: Track, entries: list[RaceEntry], rules: RaceRules) -> Race:
    """Build the host's race and announce it, so every client lines up with it."""
    race = build_race(game, track, entries, rules, game.hot_potato)
    session = game.net_session
    if isinstance(session, HostSession):
        session.announce_start(
            track.name, entries, rules, series=game.series, hot_potato=game.hot_potato
        )
    return race


def read_start(game: Game, payload: dict[str, Any]) -> Race | None:
    """Client side: rebuild the race the host just announced."""
    wanted = payload.get("track")
    index = next(
        (position for position, item in enumerate(game.tracks) if item.name == wanted),
        None,
    )
    if index is None:
        return None
    entries = read_entries(payload)
    if not entries:
        return None
    game.select_track(index)
    game.series = read_series(payload)
    try:
        return build_race(
            game,
            game.tracks[index],
            entries,
            read_rules(payload),
            hot_potato=bool(payload.get("hot_potato")),
        )
    except ValueError:
        return None


def series_payload(series: Series | None) -> dict[str, Any] | None:
    """The series state a client needs to show the score."""
    if series is None:
        return None
    return {"best_of": series.best_of, "rounds": series.rounds, "wins": dict(series.wins)}


def read_entries(payload: dict[str, Any]) -> list[RaceEntry]:
    raw = payload.get("entries")
    if not isinstance(raw, list) or not raw:
        return []
    entries: list[RaceEntry] = []
    for item in raw:
        if not isinstance(item, dict):
            return []
        label = item.get("label")
        palette = item.get("palette")
        if not isinstance(label, str) or not isinstance(palette, str):
            return []
        entries.append(RaceEntry(label=label[:8], palette=palette[:12]))
    return entries


def read_rules(payload: dict[str, Any]) -> RaceRules:
    raw = payload.get("rules")
    allowed = {field.name for field in dataclasses.fields(RaceRules)}
    values: dict[str, Any] = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            if key in allowed and isinstance(value, int | float) and not isinstance(value, bool):
                values[key] = value
    return RaceRules(**values)


def read_series(payload: dict[str, Any]) -> Series | None:
    raw = payload.get("series")
    if not isinstance(raw, dict):
        return None
    best_of = raw.get("best_of")
    if not isinstance(best_of, int) or isinstance(best_of, bool) or best_of not in SERIES_LENGTHS:
        return None
    rounds = raw.get("rounds")
    series = Series(best_of=best_of, rounds=rounds if isinstance(rounds, int) else 0)
    wins = raw.get("wins")
    if isinstance(wins, dict):
        series.wins = {
            str(label): int(count)
            for label, count in wins.items()
            if isinstance(count, int) and not isinstance(count, bool) and count >= 0
        }
    return series
