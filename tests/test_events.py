import pytest

from racing.core.events import CarEliminated, EventBus, LapCompleted


def test_events_are_drained_in_order():
    bus = EventBus()
    first = LapCompleted(car_id=0, lap=1, race_time=1.0)
    second = CarEliminated(car_id=1)
    bus.publish(first)
    bus.publish(second)
    assert len(bus) == 2
    assert bus.drain() == [first, second]
    assert bus.drain() == []


def test_events_are_frozen_and_comparable():
    event = LapCompleted(car_id=2, lap=3, race_time=4.5)
    with pytest.raises(AttributeError):
        event.lap = 4  # type: ignore[misc]
    assert event == LapCompleted(car_id=2, lap=3, race_time=4.5)
