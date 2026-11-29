"""Render one draft Short per format (never uploads) and write a contact sheet. Usage: python tools/render_formats.py [--full] [fmt ...]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shorts_engine.catalog import scan_assets  # noqa: E402
from shorts_engine.formats.library import FORMATS, build_timeline  # noqa: E402
from shorts_engine.g3d.render import render_timeline  # noqa: E402
from shorts_engine.voice import scan_voice_library  # noqa: E402
from shorts_engine.voice.delivery import trimmed_duration  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("formats", nargs="*", default=["letter_sound", "guess_it", "count_it", "which_starts", "mini_gag"])
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--full", action="store_true", help="render 1080x1920 instead of the 540x960 draft")
    args = parser.parse_args()
    assets = [a for a in scan_assets(ROOT) if a.teacher_takes and a.image.exists()]
    library = scan_voice_library(ROOT)
    out_dir = ROOT / ".work" / "s5"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for n, name in enumerate(args.formats):
        assert name in FORMATS, name
        timeline = build_timeline(name, args.seed + n, assets, library, lambda p: trimmed_duration(p) + 0.15)
        out = out_dir / f"{n + 1}_{name}.mp4"
        info = render_timeline(ROOT, timeline, assets, out, draft=not args.full)
        results.append(info)
        print(json.dumps({k: info[k] for k in ("format", "layout", "transition", "intro", "duration", "participation_beats", "render_seconds", "total_seconds", "peak_memory_mb", "words")}, ensure_ascii=False))
    for n, info in enumerate(results):
        sheet = out_dir / f"row{n + 1}.png"
        step = max(1.0, info["duration"] / 7)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", info["output"], "-vf", f"fps=1/{step:.2f},scale=216:384,tile=7x1", "-frames:v", "1", str(sheet)], check=True)
    rows = [str(out_dir / f"row{n + 1}.png") for n in range(len(results))]
    if len(rows) < 2:
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for row in rows:
        cmd += ["-i", row]
    cmd += ["-filter_complex", f"vstack=inputs={len(rows)}", str(out_dir / "contact_sheet.png")]
    subprocess.run(cmd, check=True)
    (out_dir / "report.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
