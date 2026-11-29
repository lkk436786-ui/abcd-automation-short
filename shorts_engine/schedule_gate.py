from __future__ import annotations

from datetime import date, datetime, timedelta
import hashlib
import random
from pathlib import Path
from zoneinfo import ZoneInfo

from .history import read_json
from .planner import DEFAULT_BATCH


# Upload windows (IST hours). Times inside them are drawn per day, so no two days
# (and no two Shorts) share a timestamp pattern.
_WINDOWS = [(5, 11, "morning"), (12, 18, "best"), (19, 24, "night")]
MIN_GAP_MINUTES = 120


def daily_times(day: date, count: int) -> list[int]:
    """Deterministic, jittered upload minutes-after-midnight (IST) for one day, at least 2 h apart."""
    rng = random.Random(int(hashlib.sha256(f"upload-times-{day.isoformat()}".encode()).hexdigest()[:12], 16))
    spans = [(lo * 60, hi * 60 - 30) for lo, hi, _ in _WINDOWS]
    for _ in range(500):
        picks = sorted(rng.randint(*rng.choice(spans)) for _ in range(count))
        if all(b - a >= MIN_GAP_MINUTES for a, b in zip(picks, picks[1:])):
            return picks
    return sorted(rng.sample(range(5 * 60, 23 * 60), count))


def _slot_name(ist_hour: int) -> str:
    for lo, hi, name in _WINDOWS:
        if lo <= ist_hour < hi:
            return name
    return "off"


def _slot_cumulative_quota(now: datetime, batch_size: int = DEFAULT_BATCH) -> int:
    """How many of today's jittered upload times have already passed."""
    minute = now.hour * 60 + now.minute
    return sum(1 for t in daily_times(now.date(), batch_size) if t <= minute)


def _uploaded_count(history: dict, day: str) -> int:
    return sum(1 for item in history.get("shorts", []) if item.get("date") == day and item.get("status") == "uploaded")


def _uploaded_count_from_batch(root: Path, day: str) -> int:
    for path in (root / ".shorts_work").glob("daily_batch_*.json"):
        data = read_json(path, {})
        if data.get("date") == day:
            return sum(1 for status in data.get("status", {}).values() if status.get("status") == "uploaded")
    return 0


def _pending_batch_days(root: Path, today: date) -> list[str]:
    pending: list[str] = []
    for path in sorted((root / ".shorts_work").glob("daily_batch_*.json")):
        data = read_json(path, {})
        value = data.get("date")
        if not value:
            continue
        try:
            day = date.fromisoformat(value)
        except ValueError:
            continue
        total_uploaded = sum(1 for status in data.get("status", {}).values() if status.get("status") == "uploaded")
        planned = len(data.get("plans", [])) or DEFAULT_BATCH
        if today - timedelta(days=2) <= day < today and total_uploaded < planned:
            pending.append(value)
    return pending


def main() -> int:
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    today = now.date()
    today_key = today.isoformat()
    ist_hour = now.hour

    history = read_json(Path(".shorts_work") / "upload_history.json", {"shorts": []})
    uploaded_today = max(
        _uploaded_count(history, today_key),
        _uploaded_count_from_batch(Path("."), today_key),
    )

    slot = _slot_name(ist_hour)
    cumulative_quota = _slot_cumulative_quota(now)

    pending = _pending_batch_days(Path("."), today)

    if pending:
        # Incomplete batch from a previous day — finish it in current slot
        run_date = min(pending)
        max_upload = max(1, cumulative_quota - uploaded_today) if cumulative_quota > 0 else 2
        should_run = True
    else:
        run_date = today_key
        max_upload = max(0, cumulative_quota - uploaded_today)
        should_run = max_upload > 0

    print(f"run={'true' if should_run else 'false'}")
    print(f"run_date={run_date}")
    print(f"slot={slot}")
    print(f"max_upload={max_upload}")
    print(f"uploaded_today={uploaded_today}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
