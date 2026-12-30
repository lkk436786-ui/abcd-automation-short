from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


def normalize_name(value: str) -> str:
    stem = Path(value).stem.lower().strip()
    stem = re.sub(r"(?:[ _-]*\d+)$", "", stem)
    return re.sub(r"[^a-z0-9]+", "", stem)


def display_name(value: str) -> str:
    return re.sub(r"[_-]+", " ", value).strip().title()


@dataclass(frozen=True)
class Asset:
    letter: str
    key: str
    name: str
    image: Path
    teacher_voice: Path | None
    student_voice: Path | None
    teacher_takes: tuple[Path, ...] = ()
    student_takes: tuple[Path, ...] = ()
    images: tuple[Path, ...] = ()       # every picture of this word (apple.png, apple_2.png, ...); ``image`` is the first
    videos: tuple[Path, ...] = ()       # real footage indexed by word, when available

    @property
    def pictures(self) -> tuple[Path, ...]:
        return self.images or (self.image,)


def _files_by_key(folder: Path) -> dict[str, Path]:
    if not folder.exists():
        return {}
    result: dict[str, Path] = {}
    for path in folder.iterdir():
        if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".m4a"}:
            result.setdefault(normalize_name(path.stem), path)
    return result


def takes_by_key(folder: Path) -> dict[str, list[Path]]:
    """Every recorded take per word (apple1.mp3, apple2.mp3, ...), sorted by file name."""
    if not folder.exists():
        return {}
    result: dict[str, list[Path]] = {}
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in {".wav", ".mp3", ".m4a"}:
            result.setdefault(normalize_name(path.stem), []).append(path)
    return result


def _variant_order(path: Path) -> tuple[int, str]:
    """apple.png first, then apple_2.png, apple-3.png, ... by their number."""
    match = re.search(r"(\d+)$", path.stem)
    return (int(match.group(1)) if match else 0, path.name)


def _letter_folder(root: Path, letter: str) -> Path:
    """Resolve asset folders on both case-sensitive and case-insensitive hosts."""
    for candidate in (root / letter, root / letter.upper()):
        if candidate.is_dir():
            return candidate
    return root / letter


def scan_assets(project_root: Path) -> list[Asset]:
    root = project_root / "assets"
    image_root = root / "real_png"
    teacher_root = root / "voices" / "teacher"
    student_root = root / "voices" / "student_voice"
    assets: list[Asset] = []
    letter_dirs = [
        path for path in image_root.iterdir()
        if path.is_dir() and len(path.name) == 1 and path.name.isalpha()
    ] if image_root.is_dir() else []
    for letter_dir in sorted(letter_dirs, key=lambda path: path.name.lower()):
        letter = letter_dir.name.lower()
        teachers = _files_by_key(_letter_folder(teacher_root, letter))
        students = _files_by_key(_letter_folder(student_root, letter))
        teacher_takes = takes_by_key(_letter_folder(teacher_root, letter))
        student_takes = takes_by_key(_letter_folder(student_root, letter))
        pictures: dict[str, list[Path]] = {}
        for image in sorted(letter_dir.iterdir()):
            if image.is_file() and image.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                pictures.setdefault(normalize_name(image.stem), []).append(image)
        for key, images in pictures.items():
            images.sort(key=_variant_order)
            # apple.png, apple_2.png, apple-3.png ... are pictures of one word: one Asset, several looks to rotate through
            first = images[0]
            name = display_name(re.sub(r"(?:[ _-]*\d+)$", "", first.stem) or first.stem)
            video_roots = (project_root / "downloaded_videos" / letter.upper() / key,
                           project_root / "downloaded_videos" / letter / key)
            videos = tuple(sorted({p.resolve() for folder in video_roots if folder.is_dir()
                                   for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".m4v", ".webm"}}, key=lambda p: p.name.lower()))
            assets.append(Asset(letter, key, name, first, teachers.get(key), students.get(key),
                                 tuple(teacher_takes.get(key, ())), tuple(student_takes.get(key, ())), tuple(images), videos))
    return assets
