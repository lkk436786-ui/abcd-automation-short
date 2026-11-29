"""Variation report and the weekly human review sample."""
from __future__ import annotations

from collections import Counter
import itertools
import math
from pathlib import Path
import random
import shutil

from .checks import audio_distance, text_overlap, visual_distance
from .fingerprint import FORMAT_IDS, INTRO_IDS, LAYOUT_IDS, TRANSITION_IDS, Fingerprint

# Median distance between two unrelated random Shorts (measured over the planner's own output, see docs/VARIATION_REPORT.md).
REF_VISUAL = 6.70
REF_AUDIO = 4.26
NEWEST = 30
GOOD, WATCH = 0.15, 0.30

DIMENSIONS = {
    "format": (lambda f: f.format, len(FORMAT_IDS)),
    "layout": (lambda f: f.layout, len(LAYOUT_IDS)),
    "transition": (lambda f: f.transition, len(TRANSITION_IDS)),
    "intro look": (lambda f: f.intro, len(INTRO_IDS)),
    "camera style": (lambda f: f.camera, 4),
    "stage scheme": (lambda f: f.stage_scheme, 4),
    "ambient items": (lambda f: f.ambient, 5),
    "palette family": (lambda f: f.palette_family, 6),
    "tempo band": (lambda f: f.band, 4),
    "music key": (lambda f: f.root, 12),
    "progression": (lambda f: f.progression, 19),
    "title pattern": (lambda f: f.title_pattern, 26),
}


def entropy(values: list) -> float:
    """Shannon entropy in bits of the observed values."""
    counts = Counter(values)
    total = sum(counts.values())
    return -sum(c / total * math.log2(c / total) for c in counts.values()) if total else 0.0


def normalised_entropy(values: list, options: int) -> float:
    """0 = every Short identical, 1 = as spread out as the sample size and number of options allow."""
    top = math.log2(max(2, min(len(values), options)))
    return min(1.0, entropy(values) / top) if values else 0.0


def pairwise(fps: list[Fingerprint], fn) -> float:
    pairs = list(itertools.combinations(fps, 2))
    return sum(fn(a, b) for a, b in pairs) / len(pairs) if pairs else 0.0


def script_overlap(a: Fingerprint, b: Fingerprint) -> float:
    x, y = set(a.script.split(">")), set(b.script.split(">"))
    return len(x & y) / len(x | y) if x | y else 0.0


def similarity(fps: list[Fingerprint]) -> dict[str, float]:
    """Per-dimension template similarity of a set of Shorts: 0 = unrelated, 1 = identical."""
    return {
        "look": max(0.0, 1 - pairwise(fps, visual_distance) / REF_VISUAL),
        "music": max(0.0, 1 - pairwise(fps, audio_distance) / REF_AUDIO),
        "text": pairwise(fps, text_overlap),
        "script": pairwise(fps, script_overlap),
    }


def verdict(value: float) -> str:
    return "good" if value < GOOD else ("watch" if value < WATCH else "BAD")


def report_variation(fps: list[Fingerprint]) -> str:
    sample = fps[-NEWEST:]
    if len(sample) < 3:
        return f"Need at least 3 recorded Shorts to report variation (have {len(sample)})."
    lines = [f"Variation of the newest {len(sample)} Shorts", "", "Diversity per dimension (1.00 = as varied as possible, 0.00 = always the same)"]
    for name, (getter, options) in DIMENSIONS.items():
        score = normalised_entropy([getter(f) for f in sample], options)
        flag = "good" if score >= 0.85 else ("watch" if score >= 0.6 else "LOW")
        lines.append(f"  {name:<16} {score:4.2f}  {flag}")
    sims = similarity(sample)
    lines += ["", "Template similarity (0 = unrelated, 1 = identical)"]
    for name, value in sims.items():
        lines.append(f"  {name:<16} {value:4.2f}  {verdict(value)}")
    overall = sum(sims.values()) / len(sims)
    lines += ["", f"Overall template similarity: {overall:.2f}  ({verdict(overall)})", f"Average length: {sum(f.duration for f in sample) / len(sample):.0f} s"]
    return "\n".join(lines)


CHECKLIST = """Weekly review checklist (answer for each video)
  [ ] Does it teach something real (letter, sound, word, count, colour)?
  [ ] Does it feel different from the others in this folder (look, music, voice, pace)?
  [ ] Is every object clear and kid-safe (nothing scary, confusing or misnamed)?
  [ ] Is the spoken word correct and clearly audible over the music?
  [ ] Is the participation beat obvious (the child knows when to answer)?
  [ ] Is all text readable and clear of the bottom and right edges?
Write down anything that repeats between videos: that is what viewers will notice."""


def review_sample(fps: list[Fingerprint], out_dir: Path, count: int = 5, seed: int | None = None) -> list[Path]:
    """Copy ``count`` random recent Shorts that still exist on disk into ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = [f for f in fps[-60:] if f.file and Path(f.file).exists()]
    picks = random.Random(seed).sample(existing, min(count, len(existing)))
    copied = []
    for fp in picks:
        target = out_dir / f"{fp.date}_{fp.format}_{fp.id}.mp4"
        shutil.copy2(fp.file, target)
        copied.append(target)
    return copied
