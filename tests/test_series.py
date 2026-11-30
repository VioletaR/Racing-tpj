import random

import pytest

from racing.gameplay.series import Series, choose_map, cycle_length


def test_target_is_majority():
    assert Series(best_of=3).target == 2
    assert Series(best_of=5).target == 3


def test_invalid_length_is_rejected():
    with pytest.raises(ValueError):
        Series(best_of=4)


def test_wins_accumulate_and_count_rounds():
    series = Series(best_of=3)
    series.record_win("P1")
    series.record_win("P1")
    series.record_win("P2")
    assert series.wins == {"P1": 2, "P2": 1}
    assert series.rounds == 3


def test_champion_only_after_the_target():
    series = Series(best_of=3)
    series.record_win("P1")
    assert series.champion() is None
    assert not series.decided
    series.record_win("P1")
    assert series.champion() == "P1"
    assert series.decided


def test_score_keeps_the_lineup_order():
    series = Series(best_of=3)
    series.record_win("P2")
    assert series.score(["P1", "P2", "P3"]) == [("P1", 0), ("P2", 1), ("P3", 0)]


def test_best_of_five_runs_to_three():
    series = Series(best_of=5)
    for _ in range(2):
        series.record_win("P1")
        series.record_win("P2")
    assert not series.decided
    series.record_win("P2")
    assert series.champion() == "P2"


def test_choose_map_avoids_the_previous_one():
    rng = random.Random(7)
    names = ["a", "b", "c"]
    for _ in range(20):
        assert names[choose_map(names, "b", rng)] != "b"


def test_choose_map_returns_the_only_map():
    rng = random.Random(1)
    assert choose_map(["only"], "only", rng) == 0


def test_choose_map_needs_candidates():
    with pytest.raises(ValueError):
        choose_map([], None, random.Random(0))


def test_choose_map_is_deterministic_for_a_seed():
    first = [choose_map(["a", "b", "c", "d"], None, random.Random(3)) for _ in range(5)]
    second = [choose_map(["a", "b", "c", "d"], None, random.Random(3)) for _ in range(5)]
    assert first == second


def test_the_series_length_cycles_both_ways():
    assert cycle_length(1, 1) == 3
    assert cycle_length(3, 1) == 5
    assert cycle_length(5, 1) == 1
    assert cycle_length(1, -1) == 5
    assert cycle_length(5, -1) == 3
