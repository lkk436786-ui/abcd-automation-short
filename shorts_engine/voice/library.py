"""Scans recorded carrier phrases and reactions and loads the phrase/recipe definitions."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ..catalog import normalize_name, takes_by_key

DEFINITIONS = Path(__file__).with_name("phrases.yaml")


@dataclass
class VoiceLibrary:
    phrases: dict[str, dict[str, Any]]
    reactions: dict[str, dict[str, Any]]
    recipes: dict[str, list[list[dict[str, Any]]]]
    phrase_takes: dict[str, list[Path]] = field(default_factory=dict)
    reaction_takes: dict[str, list[Path]] = field(default_factory=dict)
    letter_names: dict[str, list[Path]] = field(default_factory=dict)
    letter_sounds: dict[str, list[Path]] = field(default_factory=dict)
    assumed: bool = False

    def available(self, clip_id: str) -> bool:
        return self.assumed or bool(self.phrase_takes.get(clip_id) or self.reaction_takes.get(clip_id))

    def coverage(self) -> dict[str, tuple[int, int]]:
        """(recorded, total) for phrases, reactions, letter names and letter sounds."""
        return {
            "phrases": (sum(1 for k in self.phrases if self.phrase_takes.get(k)), len(self.phrases)),
            "reactions": (sum(1 for k in self.reactions if self.reaction_takes.get(k)), len(self.reactions)),
            "letter_names": (len(self.letter_names), 26),
            "letter_sounds": (len(self.letter_sounds), 26),
        }


def load_definitions() -> dict[str, Any]:
    return yaml.safe_load(DEFINITIONS.read_text(encoding="utf-8"))


def scan_voice_library(project_root: Path, assume_recorded: bool = False) -> VoiceLibrary:
    """Reads the definitions and finds recordings under assets/voices/{phrases,reactions,letters}."""
    data = load_definitions()
    voices = project_root / "assets" / "voices"
    by_phrase = takes_by_key(voices / "phrases")
    by_reaction = takes_by_key(voices / "reactions")
    names = takes_by_key(voices / "letters" / "names")
    sounds = takes_by_key(voices / "letters" / "sounds")
    return VoiceLibrary(
        phrases=data["phrases"], reactions=data["reactions"], recipes=data["recipes"],
        phrase_takes={k: by_phrase[normalize_name(k)] for k in data["phrases"] if normalize_name(k) in by_phrase},
        reaction_takes={k: by_reaction[normalize_name(k)] for k in data["reactions"] if normalize_name(k) in by_reaction},
        letter_names={k: v for k, v in names.items() if len(k) == 1},
        letter_sounds={k: v for k, v in sounds.items() if len(k) == 1},
        assumed=assume_recorded,
    )
