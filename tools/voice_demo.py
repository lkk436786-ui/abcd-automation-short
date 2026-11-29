"""S3 demo: 5 composed scripts (today and after recording) and 5 delivery variants of one real clip."""
from __future__ import annotations

import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shorts_engine.catalog import scan_assets
from shorts_engine.music.mix import measure_loudness
from shorts_engine.voice import (
    compose_script,
    render_clip,
    sample_delivery,
    scan_voice_library,
)

RECIPES = ["teach_word", "guess_reveal", "call_response", "teach_word", "praise"]


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)], check=True, stdout=subprocess.PIPE, text=True)
    return float(out.stdout)


def main() -> None:
    assets = [a for a in scan_assets(ROOT) if a.teacher_takes]
    today = scan_voice_library(ROOT)
    planned = scan_voice_library(ROOT, assume_recorded=True)
    print("recorded now:", today.coverage())
    for label, lib in (("TODAY (only your existing word clips)", today), ("AFTER you record the list", planned)):
        print(f"\n=== {label}")
        for i in range(5):
            rng = random.Random(40 + i)
            picks = rng.sample(assets, 2)
            script = compose_script([(RECIPES[i], picks[0]), ("teach_word" if i < 4 else "praise", picks[1])], lib, rng)
            print(f"{i + 1}. {script.render_text()}")
            if script.skipped and label.startswith("TODAY") and i < 2:
                print("   skipped:", "; ".join(dict.fromkeys(script.skipped)))
    clip = next(a for a in assets if a.key == "apple").teacher_takes[0]
    out = ROOT / ".work" / "voice"
    out.mkdir(parents=True, exist_ok=True)
    print(f"\n=== delivery variants of {clip.name} (original {duration(clip):.2f}s)")
    for i in range(5):
        d = sample_delivery(200 + i)
        target = out / f"apple_variant_{i + 1}.wav"
        render_clip(clip, target, d)
        m = measure_loudness(target)
        print(f"{i + 1}. tempo {d.tempo:.3f} pitch {d.pitch:+.2f}st bass {d.bass_db:+.1f} treble {d.treble_db:+.1f} room={d.room} pan {d.pan:+.2f} "
              f"preroll {d.preroll:.2f}s -> {duration(target):.2f}s, {m['lufs']:.1f} LUFS, peak {m['true_peak']:.1f}")


if __name__ == "__main__":
    main()
