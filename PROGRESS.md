# Progress

- [x] S0 audit (`docs/AUDIT.md`), `--engine` flag, `P()` scaffold + lint test. 12 tests pass.
- [x] S1 (legacy renderer): per-Short metadata (26 title patterns), no fixed end frame or thumbnail, per-Short thumbnail from best frame, jittered upload times, batch default 3, wider planner (3-5 scenes, random background/music/colours/motion/echo per Short), batch diversity gate. 22 tests pass.
- [x] S2 music engine (`shorts_engine/music/`): genome, 19 progressions, 7 synth voices + 6 drums, 7 sound effects, ducking, two-pass loudnorm. 41 tests pass.
- [x] S3 voice (`shorts_engine/voice/`): phrase composer (40 phrases, 20 reactions, 5 recipes), take rotation, bounded DSP delivery, `docs/RECORD_LIST.md`. 53 tests pass.`n- [ ] S4 3D core, S5 formats, S6 gate, S7 integration

Measured (legacy renderer, Windows i5 laptop, 4 scenes): one Short rendered (time not measured yet), 31.5 s long, 1080x1920 h264+aac, 1.8 MB.

S1 measured: planning 21 Shorts takes 0.08 s; one 41.6 s Short (5 scenes) rendered in 43.2 s on the Windows laptop.
S2 measured: 20 s track composed in about 1.5 s on the laptop; all 10 samples normalised to -14.0..-14.1 LUFS, true peak -1.0..-1.5 dBTP; nearest pair of samples distance 3.90 (scale: unrelated tracks 4-5).
