"""Tiny numpy synthesisers: melodic voices and drums. All return mono float arrays at SR."""
from __future__ import annotations

import numpy as np

SR = 48000


def midi_hz(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


def _t(duration: float) -> np.ndarray:
    return np.arange(int(duration * SR)) / SR


def _decay(t: np.ndarray, tau: float, attack: float = 0.004) -> np.ndarray:
    return np.exp(-t / tau) * np.minimum(1.0, t / attack)


def fm_bell(freq: float, dur: float, ratio: float, index: float, decay: float) -> np.ndarray:
    t = _t(dur)
    env = _decay(t, decay)
    mod = np.sin(2 * np.pi * freq * ratio * t) * index * np.exp(-t / (decay * 0.6))
    return np.sin(2 * np.pi * freq * t + mod) * env


def marimba(freq: float, dur: float, decay: float) -> np.ndarray:
    t = _t(dur)
    body = np.sin(2 * np.pi * freq * t) * _decay(t, decay * 0.7)
    over = 0.35 * np.sin(2 * np.pi * freq * 4 * t) * _decay(t, 0.05)
    return body + over


def pluck(freq: float, dur: float, decay: float) -> np.ndarray:
    """Karplus-Strong string, vectorised one delay-line block at a time."""
    n = int(dur * SR)
    period = max(2, int(SR / freq))
    rng = np.random.default_rng(int(freq * 100) & 0xFFFF)
    block = rng.uniform(-1, 1, period)
    out = np.empty(n)
    # Per-pass energy loss chosen so the string rings for about ``decay`` seconds.
    loss = float(np.exp(-period / (SR * max(decay, 0.05) * 2)))
    pos = 0
    while pos < n:
        out[pos:pos + period] = block[: n - pos]
        block = 0.5 * loss * (block + np.roll(block, 1))
        pos += period
    return out * np.minimum(1.0, np.arange(n) / (0.003 * SR))


def chip(freq: float, dur: float, duty: float, decay: float) -> np.ndarray:
    t = _t(dur)
    phase = (freq * t) % 1.0
    wave = np.where(phase < duty, 1.0, -1.0) * 0.5
    return wave * _decay(t, decay * 0.6)


def pad(freq: float, dur: float, detune: float) -> np.ndarray:
    t = _t(dur)
    wave = sum(np.sin(2 * np.pi * freq * (1 + k * detune) * t) for k in (-1, 0, 1)) / 3
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.12).clip(0, 1)
    return wave * env


def bass_sine(freq: float, dur: float) -> np.ndarray:
    t = _t(dur)
    wave = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * freq * 2 * t)
    return wave * _decay(t, dur * 0.8, 0.006) * np.minimum(1.0, (dur - t) / 0.03).clip(0, 1)


def bass_square(freq: float, dur: float) -> np.ndarray:
    t = _t(dur)
    wave = sum(np.sin(2 * np.pi * freq * k * t) / k for k in (1, 3, 5))
    return wave * 0.6 * _decay(t, dur * 0.7, 0.006) * np.minimum(1.0, (dur - t) / 0.03).clip(0, 1)


def _noise(n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-1, 1, n)


def kick(punch: bool) -> np.ndarray:
    t = _t(0.28 if punch else 0.22)
    freq = 45 + (170 if punch else 110) * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / (0.11 if punch else 0.09))


def snare() -> np.ndarray:
    t = _t(0.2)
    hiss = np.diff(_noise(len(t) + 1, 3)) * np.exp(-t / 0.06)
    return 0.7 * hiss + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04)


def clap() -> np.ndarray:
    t = _t(0.22)
    noise = np.diff(_noise(len(t) + 1, 5))
    env = sum(np.exp(-np.clip(t - d, 0, None) / 0.012) * (t >= d) for d in (0.0, 0.011, 0.022)) * 0.4 + np.exp(-t / 0.07) * 0.5
    return noise * env


def shaker() -> np.ndarray:
    t = _t(0.07)
    return np.diff(_noise(len(t) + 1, 7)) * np.exp(-t / 0.02) * 0.6


def tambourine() -> np.ndarray:
    t = _t(0.16)
    noise = np.diff(_noise(len(t) + 1, 9)) * np.exp(-t / 0.05)
    ring = sum(np.sin(2 * np.pi * f * t) for f in (3100, 4700, 6300)) * np.exp(-t / 0.04) * 0.12
    return noise * 0.5 + ring


DRUMS = {"kick_soft": lambda: kick(False), "kick_punch": lambda: kick(True), "snare": snare, "clap": clap, "shaker": shaker, "tambourine": tambourine}
