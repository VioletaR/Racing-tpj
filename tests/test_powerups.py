import pytest

from racing.config.tuning import CarTuning, PowerUpTuning, RaceRules
from racing.core.events import PowerUpCollected
from racing.core.intent import Intent
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, RESPAWNING
from racing.gameplay.powerups import PowerUpKind
from racing.net import protocol
from racing.physics.body import Body, step_body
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


def test_zones_sit_on_the_road():
    race = ready_race()
    assert len(race.powerups.zones) == PowerUpTuning().zones
    for zone in race.powerups.zones:
        assert race.track.distance_to_line(zone.position) < 30.0
        assert race.track.is_on_road(zone.position)


def test_a_pickup_triggers_once_then_goes_on_cooldown():
    race = ready_race()
    zone = zone_of(race, PowerUpKind.SPEED)
    drive_into(race, 0, zone.position)
    race.update(FRAME, {})

    assert race.car(0).boost_timer > 0.0
    assert zone.cooldown > PowerUpTuning().respawn - 1.0

    collected = [event for event in race.bus.drain() if isinstance(event, PowerUpCollected)]
    assert [event.kind for event in collected] == [PowerUpKind.SPEED.value]


def test_speed_boosts_only_the_collector():
    race = ready_race()
    drive_into(race, 0, zone_of(race, PowerUpKind.SPEED).position)
    race.update(FRAME, {})

    assert race.car(0).speed_factor > 1.0
    assert race.car(1).speed_factor == pytest.approx(1.0)


def test_the_global_rush_speeds_everyone_up():
    race = ready_race(players=3)
    drive_into(race, 0, zone_of(race, PowerUpKind.GLOBAL).position)
    race.update(FRAME, {})

    tuning = PowerUpTuning()
    assert race.powerups.global_timer > 0.0
    for car in race.cars:
        assert car.speed_factor == pytest.approx(tuning.global_factor)
    assert tuning.global_factor > tuning.boost_factor  # "really fast"


def test_sticky_leaves_a_puddle_for_the_others():
    race = ready_race()
    drive_into(race, 0, zone_of(race, PowerUpKind.STICKY).position)
    race.update(FRAME, {})

    assert len(race.powerups.puddles) == 1
    puddle = race.powerups.puddles[0]

    drive_into(race, 1, puddle.position)
    race.update(FRAME, {})
    assert race.car(1).slow_timer > 0.0
    assert race.car(1).speed_factor < 1.0


def test_the_dropper_is_immune_to_its_own_puddle_for_a_moment():
    race = ready_race()
    drive_into(race, 0, zone_of(race, PowerUpKind.STICKY).position)
    race.update(FRAME, {})

    puddle = race.powerups.puddles[0]
    drive_into(race, 0, puddle.position)
    race.update(FRAME, {})
    assert race.car(0).slow_timer == pytest.approx(0.0)


def test_life_gives_one_more_life_up_to_the_cap():
    race = ready_race()
    car = race.car(0)
    before = car.lives
    drive_into(race, 0, zone_of(race, PowerUpKind.LIFE).position)
    race.update(FRAME, {})
    assert car.lives == before + 1

    car.lives = PowerUpTuning().life_cap
    zone = zone_of(race, PowerUpKind.LIFE)
    zone.cooldown = 0.0
    drive_into(race, 0, zone.position)
    race.update(FRAME, {})
    assert car.lives == PowerUpTuning().life_cap


def test_bomb_crashes_one_random_other_car():
    race = ready_race(players=3)
    drive_into(race, 0, zone_of(race, PowerUpKind.BOMB).position)
    race.update(FRAME, {})

    victims = [car for car in race.cars if car.car_id != 0]
    crashed = [car for car in victims if car.state == RESPAWNING]
    assert len(crashed) == 1
    assert race.car(0).state == DRIVING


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


def test_power_up_state_round_trips_through_a_snapshot():
    race = ready_race()
    drive_into(race, 0, zone_of(race, PowerUpKind.STICKY).position)
    race.update(FRAME, {})
    drive_into(race, 1, zone_of(race, PowerUpKind.GLOBAL).position)
    race.update(FRAME, {})

    replica = make_race(track=race.track, rules=RaceRules(countdown=0.0), players=2)
    replica.apply_snapshot(race.snapshot(), FRAME)

    assert len(replica.powerups.puddles) == len(race.powerups.puddles)
    assert replica.powerups.global_timer == pytest.approx(race.powerups.global_timer, abs=0.05)
    assert replica.powerups.zones[0].cooldown == pytest.approx(
        race.powerups.zones[0].cooldown, abs=0.05
    )
    assert replica.car(1).boost_timer == pytest.approx(race.car(1).boost_timer, abs=0.05)


def test_a_speed_factor_raises_the_reachable_speed():
    tuning = CarTuning()
    plain = Body()
    boosted = Body()
    for _ in range(240):
        step_body(plain, Intent(1.0, 0.0), FRAME, tuning)
        step_body(boosted, Intent(1.0, 0.0), FRAME, tuning, 2.0)

    assert plain.forward_speed == pytest.approx(tuning.max_speed, abs=5.0)
    assert boosted.forward_speed == pytest.approx(tuning.max_speed * 2.0, abs=10.0)


def test_a_sticky_factor_slows_the_reachable_speed():
    tuning = CarTuning()
    stuck = Body()
    for _ in range(240):
        step_body(stuck, Intent(1.0, 0.0), FRAME, tuning, 0.45)
    assert stuck.forward_speed < tuning.max_speed * 0.5


def test_a_snapshot_with_power_ups_still_fits_one_datagram():
    race = ready_race(players=4)
    for index in range(4):
        drive_into(race, index, zone_of(race, PowerUpKind.STICKY).position)
        race.powerups.zones[0].cooldown = 0.0
        race.update(FRAME, {})
    packet = protocol.encode(protocol.SNAPSHOT, race.snapshot())
    assert len(packet) < protocol.MAX_PACKET


def grant(race, car_index: int, kind: PowerUpKind) -> None:
    """Give a car one specific pickup without hunting for its zone."""
    zone = race.powerups.zones[0]
    zone.kind = kind
    zone.cooldown = 0.0
    drive_into(race, car_index, zone.position)
    race.update(FRAME)


def test_zone_cycle_covers_every_kind():
    from racing.gameplay.powerups import ZONE_CYCLE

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
