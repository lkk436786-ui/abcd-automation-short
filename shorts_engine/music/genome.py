"""Music genome: every creative choice of a track, sampled from a seed, plus distance between tracks."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from ..creative import P, Sampler

MAJOR = [0, 2, 4, 5, 7, 9, 11]
PENTATONIC = [0, 2, 4, 7, 9]
# Progressions as 0-based diatonic scale degrees (0 = I, 3 = IV, 4 = V, 5 = vi ...).
PROGRESSIONS: dict[str, list[int]] = {
    "I-V-vi-IV": [0, 4, 5, 3], "I-IV-V-I": [0, 3, 4, 0], "I-vi-IV-V": [0, 5, 3, 4], "vi-IV-I-V": [5, 3, 0, 4],
    "I-IV-I-V": [0, 3, 0, 4], "I-V-IV-V": [0, 4, 3, 4], "I-iii-IV-V": [0, 2, 3, 4], "I-ii-V-I": [0, 1, 4, 0],
    "I-vi-ii-V": [0, 5, 1, 4], "IV-I-V-vi": [3, 0, 4, 5], "I-IV-vi-V": [0, 3, 5, 4], "I-V-vi-iii-IV-I-IV-V": [0, 4, 5, 2, 3, 0, 3, 4],
    "I-I-IV-V": [0, 0, 3, 4], "vi-V-IV-V": [5, 4, 3, 4], "I-IV-V-IV": [0, 3, 4, 3], "ii-V-I-I": [1, 4, 0, 0],
    "I-iii-vi-IV": [0, 2, 5, 3], "IV-V-iii-vi": [3, 4, 2, 5], "I-V-I-IV": [0, 4, 0, 3],
}
LEADS = ["fm_bell", "marimba", "pluck", "chip"]
HARMONIES = ["marimba", "pluck", "chip", "pad"]
BASSES = ["bass_sine", "bass_square"]
KICKS = ["kick_soft", "kick_punch"]
BACKBEATS = ["snare", "clap"]
SHAKERS = ["shaker", "tambourine"]


@dataclass
class MusicGenome:
    seed: int
    bpm: float
    root: int
    progression: str
    scale: str
    swing: float
    humanize: float
    kick_hits: int
    hat_hits: int
    backbeat: str
    kick: str
    shaker: str
    lead: str
    harmony: str
    bass: str
    use_harmony: bool
    use_bass: bool
    motif: list[int]
    motif_rhythm: list[int]
    key_lift: bool
    riser: bool
    params: dict[str, float] = field(default_factory=dict)

    def timbres(self) -> list[str]:
        out = [self.lead]
        if self.use_harmony:
            out.append(self.harmony)
        if self.use_bass:
            out.append(self.bass)
        return out

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def sample_genome(seed: int) -> MusicGenome:
    s = Sampler(seed)
    use_harmony = bool(s.get(P("use_harmony", choices=[True, True, False])))
    use_bass = bool(s.get(P("use_bass", choices=[True, True, False])))
    if not (use_harmony or use_bass):
        use_bass = True  # every track has at least two timbres
    length = int(s.get(P("motif_len", 4, 7, integer=True)))
    motif = [int(s.get(P(f"motif_step_{i}", -2, 2, integer=True))) for i in range(length)]
    rhythm = sorted({int(s.get(P(f"motif_slot_{i}", 0, 7, integer=True))) for i in range(length + 2)})
    return MusicGenome(
        seed=seed,
        bpm=round(float(s.get(P("bpm", 96, 132))), 1),
        root=int(s.get(P("root", 0, 11, integer=True))),
        progression=str(s.get(P("progression", choices=list(PROGRESSIONS)))),
        scale=str(s.get(P("scale", choices=["major", "pentatonic"]))),
        swing=round(float(s.get(P("swing", 0.0, 0.22))), 3),
        humanize=round(float(s.get(P("humanize", 0.002, 0.012))), 4),
        kick_hits=int(s.get(P("kick_hits", 3, 6, integer=True))),
        hat_hits=int(s.get(P("hat_hits", 6, 14, integer=True))),
        backbeat=str(s.get(P("backbeat", choices=BACKBEATS))),
        kick=str(s.get(P("kick", choices=KICKS))),
        shaker=str(s.get(P("shaker", choices=SHAKERS))),
        lead=str(s.get(P("lead", choices=LEADS))),
        harmony=str(s.get(P("harmony", choices=HARMONIES))),
        bass=str(s.get(P("bass", choices=BASSES))),
        use_harmony=use_harmony,
        use_bass=use_bass,
        motif=motif,
        motif_rhythm=rhythm,
        key_lift=bool(s.get(P("key_lift", choices=[True, False]))),
        riser=bool(s.get(P("riser", choices=[True, False]))),
        params={
            "fm_ratio": round(float(s.get(P("fm_ratio", 2.0, 5.0))), 2),
            "fm_index": round(float(s.get(P("fm_index", 1.0, 4.0))), 2),
            "decay": round(float(s.get(P("decay", 0.25, 0.7))), 2),
            "duty": round(float(s.get(P("duty", 0.15, 0.4))), 2),
            "detune": round(float(s.get(P("detune", 0.002, 0.01))), 4),
            "melody_octave": float(s.get(P("melody_octave", 0, 1, integer=True))),
        },
    )


def genome_vector(g: MusicGenome) -> np.ndarray:
    """Fixed-length feature vector; distance between two vectors is how different two tracks sound."""
    degrees = PROGRESSIONS[g.progression]
    hist = np.zeros(7)
    for d in degrees:
        hist[d] += 1.0 / len(degrees)
    angle = 2 * math.pi * g.root / 12
    timbre = np.zeros(len(LEADS) + len(HARMONIES) + len(BASSES))
    timbre[LEADS.index(g.lead)] = 1
    if g.use_harmony:
        timbre[len(LEADS) + HARMONIES.index(g.harmony)] = 1
    if g.use_bass:
        timbre[len(LEADS) + len(HARMONIES) + BASSES.index(g.bass)] = 1
    contour = np.zeros(7)
    contour[: len(g.motif)] = np.array(g.motif) / 2.0
    kit = np.array([g.backbeat == "clap", g.kick == "kick_punch", g.shaker == "tambourine"], dtype=float)
    return np.concatenate([
        [(g.bpm - 96) / 36.0 * 2.0], [math.cos(angle), math.sin(angle)], hist * 2.0, timbre * 1.5,
        [g.swing * 4, g.kick_hits / 6.0, g.hat_hits / 14.0], kit, contour * 0.7, [float(g.scale == "pentatonic")],
        [g.params["fm_ratio"] / 5.0, g.params["duty"] / 0.4],
    ]).astype(np.float32)


def distance(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a.astype(np.float64) - b.astype(np.float64)))


def pick_genome(history: list[np.ndarray], seed: int, tries: int = 48, accept=None) -> MusicGenome:
    """Maximin selection: of ``tries`` candidates, keep the one farthest from its nearest past track."""
    best, best_score = None, -1.0
    for i in range(tries):
        candidate = sample_genome(seed * 1000 + i)
        if accept is not None and not accept(candidate):
            continue
        vec = genome_vector(candidate)
        score = min((distance(vec, h) for h in history), default=float("inf"))
        if score > best_score:
            best, best_score = candidate, score
    if best is None:   # no candidate satisfied the constraint: take the first one that does, searching further
        for i in range(tries, tries * 20):
            candidate = sample_genome(seed * 1000 + i)
            if accept(candidate):
                return candidate
        raise RuntimeError("no music genome satisfies the constraint")
    return best
