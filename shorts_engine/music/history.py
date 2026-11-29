"""Compact JSONL registry of past tracks so the next one can be chosen to differ (maximin)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .genome import MusicGenome, genome_vector

KEEP = 500


def load_vectors(path: Path, limit: int = KEEP) -> list[np.ndarray]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [np.array(row["vec"], dtype=np.float32) for row in rows[-limit:]]


def append(path: Path, genome: MusicGenome) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"seed": genome.seed, "bpm": genome.bpm, "root": genome.root, "prog": genome.progression, "timbres": genome.timbres(),
           "vec": [round(float(x), 3) for x in genome_vector(genome)]}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) > KEEP * 2:
        path.write_text("\n".join(lines[-KEEP:]) + "\n", encoding="utf-8")
