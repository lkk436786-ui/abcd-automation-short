"""S1 demo: sample metadata, planner simulation and one scratch render. Never uploads."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shorts_engine.catalog import scan_assets  # noqa: E402
from shorts_engine.history import record  # noqa: E402
from shorts_engine.main import _names  # noqa: E402
from shorts_engine.planner import plan_batch  # noqa: E402


def main() -> None:
    assets = scan_assets(ROOT)
    bgs = _names(ROOT / "assets" / "backrounds", {".png"})
    music = _names(ROOT / "assets" / "back_musics", {".mp3"})
    work = ROOT / ".work" / "s1"
    work.mkdir(parents=True, exist_ok=True)
    history = work / "sim_history.json"
    history.unlink(missing_ok=True)
    start = time.time()
    plans = []
    for offset in range(7):
        batch = plan_batch(assets, history, count=3, on_date=date(2026, 12, 1) + timedelta(days=offset), backgrounds=bgs, music=music)
        for p in batch:
            record(history, {"signature": p.signature, "title": p.title, "title_pattern": p.title_pattern})
        plans += batch
    elapsed = time.time() - start
    out = []
    for i, p in enumerate(plans[:20], 1):
        out.append(f"--- {i} [{p.theme}] scenes={len(p.assets)}\nTITLE: {p.title}\n{p.description}\nTAGS: {', '.join(p.tags)}\n")
    (work / "sample_metadata.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[:4]))
    print(f"planned {len(plans)} Shorts in {elapsed:.2f}s ({elapsed / len(plans):.3f}s each)")
    print("unique titles:", len({p.title for p in plans}), "/", len(plans))
    print("themes:", dict(Counter(p.theme for p in plans)))
    print("unique music:", len({p.variant['music'] for p in plans}), " unique first backgrounds:", len({p.variant['bgs'][0] for p in plans}))
    print("scene counts:", dict(Counter(len(p.assets) for p in plans)))


if __name__ == "__main__":
    main()
