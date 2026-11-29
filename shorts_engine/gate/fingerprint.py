"""Per-Short fingerprint: everything needed to judge, later, how much a new Short resembles old ones."""
from __future__ import annotations

from dataclasses import dataclass, field
import colorsys
import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from ..formats.base import Timeline
from ..music.genome import MusicGenome, genome_vector
from ..g3d.camera import STYLES as CAMERA_STYLES, CameraGenome
from ..g3d.motion import STYLES as DANCE_STYLES, DanceGenome
from ..g3d.stage import AMBIENT_KINDS, FLOORS, SCHEMES, StageGenome

FORMAT_IDS = ["letter_sound", "guess_it", "count_it", "which_starts", "odd_one_out", "colour_pop", "say_it_loud", "mini_gag"]
LAYOUT_IDS = ["stack", "side", "diagonal", "row", "stagger", "arc", "grid", "pile", "center", "low", "high", "left", "right", "mixed"]
TRANSITION_IDS = ["bounce_out", "iris", "wipe_h", "wipe_diag", "wipe_circle", "confetti"]
INTRO_IDS = ["pop", "drop", "spin", "stagger"]
TEMPO_BANDS = [(0, 104), (104, 112), (112, 120), (120, 999)]
HUE_BINS = 8


def tempo_band(bpm: float) -> int:
    return next(i for i, (lo, hi) in enumerate(TEMPO_BANDS) if lo <= bpm < hi)


def _onehot(value: str, options: list[str]) -> list[float]:
    return [1.0 if value == option else 0.0 for option in options]


def _hue_hist(colours: list[tuple[float, float, float]]) -> list[float]:
    hist = np.zeros(HUE_BINS)
    for r, g, b in colours:
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        hist[int(h * HUE_BINS) % HUE_BINS] += s * v + 0.05
    return list(hist / hist.sum())


def stage_colours(stage: StageGenome) -> list[tuple[float, float, float]]:
    return [stage.top, stage.mid, stage.bot, stage.floor, stage.floor2] + [layer[1] for layer in stage.layers]


def visual_vector(timeline: Timeline, stage: StageGenome, camera: CameraGenome, dance: DanceGenome) -> np.ndarray:
    """Weighted look-and-feel vector (everything the eye notices that is not the objects themselves)."""
    palette = _hue_hist(stage_colours(stage))
    groups: list[tuple[float, list[float]]] = [
        (1.0, [c for colour in (stage.top, stage.mid, stage.bot, stage.floor, stage.floor2) for c in colour]),
        (1.5, palette),
        (1.0, _onehot(stage.scheme, SCHEMES) + _onehot(stage.floor_kind, FLOORS)),
        (1.5, _onehot(stage.ambient_kind, AMBIENT_KINDS)),
        (0.8, [1.0 if any(layer[0] == k for layer in stage.layers) else 0.0 for k in (1, 2, 3, 4, 5)]),
        (1.2, _onehot(camera.style, CAMERA_STYLES) + [(camera.distance - 5.6) / 1.8, (camera.fov - 34) / 12, camera.orbit_amp * 3]),
        (1.0, _onehot(dance.style, DANCE_STYLES) + [dance.amp * 2, dance.beats_per_move - 1.0]),
        (2.0, _onehot(timeline.format_id, FORMAT_IDS)),
        (1.0, _onehot(timeline.layout, LAYOUT_IDS)),
        (1.0, _onehot(timeline.transition_style, TRANSITION_IDS)),
        (1.0, _onehot(timeline.intro_style, INTRO_IDS)),
    ]
    return np.concatenate([np.asarray(values, dtype=np.float64) * weight for weight, values in groups]).astype(np.float32)


def text_ngrams(title: str, description: str, n: int = 3) -> set[tuple[str, ...]]:
    """Word trigrams of the title and the description body (hashtag line excluded)."""
    body = "\n".join(line for line in description.splitlines() if not line.strip().startswith("#"))
    words = re.findall(r"[a-z0-9']+", f"{title}\n{body}".lower())
    return {tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def script_key(timeline: Timeline) -> str:
    """Ordered voice clips without the take number: the same words in the same order is the same script."""
    return ">".join(re.sub(r"/[^/]*$", "", event.clip_id) if "/" in event.clip_id else event.clip_id for event in sorted(timeline.voice, key=lambda e: e.time))


@dataclass
class Fingerprint:
    id: str
    date: str
    format: str
    layout: str
    transition: str
    intro: str
    objects: list[str]
    letters: list[str]
    camera: str
    stage_scheme: str
    ambient: str
    palette_family: int
    visual: np.ndarray
    music_vec: np.ndarray
    bpm: float
    root: int
    progression: str
    timbres: list[str]
    script: str
    title: str
    description: str
    title_pattern: str
    duration: float
    file: str = ""
    dhashes: list[str] = field(default_factory=list)
    chroma: list[float] = field(default_factory=list)
    _grams: set[tuple[str, ...]] | None = field(default=None, repr=False, compare=False)

    @property
    def grams(self) -> set[tuple[str, ...]]:
        if self._grams is None:
            self._grams = text_ngrams(self.title, self.description)
        return self._grams

    @property
    def band(self) -> int:
        return tempo_band(self.bpm)

    def to_row(self) -> dict[str, Any]:
        row = {k: getattr(self, k) for k in ("id", "date", "format", "layout", "transition", "intro", "objects", "letters", "camera", "stage_scheme", "ambient",
                                             "palette_family", "bpm", "root", "progression", "timbres", "script", "title", "description", "title_pattern", "duration", "file", "dhashes", "chroma")}
        row["visual"] = [round(float(x), 3) for x in self.visual.astype(np.float16)]
        row["music_vec"] = [round(float(x), 3) for x in self.music_vec.astype(np.float16)]
        return row

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Fingerprint:
        data = dict(row)
        data["visual"] = np.asarray(data["visual"], dtype=np.float32)
        data["music_vec"] = np.asarray(data["music_vec"], dtype=np.float32)
        return cls(**data)


def build_fingerprint(timeline: Timeline, stage: StageGenome, camera: CameraGenome, dance: DanceGenome, music: MusicGenome,
                      title: str, description: str, title_pattern: str, date: str, objects: list[str], letters: list[str]) -> Fingerprint:
    ident = hashlib.sha1(f"{date}|{timeline.seed}|{timeline.format_id}".encode()).hexdigest()[:10]
    return Fingerprint(
        id=ident, date=date, format=timeline.format_id, layout=timeline.layout, transition=timeline.transition_style, intro=timeline.intro_style,
        objects=sorted(set(objects)), letters=sorted(set(letters)), camera=camera.style, stage_scheme=stage.scheme, ambient=stage.ambient_kind,
        palette_family=stage.palette_family, visual=visual_vector(timeline, stage, camera, dance), music_vec=genome_vector(music), bpm=music.bpm,
        root=music.root, progression=music.progression, timbres=music.timbres(), script=script_key(timeline), title=title, description=description,
        title_pattern=title_pattern, duration=round(timeline.duration, 1),
    )


# ── measurements on rendered output ─────────────────────────────────────────────
def dhash(gray: np.ndarray) -> str:
    """64-bit difference hash of a 2-D grayscale array, as 16 hex digits."""
    from PIL import Image
    small = np.asarray(Image.fromarray(gray.astype(np.uint8)).resize((9, 8), Image.LANCZOS), dtype=np.int16)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def frame_hashes(video: Path, count: int = 8) -> list[str]:
    """dHash of ``count`` frames spread over the video."""
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)], check=True, stdout=subprocess.PIPE, text=True)
    length = float(probe.stdout)
    hashes = []
    for i in range(count):
        moment = length * (i + 0.5) / count
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{moment:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=64:64,format=gray", "-f", "rawvideo", "-"],
                             check=True, stdout=subprocess.PIPE).stdout
        hashes.append(dhash(np.frombuffer(raw, dtype=np.uint8).reshape(64, 64)))
    return hashes


def audio_chroma(audio: np.ndarray, sr: int = 48000) -> list[float]:
    """12-bin pitch-class energy summary of the whole track (normalised)."""
    seg = audio[: sr * 20].astype(np.float64)
    spectrum = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), 1 / sr)
    mask = (freqs > 60) & (freqs < 2000)
    pitch = (np.round(12 * np.log2(freqs[mask] / 440.0)) + 9).astype(int) % 12
    chroma = np.bincount(pitch, weights=spectrum[mask] ** 2, minlength=12)
    return [round(float(x), 4) for x in chroma / max(chroma.sum(), 1e-12)]
