from pathlib import Path
import random

import pytest

from shorts_engine.catalog import Asset
from shorts_engine.formats.base import MIN_TEXT_PX, SAFE_X_MAX, SAFE_Y_MIN
from shorts_engine.formats.library import FORMATS, INTRO_STYLES, TRANSITIONS, build_timeline, pick_formats
from shorts_engine.g3d.overlay import MAX_TEXT_W, contrast_ratio, readable_colours, text_ndc_size
from shorts_engine.music import KINDS
from shorts_engine.voice import scan_voice_library

WORDS = ["apple", "banana", "grapes", "lemon", "mango", "bus", "car", "jeep", "train", "van", "cat", "dog", "lion", "tiger", "zebra",
         "egg", "fish", "goat", "hat", "ice", "jam", "kite", "moon", "nest", "owl", "pig", "queen", "rose", "sun", "umbrella"]


def assets() -> list[Asset]:
    out = []
    for word in WORDS:
        take = (Path(f"{word}1.mp3"), Path(f"{word}2.mp3"))
        out.append(Asset(word[0], word, word.title(), Path(f"{word}.png"), take[0], take[0], take, take))
    return out


LIB = scan_voice_library(Path("."))


def timeline(fmt, seed, target=None):
    return build_timeline(fmt, seed, assets(), LIB, lambda p: 1.4, target)


@pytest.mark.parametrize("fmt", list(FORMATS))
def test_format_is_valid_over_many_seeds(fmt):
    for seed in range(40):
        tl = timeline(fmt, seed)
        assert 16.0 <= tl.duration <= 58.5, (fmt, seed, tl.duration)
        assert tl.participation, "every format needs a participation beat"
        assert all(1.0 <= end - start <= 2.6 for start, end in tl.participation)
        assert all(a.t0 < a.t1 for a in tl.actors) and tl.actors
        assert all(kind in KINDS for _, kind in tl.sfx)
        assert tl.format_id == fmt and tl.words


@pytest.mark.parametrize("fmt", list(FORMATS))
def test_text_stays_in_safe_zone_and_is_big_enough(fmt):
    for seed in range(15):
        for ov in timeline(fmt, seed).overlays:
            assert ov.px >= MIN_TEXT_PX and ov.x <= SAFE_X_MAX and ov.y >= SAFE_Y_MIN


@pytest.mark.parametrize("fmt", list(FORMATS))
def test_nothing_lingers_into_the_next_scene(fmt):
    for seed in range(15):
        tl = timeline(fmt, seed)
        cuts = sorted(c.time for c in tl.transitions)
        for actor in tl.actors:
            nxt = next((c for c in cuts if c >= actor.t0), None)
            assert nxt is None or actor.t1 <= nxt + 0.05, (fmt, seed, actor.mesh)


@pytest.mark.parametrize("fmt", list(FORMATS))
def test_voice_never_overlaps(fmt):
    for seed in range(15):
        voice = sorted(timeline(fmt, seed).voice, key=lambda e: e.time)
        for a, b in zip(voice, voice[1:]):
            assert b.time >= a.time + 1.4 - 0.01, (fmt, seed)


@pytest.mark.parametrize("fmt", list(FORMATS))
def test_no_fast_flashing(fmt):
    """A cover transition is about 0.6 s long; keeping cuts 1 s apart means well under 3 flashes per second."""
    for seed in range(15):
        times = sorted(c.time for c in timeline(fmt, seed).transitions)
        assert all(b - a >= 1.0 for a, b in zip(times, times[1:]))


def test_enough_layouts_and_transition_styles():
    assert len(FORMATS) == 8
    assert all(len(layouts) >= 3 for _, layouts, _ in FORMATS.values())
    assert len(set(TRANSITIONS)) >= 3 and len(INTRO_STYLES) >= 3


def test_same_format_still_varies_between_seeds():
    layouts = {timeline("letter_sound", s).layout for s in range(30)}
    transitions = {timeline("guess_it", s).transition_style for s in range(40)}
    words = {tuple(timeline("count_it", s).words) for s in range(30)}
    assert len(layouts) == 3 and len(transitions) >= 4 and len(words) > 15


def test_timeline_is_deterministic():
    a, b = timeline("which_starts", 7), timeline("which_starts", 7)
    assert [(x.mesh, round(x.t0, 3)) for x in a.actors] == [(x.mesh, round(x.t0, 3)) for x in b.actors]
    assert a.words == b.words


def test_format_picker_rules_over_many_days():
    rng = random.Random(1)
    previous = None
    for _ in range(1000):
        day = pick_formats(3, rng, previous)
        assert all(a != b for a, b in zip(day, day[1:])) and day[0] != previous
        assert all(day.count(f) <= 2 for f in day)
        previous = day[-1]


def test_missing_carrier_phrases_are_logged_not_invented():
    tl = timeline("guess_it", 3)
    assert not any(str(e.clip_id).startswith("phrase:") for e in tl.voice)
    assert any("not recorded" in note for note in tl.skipped)


def test_text_colours_always_have_enough_contrast():
    rng = random.Random(2)
    for _ in range(300):
        background = (rng.random(), rng.random(), rng.random())
        fill, outline = readable_colours(background)
        assert contrast_ratio(fill, outline) >= 4.5


def test_overlay_width_fits_next_to_the_ui_strip():
    width, _ = text_ndc_size(MAX_TEXT_W, 100)
    assert width / 2 + (-0.13) <= SAFE_X_MAX
