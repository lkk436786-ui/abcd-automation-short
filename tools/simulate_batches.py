"""Simulate many daily batches without rendering and check that the gates hold. Usage: python tools/simulate_batches.py [days]"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shorts_engine.catalog import scan_assets  # noqa: E402
from shorts_engine.gate.checks import DEFAULT, check_batch, check_history  # noqa: E402
from shorts_engine.gate.daily import plan_day  # noqa: E402
from shorts_engine.gate.report import report_variation  # noqa: E402
from shorts_engine.voice import scan_voice_library  # noqa: E402


def simulate(days: int, batch: int = 3, verbose: bool = True, assets=None) -> dict:
    assets = assets or [a for a in scan_assets(ROOT) if a.teacher_takes and a.image.exists()]
    library = scan_voice_library(ROOT)
    history, planned, skipped, slowest = [], 0, 0, 0.0
    attempts: Counter = Counter()
    reasons: Counter = Counter()
    violations = 0
    start = time.time()
    for k in range(days):
        day = (date(2026, 12, 1) + timedelta(days=k)).isoformat()
        t0 = time.time()
        plan = plan_day(day, batch, assets, library, lambda p: 1.6, history)
        slowest = max(slowest, (time.time() - t0) / max(1, batch))
        accepted: list = []
        for short in plan.shorts:
            # Re-verify independently: each accepted Short must pass both gates against everything planned before it.
            if check_history(short.fingerprint, history[-500:], DEFAULT) or check_batch(short.fingerprint, accepted, batch):
                violations += 1
            accepted.append(short.fingerprint)
            attempts[short.attempts] += 1
        history += accepted
        planned += len(plan.shorts)
        skipped += len(plan.skipped)
        for s in plan.skipped:
            reasons.update(" ".join(r.split(" ")[:3]) for r in s["reasons"])
        if verbose and (k + 1) % 250 == 0:
            print(f"  {k + 1} days: {planned} planned, {skipped} skipped, {time.time() - start:.0f}s", flush=True)
    elapsed = time.time() - start
    return {
        "days": days, "planned": planned, "skipped": skipped, "violations": violations, "seconds": round(elapsed, 1),
        "per_short_ms": round(elapsed / max(1, planned + skipped) * 1000, 1), "slowest_day_per_short_s": round(slowest, 3),
        "attempts": dict(sorted(attempts.items())), "skip_reasons": reasons.most_common(6), "report": report_variation(history),
    }


if __name__ == "__main__":
    result = simulate(int(sys.argv[1]) if len(sys.argv) > 1 else 2000)
    report = result.pop("report")
    print(result)
    print()
    print(report)
