"""Scene-graph building blocks shared by every format.

A format is a function that fills a ``Builder`` with actors, overlays, voice and sound-effect events. Nothing here
touches OpenGL: the result (a ``Timeline``) is plain data, so planning can be tested and fingerprinted without rendering.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import random

from ..catalog import Asset
from ..voice.library import VoiceLibrary

INTRO_LENGTH = (1.2, 1.7)
# Shorts UI covers the bottom 22% and the right 14% of the frame. In NDC (-1..1) that is y < -0.56 and x > 0.72.
SAFE_X_MAX = 0.72
SAFE_Y_MIN = -0.56
MIN_TEXT_PX = 56


@dataclass
class Mod:
    """Per-frame adjustments an actor can apply on top of its base placement."""

    scale: float = 1.0
    dx: float = 0.0
    dy: float = 0.0
    roll: float = 0.0
    turn: float = 0.0
    tint: tuple[float, float, float] | None = None
    silhouette: bool = False
    hidden: bool = False


@dataclass
class Actor:
    mesh: str                       # key understood by the renderer's MeshBank: "obj:<asset key>", "letter:<char>", "confetti"
    t0: float
    t1: float
    pos: tuple[float, float, float]
    height: float
    width: float
    enter: str = "pop"              # pop | drop | slide_l | slide_r | none
    leave: str = "shrink"           # shrink | none
    dance: bool = False
    eyes: bool | None = None
    mod: Callable[[float], Mod] | None = None
    seed: int = 0


@dataclass
class Overlay:
    text: str
    t0: float
    t1: float
    x: float
    y: float
    px: int = 110
    style: str = "pop"              # pop | pulse | still
    colour: tuple[float, float, float] | None = None


@dataclass
class Transition:
    time: float
    style: str                      # bounce_out | iris | wipe_h | wipe_diag | wipe_circle | confetti


@dataclass
class VoiceEvent:
    time: float
    path: object
    seed: int
    clip_id: str


@dataclass
class Timeline:
    format_id: str
    layout: str
    transition_style: str
    intro_style: str
    seed: int
    duration: float = 0.0
    actors: list[Actor] = field(default_factory=list)
    overlays: list[Overlay] = field(default_factory=list)
    transitions: list[Transition] = field(default_factory=list)
    voice: list[VoiceEvent] = field(default_factory=list)
    sfx: list[tuple[float, str]] = field(default_factory=list)
    participation: list[tuple[float, float]] = field(default_factory=list)
    words: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    beats: int = 0
    intro_len: float = 1.5


class Builder:
    """Cursor-based timeline author. ``b.t`` is the current time; every ``say``/``wait`` moves it forward."""

    def __init__(self, format_id: str, layout: str, transition_style: str, intro_style: str, seed: int, assets: list[Asset],
                 library: VoiceLibrary, durations: Callable[[object], float], target: float) -> None:
        self.rng = random.Random(seed)
        self.tl = Timeline(format_id, layout, transition_style, intro_style, seed)
        self.assets, self.library, self._duration, self.target = assets, library, durations, target
        self.t = 0.0
        self._last: dict[str, object] = {}
        self._take_count = 0

    # ── speech ───────────────────────────────────────────────────────────
    def _place(self, path, clip_id: str, at: float | None = None) -> tuple[float, float]:
        start = self.t if at is None else at
        length = self._duration(path)
        self._take_count += 1
        self.tl.voice.append(VoiceEvent(start, path, self.tl.seed * 1000 + self._take_count, clip_id))
        end = start + length
        if at is None:
            self.t = end
        return start, end

    def say_word(self, asset: Asset, role: str = "teacher", at: float | None = None) -> tuple[float, float]:
        if asset.name not in self.tl.words:
            self.tl.words.append(asset.name)
        takes = list(asset.teacher_takes if role == "teacher" else asset.student_takes) or [asset.teacher_voice]
        choices = [p for p in takes if p != self._last.get(f"{asset.key}:{role}")] or takes
        path = self.rng.choice(choices)
        self._last[f"{asset.key}:{role}"] = path
        return self._place(path, f"{asset.key}/{role}/{getattr(path, 'stem', 'take')}", at)

    def say_phrase(self, group: str, at: float | None = None) -> tuple[float, float] | None:
        """Speak a recorded carrier phrase of this group, if any exists; otherwise do nothing (never synthesised)."""
        ids = [k for k, v in self.library.phrases.items() if v.get("group") == group and self.library.phrase_takes.get(k)]
        if not ids:
            self.tl.skipped.append(f"phrase group {group}: not recorded")
            return None
        pick = self.rng.choice(ids)
        return self._place(self.rng.choice(self.library.phrase_takes[pick]), f"phrase:{pick}", at)

    def wait(self, seconds: float) -> None:
        self.t += seconds

    def sfx(self, kind: str, at: float | None = None) -> None:
        self.tl.sfx.append((self.t if at is None else at, kind))

    # ── visuals ──────────────────────────────────────────────────────────
    def actor(self, mesh: str, t0: float, t1: float, pos: tuple[float, float, float], height: float, width: float, **kw) -> Actor:
        actor = Actor(mesh, t0, t1, pos, height, width, seed=self.tl.seed + len(self.tl.actors), **kw)
        self.tl.actors.append(actor)
        return actor

    def text(self, text: str, t0: float, t1: float, x: float = 0.0, y: float = -0.4, px: int = 110, style: str = "pop", colour=None) -> Overlay:
        px = max(px, MIN_TEXT_PX)
        overlay = Overlay(text, t0, t1, min(x, SAFE_X_MAX), max(y, SAFE_Y_MIN), px, style, colour)
        self.tl.overlays.append(overlay)
        return overlay

    def participation(self, prompt: str, seconds: float, y: float = 0.36) -> tuple[float, float]:
        """The visible 'your turn' pause: prompt text, a 3-2-1 style countdown and ticking sound, then a chime."""
        start = self.t
        self.say_phrase("ask_repeat")
        seconds = max(1.0, seconds)
        self.text(prompt, start, start + seconds, 0.0, y, 120, "pulse")
        steps = max(1, int(seconds))
        for k in range(steps):
            at = start + k * seconds / steps
            self.text(str(steps - k), at, at + seconds / steps, 0.0, -0.36, 230, "pop")
            self.sfx("tick", at)
        self.t = start + seconds
        self.sfx("chime", self.t)
        self.tl.participation.append((start, self.t))
        return start, self.t

    def scene_break(self) -> None:
        """End of a scene: a transition of this Short's style, and a small breath of silence."""
        for actor in self.tl.actors:
            actor.t1 = min(actor.t1, self.t + 0.1)   # nothing from this scene may linger into the next one
        self.tl.transitions.append(Transition(self.t + 0.1, self.tl.transition_style))
        self.sfx("whoosh", self.t - 0.05)
        self.tl.beats += 1
        self.t += 0.35

    def finish(self, tail: float = 0.9) -> Timeline:
        self.t += tail
        self.tl.duration = self.t
        return self.tl
