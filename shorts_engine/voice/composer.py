"""Composes a different spoken script for every beat from the owner's recorded clips."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..catalog import Asset
from .library import VoiceLibrary

PLACEHOLDER = None  # path used when a library assumes every clip is recorded (planning only)


@dataclass
class Segment:
    kind: str  # phrase | reaction | word | letter_name | letter_sound | pause
    clip_id: str
    path: Path | None = None
    role: str = ""
    pause: float = 0.0
    text: str = ""


@dataclass
class Script:
    segments: list[Segment] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def signature(self) -> str:
        """Ordered clip ids (pauses excluded): identical scripts have identical signatures."""
        return ">".join(f"{s.kind}:{s.clip_id}" for s in self.segments if s.kind != "pause")

    def render_text(self) -> str:
        parts = []
        for s in self.segments:
            if s.kind == "pause":
                parts.append(f"[{s.pause:.1f}s]")
            else:
                parts.append(f"{s.text or s.clip_id}{'(T)' if s.role == 'teacher' else '(S)' if s.role == 'student' else ''}")
        return " ".join(parts)


def _take(takes: list[Path], rng: random.Random, last: dict[str, Path], key: str) -> Path | None:
    if not takes:
        return None
    choices = [t for t in takes if t != last.get(key)] or takes
    pick = rng.choice(choices)
    last[key] = pick
    return pick


def _word_takes(asset: Asset, role: str) -> list[Path]:
    takes = list(asset.teacher_takes if role == "teacher" else asset.student_takes)
    fallback = asset.teacher_voice if role == "teacher" else (asset.student_voice or asset.teacher_voice)
    return takes or ([fallback] if fallback else [])


def playable(recipe: list[dict[str, Any]], asset: Asset, library: VoiceLibrary) -> bool:
    """A recipe is playable only if every required (non-optional) word and letter clip exists."""
    for step in recipe:
        if step.get("p", 1.0) < 1.0:
            continue
        if "word" in step and not (library.assumed or _word_takes(asset, step["word"])):
            return False
        if "letter_name" in step and not (library.assumed or library.letter_names.get(asset.letter.lower())):
            return False
        if "letter_sound" in step and not (library.assumed or library.letter_sounds.get(asset.letter.lower())):
            return False
    return True


def compose_beat(recipe_name: str, asset: Asset, library: VoiceLibrary, rng: random.Random, last: dict[str, Path] | None = None,
                 pause_scale: float = 1.0) -> Script:
    """One beat of speech. Falls back to ``teach_word`` if the named recipe cannot be played yet."""
    last = last if last is not None else {}
    script = Script()
    options = [r for r in library.recipes.get(recipe_name, []) if playable(r, asset, library)]
    if not options:
        if recipe_name != "teach_word":
            script.skipped.append(f"recipe {recipe_name}: missing clips, used teach_word")
        options = [r for r in library.recipes["teach_word"] if playable(r, asset, library)]
    if not options:
        raise ValueError(f"no playable recipe for {asset.name}: it has no recorded voice")
    letter = asset.letter.lower()
    for step in rng.choice(options):
        if rng.random() > step.get("p", 1.0):
            continue
        if "pause" in step:
            low, high = step["pause"]
            script.segments.append(Segment("pause", "pause", pause=round(rng.uniform(low, high) * pause_scale, 2)))
        elif "word" in step:
            role = step["word"]
            path = _take(_word_takes(asset, role), rng, last, f"{asset.key}:{role}")
            take = path.stem if path else "assumed"
            script.segments.append(Segment("word", f"{asset.key}/{role}/{take}", path, role, text=asset.name))
        elif "phrase" in step or "reaction" in step:
            kind = "phrase" if "phrase" in step else "reaction"
            ids = list(step[kind])
            rng.shuffle(ids)
            pool = library.phrase_takes if kind == "phrase" else library.reaction_takes
            defs = library.phrases if kind == "phrase" else library.reactions
            chosen = next((i for i in ids if library.available(i)), None)
            if chosen is None:
                script.skipped.append(f"{kind} {'/'.join(step[kind])}: not recorded")
                continue
            path = _take(pool.get(chosen, []), rng, last, chosen)
            take = path.stem if path else "assumed"
            script.segments.append(Segment(kind, f"{chosen}/{take}", path, text=defs[chosen]["text"]))
        elif "letter_name" in step or "letter_sound" in step:
            kind = "letter_name" if "letter_name" in step else "letter_sound"
            pool = library.letter_names if kind == "letter_name" else library.letter_sounds
            path = _take(pool.get(letter, []), rng, last, f"{kind}:{letter}")
            script.segments.append(Segment(kind, f"{letter}/{path.stem if path else 'assumed'}", path, text=letter.upper()))
    return script


def compose_script(beats: list[tuple[str, Asset]], library: VoiceLibrary, rng: random.Random, pause_scale: float = 1.0) -> Script:
    """Chain several beats; consecutive beats never reuse the same take of the same clip."""
    last: dict[str, Path] = {}
    out = Script()
    for recipe, asset in beats:
        part = compose_beat(recipe, asset, library, rng, last, pause_scale)
        out.segments.extend(part.segments)
        out.skipped.extend(part.skipped)
    return out
