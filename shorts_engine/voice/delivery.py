"""Delivery variation by DSP only: small, bounded changes so it is always the same, intelligible person."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..creative import P, Sampler

SR = 48000
# Hard limits that keep every word clearly intelligible and recognisably the same speaker.
MAX_TEMPO = 0.05          # +-5 % speed
MAX_PITCH_SEMITONES = 0.4
MAX_EQ_DB = 2.5
MAX_PAN = 0.3
MAX_PREROLL = 0.12
MAX_GAIN_DB = 1.0
ROOMS = ["none", "none", "echo", "room"]


@dataclass(frozen=True)
class Delivery:
    tempo: float
    pitch: float
    bass_db: float
    treble_db: float
    room: str
    echo_delay: int
    echo_decay: float
    pan: float
    preroll: float
    gain_db: float

    def within_bounds(self) -> bool:
        return (abs(self.tempo - 1) <= MAX_TEMPO + 1e-9 and abs(self.pitch) <= MAX_PITCH_SEMITONES + 1e-9
                and abs(self.bass_db) <= MAX_EQ_DB and abs(self.treble_db) <= MAX_EQ_DB and abs(self.pan) <= MAX_PAN
                and 0 <= self.preroll <= MAX_PREROLL and abs(self.gain_db) <= MAX_GAIN_DB)


def sample_delivery(seed: int) -> Delivery:
    s = Sampler(seed)
    return Delivery(
        tempo=round(float(s.get(P("tempo", 1 - MAX_TEMPO, 1 + MAX_TEMPO))), 4),
        pitch=round(float(s.get(P("pitch", -MAX_PITCH_SEMITONES, MAX_PITCH_SEMITONES))), 3),
        bass_db=round(float(s.get(P("bass_db", -MAX_EQ_DB, MAX_EQ_DB))), 2),
        treble_db=round(float(s.get(P("treble_db", -MAX_EQ_DB, MAX_EQ_DB))), 2),
        room=str(s.get(P("room", choices=ROOMS))),
        echo_delay=int(s.get(P("echo_delay", 40, 80, integer=True))),
        echo_decay=round(float(s.get(P("echo_decay", 0.30, 0.46))), 2),
        pan=round(float(s.get(P("pan", -MAX_PAN, MAX_PAN))), 3),
        preroll=round(float(s.get(P("preroll", 0.0, MAX_PREROLL))), 3),
        gain_db=round(float(s.get(P("gain_db", -MAX_GAIN_DB, MAX_GAIN_DB))), 2),
    )


@lru_cache(maxsize=1)
def has_rubberband() -> bool:
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return False
    return " rubberband " in out


def build_filter(d: Delivery, rubberband: bool | None = None) -> str:
    """ffmpeg audio filter chain for one clip (input is converted to mono, output is stereo)."""
    rubberband = has_rubberband() if rubberband is None else rubberband
    ratio = 2 ** (d.pitch / 12)
    if rubberband:
        shift = f"rubberband=tempo={d.tempo:.4f}:pitch={ratio:.5f}"
    else:
        shift = f"asetrate={SR * ratio:.1f},aresample={SR},atempo={d.tempo / ratio:.5f}"
    trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
    chain = ["aformat=channel_layouts=mono", f"aresample={SR}", trim, "areverse", trim, "areverse", shift, f"bass=g={d.bass_db:.2f}:f=200", f"treble=g={d.treble_db:.2f}:f=4000"]
    if d.room == "echo":
        chain.append(f"aecho=0.8:0.9:{d.echo_delay}:{d.echo_decay:.2f}")
    elif d.room == "room":
        chain.append("aecho=0.8:0.7:20|37:0.25|0.15")
    chain.append(f"volume={d.gain_db:.2f}dB")
    if d.preroll > 0:
        chain.append(f"adelay={round(d.preroll * 1000)}")
    left, right = 1 - max(0.0, d.pan), 1 + min(0.0, d.pan)
    chain.append(f"pan=stereo|c0={left:.3f}*c0|c1={right:.3f}*c0")
    chain.append("alimiter=limit=0.95")
    return ",".join(chain)


_TRIM = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
_DURATIONS: dict[str, float] = {}


def trimmed_duration(source: Path) -> float:
    """Length in seconds of a clip once leading and trailing silence is removed (cached). Delivery adds <= ~0.2 s."""
    key = str(source)
    if key not in _DURATIONS:
        cmd = ["ffmpeg", "-v", "error", "-i", key, "-af", f"aformat=channel_layouts=mono,aresample={SR},{_TRIM},areverse,{_TRIM},areverse", "-f", "f32le", "-"]
        out = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        _DURATIONS[key] = len(out) / 4 / SR
    return _DURATIONS[key]


def render_clip(source: Path, target: Path, delivery: Delivery) -> None:
    """Write ``source`` with the sampled delivery to a 48 kHz stereo WAV."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source), "-af", build_filter(delivery), "-ar", str(SR), str(target)]
    result = subprocess.run(cmd, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise RuntimeError("FFmpeg failed: " + " | ".join(result.stderr.strip().splitlines()[-6:]))
