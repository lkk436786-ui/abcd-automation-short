"""Batch diversity gate: no two Shorts of one day may look or sound alike."""
from __future__ import annotations

from typing import Any


def violations(plan: Any, others: list[Any], batch_size: int) -> list[str]:
    """Reasons ``plan`` is too similar to the already accepted Shorts of the same day."""
    found: list[str] = []
    max_theme = 1 if batch_size <= 6 else 2
    if sum(1 for o in others if o.theme == plan.theme) >= max_theme:
        found.append(f"theme {plan.theme} already used")
    for other in others:
        if plan.title_pattern and plan.title_pattern == other.title_pattern:
            found.append("title pattern reused")
        if len({a.key for a in plan.assets} & {a.key for a in other.assets}) > 1:
            found.append("shares more than one word")
        mine, theirs = plan.variant, other.variant
        if mine.get("music") and mine.get("music") == theirs.get("music"):
            found.append("same music track")
        if batch_size <= 6 and "palette_family" in mine and mine.get("palette_family") == theirs.get("palette_family"):
            found.append("same palette family")
    return list(dict.fromkeys(found))
