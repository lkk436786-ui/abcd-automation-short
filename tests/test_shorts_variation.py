import random
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from shorts_engine.catalog import Asset
from shorts_engine.gate import violations
from shorts_engine.meta import MetaContext, generate_metadata
from shorts_engine.meta.grammar import TITLE_PATTERNS
from shorts_engine.planner import plan_batch
from shorts_engine.schedule_gate import MIN_GAP_MINUTES, daily_times
from shorts_engine.thumbnail import frame_score

WORDS = {
    "a": ["apple", "ant"], "b": ["ball", "bus", "banana"], "c": ["cat", "car"], "d": ["dog", "dolphin"], "e": ["elephant"],
    "f": ["frog"], "g": ["giraffe", "grapes"], "h": ["horse"], "i": ["igloo"], "j": ["jeep"], "k": ["koala"], "l": ["lion", "lemon"],
    "m": ["monkey", "mango"], "o": ["orange"], "p": ["pineapple"], "r": ["rabbit", "rocket"], "s": ["ship", "strawberry"],
    "t": ["tiger", "train"], "z": ["zebra"],
}
BACKGROUNDS = [f"bg{i}.png" for i in range(30)]
MUSIC = [f"m{i}.mp3" for i in range(40)]


def make_assets():
    assets = []
    for letter, names in WORDS.items():
        for name in names:
            assets.append(Asset(letter, name, name.title(), None, None, None))  # type: ignore[arg-type]
    return assets


def plan(day, count=3, seed=None):
    return plan_batch(make_assets(), Path("none.json"), count=count, on_date=day, seed=seed, backgrounds=BACKGROUNDS, music=MUSIC)


def test_title_pattern_pool_is_large_enough():
    assert sum(len(v) for v in TITLE_PATTERNS.values()) >= 20


def test_metadata_is_unique_and_bounded():
    ctx = MetaContext("abc", ["Apple", "Ball", "Cat", "Dog", "Egg"], ["a", "b", "c", "d", "e"])
    seen = set()
    for seed in range(60):
        meta = generate_metadata(ctx, random.Random(seed))
        assert len(meta.title) <= 100
        assert "#Shorts" in meta.description
        assert 5 <= meta.description.count("#") <= 8
        assert "apple" in meta.tags and len(",".join(meta.tags)) <= 500
        seen.add(meta.description)
    assert len(seen) > 40


def test_avoided_titles_and_patterns_are_never_reused():
    ctx = MetaContext("quiz", ["cat", "dog", "pig"], ["c", "d", "p"])
    first = generate_metadata(ctx, random.Random(1))
    second = generate_metadata(ctx, random.Random(1), {first.title}, {first.pattern})
    assert second.pattern != first.pattern and second.title != first.title


def test_daily_batch_is_diverse_and_not_fixed_text():
    plans = plan(date(2026, 12, 1), count=3, seed=5)
    assert len({p.title for p in plans}) == 3
    assert len({p.theme for p in plans}) == 3
    assert len({p.variant["music"] for p in plans}) == 3
    for i, p in enumerate(plans):
        assert not violations(p, plans[:i] + plans[i + 1:], 3)
        assert 3 <= len(p.assets) <= 5
        assert "A for apple" not in p.title


def test_many_days_never_repeat_title_or_music_within_a_day(tmp_path):
    from shorts_engine.history import record
    history = tmp_path / "history.json"
    day = date(2026, 12, 1)
    titles = []
    for offset in range(100):
        batch = plan_batch(make_assets(), history, count=3, on_date=day + timedelta(days=offset), backgrounds=BACKGROUNDS, music=MUSIC)
        assert len({p.variant["music"] for p in batch}) == 3
        assert len({p.title_pattern for p in batch}) == 3
        for p in batch:
            record(history, {"signature": p.signature, "title": p.title})
        titles += [p.title for p in batch]
    assert len(set(titles)) == len(titles)


def test_plan_round_trip_keeps_variant():
    from shorts_engine.planner import ShortPlan
    original = plan(date(2026, 12, 2))[0]
    restored = ShortPlan.from_row(original.to_row(), {a.key: a for a in make_assets()})
    assert restored.title == original.title and restored.variant == original.variant and restored.tags == original.tags


def test_old_saved_batch_gets_fresh_metadata():
    from shorts_engine.planner import ShortPlan
    assets = make_assets()
    row = {"signature": "abc|apple,ball,cat|style-1", "theme": "abc", "style_index": 1, "asset_keys": ["apple", "ball", "cat"]}
    restored = ShortPlan.from_row(row, {a.key: a for a in assets})
    assert restored.title and restored.tags and "A for apple" not in restored.title


def test_upload_times_are_jittered_and_spaced():
    seen = set()
    for offset in range(60):
        times = daily_times(date(2026, 12, 1) + timedelta(days=offset), 3)
        assert len(times) == 3 and all(b - a >= MIN_GAP_MINUTES for a, b in zip(times, times[1:]))
        assert all(5 * 60 <= t < 24 * 60 for t in times)
        seen.add(tuple(times))
    assert len(seen) > 50


def test_gate_flags_similar_shorts():
    a, b = plan(date(2026, 12, 3), count=3)[:2]
    clone = type(a)(a.signature + "x", a.theme, "t", "d", a.assets, 0, [], dict(a.variant), a.title_pattern)
    reasons = violations(clone, [a], 3)
    assert "same music track" in reasons and "title pattern reused" in reasons
    assert not violations(b, [a], 3)


def test_frame_score_prefers_detail_over_flat():
    flat = Image.new("RGB", (64, 64), (120, 120, 120))
    busy = Image.new("RGB", (64, 64), (0, 0, 0))
    for x in range(0, 64, 8):
        for y in range(64):
            busy.putpixel((x, y), (255, 255, 255))
    assert frame_score(busy) > frame_score(flat)
