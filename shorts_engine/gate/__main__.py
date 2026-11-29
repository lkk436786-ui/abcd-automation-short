"""Command line: python -m shorts_engine.gate report-variation | review-sample"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from . import registry
from .report import CHECKLIST, report_variation, review_sample


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(prog="python -m shorts_engine.gate")
    parser.add_argument("command", choices=["report-variation", "review-sample"])
    parser.add_argument("--project-root", type=Path, default=Path("."))
    parser.add_argument("--count", type=int, default=5)
    args = parser.parse_args()
    root = args.project_root.resolve()
    fps = registry.load(root / ".shorts_work" / registry.FILE)
    if args.command == "report-variation":
        print(report_variation(fps))
        return 0
    copied = review_sample(fps, root / ".work" / "review", args.count)
    print(f"Copied {len(copied)} Short(s) to {root / '.work' / 'review'}")
    for path in copied:
        print("  ", path.name)
    if not copied:
        print("No rendered v4 Shorts with a file on disk were found in the registry yet.")
    print()
    print(CHECKLIST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
