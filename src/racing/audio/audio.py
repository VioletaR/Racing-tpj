"""The sound service: one engine voice, one-shot cues, and a silent fallback.

Audio is presentation only — nothing in the rules layer may depend on it. When
no audio device exists (headless tests, locked-down machines) the mixer fails to
initialise once, `available` stays false, and every call becomes a cheap no-op.
"""

from __future__ import annotations

import math
from pathlib import Path

import pygame

MIXER_FREQUENCY = 22050
MIXER_BUFFER = 512
CHANNELS = 12
ENGINE_FADE_MS = 120  # crossfade time when the engine note steps to the next band

SOUND_NAMES = (
    "ui_move",
    "ui_select",
    "ui_back",
    "countdown",
    "go",
    "lap",
    "crash",
    "explosion",
    "pickup",
    "pickup_power",
    "pickup_shield",
    "pickup_ghost",
    "life",
    "finish",
)
# Three recorded loops of the same engine note at rising pitch (see CREDITS.md).
ENGINE_BANDS = tuple(f"engine_{index}" for index in range(3))
ENGINE_VOLUME = (0.10, 0.60)  # lerp between idle and flat-out
ENGINE_SWITCH_RAMP = 0.12  # seconds the new band takes to reach full volume
RPM_LAG = 0.60  # seconds the note takes to follow the wheels

PICKUP_SOUNDS = {
    "speed": "pickup_power",
    "global": "pickup_power",
    "sticky": "pickup",
    "life": "life",
    "bomb": "pickup",
    "shield": "pickup_shield",
    "ghost": "pickup_ghost",
    "lightning": "pickup_power",
}

CRASH_REASONS = ("bomb", "hot-potato")


class Audio:
    """Owns the mixer; safe to call whether or not it could start."""

    def __init__(self, enabled: bool = True, folder: Path | None = None) -> None:
        self.available = False
        self.muted = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._engines: list[pygame.mixer.Channel] = []
        self._engine_slot = 0
        self._band: str | None = None
        self._rpm = 0.0
        self._switched_at: float = 0.0
        self._folder = folder
        if enabled:
            self._start()

    def _start(self) -> None:
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(
                    frequency=MIXER_FREQUENCY, size=-16, channels=1, buffer=MIXER_BUFFER
                )
            pygame.mixer.set_num_channels(CHANNELS)
            self._engines = [pygame.mixer.Channel(0), pygame.mixer.Channel(1)]
        except pygame.error:
            return
        self._sounds = self._load()
        self.available = True

    def _load(self) -> dict[str, pygame.mixer.Sound]:
        folder = self._folder
        if folder is None:
            from racing.config import settings

            folder = settings.sounds_dir()
        sounds: dict[str, pygame.mixer.Sound] = {}
        for name in (*SOUND_NAMES, *ENGINE_BANDS):
            path = folder / f"{name}.wav"
            try:
                sounds[name] = pygame.mixer.Sound(str(path))
            except (pygame.error, FileNotFoundError):
                continue
        return sounds

    # ---- one-shots -------------------------------------------------------
    def play(self, name: str, volume: float = 0.8) -> None:
        if not self.available or self.muted:
            return
        sound = self._sounds.get(name)
        if sound is None:
            return
        channel = sound.play()
        if channel is not None:
            channel.set_volume(max(0.0, min(1.0, volume)))

    def ui_move(self) -> None:
        self.play("ui_move", 0.5)

    def ui_select(self) -> None:
        self.play("ui_select", 0.7)

    def ui_back(self) -> None:
        self.play("ui_back", 0.6)

    def pickup(self, kind: str) -> None:
        self.play(PICKUP_SOUNDS.get(kind, "pickup"), 0.8)

    def crash(self, reason: str = "") -> None:
        self.play("explosion" if reason in CRASH_REASONS else "crash", 0.85)

    # ---- engine ----------------------------------------------------------
    def engine(self, speed_fraction: float, dt: float = 0.0, active: bool = True) -> None:
        """Loop the engine note, choosing a band and volume from the speed.

        The note follows the wheels through a short lag: a car that reaches top
        speed in half a second still sweeps audibly through all three bands
        instead of skipping straight to the top one. Bands are real recordings
        at rising pitch, so stepping between them is crossfaded over two
        channels instead of cut hard.
        """
        if not self.available or not self._engines:
            return
        speed = max(0.0, min(1.0, speed_fraction))
        if not active or self.muted or speed <= 0.02:
            self.stop_engine()
            return
        if dt > 0.0:
            self._rpm += (speed - self._rpm) * (1.0 - math.exp(-dt / RPM_LAG))
        else:
            self._rpm = speed
        self._rpm = max(0.0, min(1.0, self._rpm))
        band = _band_for(self._rpm)
        sound = self._sounds.get(band)
        if sound is None:
            return
        now = pygame.time.get_ticks() / 1000.0
        if band != self._band:
            previous = self._engines[self._engine_slot]
            self._engine_slot = 1 - self._engine_slot
            current = self._engines[self._engine_slot]
            current.play(sound, loops=-1)
            current.set_volume(0.0)
            previous.fadeout(ENGINE_FADE_MS)
            self._band = band
            self._switched_at = now
        low, high = ENGINE_VOLUME
        target = low + (high - low) * self._rpm
        ramp = min(1.0, (now - self._switched_at) / ENGINE_SWITCH_RAMP)
        self._engines[self._engine_slot].set_volume(target * ramp)

    def stop_engine(self) -> None:
        for channel in self._engines:
            if channel.get_busy():
                channel.fadeout(ENGINE_FADE_MS)
        self._band = None
        self._rpm = 0.0

    # ---- settings --------------------------------------------------------
    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted:
            self.stop_engine()
        return self.muted


def _band_for(speed: float) -> str:
    index = min(len(ENGINE_BANDS) - 1, int(max(0.0, speed) * len(ENGINE_BANDS)))
    return ENGINE_BANDS[index]
