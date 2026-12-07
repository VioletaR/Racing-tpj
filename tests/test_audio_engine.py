"""The car engine: recorded loops, band mapping and the audible RPM sweep."""

import wave

from racing.audio.audio import ENGINE_BANDS, RPM_LAG, Audio, _band_for
from racing.config import settings
from tests.helpers import full_sound_folder


def test_engine_bands_follow_the_speed():
    assert _band_for(0.0) == ENGINE_BANDS[0]
    assert _band_for(0.99) == ENGINE_BANDS[-1]
    chosen = [_band_for(fraction / 100) for fraction in range(0, 100, 5)]
    assert chosen == sorted(chosen, key=ENGINE_BANDS.index)  # never steps backwards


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


def test_the_engine_note_sweeps_every_band_on_a_launch(tmp_path):
    """A car that reaches top speed in half a second still visits every band."""
    audio = Audio(folder=full_sound_folder(tmp_path))
    dt = 1 / 60
    seen: list[str] = []
    for frame in range(120):
        speed = min(1.0, frame / 26)  # 0 -> top speed in ~0.43 s, like the car
        audio.engine(speed, dt)
        if audio._band is not None and audio._band not in seen:
            seen.append(audio._band)
    assert seen == list(ENGINE_BANDS)
    assert RPM_LAG >= 0.4  # long enough to keep each band audible


def test_the_engine_starts_on_the_idle_band(tmp_path):
    audio = Audio(folder=full_sound_folder(tmp_path))
    audio.engine(0.03, 1 / 60)
    assert audio._band == "engine_0"
    channel = audio._engines[audio._engine_slot]
    assert channel.get_sound() is audio._sounds["engine_0"]
