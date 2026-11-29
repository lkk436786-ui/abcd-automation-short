import shutil

import numpy as np
import pytest

from shorts_engine.creative import Sampler
from shorts_engine.music import (
    KINDS,
    compose,
    distance,
    duck_gain,
    genome_vector,
    make_sfx,
    mix,
    pick_genome,
    sample_genome,
)
from shorts_engine.music.genome import PROGRESSIONS
from shorts_engine.music.history import append, load_vectors
from shorts_engine.music.mix import (
    measure_loudness,
    normalize_loudness,
    rms_db,
    write_wav,
)
from shorts_engine.music.sequencer import euclid
from shorts_engine.music.synth import SR, pluck

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def test_genome_ranges_and_variety():
    genomes = [sample_genome(seed) for seed in range(300)]
    assert all(96 <= g.bpm <= 132 and 0 <= g.root <= 11 for g in genomes)
    assert all(2 <= len(g.timbres()) <= 3 for g in genomes)
    assert len(PROGRESSIONS) >= 15
    assert len({g.progression for g in genomes}) >= 15
    assert len({g.root for g in genomes}) == 12
    assert len({tuple(g.timbres()) for g in genomes}) > 20


def test_genome_is_deterministic():
    assert sample_genome(5).to_json() == sample_genome(5).to_json()
    assert sample_genome(5).to_json() != sample_genome(6).to_json()


def test_euclid_hit_counts():
    for hits in range(1, 16):
        assert sum(euclid(hits, 16)) == hits


def test_pluck_is_stable():
    for freq in (110, 440, 880):
        wave = pluck(freq, 0.6, 0.5)
        assert np.isfinite(wave).all() and np.max(np.abs(wave)) <= 1.5


def test_track_is_clean_and_beat_aligned():
    g = sample_genome(3)
    track = compose(g, 8.0, key_moment=5.0)
    assert len(track.audio) == 8 * SR
    assert np.isfinite(track.audio).all()
    assert 0.5 < np.max(np.abs(track.audio)) <= 0.95
    assert rms_db(track.audio) > -40
    spb = 60.0 / g.bpm
    assert track.beats[:3] == pytest.approx([0.0, spb, 2 * spb], abs=1e-3)
    assert len(track.downbeats) >= 2 and track.melody_hits


def test_different_seeds_sound_different():
    a, b = compose(sample_genome(1), 4.0), compose(sample_genome(2), 4.0)
    assert not np.allclose(a.audio, b.audio)


def test_distance_and_maximin():
    vecs = [genome_vector(sample_genome(i)) for i in range(6)]
    assert distance(vecs[0], vecs[0]) == 0 and distance(vecs[0], vecs[1]) == pytest.approx(distance(vecs[1], vecs[0]))
    history = vecs[:5]
    chosen = genome_vector(pick_genome(history, seed=7))
    random_pick = genome_vector(sample_genome(7000))
    near = lambda v: min(distance(v, h) for h in history)
    assert near(chosen) >= near(random_pick) or near(chosen) > 3.5


def test_history_keeps_vectors(tmp_path):
    path = tmp_path / "music.jsonl"
    for seed in range(3):
        append(path, sample_genome(seed))
    loaded = load_vectors(path)
    assert len(loaded) == 3
    assert np.allclose(loaded[0], genome_vector(sample_genome(0)), atol=1e-3)


@pytest.mark.parametrize("kind", KINDS)
def test_every_sfx_is_audible_and_bounded(kind):
    sound = make_sfx(kind, Sampler(1))
    assert len(sound) > 0 and np.isfinite(sound).all()
    assert 0.05 < np.max(np.abs(sound)) <= 1.5


def test_sfx_parameters_vary_with_seed():
    assert not np.allclose(make_sfx("pop", Sampler(1))[:2000], make_sfx("pop", Sampler(2))[:2000])


def _voice():
    t = np.arange(SR * 4) / SR
    voice = np.zeros_like(t, dtype=np.float32)
    voice[SR: 2 * SR] = (0.5 * np.sin(2 * np.pi * 220 * t[SR: 2 * SR])).astype(np.float32)
    return voice


def test_music_ducks_under_voice_and_recovers():
    gain = duck_gain(_voice(), depth_db=12)
    assert gain[int(1.5 * SR)] < 0.4          # ducked while speaking
    assert gain[int(3.8 * SR)] > 0.9          # recovered afterwards
    assert gain[int(0.2 * SR)] > 0.95         # untouched before the voice


def test_music_never_louder_than_voice():
    voice = _voice()
    music = compose(sample_genome(4), 4.0).audio
    mixed = mix(voice, music)
    speaking = slice(int(1.1 * SR), int(1.9 * SR))
    music_part = mixed[speaking] - voice[speaking]
    assert rms_db(music_part) < rms_db(voice[speaking]) - 6


@needs_ffmpeg
def test_loudness_target_and_true_peak(tmp_path):
    raw, final = tmp_path / "raw.wav", tmp_path / "final.wav"
    write_wav(raw, compose(sample_genome(9), 12.0).audio * 0.3)
    result = normalize_loudness(raw, final)
    assert abs(result["lufs"] - (-14.0)) <= 1.0
    assert result["true_peak"] <= -1.0
    assert measure_loudness(final)["true_peak"] <= -1.0
