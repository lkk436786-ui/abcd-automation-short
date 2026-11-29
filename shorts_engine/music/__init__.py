"""Procedural music for Shorts: a fresh track and matching sound effects for every video."""
from .genome import MusicGenome, distance, genome_vector, pick_genome, sample_genome
from .mix import duck_gain, mix, normalize_loudness
from .sequencer import Track, compose
from .sfx import KINDS, make_sfx, render_sfx

__all__ = [
    "KINDS", "MusicGenome", "Track", "compose", "distance", "duck_gain", "genome_vector", "make_sfx", "mix",
    "normalize_loudness", "pick_genome", "render_sfx", "sample_genome",
]
