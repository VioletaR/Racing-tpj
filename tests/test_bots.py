from racing.ai.evolution import random_genome
from racing.ai.network import LAYERS, genome_size
from racing.config.tuning import CarTuning, RaceRules
from racing.core.events import EventBus
from racing.entities.brain import Brain
from racing.gameplay.race import Race
from racing.gameplay.race_types import RaceEntry
from racing.scenes.race_entries import BOT_PREFIX, bot_brains, build_local_entries
from tests.helpers import circle_track
from tests.stub_game import StubGame

FRAME = 1.0 / 60.0


def make_game(bots: int, has_network: bool = True) -> StubGame:
    game = StubGame(track=circle_track(), bots=bots)
    if has_network:
        game.network = random_genome(__import__("random").Random(5))
    return game


def test_bot_entries_fill_the_grid_after_the_players():
    game = make_game(bots=2)
    entries = build_local_entries(game)
    assert [entry.label for entry in entries] == ["P1", "P2", f"{BOT_PREFIX}1", f"{BOT_PREFIX}2"]


def test_bots_are_capped_by_the_spawn_points():
    game = make_game(bots=3)
    while game.lineup.enabled_count() > 1:
        game.lineup.toggle(game.lineup.enabled_indices()[-1])
    entries = build_local_entries(game)
    assert len(entries) == len(game.track.spawns)


def test_no_network_means_no_bots():
    game = make_game(bots=2, has_network=False)
    assert all(not entry.label.startswith(BOT_PREFIX) for entry in build_local_entries(game))


def test_bot_brains_only_drive_bot_cars():
    track = circle_track()
    race = Race(
        track,
        RaceRules(countdown=0.0),
        CarTuning(),
        EventBus(),
        1280,
        720,
        [RaceEntry(label="P1", palette="blue"), RaceEntry(label=f"{BOT_PREFIX}1", palette="green")],
    )
    genome = [0.0] * genome_size()
    brains = bot_brains(race, genome, LAYERS)
    assert set(brains) == {1}
    assert isinstance(brains[1], Brain)


def test_a_bot_drives_forward():
    track = circle_track()
    race = Race(
        track,
        RaceRules(countdown=0.0),
        CarTuning(),
        EventBus(),
        1280,
        720,
        [RaceEntry(label=f"{BOT_PREFIX}1", palette="blue")],
    )
    genome = [0.0] * genome_size()
    genome[232] = 1.0  # last-layer bias on "accelerate"
    brains = bot_brains(race, genome, LAYERS)
    start = race.car(0).position
    for _ in range(90):
        race.update(FRAME, {car_id: brain.control() for car_id, brain in brains.items()})
    assert (race.car(0).position - start).length() > 20.0
