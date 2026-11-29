"""Write 10 procedural sample tracks to .work/music_samples/ and print a distance table.

Also writes demo_mix.wav: a real teacher clip over a track with sound effects and ducking.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from shorts_engine.creative import Sampler
from shorts_engine.music import (
    compose,
    distance,
    genome_vector,
    mix,
    normalize_loudness,
    pick_genome,
    render_sfx,
)
from shorts_engine.music.mix import measure_loudness, read_audio, write_wav

COUNT = 10
LENGTH = 20.0


def main() -> None:
    out = ROOT / ".work" / "music_samples"
    out.mkdir(parents=True, exist_ok=True)
    history: list[np.ndarray] = []
    vectors, names = [], []
    for i in range(COUNT):
        genome = pick_genome(history, seed=100 + i)
        start = time.time()
        track = compose(genome, LENGTH, key_moment=LENGTH - 4)
        raw = out / f"raw_{i + 1:02d}.wav"
        final = out / f"track_{i + 1:02d}.wav"
        write_wav(raw, track.audio)
        measured = normalize_loudness(raw, final)
        raw.unlink()
        vec = genome_vector(genome)
        history.append(vec)
        vectors.append(vec)
        names.append(f"{i + 1:02d}")
        print(f"track_{i + 1:02d}: {genome.bpm:>5.1f} bpm root={genome.root:>2} {genome.progression:<22} {'+'.join(genome.timbres()):<28} "
              f"{measured['lufs']:.1f} LUFS tp {measured['true_peak']:.1f} dB  ({time.time() - start:.1f}s)")
    print("\npairwise distances (higher = more different)")
    print("     " + " ".join(f"{n:>5}" for n in names))
    for i, row in enumerate(vectors):
        print(f"{names[i]}   " + " ".join(f"{distance(row, other):5.2f}" for other in vectors))
    clips = sorted((ROOT / "assets" / "voices" / "teacher" / "A").glob("*.mp3"))
    if clips:
        voice = np.concatenate([np.zeros(int(0.5 * 48000), dtype=np.float32), read_audio(clips[0]), np.zeros(int(1.0 * 48000), dtype=np.float32), read_audio(clips[0])])
        length = len(voice) / 48000 + 1.5
        voice = np.pad(voice, (0, int(1.5 * 48000)))
        track = compose(pick_genome(history, seed=999), length, key_moment=length - 2)
        sfx = render_sfx([(0.0, "pop"), (length - 2.0, "chime"), (length - 3.6, "whoosh")], Sampler(5), length)
        mixed = mix(voice, track.audio, sfx)
        raw = out / "raw_demo.wav"
        write_wav(raw, mixed)
        print("\ndemo_mix.wav:", normalize_loudness(raw, out / "demo_mix.wav"))
        raw.unlink()
        print("sample loudness check:", measure_loudness(out / "track_01.wav"))


if __name__ == "__main__":
    main()
