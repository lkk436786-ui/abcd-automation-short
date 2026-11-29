# Progress

- [x] S0 audit (`docs/AUDIT.md`), `--engine` flag, `P()` scaffold + lint test. 12 tests pass.
- [x] S1 (legacy renderer): per-Short metadata (26 title patterns), no fixed end frame or thumbnail, per-Short thumbnail from best frame, jittered upload times, batch default 3, wider planner (3-5 scenes, random background/music/colours/motion/echo per Short), batch diversity gate. 22 tests pass.
- [x] S2 music engine (`shorts_engine/music/`): genome, 19 progressions, 7 synth voices + 6 drums, 7 sound effects, ducking, two-pass loudnorm. 41 tests pass.
- [x] S3 voice (`shorts_engine/voice/`): phrase composer (40 phrases, 20 reactions, 5 recipes), take rotation, bounded DSP delivery, `docs/RECORD_LIST.md`. 53 tests pass.
- [x] S4 3D core (`shorts_engine/g3d/`): vendored v3 kernel + toy shader, `png_inflate`, letters, stage/camera/dance genomes, headless GL, test Short. 68 tests pass (2 skipped without ffmpeg/art).
- [x] S5 formats (`shorts_engine/formats/`, `g3d/render.py`, `g3d/overlay.py`): 8 formats with participation beats, 6 transition styles, 4 intro styles, safe-zone text with contrast check, 3 layouts per format. 115 tests pass.
- [x] S6 gate and registry (`shorts_engine/gate/`): fingerprints, 5 history gates plus the batch gate, `report-variation`, `review-sample`, 2,000-day simulation. 134 tests pass.
- [ ] S7 integration

Measured (legacy renderer, Windows i5 laptop, 4 scenes): one Short rendered (time not measured yet), 31.5 s long, 1080x1920 h264+aac, 1.8 MB.

S1 measured: planning 21 Shorts takes 0.08 s; one 41.6 s Short (5 scenes) rendered in 43.2 s on the Windows laptop.
S2 measured: 20 s track composed in about 1.5 s on the laptop; all 10 samples normalised to -14.0..-14.1 LUFS, true peak -1.0..-1.5 dBTP; nearest pair of samples distance 3.90 (scale: unrelated tracks 4-5).

S4 measured (Windows i5 laptop, Intel UHD iGPU, 4x MSAA): 25.7 s Short at 1080x1920 rendered in 30.1 s (0.039 s per frame, 771 frames), plus 3.4 s for voice+music; 36.1 s total; peak memory 305 MB. Draft 540x960: 0.019 s per frame. Not yet measured on the GitHub runner (Mesa llvmpipe): the workflow now installs Mesa and runs `tools/check_gl.py` first, so the first runner execution will show whether GL works there.

S5 measured (540x960 draft, Windows laptop): 5 Shorts of 16.5 to 51.9 s rendered in 6.9 to 29.5 s of video time each (8.8 to 36.8 s including audio); peak memory 269 to 524 MB. Full 1080x1920 takes about 2x the render time. Over 40 seeds per format, durations stay inside 16-58 s.

S6 measured (planning only, no rendering, 3 Shorts per day, Windows laptop): 2,000 simulated days gave 5,664 planned Shorts and 336 skipped slots (5.6%), 0 gate violations on independent re-check. Attempts needed: 1st try 2,656, 2nd 1,340, 3rd 928, 4th 474, 5th 266. Slowest day cost 1.07 s per Short (limit 2 s); average 0.26 s. Skip reasons: title/description text overlap 1,460, music too close 196, batch rule 65, same script 18, look too close 7. Newest-30 report: overall template similarity 0.01; lowest diversity rows are chord progression 0.81 and title pattern 0.74.
