"""S4 test Short: 3D intro, three inflated objects with 3D letters, generated music, composed voice.

This is the 3D core exercised end to end. The full format grammar arrives in S5.
"""
from __future__ import annotations

import colorsys
from dataclasses import dataclass
from pathlib import Path
import random
import subprocess
import time

import numpy as np

from ..catalog import Asset, scan_assets
from ..creative import Sampler
from ..music import compose, normalize_loudness, pick_genome, render_sfx
from ..music.mix import mix, read_audio, write_wav
from ..voice import compose_script, render_clip, sample_delivery, scan_voice_library
from .camera import camera_at, sample_camera
from .gl import GL
from .inflate import find_font, inflate_image, letter_is_legible, letter_picture, load_picture, sample_inflate
from .material import Material
from .mesh import Mesh
from .motion import pose_at, sample_dance, spring_pop
from .perf import peak_memory_mb
from .stage import Ambient, sample_stage
from .toy import ToyRenderer
from .xform import compose as mat_compose
from .xform import rot, scale, translate

FPS = 30
SR = 48000
INTRO = 1.7
SCENE_MIN = 5.0
TAIL = 1.1
OUTRO = 1.0


@dataclass
class SceneTiming:
    asset: Asset
    start: float
    reveal: float
    end: float
    answered: float


def _rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def _fit(mesh: Mesh, max_h: float, max_w: float) -> float:
    size = mesh.size()
    return float(min(max_h / size[1], max_w / size[0]))


def build_audio(root: Path, seed: int, assets: list[Asset], work: Path, words: int) -> tuple[np.ndarray, list[SceneTiming], float, list[str]]:
    """Compose speech for ``words`` objects. Returns the voice track, per-scene timing and total duration."""
    rng = random.Random(seed)
    library = scan_voice_library(root)
    voice = np.zeros(int(90 * SR), dtype=np.float32)
    cursor = INTRO
    timings: list[SceneTiming] = []
    notes: list[str] = []
    for index, asset in enumerate(assets[:words]):
        script = compose_script([("teach_word", asset)], library, rng)
        notes.extend(script.skipped)
        start, reveal, answered = cursor, cursor + 0.35, cursor
        cursor += 0.35
        for number, segment in enumerate(script.segments):
            if segment.kind == "pause":
                cursor += segment.pause
                continue
            if segment.path is None:
                continue
            clip = work / f"voice_{index}_{number}.wav"
            render_clip(segment.path, clip, sample_delivery(seed * 100 + index * 10 + number))
            audio = read_audio(clip)
            voice[int(cursor * SR): int(cursor * SR) + len(audio)] += audio
            cursor += len(audio) / SR
            if segment.role == "student":
                answered = cursor
        end = max(cursor + TAIL, start + SCENE_MIN)
        timings.append(SceneTiming(asset, start, reveal, end, answered))
        cursor = end
    total = cursor + OUTRO
    return voice[: int(total * SR)], timings, total, notes


def render_test_short(root: Path, out: Path, seed: int = 1, words: int = 3, draft: bool = False) -> dict:
    """Render one complete Short to ``out`` (never uploads). Returns timings and memory for PROGRESS.md."""
    started = time.time()
    work = out.parent / f".{out.stem}_work"
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    pool = [a for a in scan_assets(root) if a.teacher_takes and a.image.exists()]
    chosen = []
    for asset in rng.sample(pool, len(pool)):
        if all(asset.letter != c.letter for c in chosen):
            chosen.append(asset)
        if len(chosen) == words:
            break
    voice, timings, total, notes = build_audio(root, seed, chosen, work, words)
    genome = pick_genome([], seed)
    track = compose(genome, total, key_moment=total - 2.5)
    spb = 60.0 / genome.bpm
    events = [(0.15 + 0.4 * i, "pop") for i in range(3)] + [(INTRO - 0.5, "whoosh")]
    for t in timings:
        events += [(t.start - 0.1, "whoosh"), (t.reveal, "pop"), (t.reveal + 0.05, "sparkle"), (t.answered + 0.1, "chime")]
    sfx = render_sfx(events, Sampler(seed), total)
    mixed = mix(voice, track.audio, sfx)
    raw = work / "mix_raw.wav"
    write_wav(raw, mixed)
    final_audio = work / "mix.wav"
    loudness = normalize_loudness(raw, final_audio)
    audio_done = time.time()

    width, height = (540, 960) if draft else (1080, 1920)
    gl = GL(width, height, 4)
    toy = ToyRenderer(gl)
    stage, cam, dance = sample_stage(seed), sample_camera(seed), sample_dance(seed)
    toy.set_lights(stage.lights)
    ambient = Ambient(stage, seed)
    ambient_gpu = toy.upload(ambient.mesh)
    font = find_font(root)
    objects = []
    for index, asset in enumerate(chosen):
        mesh = inflate_image(load_picture(asset.image), sample_inflate(seed * 7 + index), seed + index, 1.0)
        objects.append((toy.upload(mesh), _fit(mesh, 2.0, 2.5)))
    letters = []
    legible = True
    hues = stage.accent_hues
    for index, asset in enumerate(chosen):
        mesh = inflate_image(letter_picture(asset.letter.upper(), font, _rgb(hues[index % len(hues)] + 0.5, 0.75, 0.95)), sample_inflate(seed * 11 + index, eyes=False), seed + index, 1.0, res=160)
        legible = legible and letter_is_legible(mesh)
        letters.append((toy.upload(mesh), _fit(mesh, 1.0, 1.3)))
    intro_meshes = []
    for index, char in enumerate("ABC"):
        mesh = inflate_image(letter_picture(char, font, _rgb(hues[index % len(hues)] + 0.1 * index, 0.8, 0.95)), sample_inflate(seed * 13 + index, eyes=False), seed, 1.0, res=160)
        intro_meshes.append((toy.upload(mesh), _fit(mesh, 1.3, 1.2)))
    mat_solid = Material(spec=0.55)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
           "-i", str(final_audio), "-vf", "vflip", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = int(total * FPS)
    render_started = time.time()
    for frame in range(frames):
        t = frame / FPS
        view, proj, eye = camera_at(cam, t, spb, width / height)
        toy.set_camera(view, proj, eye)
        gl.begin((*stage.mid, 1.0))
        toy.draw_sky(stage.top, stage.mid, stage.bot, stage.horizon, stage.glow, stage.glow_col, stage.layers, t)
        shadows = []
        active = next((s for s in timings if s.start <= t < s.end), None)
        for item in ambient.items:
            x, y, z, spin = ambient.placement(item, t)
            toy.draw(ambient_gpu, mat_compose(translate(x, y, z), rot("y", spin), scale(item.size)), ambient.material(item))
        if t < INTRO + 0.2:
            for i, (gpu, fit) in enumerate(intro_meshes):
                u = t - (0.15 + 0.4 * i)
                s_ = spring_pop(u) * (1.0 - min(1.0, max(0.0, (t - (INTRO - 0.35)) / 0.35)))
                if s_ > 0.01:
                    toy.draw(gpu, mat_compose(translate((i - 1) * 1.5, 1.9 + 0.1 * np.sin(t * 6 + i), 0), rot("z", 6 * (i - 1)), scale(fit * s_)), mat_solid)
        if active is not None:
            index = timings.index(active)
            gpu, fit = objects[index]
            u = t - active.start
            appear = spring_pop(t - active.reveal)
            leave = 1.0 - min(1.0, max(0.0, (t - (active.end - 0.35)) / 0.35))
            pose = pose_at(dance, t - active.reveal, spb)
            size = fit * appear * leave
            if size > 0.01:
                model = mat_compose(translate(0, 1.0 + pose.dy, 0), rot("y", pose.turn), rot("z", pose.roll), scale(size * pose.sx, size * pose.sy, size * pose.sx))
                toy.draw(gpu, model, mat_solid)
                shadows.append((0.0, 0.0, 1.0 * size, 0.35 * max(0.0, 1 - pose.dy)))
            lg, lfit = letters[index]
            lscale = spring_pop(t - (active.reveal + 0.15)) * leave * lfit
            if lscale > 0.01:
                toy.draw(lg, mat_compose(translate(0, 2.85 + 0.06 * np.sin(t * 5), 0.2), rot("y", 10 * np.sin(t * 1.6)), scale(lscale)), mat_solid)
            del u
        toy.draw_floor(stage.floor, stage.floor2, stage.floor_kind, stage.floor_scale, stage.floor_reflect, shadows=shadows)
        gl.end()
        proc.stdin.write(gl.read_rgba().tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding the video")
    done = time.time()
    return {
        "output": str(out), "duration": total, "frames": frames, "resolution": f"{width}x{height}", "words": [a.name for a in chosen],
        "audio_seconds": round(audio_done - started, 1), "render_seconds": round(done - render_started, 1), "total_seconds": round(done - started, 1),
        "seconds_per_frame": round((done - render_started) / frames, 3), "peak_memory_mb": round(peak_memory_mb()), "gl": gl.info, "loudness": loudness,
        "letters_legible": legible, "skipped_phrases": sorted(set(notes)), "music": {"bpm": genome.bpm, "root": genome.root, "progression": genome.progression, "timbres": genome.timbres()},
        "stage": {"scheme": stage.scheme, "ambient": stage.ambient_kind, "floor": stage.floor_kind}, "camera": cam.style, "dance": dance.style,
    }

