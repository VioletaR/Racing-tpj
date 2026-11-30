from dataclasses import replace

from racing.config.tuning import RaceRules
from racing.core.vec2 import Vec2
from racing.entities.car import DRIVING, RESPAWNING
from racing.gameplay.race import Race
from racing.render.effects import Effects
from racing.world.tilemap import Surface, TileMap
from tests.helpers import advance_to_racing, make_race

FRAME = 1.0 / 60.0


def ready_race(hot_potato: bool, players: int = 2) -> Race:
    race = make_race(rules=RaceRules(countdown=0.0), players=players)
    race.hot_potato = hot_potato
    race.powerups.zones.clear()  # isolate the contact rule from pickups
    advance_to_racing(race)
    return race


def overlap(race: Race) -> None:
    first, second = race.car(0), race.car(1)
    second.body.position = first.body.position + Vec2(4.0, 0.0)
    second.body.velocity = Vec2()


def test_touching_another_car_explodes_in_hot_potato():
    race = ready_race(hot_potato=True)
    overlap(race)
    race.update(FRAME, {})

    for car in race.cars:
        assert car.state == RESPAWNING
        assert car.lives == race.rules.lives - 1


def test_normal_mode_just_bounces_cars_apart():
    race = ready_race(hot_potato=False)
    overlap(race)
    race.update(FRAME, {})

    for car in race.cars:
        assert car.state == DRIVING
        assert car.lives == race.rules.lives


def test_an_obstacle_explodes_a_car_in_hot_potato():
    base = make_race(rules=RaceRules(countdown=0.0))
    track = _with_obstacle(base)
    race = make_race(track=track, rules=RaceRules(countdown=0.0))
    race.hot_potato = True
    race.powerups.zones.clear()
    advance_to_racing(race)

    tile = _obstacle_tile(track)
    car = race.car(0)
    car.body.position = Vec2(
        tile[0] * track.tiles.tile_size + 24, tile[1] * track.tiles.tile_size + 24
    )
    race.update(FRAME, {})

    assert car.state == RESPAWNING
    assert car.lives == race.rules.lives - 1


def test_the_same_obstacle_is_survivable_in_normal_mode():
    base = make_race(rules=RaceRules(countdown=0.0))
    track = _with_obstacle(base)
    race = make_race(track=track, rules=RaceRules(countdown=0.0))
    race.powerups.zones.clear()
    advance_to_racing(race)

    tile = _obstacle_tile(track)
    car = race.car(0)
    car.body.position = Vec2(
        tile[0] * track.tiles.tile_size + 24, tile[1] * track.tiles.tile_size + 24
    )
    race.update(FRAME, {})

    assert car.state == DRIVING
    assert car.lives == race.rules.lives


def test_effects_spawn_a_blast():
    effects = Effects()
    effects.explode(Vec2(100.0, 50.0))
    assert effects.blast_count == 1
    for _ in range(60):
        effects.update(FRAME, [])
    assert effects.blast_count == 0


def test_the_mode_travels_in_the_start_message():
    from racing.net.match import read_start

    class Screen:
        def get_width(self) -> int:
            return 1280

        def get_height(self) -> int:
            return 720

    class Game:
        def __init__(self, track) -> None:
            self.tracks = [track]
            self.screen = Screen()
            self.series = None

        def select_track(self, index: int) -> None:
            return

    base = make_race(rules=RaceRules(countdown=0.0))
    game = Game(base.track)
    payload = {
        "track": base.track.name,
        "entries": [{"label": "P1", "palette": "blue"}],
        "rules": {},
        "hot_potato": True,
    }
    race = read_start(game, payload)
    assert race is not None
    assert race.hot_potato is True


def _obstacle_tile(track) -> tuple[int, int]:
    tiles = track.tiles
    for y, row in enumerate(tiles.grid):
        for x, kind in enumerate(row):
            if kind is Surface.OBSTACLE:
                return (x, y)
    raise AssertionError("no obstacle placed")


def _with_obstacle(base: Race):
    """Copy the track with one block stamped on the racing line."""
    tiles = base.track.tiles
    grid = [list(row) for row in tiles.grid]
    placed = None
    for y, row in enumerate(grid):
        for x, kind in enumerate(row):
            if kind is not Surface.ROAD:
                continue
            centre = Vec2(x * tiles.tile_size + 24, y * tiles.tile_size + 24)
            if base.track.distance_to_line(centre) < 20.0:
                grid[y][x] = Surface.OBSTACLE
                placed = (x, y)
                break
        if placed is not None:
            break
    assert placed is not None
    new_tiles = TileMap(
        grid=tuple(tuple(row) for row in grid),
        tile_size=tiles.tile_size,
    )
    return replace(base.track, tiles=new_tiles)
