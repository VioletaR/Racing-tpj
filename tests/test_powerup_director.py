import pytest

from racing.config.tuning import RaceRules
from racing.core.events import PowerUpCollected
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, RESPAWNING
from racing.gameplay.powerup_types import ZONE_CYCLE, PowerUpKind
from tests.helpers import advance_to_racing, make_race

FRAME = 1.0 / 60.0


def ready_race(players: int = 2):
    race = make_race(rules=RaceRules(countdown=0.0), players=players)
    advance_to_racing(race)
    return race


def zone_of(race, kind: PowerUpKind):
    return next(zone for zone in race.powerups.zones if zone.kind is kind)


def drive_into(race, car_index: int, position: Vec2) -> None:
    car = race.car(car_index)
    car.body.position = position
    car.body.velocity = Vec2()


def grant(race, car_index: int, kind: PowerUpKind) -> None:
    """Give a car one specific pickup without hunting for its zone."""
    zone = race.powerups.zones[0]
    zone.kind = kind
    zone.cooldown = 0.0
    drive_into(race, car_index, zone.position)
    race.update(FRAME)


def test_a_used_zone_comes_back_after_its_cooldown():
    race = ready_race()
    zone = zone_of(race, PowerUpKind.SPEED)
    drive_into(race, 0, zone.position)
    race.update(FRAME, {})
    race.bus.drain()

    zone.cooldown = 0.0
    drive_into(race, 0, zone.position)
    race.update(FRAME, {})
    collected = [event for event in race.bus.drain() if isinstance(event, PowerUpCollected)]
    assert len(collected) == 1


def test_puddles_expire():
    race = ready_race()
    drive_into(race, 0, zone_of(race, PowerUpKind.STICKY).position)
    race.update(FRAME, {})
    assert race.powerups.puddles
    race.powerups.puddles[0].remaining = 0.01
    race.update(FRAME, {})
    assert race.powerups.puddles == []


def test_zone_cycle_covers_every_kind():
    assert set(ZONE_CYCLE) == set(PowerUpKind)
    assert len(ZONE_CYCLE) == len(list(PowerUpKind))


def test_shield_absorbs_one_crash():
    race = ready_race(players=2)
    race.hot_potato = True
    grant(race, 0, PowerUpKind.SHIELD)
    assert race.car(0).shield_timer > 0.0
    lives = race.car(0).lives

    first, second = race.car(0), race.car(1)
    second.body.position = first.body.position + Vec2(4.0, 0.0)
    race.update(FRAME, {})

    assert race.car(0).lives == lives
    assert race.car(0).shield_timer == pytest.approx(0.0)
    assert race.car(1).state == RESPAWNING  # the shield does not save the other car

    # a second hit costs a life now
    second.body.position = first.body.position + Vec2(4.0, 0.0)
    second.restore_state(DRIVING)
    race.update(FRAME, {})
    assert race.car(0).lives == lives - 1


def test_ghost_passes_through_cars_and_blocks():
    race = ready_race(players=2)
    race.hot_potato = True
    grant(race, 0, PowerUpKind.GHOST)
    assert race.car(0).ghost_timer > 0.0

    first, second = race.car(0), race.car(1)
    second.body.position = first.body.position + Vec2(4.0, 0.0)
    race.update(FRAME, {})

    assert race.car(0).lives == race.rules.lives
    assert race.car(1).lives == race.rules.lives
    assert race.car(0).state == DRIVING


def test_lightning_slows_the_others_not_the_collector():
    race = ready_race(players=3)
    grant(race, 0, PowerUpKind.LIGHTNING)

    assert race.car(0).slow_timer == pytest.approx(0.0)
    assert race.car(1).slow_timer > 0.0
    assert race.car(2).slow_timer > 0.0
    assert race.car(0).speed_factor == pytest.approx(1.0)
    assert race.car(1).speed_factor < 1.0


def test_snapshot_carries_shield_and_ghost():
    race = ready_race(players=2)
    grant(race, 0, PowerUpKind.SHIELD)
    zone = race.powerups.zones[0]
    zone.kind = PowerUpKind.GHOST
    zone.cooldown = 0.0
    drive_into(race, 1, zone.position)
    race.update(FRAME, {})

    replica = make_race(track=race.track, rules=RaceRules(countdown=0.0), players=2)
    replica.apply_snapshot(race.snapshot(), FRAME)

    assert replica.car(0).shield_timer == pytest.approx(race.car(0).shield_timer, abs=0.05)
    assert replica.car(1).ghost_timer == pytest.approx(race.car(1).ghost_timer, abs=0.05)
