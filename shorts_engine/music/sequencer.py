"""Turns a MusicGenome into audio plus the beat events the visuals sync to."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import synth
from .genome import MAJOR, PENTATONIC, PROGRESSIONS, MusicGenome

SR = synth.SR
GAINS = {"lead": 0.5, "harmony": 0.28, "bass": 0.45, "kick": 0.8, "backbeat": 0.5, "shaker": 0.25}


@dataclass
class Track:
    audio: np.ndarray
    genome: MusicGenome
    beats: list[float] = field(default_factory=list)
    downbeats: list[float] = field(default_factory=list)
    melody_hits: list[float] = field(default_factory=list)
    key_moment: float | None = None

    @property
    def duration(self) -> float:
        return len(self.audio) / SR


def euclid(hits: int, steps: int = 16) -> list[bool]:
    return [((i + 1) * hits) // steps - (i * hits) // steps == 1 for i in range(steps)]


def _scale_semitone(scale: list[int], index: int) -> int:
    return scale[index % len(scale)] + 12 * (index // len(scale))


def _chord(degree: int) -> list[int]:
    return [MAJOR[(degree + k) % 7] + 12 * ((degree + k) // 7) for k in (0, 2, 4)]


def _place(buf: np.ndarray, sound: np.ndarray, time_s: float, gain: float) -> None:
    start = int(time_s * SR)
    if start >= len(buf) or start < 0:
        return
    end = min(len(buf), start + len(sound))
    buf[start:end] += sound[: end - start] * gain


def _voice(g: MusicGenome, kind: str, midi: float, dur: float) -> np.ndarray:
    freq = synth.midi_hz(midi)
    p = g.params
    if kind == "fm_bell":
        return synth.fm_bell(freq, dur, p["fm_ratio"], p["fm_index"], p["decay"])
    if kind == "marimba":
        return synth.marimba(freq, dur, p["decay"])
    if kind == "pluck":
        return synth.pluck(freq, dur, p["decay"])
    if kind == "chip":
        return synth.chip(freq, dur, p["duty"], p["decay"])
    if kind == "pad":
        return synth.pad(freq, dur, p["detune"])
    if kind == "bass_sine":
        return synth.bass_sine(freq, dur)
    return synth.bass_square(freq, dur)


def compose(g: MusicGenome, duration: float, key_moment: float | None = None) -> Track:
    rng = np.random.default_rng(g.seed)
    spb = 60.0 / g.bpm
    bar_len = 4 * spb
    bars = max(2, math.ceil(duration / bar_len))
    total = bars * bar_len
    buf = np.zeros(int((total + 1.0) * SR))
    scale = PENTATONIC if g.scale == "pentatonic" else MAJOR
    degrees = PROGRESSIONS[g.progression]
    drums = {name: fn() for name, fn in synth.DRUMS.items()}
    kick_pat, hat_pat = euclid(g.kick_hits), euclid(g.hat_hits)
    kick_pat[0] = True
    beats, downbeats, hits = [], [], []
    octave = int(g.params["melody_octave"])
    lift_from = bars - 1 if (g.key_lift and bars >= 4) else bars
    cum = 0
    for bar in range(bars):
        t0 = bar * bar_len
        lift = 2 if bar >= lift_from else 0
        degree = degrees[bar % len(degrees)]
        base = 60 + g.root + lift
        downbeats.append(t0)
        beats.extend(t0 + i * spb for i in range(4))
        chord = _chord(degree)
        if g.use_harmony:
            for note in chord:
                _place(buf, _voice(g, g.harmony, base + note, bar_len * (0.95 if g.harmony == "pad" else 0.5)), t0, GAINS["harmony"] / 2)
                if g.harmony != "pad":
                    _place(buf, _voice(g, g.harmony, base + note, spb), t0 + 2 * spb, GAINS["harmony"] / 2)
        if g.use_bass:
            for beat in range(4):
                note = chord[0] if beat % 2 == 0 else chord[2] - 12
                _place(buf, _voice(g, g.bass, base - 24 + note, spb * 0.9), t0 + beat * spb, GAINS["bass"])
        anchor = min(range(-4, 14), key=lambda i: abs(_scale_semitone(scale, i) - MAJOR[degree]))
        phrase = bar % 4
        idx = anchor + 2
        for k, slot in enumerate(g.motif_rhythm):
            step = g.motif[k % len(g.motif)]
            if phrase == 2:
                step = -step
            idx = max(anchor - 2, min(anchor + 5, idx + step))
            if phrase == 3 and k == len(g.motif_rhythm) - 1:
                idx = anchor
            swing = g.swing * spb / 2 if slot % 2 else 0.0
            when = t0 + slot * spb / 2 + swing + abs(rng.normal(0, g.humanize))
            midi = base + 12 * octave + _scale_semitone(scale, idx)
            _place(buf, _voice(g, g.lead, midi, spb * 0.9), when, GAINS["lead"] * float(rng.uniform(0.85, 1.0)))
            hits.append(when)
            cum += 1
        step_len = spb / 4
        for s in range(16):
            when = t0 + s * step_len + (g.swing * step_len if s % 2 else 0.0) + abs(rng.normal(0, g.humanize))
            if kick_pat[s]:
                _place(buf, drums[g.kick], when, GAINS["kick"])
            if s in (4, 12):
                _place(buf, drums[g.backbeat], when, GAINS["backbeat"])
            if hat_pat[s]:
                _place(buf, drums[g.shaker], when, GAINS["shaker"] * float(rng.uniform(0.6, 1.0)))
    if g.riser and key_moment is not None and key_moment > 1.0:
        n = int(1.2 * SR)
        t = np.arange(n) / SR
        sweep = rng.uniform(-1, 1, n) * np.sin(2 * np.pi * (300 + 2500 * (t / 1.2) ** 2) * t) * (t / 1.2) ** 2
        _place(buf, sweep, key_moment - 1.2, 0.3)
    cut = int(duration * SR)
    audio = buf[:cut].copy()
    fade = int(0.4 * SR)
    audio[-fade:] *= np.linspace(1.0, 0.0, fade)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = np.tanh(audio / peak * 1.3) / np.tanh(1.3) * 0.9
    keep = lambda times: [round(x, 4) for x in times if x < duration]
    return Track(audio.astype(np.float32), g, keep(beats), keep(downbeats), keep(hits), key_moment)
