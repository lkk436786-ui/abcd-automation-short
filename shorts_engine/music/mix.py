"""Mixing: sidechain-style ducking under the voice, loudness normalisation, WAV/ffmpeg helpers."""
from __future__ import annotations

import re
import subprocess
import wave
from pathlib import Path

import numpy as np

from .synth import SR

TARGET_LUFS = -14.0
TRUE_PEAK = -1.5  # target below the -1 dBTP limit to leave headroom for the AAC encoder


def duck_gain(voice: np.ndarray, depth_db: float = 12.0, attack: float = 0.02, release: float = 0.3, hop: float = 0.01) -> np.ndarray:
    """Per-sample gain (<=1) that dips while the voice speaks and recovers after it stops."""
    step = int(hop * SR)
    blocks = max(1, len(voice) // step)
    rms = np.sqrt(np.mean(voice[: blocks * step].reshape(blocks, step) ** 2, axis=1))
    reference = float(np.percentile(rms, 95)) or 1.0
    active = np.clip(rms / (0.25 * reference), 0, 1)
    smooth = np.zeros(blocks)
    a_att, a_rel = np.exp(-hop / attack), np.exp(-hop / release)
    level = 0.0
    for i, x in enumerate(active):
        coeff = a_att if x > level else a_rel
        level = coeff * level + (1 - coeff) * x
        smooth[i] = level
    gain_blocks = 10 ** (-depth_db * smooth / 20)
    centers = (np.arange(blocks) + 0.5) * step
    return np.interp(np.arange(len(voice)), centers, gain_blocks).astype(np.float32)


def rms_db(x: np.ndarray) -> float:
    return 20 * np.log10(float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) + 1e-12)


def mix(voice: np.ndarray, music: np.ndarray, sfx: np.ndarray | None = None, music_db: float = -16.0, depth_db: float = 12.0) -> np.ndarray:
    """Voice stays on top: music sits at ``music_db`` below the voice and ducks while the voice speaks."""
    n = len(voice)
    music = np.resize(music, n) if len(music) < n else music[:n]
    voice_level = rms_db(voice[np.abs(voice) > 0.02 * np.max(np.abs(voice))]) if np.any(voice) else -20.0
    music_level = rms_db(music)
    scaled = music * 10 ** ((voice_level + music_db - music_level) / 20) * duck_gain(voice, depth_db)
    out = voice + scaled
    if sfx is not None:
        out = out + np.resize(sfx, n) * 0.5 * float(np.max(np.abs(voice)) or 1.0)
    return out.astype(np.float32)


def write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(pcm.tobytes())


def read_audio(path: Path) -> np.ndarray:
    """Decode any audio file to mono float32 at SR through ffmpeg."""
    result = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return np.frombuffer(result.stdout, dtype=np.float32).copy()


def measure_loudness(path: Path) -> dict[str, float]:
    """Integrated loudness (LUFS) and true peak (dBTP) using ffmpeg's ebur128 filter."""
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    summary = result.stderr.rsplit("Summary:", 1)[-1]
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    if not lufs or not peak:
        raise RuntimeError("could not parse ebur128 output")
    return {"lufs": float(lufs.group(1)), "true_peak": float(peak.group(1))}


def normalize_loudness(source: Path, target: Path) -> dict[str, float]:
    """Two-pass loudnorm to about -14 LUFS with true peak <= -1.5 dBTP; returns the measurement of the result."""
    first = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(source), "-af", f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK}:LRA=11:print_format=json", "-f", "null", "-"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    block = first.stderr[first.stderr.rindex("{"): first.stderr.rindex("}") + 1]
    import json
    m = json.loads(block)
    filt = (f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source), "-af", filt, "-ar", str(SR), "-ac", "1", str(target)], check=True)
    return measure_loudness(target)
