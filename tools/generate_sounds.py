#!/usr/bin/env python3
"""Generate small original WAV sounds for the chess UI."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOUNDS_DIR = ROOT / "res" / "sounds"
SAMPLE_RATE = 44100
AMPLITUDE = 0.28


def envelope(index: int, total: int) -> float:
    attack = max(1, int(total * 0.08))
    release = max(1, int(total * 0.22))
    if index < attack:
        return index / attack
    if index > total - release:
        return max(0.0, (total - index) / release)
    return 1.0


def tone(freq: float, duration: float, harmonics: tuple[tuple[float, float], ...] = ()) -> list[float]:
    total = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    for i in range(total):
        t = i / SAMPLE_RATE
        value = math.sin(2 * math.pi * freq * t)
        for multiplier, gain in harmonics:
            value += gain * math.sin(2 * math.pi * freq * multiplier * t)
        samples.append(value * envelope(i, total))
    return samples


def silence(duration: float) -> list[float]:
    return [0.0] * int(SAMPLE_RATE * duration)


def write_wav(name: str, samples: list[float]) -> None:
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    path = SOUNDS_DIR / f"{name}.wav"
    peak = max(1.0, max(abs(sample) for sample in samples))
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        for sample in samples:
            value = int(max(-1.0, min(1.0, sample / peak * AMPLITUDE)) * 32767)
            file.writeframes(struct.pack("<h", value))


def make_sounds() -> None:
    write_wav("move", tone(420, 0.065, ((2.0, 0.18),)))
    write_wav("capture", tone(220, 0.055, ((1.5, 0.28),)) + tone(155, 0.065, ((2.0, 0.18),)))
    write_wav("check", tone(660, 0.055, ((2.0, 0.12),)) + silence(0.018) + tone(880, 0.075))
    write_wav("game_over", tone(520, 0.09) + tone(392, 0.09) + tone(330, 0.14))
    write_wav("illegal", tone(140, 0.075, ((2.0, 0.22),)) + silence(0.02) + tone(120, 0.08))


def main() -> int:
    make_sounds()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

