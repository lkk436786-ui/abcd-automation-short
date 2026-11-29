"""Renders a format ``Timeline`` to an MP4: 3D scene, overlays, transitions, voice, generated music and effects."""
from __future__ import annotations

import colorsys
from pathlib import Path
import subprocess
import time

import numpy as np

from ..formats.base import Actor, Mod, Timeline
from ..music import compose, normalize_loudness, pick_genome, render_sfx
from ..music.mix import mix, read_audio, write_wav
from ..voice import render_clip, sample_delivery
from ..creative import Sampler
from .camera import camera_at, sample_camera
from .gl import GL
from .intro import intro_actor
from .inflate import find_font, inflate_image, letter_is_legible, letter_picture, load_picture, sample_inflate
from .material import Material
from .motion import pose_at, sample_dance, spring_pop
from .overlay import SAFE_CENTER_X, SAFE_Y_MIN, TextBank, Transitions, readable_colours, text_ndc_size
from .perf import peak_memory_mb
from .stage import Ambient, ambient_picture, sample_stage
from .toy import ToyRenderer
from .xform import compose as mat_compose
from .xform import rot, scale, translate

FPS = 30
SR = 48000
LEAVE = 0.35
SILHOUETTE = Material(tint=(0.03, 0.03, 0.05), spec=0.0, rim=0.0, emit=0.0)


def _rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def build_audio(timeline: Timeline, work: Path, seed: int) -> tuple[Path, dict, object]:
    voice = np.zeros(int(timeline.duration * SR) + SR, dtype=np.float32)
    for n, event in enumerate(timeline.voice):
        clip = work / f"v{n}.wav"
        render_clip(Path(event.path), clip, sample_delivery(event.seed))
        audio = read_audio(clip)
        start = int(event.time * SR)
        voice[start:start + len(audio)] += audio[: len(voice) - start]
    voice = voice[: int(timeline.duration * SR)]
    genome = pick_genome([], seed)
    track = compose(genome, timeline.duration, key_moment=timeline.duration - 2.5)
    events = list(timeline.sfx) + [(0.15 + 0.4 * i, "pop") for i in range(3)]
    sfx = render_sfx(events, Sampler(seed), timeline.duration)
    raw = work / "mix_raw.wav"
    write_wav(raw, mix(voice, track.audio, sfx))
    final = work / "mix.wav"
    loudness = normalize_loudness(raw, final)
    return final, {"loudness": loudness, "bpm": genome.bpm, "root": genome.root, "progression": genome.progression, "timbres": genome.timbres()}, track


class MeshBank:
    def __init__(self, toy: ToyRenderer, root: Path, stage, seed: int) -> None:
        self.toy, self.root, self.stage, self.seed = toy, root, stage, seed
        self.font = find_font(root)
        self.cache: dict[tuple, tuple] = {}
        self.assets: dict[str, Path] = {}
        self.legible = True

    def register(self, assets) -> None:
        self.assets = {a.key: a.image for a in assets}

    def get(self, actor: Actor) -> tuple:
        key = (actor.mesh, actor.eyes)
        if key not in self.cache:
            kind, _, name = actor.mesh.partition(":")
            hues = self.stage.accent_hues
            if kind == "obj":
                mesh = inflate_image(load_picture(self.assets[name]), sample_inflate(abs(hash((name, self.seed))) % 100000, eyes=actor.eyes), self.seed, 1.0)
            elif kind == "letter":
                colour = _rgb(hues[ord(name) % len(hues)] + 0.5, 0.75, 0.95)
                mesh = inflate_image(letter_picture(name, self.font, colour), sample_inflate(ord(name) + self.seed, eyes=False), self.seed, 1.0, res=160)
                self.legible = self.legible and letter_is_legible(mesh)
            else:
                mesh = inflate_image(ambient_picture("confetti"), sample_inflate(1, eyes=False), 1, 1.0, res=48)
            size = mesh.size()
            self.cache[key] = (self.toy.upload(mesh), float(min(actor.height / size[1], actor.width / size[0])))
        return self.cache[key]


def _enter(actor: Actor, t: float) -> tuple[float, float, float]:
    """(scale factor, dx, dy) of the entrance animation at time t."""
    u = t - actor.t0
    if actor.enter == "none":
        return 1.0, 0.0, 0.0
    if actor.enter == "drop":
        k = min(1.0, u / 0.6)
        bounce = 0.18 * abs(np.sin(u * 9.0)) * np.exp(-u * 3.0) if u > 0.6 else 0.0
        return min(1.0, u * 4.0), 0.0, 3.5 * (1 - k) ** 2 + bounce
    if actor.enter in ("slide_l", "slide_r"):
        k = min(1.0, max(0.0, u / 0.8))
        return min(1.0, max(0.0, u * 5.0)), (-3.0 if actor.enter == "slide_l" else 3.0) * (1 - k) ** 2, 0.0
    return spring_pop(u), 0.0, 0.0


def _leave(actor: Actor, t: float, style: str) -> float:
    if actor.leave == "none":
        return 1.0
    u = min(1.0, max(0.0, (t - (actor.t1 - LEAVE)) / LEAVE))
    if style == "bounce_out":
        return float(max(0.0, (1 - u * u) * (1 + 0.2 * np.sin(2 * np.pi * u))))
    return 1.0 - u


def render_timeline(root: Path, timeline: Timeline, assets, out: Path, draft: bool = False) -> dict:
    started = time.time()
    seed = timeline.seed
    work = out.parent / f".{out.stem}_work"
    work.mkdir(parents=True, exist_ok=True)
    audio_path, audio_info, track = build_audio(timeline, work, seed)
    spb = 60.0 / audio_info["bpm"]
    audio_done = time.time()

    width, height = (540, 960) if draft else (1080, 1920)
    gl = GL(width, height, 4)
    toy = ToyRenderer(gl)
    stage, cam, dance = sample_stage(seed), sample_camera(seed), sample_dance(seed)
    toy.set_lights(stage.lights)
    ambient = Ambient(stage, seed)
    ambient_gpu = toy.upload(ambient.mesh)
    bank = MeshBank(toy, root, stage, seed)
    bank.register(assets)
    text_bank = TextBank(gl.ctx, find_font(root))
    transitions = Transitions(gl.ctx, width / height)
    fill, outline = readable_colours(stage.mid)
    accent = stage.accent_hues[0]
    cover = colorsys.hsv_to_rgb(accent % 1.0, 0.55, 0.95)
    intro = []
    for i, char in enumerate("ABC"):
        intro.append(intro_actor(bank, char, i, timeline.intro_style, timeline.intro_len))
    solid = Material(spec=0.55)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
           "-i", str(audio_path), "-vf", "vflip", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = int(timeline.duration * FPS)
    render_started = time.time()
    shown_text = 0
    for frame in range(frames):
        t = frame / FPS
        view, proj, eye = camera_at(cam, t, spb, width / height)
        toy.set_camera(view, proj, eye)
        gl.begin((*stage.mid, 1.0))
        toy.draw_sky(stage.top, stage.mid, stage.bot, stage.horizon, stage.glow, stage.glow_col, stage.layers, t)
        for item in ambient.items:
            x, y, z, spin = ambient.placement(item, t)
            toy.draw(ambient_gpu, mat_compose(translate(x, y, z), rot("y", spin), scale(item.size)), ambient.material(item))
        shadows = []
        if t < timeline.intro_len + 0.3:
            for actor, extra in intro:
                gpu, fit = bank.get(actor)
                appear, dx, dy = _enter(actor, t)
                leave = 1.0 - min(1.0, max(0.0, (t - (timeline.intro_len - LEAVE)) / LEAVE))
                size = fit * appear * leave
                if size > 0.01:
                    toy.draw(gpu, mat_compose(translate(actor.pos[0] + dx, actor.pos[1] + dy + 0.08 * np.sin(t * 6 + actor.pos[0]), 0), rot("z", extra * 6), rot("y", extra * 25 * np.sin(t * 3)), scale(size)), solid)
        for actor in timeline.actors:
            if not actor.t0 <= t < actor.t1:
                continue
            gpu, fit = bank.get(actor)
            appear, dx, dy = _enter(actor, t)
            leave = _leave(actor, t, timeline.transition_style)
            mod = actor.mod(t) if actor.mod else Mod()
            if mod.hidden:
                continue
            pose = pose_at(dance, t - actor.t0, spb) if actor.dance else None
            size = fit * appear * leave * mod.scale
            if size <= 0.01:
                continue
            sx = pose.sx if pose else 1.0
            sy = pose.sy if pose else 1.0
            model = mat_compose(
                translate(actor.pos[0] + dx + mod.dx, actor.pos[1] + dy + mod.dy + (pose.dy if pose else 0.0), actor.pos[2]),
                rot("y", (pose.turn if pose else 0.0) + mod.turn), rot("z", (pose.roll if pose else 0.0) + mod.roll),
                scale(size * sx, size * sy, size * sx),
            )
            if mod.silhouette:
                material = SILHOUETTE
            elif mod.tint:
                material = Material(tint=mod.tint, spec=0.55)
            else:
                material = solid
            toy.draw(gpu, model, material)
            if actor.mesh.startswith("obj"):
                shadows.append((actor.pos[0], 0.0, 0.5 * actor.width * leave, 0.3))
        toy.draw_floor(stage.floor, stage.floor2, stage.floor_kind, stage.floor_scale, stage.floor_reflect, shadows=shadows[:8])
        for cut in timeline.transitions:
            transitions.draw(timeline.transition_style, t, cut.time, cover)
        for ov in timeline.overlays:
            if not ov.t0 <= t < ov.t1 or not ov.text:
                continue
            colour_fill = ov.colour or fill
            tex, w_px, h_px = text_bank.texture(ov.text, ov.px, colour_fill, outline)
            u = t - ov.t0
            pop = spring_pop(u, 3.5, 7.0) if ov.style == "pop" else 1.0
            pulse = 1.0 + 0.07 * np.sin(u * 9.0) if ov.style == "pulse" else 1.0
            fade = min(1.0, (ov.t1 - t) / 0.15)
            w, h = text_ndc_size(w_px, h_px, max(0.01, pop) * pulse)
            cx = ov.x + SAFE_CENTER_X
            cy = max(ov.y, SAFE_Y_MIN + h / 2)
            toy.draw_overlay(tex, cx, cy, w, h, max(0.0, min(1.0, fade)))
            shown_text += 1
        gl.end()
        proc.stdin.write(gl.read_rgba().tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding the video")
    done = time.time()
    return {
        "output": str(out), "format": timeline.format_id, "layout": timeline.layout, "transition": timeline.transition_style, "intro": timeline.intro_style,
        "duration": round(timeline.duration, 1), "frames": frames, "resolution": f"{width}x{height}", "words": timeline.words,
        "participation_beats": len(timeline.participation), "audio_seconds": round(audio_done - started, 1), "render_seconds": round(done - render_started, 1),
        "total_seconds": round(done - started, 1), "peak_memory_mb": round(peak_memory_mb()), "loudness": audio_info["loudness"],
        "music": {k: audio_info[k] for k in ("bpm", "root", "progression", "timbres")}, "skipped": sorted(set(timeline.skipped)), "letters_legible": bank.legible,
        "stage": {"scheme": stage.scheme, "ambient": stage.ambient_kind, "floor": stage.floor_kind}, "camera": cam.style, "dance": dance.style,
        "track_beats": len(track.beats),
    }
