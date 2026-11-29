"""The eight formats. Each is a grammar: it samples counts, layouts and sub-recipes, and always includes a participation beat."""
from __future__ import annotations

import colorsys
import math
import random

from ..catalog import Asset
from ..planner import THEME_POOLS
from .base import Builder, Mod, Timeline
from .layouts import GRID_VARIANTS, HERO_VARIANTS, ROW_VARIANTS, grid_slots, hero_slots, row_slots

COLOUR_NAMES = [("Red", 0.0), ("Orange", 0.07), ("Yellow", 0.15), ("Green", 0.33), ("Blue", 0.6), ("Purple", 0.78), ("Pink", 0.92)]
INTRO_STYLES = ["pop", "drop", "spin", "stagger"]
TRANSITIONS = ["bounce_out", "iris", "wipe_h", "wipe_diag", "wipe_circle", "confetti"]
REVEALS = ["pop", "drop", "slide_l", "slide_r"]


def _pool(assets: list[Asset], theme: str) -> list[Asset]:
    names = THEME_POOLS[theme]
    return [a for a in assets if a.key in names]


def _distinct_letters(rng: random.Random, assets: list[Asset], n: int) -> list[Asset]:
    chosen: list[Asset] = []
    for asset in rng.sample(assets, len(assets)):
        if all(asset.letter != c.letter for c in chosen):
            chosen.append(asset)
        if len(chosen) == n:
            break
    return chosen


def _count(b: Builder, per_scene: float, low: int, high: int) -> int:
    return max(low, min(high, round((b.target - 2.5) / per_scene)))


def _hop(t0: float, height: float = 0.45, length: float = 0.7):
    """A celebratory jump starting at t0."""
    def mod(t: float) -> Mod:
        u = (t - t0) / length
        if 0 <= u <= 1:
            return Mod(dy=height * math.sin(math.pi * u), scale=1 + 0.12 * math.sin(math.pi * u), roll=8 * math.sin(4 * math.pi * u))
        return Mod()
    return mod


def _label(asset: Asset) -> str:
    return asset.name


# ── 1. letter sound ──────────────────────────────────────────────────────────
def letter_sound(b: Builder) -> None:
    letters = _distinct_letters(b.rng, b.assets, _count(b, 8.5, 3, 5))
    letter_slot, object_slot = hero_slots(b.tl.layout)
    for index, asset in enumerate(letters):
        t0 = b.t
        b.actor(f"letter:{asset.letter.upper()}", t0, t0 + 7.5, (letter_slot.x, letter_slot.y, 0.2), letter_slot.h, letter_slot.w, enter="pop")
        b.sfx("pop", t0 + 0.05)
        b.wait(0.35)
        b.actor(f"obj:{asset.key}", b.t, b.t + 7.0, (object_slot.x, object_slot.y, 0), object_slot.h, object_slot.w, enter=b.rng.choice(REVEALS), dance=True)
        b.sfx("sparkle", b.t + 0.05)
        b.text(f"{asset.letter.upper()} is for {_label(asset)}", b.t, b.t + 3.6, 0.0, -0.42, 96, "pop")
        b.say_word(asset, "teacher")
        b.wait(0.3)
        if index == len(letters) - 1 or b.rng.random() < 0.4:
            b.participation("Say it!", b.rng.uniform(1.5, 2.2))
        b.say_word(asset, "student")
        b.sfx("chime", b.t + 0.1)
        b.wait(0.7)
        b.scene_break()


# ── 2. guess it ──────────────────────────────────────────────────────────────
def guess_it(b: Builder) -> None:
    items = b.rng.sample(b.assets, _count(b, 9.0, 3, 5))
    reveal = b.rng.choice(REVEALS)
    for asset in items:
        t0 = b.t
        mystery = b.t + 2.8
        grow = lambda t, t0=t0, mystery=mystery: Mod(scale=0.75 + 0.25 * min(1.0, (t - t0) / (mystery - t0)), silhouette=True) if t < mystery else Mod()  # noqa: E731
        b.actor(f"obj:{asset.key}", t0, mystery, (0, 1.0, 0), 2.0, 2.4, enter="pop", leave="none", dance=False, mod=grow)
        b.sfx("tick", t0 + 0.2)
        b.wait(0.4)
        b.participation("What is it?", 2.4)
        b.actor(f"obj:{asset.key}", b.t, b.t + 3.6, (0, 1.0, 0), 2.0, 2.4, enter=reveal, dance=True)
        b.sfx("sparkle", b.t)
        b.say_word(asset, "teacher")
        b.text(_label(asset), b.t - 1.0, b.t + 1.6, 0.0, -0.42, 130, "pop")
        b.wait(0.3)
        b.say_word(asset, "student")
        b.wait(0.5)
        b.scene_break()


# ── 3. count it ──────────────────────────────────────────────────────────────
def count_it(b: Builder) -> None:
    rounds = max(1, min(2, round((b.target - 2.5) / 14)))
    for _ in range(rounds):
        asset = b.rng.choice(_pool(b.assets, "fruits") + _pool(b.assets, "animals"))
        n = b.rng.randint(3, 10)
        slots = grid_slots(b.tl.layout, n, b.rng)
        gap = b.rng.uniform(0.6, 0.85)
        t0 = b.t
        total = n * gap + 7.5
        for i, slot in enumerate(slots):
            b.actor(f"obj:{asset.key}", b.t, t0 + total, (slot.x, slot.y, 0), slot.h, slot.w, enter="drop", eyes=False, dance=True)
            b.sfx("pop", b.t)
            b.text(str(i + 1), b.t, b.t + gap, 0.0, 0.62, 300, "pop")
            b.sfx("tick", b.t + 0.05)
            b.wait(gap)
            if i == n - 3:
                b.participation("How many?", b.rng.uniform(1.4, 2.0))
        b.text(str(n), b.t, b.t + 2.6, 0.0, 0.62, 340, "pulse")
        b.sfx("chime", b.t)
        b.say_word(asset, "teacher")
        b.wait(0.4)
        b.say_word(asset, "student")
        b.wait(0.6)
        b.scene_break()


# ── 4. which one starts with... ──────────────────────────────────────────────
def which_starts(b: Builder) -> None:
    rounds = _count(b, 11.0, 2, 3)
    for _ in range(rounds):
        choices = b.rng.randint(2, 3)
        picks = _distinct_letters(b.rng, b.assets, choices)
        correct = b.rng.choice(picks)
        order = b.rng.sample(picks, len(picks))
        slots = row_slots(b.tl.layout if b.tl.layout in ROW_VARIANTS else "row", len(order))
        t0 = b.t
        end = t0 + 9.5
        b.actor(f"letter:{correct.letter.upper()}", t0, end, (0, 2.85, 0.2), 1.0, 1.3, enter="pop")
        prompt = b.text(f"Which starts with {correct.letter.upper()}?", t0, t0 + 3.2, 0.0, -0.42, 92, "pop")
        b.sfx("pop", t0 + 0.05)
        b.wait(0.6)
        winner_mod = {}
        for asset, slot in zip(order, slots):
            if asset is correct:
                winner_mod[asset.key] = slot
            b.actor(f"obj:{asset.key}", b.t, end, (slot.x, slot.y, 0), slot.h, slot.w, enter=b.rng.choice(REVEALS), dance=False, eyes=False)
            b.sfx("pop", b.t + 0.05)
            b.wait(0.45)
        prompt.t1 = min(prompt.t1, b.t)   # the caption must not sit under the countdown
        b.participation("Your turn!", b.rng.uniform(1.8, 2.5))
        win = winner_mod[correct.key]
        b.actor(f"obj:{correct.key}", b.t, end, (win.x, win.y, 0.4), win.h * 1.12, win.w * 1.12, enter="pop", dance=True, mod=_hop(b.t), eyes=True)
        b.sfx("sparkle", b.t)
        b.say_word(correct, "teacher")
        b.text(_label(correct), b.t - 0.8, b.t + 1.4, 0.0, -0.42, 120, "pop")
        b.wait(0.3)
        b.say_word(correct, "student")
        b.wait(0.5)
        b.scene_break()


# ── 5. odd one out ───────────────────────────────────────────────────────────
def odd_one_out(b: Builder) -> None:
    rounds = _count(b, 11.0, 2, 3)
    themes = list(THEME_POOLS)
    for _ in range(rounds):
        main, other = b.rng.sample(themes, 2)
        same = b.rng.sample(_pool(b.assets, main), 2)
        odd = b.rng.choice(_pool(b.assets, other))
        row = same + [odd]
        b.rng.shuffle(row)
        slots = row_slots(b.tl.layout if b.tl.layout in ROW_VARIANTS else "row", 3)
        t0, end = b.t, b.t + 9.0
        prompt = b.text("Which one is different?", t0, t0 + 3.4, 0.0, 0.62, 92, "pop")
        for asset, slot in zip(row, slots):
            b.actor(f"obj:{asset.key}", b.t, end, (slot.x, slot.y, 0), slot.h, slot.w, enter=b.rng.choice(REVEALS), dance=False, eyes=False)
            b.sfx("pop", b.t + 0.05)
            b.wait(0.5)
        prompt.t1 = min(prompt.t1, b.t)
        b.participation("Look closely!", b.rng.uniform(1.8, 2.5))
        slot = slots[row.index(odd)]
        b.actor(f"obj:{odd.key}", b.t, end, (slot.x, slot.y, 0.4), slot.h * 1.12, slot.w * 1.12, enter="pop", dance=True, mod=_hop(b.t), eyes=True)
        b.sfx("sparkle", b.t)
        b.text("Odd one out!", b.t, b.t + 2.0, 0.0, -0.42, 110, "pop")
        b.say_word(odd, "teacher")
        b.wait(0.3)
        b.say_word(odd, "student")
        b.wait(0.5)
        b.scene_break()


# ── 6. colour pop ────────────────────────────────────────────────────────────
def colour_pop(b: Builder) -> None:
    items = b.rng.sample(b.assets, _count(b, 12.0, 2, 3))
    for asset in items:
        names = b.rng.sample(COLOUR_NAMES, b.rng.randint(4, 5))
        step = b.rng.uniform(1.0, 1.4)
        t0 = b.t
        end = t0 + 1.5 + step * len(names) + 6.5

        def cycle(t: float, t0=t0, names=names, step=step) -> Mod:
            k = int(max(0.0, t - t0 - 1.3) / step) % len(names)
            hue = names[k][1]
            r, g, bl = colorsys.hsv_to_rgb(hue, 0.55, 1.0)
            return Mod(tint=(0.45 + r * 0.7, 0.45 + g * 0.7, 0.45 + bl * 0.7)) if t > t0 + 1.3 else Mod()

        b.actor(f"obj:{asset.key}", t0, end, (0, 1.0, 0), 2.0, 2.4, enter="pop", dance=True, mod=cycle)
        b.sfx("pop", t0 + 0.05)
        b.say_word(asset, "teacher")
        b.wait(0.2)
        b.participation("What colour?", b.rng.uniform(1.4, 1.9))
        for name, hue in names:
            r, g, bl = colorsys.hsv_to_rgb(hue, 0.75, 1.0)
            b.text(name, b.t, b.t + step, 0.0, -0.42, 150, "pop", colour=(r, g, bl))
            b.sfx("pop", b.t)
            b.wait(step)
        b.say_word(asset, "student")
        b.wait(0.5)
        b.scene_break()


# ── 7. say it loud ───────────────────────────────────────────────────────────
def say_it_loud(b: Builder) -> None:
    items = b.rng.sample(b.assets, _count(b, 18.0, 1, 2))
    for asset in items:
        t0 = b.t
        end = t0 + 15.5
        scales = [1.0, 1.18, 1.38]
        starts: list[float] = []

        def growing(t: float, starts=starts, scales=scales) -> Mod:
            level = sum(1 for s in starts if t >= s)
            return Mod(scale=scales[min(len(scales), max(1, level)) - 1])

        b.actor(f"obj:{asset.key}", t0, end, (0, 1.0, 0), 2.0, 2.4, enter="pop", dance=True, mod=growing)
        b.sfx("pop", t0 + 0.05)
        b.wait(0.3)
        for k in range(3 if b.target >= 32 else 2):
            starts.append(b.t)
            b.say_word(asset, "teacher")
            b.wait(0.25)
            b.participation(["Say it!", "Louder!", "LOUDER!"][k], b.rng.uniform(1.0, 1.5))
            b.say_word(asset, "student")
            b.text(["", "Louder!", "LOUD!"][k] or _label(asset), b.t - 1.0, b.t + 0.6, 0.0, -0.42, 110 + 40 * k, "pulse")
            b.sfx("boing" if k == 2 else "pop", b.t)
            b.wait(0.3)
        b.wait(0.7)
        b.scene_break()


# ── 8. mini gag ──────────────────────────────────────────────────────────────
def mini_gag(b: Builder) -> None:
    stories = _count(b, 12.0, 1, 3)
    for _ in range(stories):
        hero, prop = b.rng.sample(b.assets, 2)
        side = b.rng.choice([-1, 1])
        t0 = b.t
        end = t0 + 12.0
        bump_at = t0 + 2.3
        fix_at = t0 + 4.0

        def mishap(t: float, bump_at=bump_at, fix_at=fix_at) -> Mod:
            if bump_at <= t < fix_at:
                u = (t - bump_at) / (fix_at - bump_at)
                return Mod(roll=360 * min(1.0, u * 1.5) * -1, dy=0.25 * math.sin(math.pi * min(1.0, u * 1.6)), scale=0.92)
            return Mod()

        b.actor(f"obj:{hero.key}", t0, end, (0, 1.0, 0), 1.8, 2.0, enter="slide_l" if side < 0 else "slide_r", eyes=True, dance=False, mod=mishap)
        b.sfx("whoosh", t0)
        b.text("Here comes...", t0 + 0.2, t0 + 1.8, 0.0, -0.42, 100, "pop")
        b.actor(f"obj:{prop.key}", bump_at - 0.5, bump_at + 1.2, (side * 1.0, 1.0, 0.6), 1.2, 1.2, enter="drop", eyes=False)
        b.sfx("pop", bump_at - 0.5)
        b.t = bump_at
        b.sfx("boing")
        b.text("Oops!", bump_at, bump_at + 1.4, 0.0, -0.42, 150, "pop")
        b.t = fix_at
        b.sfx("sparkle")
        b.text("All fixed!", fix_at, fix_at + 1.4, 0.0, -0.42, 110, "pop")
        b.wait(0.9)
        b.participation("What is it?", b.rng.uniform(1.6, 2.2))
        b.say_word(hero, "teacher")
        b.text(_label(hero), b.t - 1.0, b.t + 1.8, 0.0, -0.42, 130, "pop")
        b.wait(0.3)
        b.say_word(hero, "student")
        b.wait(0.5)
        b.scene_break()


FORMATS = {
    "letter_sound": (letter_sound, HERO_VARIANTS, 5.2),
    "guess_it": (guess_it, ROW_VARIANTS, 6.5),
    "count_it": (count_it, GRID_VARIANTS, 12.0),
    "which_starts": (which_starts, ROW_VARIANTS, 7.5),
    "odd_one_out": (odd_one_out, ROW_VARIANTS, 7.5),
    "colour_pop": (colour_pop, ["center", "low", "high"], 8.0),
    "say_it_loud": (say_it_loud, ["center", "low", "high"], 9.0),
    "mini_gag": (mini_gag, ["left", "right", "mixed"], 10.0),
}


def pick_formats(count: int, rng: random.Random, previous: str | None = None) -> list[str]:
    """Daily batch: never the same format twice in a row (also versus yesterday's last), at most 2 of one format."""
    chosen: list[str] = []
    for _ in range(count):
        options = [f for f in FORMATS if f != (chosen[-1] if chosen else previous) and chosen.count(f) < 2]
        chosen.append(rng.choice(options))
    return chosen


def build_timeline(format_id: str, seed: int, assets: list[Asset], library, durations, target: float | None = None, intro_style: str | None = None) -> Timeline:
    """Author one Short's timeline: format, layout, transition style, intro style and length all sampled from ``seed``."""
    rng = random.Random(seed)
    fn, layouts, _ = FORMATS[format_id]
    layout = rng.choice(layouts)
    target = target if target is not None else rng.uniform(18.0, 50.0)
    transition, intro = rng.choice(TRANSITIONS), rng.choice(INTRO_STYLES)
    intro = intro_style or intro
    start = rng.uniform(1.2, 1.7)  # the ABC intro occupies the opening
    for _ in range(4):
        b = Builder(format_id, layout, transition, intro, seed, assets, library, durations, target)
        b.t = start
        fn(b)
        tl = b.finish()
        tl.intro_len = start
        if 16.0 <= tl.duration <= 58.0:
            break
        target *= 0.75 if tl.duration > 58.0 else 1.3   # Shorts here must stay within 15-60 s
    return tl
