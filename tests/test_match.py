from racing.gameplay.series import Series
from racing.net.match import read_series, read_start, series_payload
from tests.helpers import circle_track


class Screen:
    def get_width(self) -> int:
        return 1280

    def get_height(self) -> int:
        return 720


class FakeGame:
    def __init__(self, tracks) -> None:
        self.tracks = tracks
        self.track_index = 0
        self.screen = Screen()
        self.series = None

    def select_track(self, index: int) -> None:
        self.track_index = index


def payload(track_name: str, entries: list[dict] | None = None, **extra) -> dict:
    default_entries = [{"label": "P1", "palette": "blue"}, {"label": "P2", "palette": "green"}]
    data = {
        "track": track_name,
        "entries": default_entries if entries is None else entries,
        "rules": {"laps_to_win": 4, "lives": 2},
    }
    data.update(extra)
    return data


def test_a_start_message_rebuilds_the_same_race():
    track = circle_track()
    game = FakeGame([track])
    race = read_start(game, payload(track.name))

    assert race is not None
    assert race.networked
    assert race.track is track
    assert [car.label for car in race.cars] == ["P1", "P2"]
    assert race.rules.laps_to_win == 4
    assert race.rules.lives == 2


def test_a_start_message_carries_the_series_score():
    track = circle_track()
    series = Series(best_of=3)
    series.record_win("P1")
    game = FakeGame([track])
    race = read_start(game, payload(track.name, series=series_payload(series)))

    assert race is not None
    assert game.series is not None
    assert game.series.best_of == 3
    assert game.series.wins == {"P1": 1}
    assert game.series.rounds == 1


def test_an_unknown_map_is_refused():
    game = FakeGame([circle_track()])
    assert read_start(game, payload("no such map")) is None


def test_a_start_without_entries_is_refused():
    track = circle_track()
    game = FakeGame([track])
    assert read_start(game, payload(track.name, entries=[])) is None


def test_series_payload_round_trips():
    series = Series(best_of=5)
    series.record_win("P2")
    series.record_win("P2")
    body = series_payload(series)
    assert body == {"best_of": 5, "rounds": 2, "wins": {"P2": 2}}
    assert series_payload(None) is None


def test_garbage_series_is_ignored():
    track = circle_track()
    game = FakeGame([track])
    race = read_start(game, payload(track.name, series={"best_of": 4, "wins": "lots"}))
    assert race is not None
    assert game.series is None


def test_a_snapshot_can_carry_the_series():
    snapshot = {"phase": "racing", "series": {"best_of": 3, "rounds": 2, "wins": {"P1": 2}}}
    series = read_series(snapshot)
    assert series is not None
    assert series.rounds == 2
    assert series.champion() == "P1"


def test_a_snapshot_without_a_series_clears_it():
    assert read_series({"phase": "racing", "series": None}) is None
