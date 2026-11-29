# Decisions

- 2026-11-29 `--engine v4` is the default but not built yet: it exits with code 2 and does nothing. Legacy only runs with `--engine legacy`. Reason: v4 failing must never publish template content.
- Scheduled and push triggers stay disabled in `generate-shorts.yml`. Re-enabling needs your approval.
- `P()`/`Sampler` in `shorts_engine/creative/params.py`; a test fails on creative numeric literals outside `P(...)` (allowlist 0, 1, 2, -1).
- Fewer, more varied Shorts per day is safer than many similar ones; batch size will default to 3 in S1. You decide the final count.
- S1: the Hindi line is left out of titles until you confirm the corrected `_HINDI` words.
- S1: thumbnails are the sharpest frame of the video itself; no channel mark is added because the channel name is not in the repo.
- S1: batch default is 3 per day (`DEFAULT_BATCH`), upload times are drawn per day inside the old morning/afternoon/night windows, at least 2 h apart. Scheduled triggers are still off.
- S1: `write_json` retries on Windows file locks.
- S4: `shorts_engine/g3d/{mesh,xform,material,primitives,ops,gl,toy}.py` are copied from your own abc-engine v3 (`kids-abcd-blender/engine/geom` and `engine/render`); only imports changed, plus one line in the toy shader (`discard` when vertex alpha < 0.5, needed for inflated pictures). The v3 grammars were not ported: they depend on v3's seed-tree and genome machinery. `png_inflate` covers the art library instead.
- S4: png_inflate first used Delaunay triangulation of the outline; it left jagged rims and holes in thin parts, so it now lifts a pixel grid and cuts the silhouette in the shader with the picture's own alpha.
- S4: 3D letters are the same inflate pipeline applied to a rendered font bitmap (fonts/ if present, else DejaVu on the runner, Arial locally). Please add an OFL font to `fonts/` if you want one specific look.
- S4: `make_context` tries the default backend, then EGL, for the Linux runner. EGL path is untested here.
- S5: until you record the carrier phrases, the participation beat is carried by on-screen text, a 3-2-1 countdown and ticking sounds; spoken prompts appear automatically as phrases are recorded.
- S5: transition styles implemented: bounce_out, iris, wipe_h, wipe_diag, wipe_circle, confetti. "Zoom through object" and "page curl" from the brief are not built.
- S5: a scene's actors are cut off at the scene break so nothing lingers into the next scene (tested).
