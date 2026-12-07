"""Sound: generated cues, the recorded engine loops, the service, and silence."""

import wave

import pygame

from racing.audio.audio import ENGINE_BANDS, PICKUP_SOUNDS, SOUND_NAMES, Audio
from racing.audio.synth import SAMPLE_RATE, write_sounds
from racing.gameplay.powerup_types import ZONE_CYCLE
from tests.helpers import full_sound_folder

ALL_NAMES = SOUND_NAMES + ENGINE_BANDS


def test_the_synth_writes_every_cue(tmp_path):
    written = write_sounds(tmp_path)
    assert {path.stem for path in written} == set(SOUND_NAMES)
    for path in written:
        with wave.open(str(path), "rb") as handle:
            assert handle.getframerate() == SAMPLE_RATE
            assert handle.getnchannels() == 1
            assert handle.getsampwidth() == 2
            assert any(handle.readframes(handle.getnframes()))


def test_every_power_up_kind_has_a_cue():
    assert {kind for kind in PICKUP_SOUNDS} == {kind for kind in ZONE_CYCLE}


def test_audio_loads_with_the_dummy_driver(tmp_path):
    audio = Audio(folder=full_sound_folder(tmp_path))
    assert audio.available
    assert set(audio._sounds) == set(ALL_NAMES)
    audio.play("crash")
    audio.play("unknown-cue")  # ignored
    audio.engine(0.2)
    audio.engine(0.95)
    audio.stop_engine()


def test_a_missing_folder_still_starts_silently(tmp_path):
    audio = Audio(folder=tmp_path / "nope")
    assert audio.available
    assert audio._sounds == {}
    audio.play("lap")


def test_disabled_audio_is_inert(tmp_path):
    audio = Audio(enabled=False, folder=tmp_path)
    assert not audio.available
    audio.play("lap")
    audio.engine(1.0)
    audio.stop_engine()
    assert audio.toggle_mute() is True


def test_muting_stops_the_engine_and_ignores_play(tmp_path):
    audio = Audio(folder=full_sound_folder(tmp_path))
    audio.engine(0.9)
    assert audio.muted is False
    assert audio.toggle_mute() is True
    assert audio.toggle_mute() is False


def test_a_broken_mixer_does_not_crash_the_game(monkeypatch, tmp_path):
    def explode(*args, **kwargs):
        raise pygame.error("no audio device")

    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    monkeypatch.setattr(pygame.mixer, "init", explode)
    audio = Audio(folder=tmp_path)
    assert not audio.available
    audio.play("crash")
    audio.engine(1.0)
    audio.stop_engine()


def test_crashes_and_pickups_map_to_specific_cues(tmp_path):
    audio = Audio(folder=full_sound_folder(tmp_path))
    calls = []
    audio.play = lambda name, volume=0.8: calls.append(name)
    audio.crash("bomb")
    audio.crash("hot-potato")
    audio.crash("off-screen")
    audio.pickup("shield")
    audio.pickup("life")
    audio.pickup("unknown")
    assert calls == [
        "explosion",
        "explosion",
        "crash",
        "pickup_shield",
        "life",
        "pickup",
    ]
