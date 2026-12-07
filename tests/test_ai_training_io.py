import math
from itertools import pairwise

from racing.ai.network import genome_size
from racing.ai.store import load_network, load_recording, save_network
from racing.ai.trainer import Trainer
from racing.world.loader import build_track
from racing.world.track_builder import TrackDraft, build_payload
from tests.helpers import circle_track
from tests.test_ai_trainer import run_to_the_end, tiny_config


def test_a_short_run_finishes_and_saves(tmp_path):
    trainer = Trainer(
        circle_track(),
        tiny_config(),
        network_dir=tmp_path / "nets",
        recording_dir=tmp_path / "recs",
    )
    run_to_the_end(trainer)

    assert len(trainer.summaries) == 2
    assert trainer.summaries[0].best_score > -10_000
    assert trainer.summaries[-1].recording
    assert (tmp_path / "nets" / "gen_001.json").exists()
    recording = load_recording(tmp_path / "recs" / "gen_002.json")
    assert recording is not None
    assert recording["track"] == trainer.track.name
    assert recording["frames"]


def test_training_resumes_from_a_saved_network(tmp_path):
    genome = [0.1] * genome_size()
    path = tmp_path / "gen_001.json"
    save_network(path, genome, {"generation": 1})
    loaded = load_network(path)
    assert loaded is not None
    trainer = Trainer(circle_track(), tiny_config(generations=1), seed_genome=loaded[0])
    assert trainer.population[0] == genome
    assert any(candidate != genome for candidate in trainer.population[1:])


def test_a_malformed_network_file_is_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_network(path) is None
    path.write_text('{"layers": [7, 4], "genome": [1, 2]}', encoding="utf-8")
    assert load_network(path) is None


def named_track(name: str):
    points = [
        (
            25.0 + 16.0 * math.cos(math.tau * index / 8),
            16.5 + 10.0 * math.sin(math.tau * index / 8),
        )
        for index in range(8)
    ]
    return build_track(build_payload(TrackDraft(name=name, control_points=points)))


def test_random_maps_rotate_between_generations():
    tracks = [named_track(f"map {index}") for index in range(3)]
    trainer = Trainer(
        tracks[0],
        tiny_config(generations=3, seconds=2.0),
        tracks=tracks,
    )
    run_to_the_end(trainer)
    names = [summary.track_name for summary in trainer.summaries]
    assert all(name in {track.name for track in tracks} for name in names)
    assert all(first != second for first, second in pairwise(names))


def test_a_random_run_is_reproducible_with_the_same_seed():
    tracks = [named_track(f"map {index}") for index in range(3)]
    first = Trainer(tracks[0], tiny_config(generations=3, seconds=2.0), tracks=tracks)
    second = Trainer(tracks[0], tiny_config(generations=3, seconds=2.0), tracks=tracks)
    run_to_the_end(first)
    run_to_the_end(second)
    assert [s.track_name for s in first.summaries] == [s.track_name for s in second.summaries]


def test_each_generation_races_on_its_own_track():
    tracks = [named_track(f"map {index}") for index in range(2)]
    trainer = Trainer(tracks[0], tiny_config(generations=2, seconds=2.0), tracks=tracks)
    seen = set()
    while not trainer.done:
        trainer.advance(10)
        if trainer.current_race is not None:
            assert trainer.field.track.name == trainer.track.name
            seen.add(trainer.track.name)
    assert len(seen) == 2


def test_the_recording_is_a_race_with_rivals_and_power_ups(tmp_path):
    trainer = Trainer(
        circle_track(),
        tiny_config(seconds=3.0),
        recording_dir=tmp_path / "recs",
    )
    run_to_the_end(trainer)
    recording = load_recording(tmp_path / "recs" / "gen_001.json")
    assert recording is not None
    frames = recording["frames"]
    assert frames
    first = frames[0]
    for key in (
        "cars",
        "fx",
        "zones",
        "puddles",
        "global",
        "inputs",
        "kills",
        "lives",
        "powerups",
    ):
        assert key in first
    assert len(first["cars"]) >= 2  # the champion is recorded against rivals
    assert len(first["inputs"]) == 7
    assert len(first["zones"]) > 0  # pickup cooldowns are recorded
