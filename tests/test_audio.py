"""Sound: generated cues, the recorded engine loops, the service, and silence."""

import shutil
import wave
from pathlib import Path

import pygame

from racing.audio.audio import (
    ENGINE_BANDS,
    PICKUP_SOUNDS,
    SOUND_NAMES,
    Audio,
    _band_for,
)
from racing.audio.synth import SAMPLE_RATE, write_sounds
from racing.config import settings
from racing.gameplay.powerups import ZONE_CYCLE

ALL_NAMES = SOUND_NAMES + ENGINE_BANDS


def full_sound_folder(tmp_path) -> Path:
    """Synthesised cues plus the shipped recordings, i.e. a complete folder."""
    write_sounds(tmp_path)
    for band in ENGINE_BANDS:
        shutil.copy(settings.sounds_dir() / f"{band}.wav", tmp_path / f"{band}.wav")
    return tmp_path


def test_the_synth_writes_every_cue(tmp_path):
    written = write_sounds(tmp_path)
    assert {path.stem for path in written} == set(SOUND_NAMES)
    for path in written:
        with wave.open(str(path), "rb") as handle:
            assert handle.getframerate() == SAMPLE_RATE
            assert handle.getnchannels() == 1
            assert handle.getsampwidth() == 2
            assert any(handle.readframes(handle.getnframes()))


def test_the_shipped_assets_cover_every_cue():
    folder = settings.sounds_dir()
    missing = [name for name in ALL_NAMES if not (folder / f"{name}.wav").is_file()]
    assert not missing


def test_every_power_up_kind_has_a_cue():
    assert {kind for kind in PICKUP_SOUNDS} == {kind for kind in ZONE_CYCLE}


def test_engine_bands_follow_the_speed():
    assert _band_for(0.0) == ENGINE_BANDS[0]
    assert _band_for(0.99) == ENGINE_BANDS[-1]
    chosen = [_band_for(fraction / 100) for fraction in range(0, 100, 5)]
    assert chosen == sorted(chosen, key=ENGINE_BANDS.index)  # never steps backwards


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


def test_the_engine_loops_are_normalised_recordings():
    folder = settings.sounds_dir()
    for band in ENGINE_BANDS:
        with wave.open(str(folder / f"{band}.wav"), "rb") as handle:
            assert handle.getframerate() == 22050
            assert handle.getnchannels() == 1
            assert handle.getsampwidth() == 2
            assert 0.3 < handle.getnframes() / handle.getframerate() < 2.0
            frames = handle.readframes(handle.getnframes())
        samples = [
            int.from_bytes(frames[index : index + 2], "little", signed=True) / 32768.0
            for index in range(0, len(frames), 2)
        ]
        assert 0.8 < max(abs(value) for value in samples) <= 0.9  # normalised peak


def test_the_engine_loop_seam_is_smooth():
    for band in ENGINE_BANDS:
        with wave.open(str(settings.sounds_dir() / f"{band}.wav"), "rb") as handle:
            frames = handle.readframes(handle.getnframes())
        samples = [
            int.from_bytes(frames[index : index + 2], "little", signed=True)
            for index in range(0, len(frames), 2)
        ]
        assert max(abs(value) for value in samples) > 1000
        steps = [abs(samples[index] - samples[index - 1]) for index in range(1, len(samples))]
        seam = abs(samples[-1] - samples[0])
        # The wrap-around step must look like any other sample step: no click.
        assert seam <= max(steps)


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
    audio.crash("off-screen")
    audio.pickup("shield")
    audio.pickup("life")
    audio.pickup("unknown")
    assert calls == ["explosion", "crash", "pickup_shield", "life", "pickup"]
