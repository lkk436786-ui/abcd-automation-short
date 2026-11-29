"""Compact JSONL store of fingerprints in .shorts_work (committed by the workflow, so it stays small)."""
from __future__ import annotations

import json
from pathlib import Path

from .fingerprint import Fingerprint

KEEP = 500
FILE = "fingerprints.jsonl"


def load(path: Path, limit: int = KEEP) -> list[Fingerprint]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [Fingerprint.from_row(row) for row in rows[-limit:]]


def append(path: Path, fp: Fingerprint) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(fp.to_row(), ensure_ascii=False) + "\n")
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) > KEEP * 2:
        path.write_text("\n".join(lines[-KEEP:]) + "\n", encoding="utf-8")


def update_last(path: Path, fp_id: str, **changes) -> None:
    """Attach post-render measurements (frame hashes, chroma, file) to a stored fingerprint."""
    lines = path.read_text(encoding="utf-8").splitlines()
    for i in range(len(lines) - 1, -1, -1):
        row = json.loads(lines[i])
        if row["id"] == fp_id:
            row.update(changes)
            lines[i] = json.dumps(row, ensure_ascii=False)
            break
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
