"""Slot layouts: where actors stand. Positions are world units; the visible area is about x in [-1.2, 1.2], y in [0, 3.7]."""
from __future__ import annotations

from dataclasses import dataclass

ROW_VARIANTS = ["row", "stagger", "arc"]
HERO_VARIANTS = ["stack", "side", "diagonal"]
GRID_VARIANTS = ["grid", "arc", "pile"]


@dataclass(frozen=True)
class Slot:
    x: float
    y: float
    h: float
    w: float


def row_slots(kind: str, n: int) -> list[Slot]:
    """n items side by side. The three kinds differ in height pattern, not only spacing."""
    if n == 1:
        return [Slot(0.0, 1.0, 2.0, 2.4)]
    # The visible width is about 2.6 units, so spans are kept tight: nothing may touch the frame edge.
    span, size = (0.72, 1.35) if n == 2 else (0.78, 0.76)
    xs = [(-span + 2 * span * i / (n - 1)) for i in range(n)]
    slots = []
    for i, x in enumerate(xs):
        if kind == "stagger":
            y = 1.3 + (0.45 if i % 2 else 0.0)
        elif kind == "arc":
            y = 1.9 - 0.5 * (x / span) ** 2
        else:
            y = 1.45
        slots.append(Slot(x, y, size, size * 1.05))
    return slots


def hero_slots(kind: str) -> tuple[Slot, Slot]:
    """(letter slot, object slot) for a letter-and-object scene."""
    if kind == "side":
        return Slot(-0.75, 1.15, 1.4, 1.0), Slot(0.5, 1.1, 1.8, 1.3)
    if kind == "diagonal":
        return Slot(-0.7, 2.75, 1.1, 1.0), Slot(0.3, 1.0, 1.9, 2.2)
    return Slot(0.0, 2.85, 1.0, 1.3), Slot(0.0, 1.0, 2.0, 2.4)


def grid_slots(kind: str, n: int, rng) -> list[Slot]:
    """n copies of one object for counting (up to 10): rows, an arc, or a loose pile."""
    per_row = n if n <= 5 else (n + 1) // 2
    rows = 1 if n <= 5 else 2
    size = min(1.0, 2.1 / per_row)
    out: list[Slot] = []
    for i in range(n):
        r, c = divmod(i, per_row)
        count = per_row if r < rows - 1 or n % per_row == 0 else n % per_row
        x = (c - (count - 1) / 2) * size * 1.08
        if kind == "arc":
            out.append(Slot(x, 0.6 + size * 0.5 + 0.35 * (1 - (x / 1.1) ** 2) + r * size * 1.05, size, size))
        elif kind == "pile":
            out.append(Slot(x + rng.uniform(-0.12, 0.12), 0.5 + size * 0.5 + r * size * 0.85 + rng.uniform(0, 0.08), size, size))
        else:
            out.append(Slot(x, 0.5 + size * 0.5 + r * size * 1.1, size, size))
    return out
