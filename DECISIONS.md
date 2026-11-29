# Decisions

- 2026-11-29 `--engine v4` is the default but not built yet: it exits with code 2 and does nothing. Legacy only runs with `--engine legacy`. Reason: v4 failing must never publish template content.
- Scheduled and push triggers stay disabled in `generate-shorts.yml`. Re-enabling needs your approval.
- `P()`/`Sampler` in `shorts_engine/creative/params.py`; a test fails on creative numeric literals outside `P(...)` (allowlist 0, 1, 2, -1).
- Fewer, more varied Shorts per day is safer than many similar ones; batch size will default to 3 in S1. You decide the final count.
