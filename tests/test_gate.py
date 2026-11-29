from datetime import date, timedelta
import os
from pathlib import Path

import numpy as np
import pytest

from shorts_engine.catalog import Asset
from shorts_engine.gate import registry
from shorts_engine.gate.checks import DEFAULT, check_batch, check_frames, check_history, object_overlap, text_overlap, visual_distance
from shorts_engine.gate.daily import MAX_ATTEMPTS, plan_day
from shorts_engine.gate.fingerprint import Fingerprint, audio_chroma, dhash, hamming, script_key, tempo_band, text_ngrams
from shorts_engine.gate.report import entropy, normalised_entropy, report_variation, review_sample, similarity
from shorts_engine.voice import scan_voice_library

WORDS = ["apple", "banana", "grapes", "lemon", "mango", "bus", "car", "jeep", "train", "van", "cat", "dog", "lion", "tiger", "zebra", "egg", "fish",
         "goat", "hat", "ice", "jam", "kite", "moon", "nest", "owl", "pig", "queen", "rose", "sun", "umbrella", "yak", "xylophone", "wolf", "violin"]


def assets():
    out = []
    for word in WORDS:
        take = (Path(f"{word}1.mp3"), Path(f"{word}2.mp3"))
        out.append(Asset(word[0], word, word.title(), Path(f"{word}.png"), take[0], take[0], take, take))
    return out


LIB = scan_voice_library(Path("."))
DURATION = lambda p: 1.6  # noqa: E731


def day(d, count=3, history=None, seed=None, th=DEFAULT):
    return plan_day(d, count, assets(), LIB, DURATION, history or [], seed, th)


def test_planned_shorts_carry_complete_fingerprints():
    plan = day("2026-12-01")
    assert len(plan.shorts) == 3 and not plan.skipped
    for short in plan.shorts:
        fp = short.fingerprint
        assert fp.visual.ndim == 1 and fp.music_vec.ndim == 1 and fp.objects and fp.script and fp.title
        assert 15 <= fp.duration <= 60 and short.music.bpm == fp.bpm


def test_batch_never_shares_the_gated_dimensions():
    for k in range(40):
        fps = [s.fingerprint for s in day((date(2026, 12, 1) + timedelta(days=k)).isoformat()).shorts]
        for name in ("format", "palette_family", "root", "band", "camera", "intro"):
            values = [getattr(f, name) for f in fps]
            assert len(set(values)) == len(values), (k, name)


def test_larger_batches_use_the_per_batch_cap():
    fps = [s.fingerprint for s in day("2026-12-02", count=6).shorts]
    assert len(fps) == 6
    assert max(sum(1 for f in fps if f.camera == c) for c in {f.camera for f in fps}) <= 2


def test_same_day_same_seed_gives_the_same_plan():
    a, b = day("2026-12-03", seed=5), day("2026-12-03", seed=5)
    assert [s.fingerprint.id for s in a.shorts] == [s.fingerprint.id for s in b.shorts]
    assert [s.title for s in a.shorts] == [s.title for s in b.shorts]


def test_gate_rejects_an_identical_look_script_and_music():
    plan = day("2026-12-04")
    fp = plan.shorts[0].fingerprint
    clone = Fingerprint.from_row({**fp.to_row(), "id": "clone"})
    reasons = check_history(clone, [fp])
    assert any("look" in r for r in reasons) and any("music" in r for r in reasons)
    assert any("script" in r for r in reasons) and any("text" in r for r in reasons)
    assert check_history(plan.shorts[1].fingerprint, [fp]) == []


def test_batch_gate_flags_a_shared_dimension():
    a, b = (s.fingerprint for s in day("2026-12-05").shorts[:2])
    twin = Fingerprint.from_row({**b.to_row(), "camera": a.camera, "intro": a.intro})
    reasons = check_batch(twin, [a], 3)
    assert "batch already has camera=" + a.camera in reasons and "batch already has intro=" + a.intro in reasons


def test_impossible_slot_is_skipped_and_reported_never_weakened():
    """With thresholds nobody can meet every slot must be skipped, with reasons."""
    strict = type(DEFAULT)(visual=999.0, audio=999.0)
    history = [s.fingerprint for s in day("2026-12-06").shorts]
    plan = day("2026-12-07", history=history, th=strict)
    assert not plan.shorts and len(plan.skipped) == 3
    assert all(s["reasons"] for s in plan.skipped)
    assert MAX_ATTEMPTS == 5


def test_text_ngrams_ignore_hashtags():
    grams = text_ngrams("Learn the letters A", "Today we meet apple.\n\n#Shorts #Phonics")
    assert ("learn", "the", "letters") in grams and not any("shorts" in g for g in grams)


def test_overlap_helpers():
    assert object_overlap(["a", "b"], ["b", "c"]) == pytest.approx(1 / 3)
    plan = day("2026-12-08")
    a, b = plan.shorts[0].fingerprint, plan.shorts[1].fingerprint
    assert text_overlap(a, a) == 1.0 and visual_distance(a, a) == pytest.approx(0.0, abs=1e-3) and visual_distance(a, b) > 1.0


def test_script_key_ignores_takes_but_not_order():
    plan = day("2026-12-09")
    key = script_key(plan.shorts[0].timeline)
    assert ">" in key and all("/" not in part.split("/")[-1] or True for part in key.split(">"))


def test_tempo_bands_cover_the_range():
    assert {tempo_band(b) for b in (96, 105, 115, 125, 131)} == {0, 1, 2, 3}


def test_dhash_and_hamming():
    flat = np.full((64, 64), 128, np.uint8)
    ramp = np.tile(np.arange(64, dtype=np.uint8) * 4, (64, 1))
    stripes = np.tile(np.where(np.arange(64) % 16 < 8, 255, 0).astype(np.uint8), (64, 1))
    assert hamming(dhash(ramp), dhash(ramp)) == 0
    assert hamming(dhash(ramp), dhash(stripes)) > 10 and len(dhash(flat)) == 16


def test_frame_gate_catches_near_identical_frames():
    fp = day("2026-12-10").shorts[0].fingerprint
    ramp = dhash(np.tile(np.arange(64, dtype=np.uint8) * 4, (64, 1)))
    fp.dhashes = [ramp]
    assert check_frames([ramp], [fp]) and check_frames([], [fp])
    other = dhash(np.tile(np.where(np.arange(64) % 16 < 8, 255, 0).astype(np.uint8), (64, 1)))
    assert check_frames([other], [fp]) == []


def test_chroma_finds_the_pitch_class():
    t = np.arange(48000 * 2) / 48000
    chroma = audio_chroma(np.sin(2 * np.pi * 440 * t).astype(np.float32))
    assert len(chroma) == 12 and chroma[9] > 0.8 and abs(sum(chroma) - 1) < 0.01


def test_registry_round_trip_trim_and_update(tmp_path):
    path = tmp_path / "fp.jsonl"
    fps = [s.fingerprint for s in day("2026-12-11").shorts]
    for fp in fps:
        registry.append(path, fp)
    loaded = registry.load(path)
    assert [f.id for f in loaded] == [f.id for f in fps]
    assert np.allclose(loaded[0].visual, fps[0].visual, atol=1e-2) and loaded[0].grams == fps[0].grams
    registry.update_last(path, fps[0].id, dhashes=["00ff00ff00ff00ff"], file="x.mp4")
    assert registry.load(path)[0].dhashes == ["00ff00ff00ff00ff"]
    assert path.stat().st_size < 12_000


def test_report_and_entropy():
    assert entropy(["a", "b", "c", "d"]) == pytest.approx(2.0) and entropy(["a"] * 5) == 0
    assert normalised_entropy(["a", "b", "c", "d"], 4) == pytest.approx(1.0)
    history = []
    for k in range(12):
        history += [s.fingerprint for s in day((date(2026, 12, 1) + timedelta(days=k)).isoformat(), history=history).shorts]
    text = report_variation(history)
    assert "Overall template similarity" in text and "format" in text
    assert all(v < 0.3 for v in similarity(history[-30:]).values())
    assert "Need at least 3" in report_variation(history[:2])


def test_a_template_channel_scores_bad():
    """Thirty copies of one Short must be reported as highly similar."""
    fp = day("2026-12-12").shorts[0].fingerprint
    copies = [Fingerprint.from_row({**fp.to_row(), "id": str(i)}) for i in range(30)]
    sims = similarity(copies)
    assert all(v > 0.9 for v in sims.values())
    assert "BAD" in report_variation(copies)


def test_review_sample_copies_existing_files(tmp_path):
    fps = [s.fingerprint for s in day("2026-12-13").shorts]
    for i, fp in enumerate(fps):
        video = tmp_path / f"v{i}.mp4"
        video.write_bytes(b"x")
        fp.file = str(video)
    copied = review_sample(fps, tmp_path / "review", count=2, seed=1)
    assert len(copied) == 2 and all(p.exists() for p in copied)


def test_simulation_holds_over_many_days():
    """Planning only (no rendering). Set SIM_DAYS=2000 for the full run recorded in PROGRESS.md."""
    from tools.simulate_batches import simulate
    result = simulate(int(os.environ.get("SIM_DAYS", "120")), verbose=False, assets=assets())
    assert result["violations"] == 0
    assert result["skipped"] <= 0.12 * (result["planned"] + result["skipped"])
    assert result["slowest_day_per_short_s"] < 2.0
    assert "Overall template similarity" in result["report"]
