"""The novelty and template gates. A Short that fails any of them is re-planned, or skipped, never published."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fingerprint import Fingerprint, hamming


@dataclass(frozen=True)
class Thresholds:
    visual: float = 3.5          # min look distance (vector + object overlap) to each of the last `window_visual` Shorts
    audio: float = 2.6           # min music-genome distance to each of the last `window_audio` Shorts
    text_overlap: float = 0.30   # max share of this Short's text trigrams found in any of the last `window_text` Shorts
    frame_bits: int = 14         # min Hamming distance (of 64) between the closest frame-hash pair, after rendering
    window_visual: int = 200
    window_audio: int = 200
    window_script: int = 200
    window_text: int = 100
    object_weight: float = 1.5


DEFAULT = Thresholds()


def object_overlap(a: list[str], b: list[str]) -> float:
    union = set(a) | set(b)
    return len(set(a) & set(b)) / len(union) if union else 0.0


def visual_distance(a: Fingerprint, b: Fingerprint, th: Thresholds = DEFAULT) -> float:
    return float(np.linalg.norm(a.visual - b.visual)) + th.object_weight * (1.0 - object_overlap(a.objects, b.objects))


def audio_distance(a: Fingerprint, b: Fingerprint) -> float:
    return float(np.linalg.norm(a.music_vec - b.music_vec))


def text_overlap(a: Fingerprint, b: Fingerprint) -> float:
    grams = a.grams
    return len(grams & b.grams) / len(grams) if grams else 0.0


def check_history(fp: Fingerprint, history: list[Fingerprint], th: Thresholds = DEFAULT) -> list[str]:
    """Reasons ``fp`` is too close to past Shorts (empty list = passes)."""
    reasons: list[str] = []
    for other in history[-th.window_visual:]:
        if visual_distance(fp, other, th) < th.visual:
            reasons.append(f"look too close to {other.id}")
            break
    for other in history[-th.window_audio:]:
        if audio_distance(fp, other) < th.audio:
            reasons.append(f"music too close to {other.id}")
            break
    if any(fp.script == other.script for other in history[-th.window_script:]):
        reasons.append("same spoken script as a recent Short")
    for other in history[-th.window_text:]:
        if text_overlap(fp, other) >= th.text_overlap:
            reasons.append(f"title/description text overlaps {other.id}")
            break
    return reasons


def check_batch(fp: Fingerprint, batch: list[Fingerprint], size: int) -> list[str]:
    """No two Shorts of one day share a format, palette family, music key, tempo band, camera style or intro look.
    When the batch is bigger than the number of options, each value may be used ceil(size / options) times."""
    options = {"format": 8, "palette": 6, "key": 12, "band": 4, "camera": 4, "intro": 4}
    cap = {name: -(-size // count) for name, count in options.items()}
    values = {"format": fp.format, "palette": fp.palette_family, "key": fp.root, "band": fp.band, "camera": fp.camera, "intro": fp.intro}
    reasons = []
    for name, value in values.items():
        used = sum(1 for other in batch if {"format": other.format, "palette": other.palette_family, "key": other.root, "band": other.band, "camera": other.camera, "intro": other.intro}[name] == value)
        if used >= cap[name]:
            reasons.append(f"batch already has {name}={value}")
    return reasons


def check_frames(hashes: list[str], history: list[Fingerprint], th: Thresholds = DEFAULT) -> list[str]:
    """Post-render check: no frame of the new video may look almost identical to a frame of a recent one."""
    if not hashes:
        return ["no frame hashes"]
    for other in history[-th.window_visual:]:
        if other.dhashes and min(hamming(a, b) for a in hashes for b in other.dhashes) < th.frame_bits:
            return [f"a frame is nearly identical to one in {other.id}"]
    return []
