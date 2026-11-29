"""Render one 3D test Short locally. Never uploads. Usage: python tools/render_test_short.py [--draft] [--seed N]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shorts_engine.g3d.scene import render_test_short  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--words", type=int, default=3)
    parser.add_argument("--out", type=Path, default=ROOT / ".work" / "s4" / "test3d.mp4")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    print(json.dumps(render_test_short(ROOT, args.out, args.seed, args.words, args.draft), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
