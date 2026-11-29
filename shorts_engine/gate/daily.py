"""Plan one day of v4 Shorts: format picker, per-Short sampling, metadata, fingerprints and the gates (re-plan up to 5 times)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import hashlib
import random

from ..catalog import Asset
from ..formats.base import Timeline
from ..formats.library import FORMATS, INTRO_STYLES, build_timeline, pick_formats
from ..g3d.camera import STYLES as CAMERA_STYLES
from ..g3d.camera import sample_camera
from ..g3d.motion import sample_dance
from ..g3d.stage import sample_stage
from ..meta import MetaContext, generate_metadata
from ..music.genome import MusicGenome, pick_genome
from ..voice.library import VoiceLibrary
from .checks import DEFAULT, Thresholds, check_batch, check_history
from .fingerprint import TEMPO_BANDS, Fingerprint, build_fingerprint, tempo_band

MAX_ATTEMPTS = 5
THEME_OF = {"letter_sound": "abc", "which_starts": "abc", "guess_it": "quiz", "odd_one_out": "quiz", "say_it_loud": "quiz", "mini_gag": "quiz", "count_it": "count", "colour_pop": "colors"}


@dataclass
class Planned:
    timeline: Timeline
    fingerprint: Fingerprint
    title: str
    description: str
    tags: list[str]
    music: MusicGenome
    attempts: int


@dataclass
class DayPlan:
    shorts: list[Planned] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)


def _unused_list(options: list, used: list, size: int) -> list:
    """Options whose use so far is below the per-batch cap (1 when the batch is no bigger than the option count)."""
    cap = -(-size // len(options))
    free = [o for o in options if used.count(o) < cap]
    return free or options


def _unused(rng: random.Random, options: list, used: list, size: int):
    return rng.choice(_unused_list(options, used, size))


def plan_day(day: str, count: int, assets: list[Asset], library: VoiceLibrary, durations: Callable, history: list[Fingerprint],
             seed: int | None = None, th: Thresholds = DEFAULT) -> DayPlan:
    """Returns the Shorts that passed every gate and, for each slot that could not be filled, why. Never falls back to a weaker plan."""
    base = seed if seed is not None else int(hashlib.sha256(day.encode()).hexdigest()[:10], 16)
    rng = random.Random(base)
    formats = pick_formats(count, rng, history[-1].format if history else None)
    plan = DayPlan()
    used_titles = {fp.title for fp in history[-500:]}
    music_history = [fp.music_vec for fp in history[-500:]]
    batch: list[Fingerprint] = []
    for slot in range(count):
        reasons: list[str] = []
        for attempt in range(MAX_ATTEMPTS):
            fmt = formats[slot]
            if attempt >= 2:   # the planned format keeps colliding: try another one the day has not used yet
                fmt = rng.choice([f for f in FORMATS if all(f != b.format for b in batch)] or list(FORMATS))
            slot_seed = (base % 10_000_000) * 100 + slot * 10 + attempt
            # Constructive sampling: pick the batch-level dimensions from values the day has not used yet,
            # instead of drawing blindly and rejecting (which would skip most slots of a larger batch).
            intro = _unused(rng, INTRO_STYLES, [b.intro for b in batch], count)
            camera_style = _unused(rng, CAMERA_STYLES, [b.camera for b in batch], count)
            family = _unused(rng, list(range(6)), [b.palette_family for b in batch], count)
            bands = _unused_list(list(range(len(TEMPO_BANDS))), [b.band for b in batch], count)
            roots = _unused_list(list(range(12)), [b.root for b in batch], count)
            timeline = build_timeline(fmt, slot_seed, assets, library, durations, intro_style=intro)
            objects = sorted({a.mesh.split(":", 1)[1] for a in timeline.actors if a.mesh.startswith("obj:")})
            by_key = {a.key: a for a in assets}
            letters = [by_key[k].letter for k in objects if k in by_key]
            try:
                meta = generate_metadata(MetaContext(THEME_OF[fmt], timeline.words or [by_key[k].name for k in objects], letters or ["a"]),
                                         random.Random(slot_seed), used_titles | {b.title for b in batch}, {b.title_pattern for b in batch})
            except ValueError as exc:
                reasons.append(str(exc))
                continue
            music = pick_genome(music_history + [b.music_vec for b in batch], slot_seed, accept=lambda g: g.root in roots and tempo_band(g.bpm) in bands)
            fp = build_fingerprint(timeline, sample_stage(slot_seed, family), sample_camera(slot_seed, camera_style), sample_dance(slot_seed), music, meta.title, meta.description,
                                   meta.pattern, day, objects, letters)
            problems = check_history(fp, history, th) + check_batch(fp, batch, count)
            if problems:
                reasons.extend(problems)
                continue
            batch.append(fp)
            plan.shorts.append(Planned(timeline, fp, meta.title, meta.description, meta.tags, music, attempt + 1))
            break
        else:
            plan.skipped.append({"slot": slot, "format": formats[slot], "reasons": sorted(set(reasons))})
    return plan
