from __future__ import annotations

import json
import hashlib
from pathlib import Path
import shutil
import subprocess

from .catalog import Asset
from .planner import ShortPlan
from .thumbnail import make_thumbnail


def _run(args: list[str]) -> None:
    result = subprocess.run(args, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        detail = result.stderr.strip().splitlines()[-8:]
        raise RuntimeError("FFmpeg failed: " + " | ".join(detail))


def _duration(path: Path, fallback: float = 1.8) -> float:
    try:
        result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return float(result.stdout.strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        return fallback


def _quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace("%", "\\%").replace("[", "\\[").replace("]", "\\]")


def _font() -> str:
    candidates = [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")]
    return str(next((item for item in candidates if item.exists()), candidates[0])).replace("\\", "/").replace(":", "\\:")


def _choose_file(folder: Path, index: int, suffixes: set[str]) -> Path | None:
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in suffixes) if folder.exists() else []
    return files[index % len(files)] if files else None


def _music_candidates(music_dir: Path, letter_index: int, preferred: str = "") -> list[Path]:
    suffixes = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
    files = sorted(p for p in music_dir.iterdir() if p.is_file() and p.suffix.lower() in suffixes) if music_dir.exists() else []
    if not files:
        return []
    n = len(files)
    ordered = [files[(letter_index + offset) % n] for offset in range(n)]
    first = [p for p in ordered if p.name == preferred]
    return first + [p for p in ordered if p.name != preferred]


_ACCENT_COLORS = ["FFD700", "FF6B35", "7BC67E", "4FC3F7", "FF8A80", "CE93D8"]

_ECHO_PARAMS = [
    (60, 0.40, 1.25),
    (45, 0.32, 1.28),
    (75, 0.45, 1.22),
    (55, 0.36, 1.30),
]


def _motion(anim: int, amp: float, period: float) -> tuple[str, str]:
    """Picture motion expressions; amp/period scale the original four wobbles."""
    a, p = amp, period
    if anim == 0:
        return f"80+{12 * a:.1f}*sin(2*PI*t/{1.2 * p:.2f})", f"720+{14 * a:.1f}*cos(2*PI*t/{1.5 * p:.2f})"
    if anim == 1:
        return f"80+{40 * a:.1f}*sin(2*PI*t/{1.0 * p:.2f})", f"720+{6 * a:.1f}*cos(2*PI*t/{2.0 * p:.2f})"
    if anim == 2:
        return f"80+{22 * a:.1f}*sin(2*PI*t/{1.4 * p:.2f})", f"720+{22 * a:.1f}*sin(2*PI*t/{2.8 * p:.2f})"
    return f"80+{8 * a:.1f}*sin(2*PI*t/{1.5 * p:.2f})", f"720+{20 * a:.1f}*abs(sin(PI*t/{0.55 * p:.2f}))"


def _scene(project_root: Path, asset: Asset, plan: ShortPlan, scene_index: int, output: Path) -> None:
    background_dir = project_root / "assets" / "backrounds"
    music_dir = project_root / "assets" / "back_musics"
    variant = plan.variant
    scene_cfg = variant.get("scenes", [])
    cfg = scene_cfg[scene_index] if scene_index < len(scene_cfg) else {}
    letter_index = ord(asset.letter.lower()) - ord('a') if asset.letter else 0
    bgs = variant.get("bgs", [])
    background = background_dir / bgs[scene_index] if scene_index < len(bgs) and (background_dir / bgs[scene_index]).exists() else None
    if background is None:
        background = _choose_file(background_dir, letter_index * 7 + plan.style_index * 13 + scene_index * 3, {".png", ".jpg", ".jpeg", ".webp"})
    music_list = _music_candidates(music_dir, letter_index, variant.get("music", ""))
    if (background is None and not asset.videos) or not music_list or asset.teacher_voice is None:
        raise RuntimeError(f"Missing background/music/teacher voice for {asset.name}")
    student = asset.student_voice or asset.teacher_voice
    teacher_duration = _duration(asset.teacher_voice, 1.8)
    student_duration = _duration(student, 1.4)
    student_start = teacher_duration + 0.30
    length = min(8.0, max(4.8, student_start + student_duration + 0.25)) + float(cfg.get("hold", 0.0))
    font = _font()
    accent = cfg.get("accent") or _ACCENT_COLORS[(letter_index + plan.style_index * 2) % len(_ACCENT_COLORS)]
    echo_delay, echo_decay, voice_vol = variant.get("echo") or _ECHO_PARAMS[plan.style_index % len(_ECHO_PARAMS)]
    music_vol = variant.get("music_vol", 0.22)
    ox, oy = _motion(int(cfg.get("anim", plan.style_index % 4)), float(cfg.get("amp", 1.0)), float(cfg.get("period", 1.0)))
    font_size, letter_y = int(cfg.get("font", 900)), int(cfg.get("letter_y", 100))
    letter_text = _quote(asset.letter.upper())
    footage = asset.videos
    audio_base = 1 if footage else 2
    if footage:
        digest = hashlib.sha256(f"{plan.signature}|{scene_index}".encode()).digest()
        clip = footage[int.from_bytes(digest[:4], "big") % len(footage)]
        start = int.from_bytes(digest[4:8], "big") % 7
        # Reframe the original pixels to portrait, then apply a small, natural color shift.
        # Crop position and grade are stable for this plan and vary between different clips/scenes.
        crop_x = ["iw/2-(ih*9/16)/2", "0", "iw-(ih*9/16)"][digest[8] % 3]
        saturation = 0.92 + digest[9] / 255 * 0.20
        brightness = (digest[10] / 255 - 0.5) * 0.06
        vf = (
            f"[0:v]trim=start={start},setpts=PTS-STARTPTS,scale=-2:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920:x='{crop_x}':y=(ih-1920)/2,eq=saturation={saturation:.3f}:brightness={brightness:.3f}[base];"
            f"[base]drawtext=fontfile='{font}':text='{letter_text}':fontcolor=0x{accent}:fontsize={font_size}:x=(w-text_w)/2:y={letter_y}:borderw=22:bordercolor=white[v];"
        )
        video_input = ["-stream_loop", "-1", "-i", str(clip)]
        video_loop = []
    else:
        vf = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bg];"
            "[1:v]format=rgba,scale=980:980:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=x={ox}:y={oy}[base];"
            f"[base]drawtext=fontfile='{font}':text='{letter_text}':fontcolor=0x{accent}:fontsize={font_size}:x=(w-text_w)/2:y={letter_y}:borderw=22:bordercolor=white[v];"
        )
        video_input = ["-loop", "1", "-framerate", "30", "-i", str(background)]
        video_loop = ["-loop", "1", "-i", str(asset.image)]
    vf += (
        f"[{audio_base}:a]aresample=48000,atrim=duration={teacher_duration:.3f},asetpts=PTS-STARTPTS,aecho=0.8:0.9:{echo_delay}:{echo_decay:.2f},volume={voice_vol:.2f},afade=t=out:st={max(0.0, teacher_duration-0.20):.3f}:d=0.20[teacher];"
        f"[{audio_base + 1}:a]aresample=48000,atrim=duration={student_duration:.3f},asetpts=PTS-STARTPTS,aecho=0.8:0.9:{echo_delay}:{echo_decay:.2f},volume={voice_vol:.2f},adelay={round(student_start * 1000)}:all=1[student];"
        f"[{audio_base + 2}:a]aresample=48000,volume={music_vol},atrim=duration={length:.3f},asetpts=PTS-STARTPTS[music];"
        f"[teacher][student]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,volume=1.0,apad,atrim=duration={length:.3f}[voicebus];"
        f"[music]apad,atrim=duration={length:.3f}[musicpad];"
        "[voicebus][musicpad]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]"
    )
    last_err: Exception = RuntimeError("No music candidates")
    for music in music_list:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *video_input, *video_loop,
            "-i", str(asset.teacher_voice), "-i", str(student), "-stream_loop", "-1", "-i", str(music),
            "-filter_complex", vf, "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}", "-r", "30", "-s", "1080x1920",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output),
        ]
        try:
            _run(cmd)
            return
        except RuntimeError as err:
            # Corrupt/invalid music file: try the next candidate.
            if "Invalid data" in str(err) or "Error opening input" in str(err) or "MPEG audio" in str(err):
                last_err = err
                continue
            raise
    raise last_err


def render_plan(project_root: Path, plan: ShortPlan, output: Path, keep_temporary: bool = False) -> dict:
    workdir = output.parent / f".{output.stem}_scenes"
    workdir.mkdir(parents=True, exist_ok=True)
    scenes: list[Path] = []
    for index, asset in enumerate(plan.assets):
        scene = workdir / f"scene-{index:02d}.mp4"
        _scene(project_root, asset, plan, index, scene)
        scenes.append(scene)
    concat = workdir / "concat.txt"
    concat.write_text("".join(f"file '{scene.as_posix()}'\n" for scene in scenes), encoding="utf-8")
    _run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", "-movflags", "+faststart", str(output)])
    thumbnail = make_thumbnail(output, output.with_suffix(".jpg"), workdir)
    manifest = {"signature": plan.signature, "title": plan.title, "theme": plan.theme, "output": str(output), "thumbnail": str(thumbnail), "assets": [asset.name for asset in plan.assets]}
    output.with_suffix(".json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if not keep_temporary:
        shutil.rmtree(workdir, ignore_errors=True)
    return manifest
