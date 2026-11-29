"""The ABC intro: three 3D letters pop in (same idea every Short, a different look and motion each time)."""
from __future__ import annotations

from ..formats.base import Actor


def intro_actor(bank, char: str, index: int, style: str, length: float) -> tuple[Actor, float]:
    """Returns (actor, wobble sign). The enter style and stagger depend on the sampled intro style."""
    enter = {"pop": "pop", "drop": "drop", "spin": "pop", "stagger": "slide_l" if index % 2 == 0 else "slide_r"}[style]
    delay = 0.12 + (0.38 if style != "drop" else 0.28) * index
    spacing = 1.5 if style != "stagger" else 1.35
    y = 1.9 if style != "stagger" else 1.9 + (0.35 if index % 2 else 0.0)
    actor = Actor(f"letter:{char}", delay, length + 0.3, ((index - 1) * spacing, y, 0.0), 1.3, 1.2, enter=enter, seed=index)
    return actor, float(index - 1) if style != "spin" else float(2 * (index - 1))
