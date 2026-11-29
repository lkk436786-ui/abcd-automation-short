"""Sound effects with sampled parameters, triggered by the same events as the visuals."""
from __future__ import annotations

import numpy as np

from ..creative import P, Sampler
from .synth import SR, _decay, _t, fm_bell

KINDS = ["pop", "whoosh", "boing", "sparkle", "tick", "chime", "countdown"]


def make_sfx(kind: str, sampler: Sampler) -> np.ndarray:
    if kind not in KINDS:
        raise ValueError(f"unknown sfx {kind!r}")
    return globals()[f"_{kind}"](sampler)


def _pop(s: Sampler) -> np.ndarray:
    t = _t(0.14)
    f0, f1 = float(s.get(P("pop_f0", 700, 1100))), float(s.get(P("pop_f1", 180, 320)))
    freq = f1 + (f0 - f1) * np.exp(-t / 0.025)
    click = np.random.default_rng(1).uniform(-1, 1, len(t)) * np.exp(-t / 0.004) * 0.3
    return (np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / 0.05) + click) * 0.8


def _whoosh(s: Sampler) -> np.ndarray:
    dur = float(s.get(P("whoosh_dur", 0.35, 0.7)))
    t = _t(dur)
    lo, hi = float(s.get(P("whoosh_lo", 200, 500))), float(s.get(P("whoosh_hi", 1800, 3200)))
    noise = np.random.default_rng(2).uniform(-1, 1, len(t))
    carrier = np.sin(2 * np.pi * np.cumsum(lo + (hi - lo) * (t / dur) ** 2) / SR)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    return noise * carrier * env * 0.6


def _boing(s: Sampler) -> np.ndarray:
    dur = float(s.get(P("boing_dur", 0.35, 0.55)))
    t = _t(dur)
    base = float(s.get(P("boing_f", 160, 260)))
    wobble = float(s.get(P("boing_wobble", 18, 34)))
    freq = base * (1 + 0.8 * np.exp(-t / 0.12)) * (1 + 0.15 * np.sin(2 * np.pi * wobble * t) * np.exp(-t / 0.15))
    return np.sin(2 * np.pi * np.cumsum(freq) / SR) * _decay(t, 0.14) * 0.8


def _sparkle(s: Sampler) -> np.ndarray:
    dur = 0.7
    out = np.zeros(int(dur * SR))
    rng = np.random.default_rng(int(s.get(P("sparkle_seed", 0, 99999, integer=True))))
    for _ in range(int(s.get(P("sparkle_n", 6, 12, integer=True)))):
        start = int(rng.uniform(0, 0.5) * SR)
        t = _t(0.18)
        tone = np.sin(2 * np.pi * rng.uniform(2500, 6500) * t) * np.exp(-t / 0.04)
        out[start:start + len(t)] += tone[: len(out) - start] * 0.25
    return out


def _tick(s: Sampler) -> np.ndarray:
    t = _t(0.05)
    return np.sin(2 * np.pi * float(s.get(P("tick_f", 900, 1500))) * t) * np.exp(-t / 0.012) * 0.7


def _chime(s: Sampler) -> np.ndarray:
    root = float(s.get(P("chime_f", 523, 784)))
    first = fm_bell(root, 0.7, 3.0, 1.5, 0.3)
    second = fm_bell(root * 1.26, 0.7, 3.0, 1.5, 0.35)
    out = np.zeros(int(0.9 * SR))
    out[: len(first)] += first * 0.6
    out[int(0.12 * SR): int(0.12 * SR) + len(second)] += second * 0.6
    return out


def _countdown(s: Sampler) -> np.ndarray:
    gap = float(s.get(P("countdown_gap", 0.8, 1.0)))
    out = np.zeros(int((3 * gap + 0.6) * SR))
    tick, high = _tick(s), fm_bell(1320.0, 0.5, 2.0, 1.0, 0.25) * 0.6
    for i in range(3):
        out[int(i * gap * SR): int(i * gap * SR) + len(tick)] += tick
    out[int(3 * gap * SR): int(3 * gap * SR) + len(high)] += high
    return out


def render_sfx(events: list[tuple[float, str]], sampler: Sampler, length: float) -> np.ndarray:
    """Place each (time, kind) event into a silent buffer of ``length`` seconds."""
    buf = np.zeros(int(length * SR))
    for when, kind in events:
        sound = make_sfx(kind, sampler)
        start = int(when * SR)
        if 0 <= start < len(buf):
            end = min(len(buf), start + len(sound))
            buf[start:end] += sound[: end - start]
    return buf
