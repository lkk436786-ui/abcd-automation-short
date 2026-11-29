from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
import colorsys
import hashlib
import random
from typing import Any

from .catalog import Asset
from .gate import violations
from .history import read_json
from .meta import MetaContext, generate_metadata


THEME_POOLS = {
    "vehicles": {"bus", "car", "firetruck", "helicopter", "jeep", "motorcycle", "rocket", "scooter", "ship", "train", "van", "yellowbus"},
    "fruits": {"apple", "banana", "grapes", "lemon", "mango", "orange", "pineapple", "strawberry", "tomato", "watermelon"},
    "animals": {"cat", "dog", "dolphin", "elephant", "frog", "giraffe", "goat", "horse", "kangaroo", "koala", "lion", "monkey", "rabbit", "tiger", "turtle", "whale", "zebra"},
}
THEMES = ["quiz", "abc", "count", "vehicles", "animals", "colors"]
DEFAULT_BATCH = 3
MIN_SCENES, MAX_SCENES = 3, 5
HISTORY_TITLES = 500


@dataclass
class ShortPlan:
    signature: str
    theme: str
    title: str
    description: str
    assets: list[Asset]
    style_index: int
    tags: list[str] = field(default_factory=list)
    variant: dict[str, Any] = field(default_factory=dict)
    title_pattern: str = ""

    def manifest(self) -> dict:
        data = asdict(self)
        data["assets"] = [asset.name for asset in self.assets]
        return data

    def to_row(self) -> dict:
        return {
            "signature": self.signature, "theme": self.theme, "title": self.title, "description": self.description,
            "style_index": self.style_index, "asset_keys": [a.key for a in self.assets], "tags": self.tags,
            "variant": self.variant, "title_pattern": self.title_pattern,
        }

    @classmethod
    def from_row(cls, row: dict, asset_by_key: dict[str, Asset]) -> "ShortPlan":
        assets = [asset_by_key[key] for key in row["asset_keys"]]
        plan = cls(row["signature"], row["theme"], row.get("title", ""), row.get("description", ""), assets, int(row["style_index"]),
                   list(row.get("tags", [])), dict(row.get("variant", {})), row.get("title_pattern", ""))
        if not plan.tags or not plan.title:
            # Batch saved before per-Short metadata existed: never reuse the old fixed text.
            seed = int(hashlib.sha256(plan.signature.encode()).hexdigest()[:12], 16)
            meta = generate_metadata(_context(plan.theme, assets), random.Random(seed))
            plan.title, plan.description, plan.tags, plan.title_pattern = meta.title, meta.description, meta.tags, meta.pattern
        return plan


def _context(theme: str, assets: list[Asset]) -> MetaContext:
    return MetaContext(theme, [a.name for a in assets], [a.letter for a in assets])


def _pool(assets: list[Asset], names: set[str] | None = None) -> list[Asset]:
    if not names:
        return list(assets)
    selected = [asset for asset in assets if asset.key in names]
    return selected or list(assets)


def _accent(rng: random.Random) -> tuple[str, int]:
    hue = rng.random()
    r, g, b = colorsys.hsv_to_rgb(hue, rng.uniform(0.55, 0.9), rng.uniform(0.75, 0.95))
    return f"{round(r * 255):02X}{round(g * 255):02X}{round(b * 255):02X}", int(hue * 6)


def _variant(rng: random.Random, scenes: int, backgrounds: list[str], music: list[str], avoid_music: set[str]) -> dict[str, Any]:
    scene_rows = []
    families = []
    for _ in range(scenes):
        color, family = _accent(rng)
        families.append(family)
        scene_rows.append({
            "accent": color, "anim": rng.randrange(4), "amp": round(rng.uniform(0.7, 1.4), 2), "period": round(rng.uniform(0.8, 1.3), 2),
            "hold": round(rng.uniform(0.0, 1.8), 2), "font": rng.randrange(720, 960, 20), "letter_y": rng.randrange(60, 170, 10),
        })
    free_music = [m for m in music if m not in avoid_music] or music
    return {
        "bgs": rng.sample(backgrounds, min(scenes, len(backgrounds))) if backgrounds else [],
        "music": rng.choice(free_music) if free_music else "",
        "echo": [rng.randrange(40, 82, 2), round(rng.uniform(0.30, 0.46), 2), round(rng.uniform(1.2, 1.32), 2)],
        "music_vol": round(rng.uniform(0.16, 0.26), 2),
        "scenes": scene_rows,
        "palette_family": families[0],
    }


def _choose_assets(theme: str, assets: list[Asset], rng: random.Random, scenes: int) -> list[Asset]:
    if theme == "abc":
        letters = sorted({a.letter for a in assets if a.letter})
        picked = rng.sample(letters, min(scenes, len(letters)))
        return [rng.choice([a for a in assets if a.letter == letter]) for letter in picked]
    names = {"count": THEME_POOLS["fruits"], "vehicles": THEME_POOLS["vehicles"], "animals": THEME_POOLS["animals"]}.get(theme)
    pool = _pool(assets, names)
    return rng.sample(pool, min(scenes, len(pool)))


def _history(path) -> tuple[set[str], list[str], set[tuple[str, ...]]]:
    rows = read_json(path, {"shorts": []}).get("shorts", [])
    titles = [str(r["title"]) for r in rows if r.get("title")][-HISTORY_TITLES:]
    sets = set()
    for row in rows:
        parts = str(row.get("signature", "")).split("|")
        if len(parts) > 1:
            sets.add(tuple(parts[1].split(",")))
    return {str(r.get("signature")) for r in rows}, titles, sets


def plan_batch(assets: list[Asset], history_path, count: int = DEFAULT_BATCH, on_date: date | None = None, seed: int | None = None,
               backgrounds: list[str] | None = None, music: list[str] | None = None) -> list[ShortPlan]:
    if not assets:
        raise RuntimeError("No usable PNG assets were found in assets/real_png")
    known, titles, asset_sets = _history(history_path)
    used_titles = set(titles)
    day = on_date or date.today()
    seed_value = seed if seed is not None else int(hashlib.sha256(day.isoformat().encode()).hexdigest()[:12], 16)
    rng = random.Random(seed_value)
    result: list[ShortPlan] = []
    for index in range(count):
        made = None
        for _ in range(400):
            unused = [t for t in THEMES if all(p.theme != t for p in result)]
            theme = rng.choice(unused or THEMES)
            scenes = rng.randint(MIN_SCENES, MAX_SCENES)
            chosen = _choose_assets(theme, assets, rng, scenes)
            keys = tuple(a.key for a in chosen)
            if len(chosen) < MIN_SCENES or keys in asset_sets or any(keys == tuple(a.key for a in p.assets) for p in result):
                continue
            variant = _variant(rng, len(chosen), backgrounds or [], music or [], {p.variant.get("music", "") for p in result})
            try:
                meta = generate_metadata(_context(theme, chosen), rng, used_titles | {p.title for p in result}, {p.title_pattern for p in result})
            except ValueError:
                continue
            digest = hashlib.sha1(repr((variant, meta.title)).encode()).hexdigest()[:10]
            signature = f"{theme}|{','.join(keys)}|v-{digest}"
            candidate = ShortPlan(signature, theme, meta.title, meta.description, chosen, rng.randrange(4), meta.tags, variant, meta.pattern)
            if signature in known or violations(candidate, result, count):
                continue
            made = candidate
            break
        if made is None:
            raise RuntimeError("Could not find a non-repeating, diverse Shorts plan after 400 attempts")
        result.append(made)
    return result
