"""Per-Short cover: the sharpest, highest-contrast frame of the rendered video."""
from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat

MAX_BYTES = 1_900_000  # YouTube's thumbnail limit is 2 MB


def _ffmpeg(args: list[str]) -> None:
    result = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise RuntimeError("FFmpeg failed: " + " | ".join(result.stderr.strip().splitlines()[-6:]))


def frame_score(image: Image.Image) -> float:
    """Edge energy plus luminance contrast: favours a crisp, clearly lit frame."""
    gray = image.convert("L")
    edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).var[0]
    return float(edges) + 4.0 * float(ImageStat.Stat(gray).stddev[0])


def best_time(scores: list[float], step: float) -> float:
    return scores.index(max(scores)) * step


def make_thumbnail(video: Path, output: Path, workdir: Path, step: float = 1.0) -> Path:
    frames = workdir / "_frames"
    frames.mkdir(parents=True, exist_ok=True)
    _ffmpeg(["-i", str(video), "-vf", f"fps=1/{step},scale=270:480", str(frames / "f%03d.png")])
    files = sorted(frames.glob("f*.png"))
    if not files:
        raise RuntimeError("no frames could be sampled for the thumbnail")
    scores = []
    for path in files:
        with Image.open(path) as img:
            scores.append(frame_score(img))
    moment = best_time(scores, step) + step / 2
    for quality in (2, 5, 9, 15):
        _ffmpeg(["-ss", f"{moment:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", str(quality), str(output)])
        if output.stat().st_size <= MAX_BYTES:
            break
    return output
