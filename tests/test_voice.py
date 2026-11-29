import random
import shutil
import subprocess
from pathlib import Path

import pytest

from shorts_engine.catalog import Asset, scan_assets
from shorts_engine.voice import (
    build_filter,
    compose_beat,
    compose_script,
    render_clip,
    sample_delivery,
    scan_voice_library,
)
from shorts_engine.voice.delivery import MAX_PAN, MAX_PITCH_SEMITONES, MAX_TEMPO
from shorts_engine.voice.library import load_definitions

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def asset(name="apple", letter="a", takes=2):
    teacher = tuple(Path(f"{name}{i}.mp3") for i in range(1, takes + 1))
    student = tuple(Path(f"{name}s{i}.mp3") for i in range(1, takes + 1))
    return Asset(letter, name, name.title(), Path(f"{name}.png"), teacher[0], student[0], teacher, student)


def library(tmp_path, phrases=(), reactions=()):
    for folder, ids in (("phrases", phrases), ("reactions", reactions)):
        (tmp_path / "assets" / "voices" / folder).mkdir(parents=True, exist_ok=True)
        for i in ids:
            for take in (1, 2):
                (tmp_path / "assets" / "voices" / folder / f"{i}{take}.mp3").touch()
    return scan_voice_library(tmp_path)


def test_definitions_have_enough_phrases_and_reactions():
    data = load_definitions()
    assert len(data["phrases"]) >= 40 and len(data["reactions"]) >= 20
    for recipe in data["recipes"].values():
        for steps in recipe:
            for step in steps:
                for key in ("phrase", "reaction"):
                    for clip in step.get(key, []):
                        assert clip in data["phrases" if key == "phrase" else "reactions"], clip


def test_all_word_takes_are_scanned():
    real = scan_assets(Path(__file__).resolve().parents[1])
    if not any(a.teacher_takes for a in real):
        pytest.skip("no voice assets in this checkout")
    assert max(len(a.teacher_takes) for a in real) >= 2


def test_unrecorded_phrases_are_skipped_not_invented(tmp_path):
    lib = library(tmp_path)
    script = compose_beat("teach_word", asset(), lib, random.Random(1))
    assert {s.kind for s in script.segments} <= {"word", "pause"}
    assert script.skipped


def test_recorded_phrases_appear_and_scripts_differ(tmp_path):
    lib = library(tmp_path, ["look", "what_is_this", "can_you_say_it", "lets_say_together", "your_turn", "great_job", "super", "well_done"], ["yay", "wow", "ooh"])
    sigs = {compose_script([("teach_word", asset())], lib, random.Random(seed)).signature() for seed in range(60)}
    assert len(sigs) > 15
    assert any("phrase:" in sig for sig in sigs)


def test_missing_letter_clips_fall_back_to_teach_word(tmp_path):
    lib = library(tmp_path)
    script = compose_beat("letter_sound", asset(), lib, random.Random(2))
    assert not any(s.kind in ("letter_name", "letter_sound") for s in script.segments)
    assert any("used teach_word" in note for note in script.skipped)


def test_takes_rotate_instead_of_repeating(tmp_path):
    lib = library(tmp_path)
    rng = random.Random(3)
    last: dict[str, Path] = {}
    first = [s for s in compose_beat("teach_word", asset(), lib, rng, last).segments if s.role == "teacher"]
    second = [s for s in compose_beat("teach_word", asset(), lib, rng, last).segments if s.role == "teacher"]
    if first and second:
        assert first[-1].path != second[0].path


def test_word_without_any_voice_cannot_be_composed(tmp_path):
    silent = Asset("z", "zebra", "Zebra", Path("z.png"), None, None)
    with pytest.raises(ValueError):
        compose_beat("teach_word", silent, library(tmp_path), random.Random(1))


def test_assumed_library_plans_every_phrase():
    lib = scan_voice_library(Path("."), assume_recorded=True)
    script = compose_script([("guess_reveal", asset())], lib, random.Random(4))
    assert any(s.kind in ("phrase", "reaction") for s in script.segments) and not script.skipped


def test_delivery_is_always_bounded():
    for seed in range(2000):
        d = sample_delivery(seed)
        assert d.within_bounds()
        assert abs(d.tempo - 1) <= MAX_TEMPO + 1e-9 and abs(d.pitch) <= MAX_PITCH_SEMITONES and abs(d.pan) <= MAX_PAN


def test_delivery_actually_varies():
    assert len({sample_delivery(s).room for s in range(50)}) >= 3
    assert len({sample_delivery(s).tempo for s in range(50)}) > 40


def test_filter_chain_for_both_pitch_paths():
    d = sample_delivery(1)
    assert "rubberband" in build_filter(d, rubberband=True)
    fallback = build_filter(d, rubberband=False)
    assert "asetrate" in fallback and "atempo" in fallback and "pan=stereo" in fallback


@needs_ffmpeg
def test_rendered_clip_keeps_length_and_does_not_clip(tmp_path):
    source = tmp_path / "tone.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1.0", str(source)], check=True)
    for seed in range(6):
        d = sample_delivery(seed)
        target = tmp_path / f"out{seed}.wav"
        render_clip(source, target, d)
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(target)], check=True, stdout=subprocess.PIPE, text=True)
        length = float(out.stdout)
        expected = 1.0 / d.tempo + d.preroll
        assert abs(length - expected) < 0.08 + (0.3 if d.room == "echo" else 0.1)
        volume = subprocess.run(["ffmpeg", "-i", str(target), "-af", "volumedetect", "-f", "null", "-"], stderr=subprocess.PIPE, text=True).stderr
        assert float(volume.split("max_volume:")[1].split("dB")[0]) <= -0.4
