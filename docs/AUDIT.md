# Shorts engine audit (S0)

Checked against the code on branch `push-to-correct` (2026-11-29). 126 PNG assets, 125 with a teacher voice.

| # | Claim | Verdict | Evidence |
|---|---|---|---|
| 1 | Title, description, tags, thumbnail identical on every upload | **Confirmed** | `planner.py` `FIXED_TITLE`/`FIXED_DESCRIPTION`; `main.py` re-applies them to saved batches; `renderer._append_fixed_thumbnail` adds 1 s of `assets/short_thumbnail.png`; the same file is the upload thumbnail. |
| 2 | Tiny plan space, cyclic background/music | **Confirmed** | 6 themes, 4 styles. Signature = `theme\|4 keys\|style`. Background index `letter*7 + style*13 + scene*3` modulo file count. Music is `files[letter_index % n]`, so it is fixed per letter and ignores style. |
| 3 | Every scene is the same recipe | **Confirmed, one correction** | One background, one PNG, one huge `drawtext` letter, teacher then student voice, 4 echo presets, 4.8-8 s per scene. Every plan has **4** scenes (not 3-4). 5 Shorts per run (`--count 5`). |
| 4 | Same teacher/student clip per word | **Confirmed** | `catalog.py` keeps the first file per normalised name (`setdefault`). Student falls back to teacher. |

## Extra findings
- The 0.30 s teacher-student gap is hard-coded (`student_start = teacher_duration + 0.30`), no participation beat.
- `_HINDI` is unused now (title is fixed) but has the mistakes you listed (c, e, k). **Not edited**: waiting for your confirmation.
- Windows: Python only finds ffmpeg if it is on the Windows PATH (it was not in this shell). On Windows `_append_fixed_thumbnail` can raise `PermissionError` on `unlink` after a successful render (file lock), which `main.py` would count as a failed Short. Harmless on Linux; to fix in S1 when that code is replaced.
- Local `--dry-run`/render writes to `.shorts_work` history; test renders should use a scratch project dir.
- The workflow has `schedule` and `push` triggers removed (manual dispatch only) since 2026-11-29.
