# Decisions

- 2026-11-29 `--engine v4` is the default but not built yet: it exits with code 2 and does nothing. Legacy only runs with `--engine legacy`. Reason: v4 failing must never publish template content.
- Scheduled and push triggers stay disabled in `generate-shorts.yml`. Re-enabling needs your approval.
- `P()`/`Sampler` in `shorts_engine/creative/params.py`; a test fails on creative numeric literals outside `P(...)` (allowlist 0, 1, 2, -1).
- Fewer, more varied Shorts per day is safer than many similar ones; batch size will default to 3 in S1. You decide the final count.
- S1: the Hindi line is left out of titles until you confirm the corrected `_HINDI` words.
- S1: thumbnails are the sharpest frame of the video itself; no channel mark is added because the channel name is not in the repo.
- S1: batch default is 3 per day (`DEFAULT_BATCH`), upload times are drawn per day inside the old morning/afternoon/night windows, at least 2 h apart. Scheduled triggers are still off.
- S1: `write_json` retries on Windows file locks.
