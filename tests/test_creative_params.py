import ast
from pathlib import Path

import pytest

from shorts_engine.creative import P, Sampler

CREATIVE = Path(__file__).resolve().parents[1] / "shorts_engine" / "creative"
ALLOWED = {0, 1, -1, 2}


def creative_literals(source: str) -> list[int | float]:
    """Numeric literals outside a ``P(...)`` call and outside the allowlist."""
    tree = ast.parse(source)
    inside_p: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "P":
            inside_p.update(id(child) for child in ast.walk(node))
    return [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool)
        and id(node) not in inside_p and node.value not in ALLOWED
    ]


def test_sampler_is_seeded_and_logged():
    p = P("hue", 0.0, 360.0)
    a, b = Sampler(7), Sampler(7)
    assert a.get(p) == b.get(p)
    assert "hue" in a.log
    assert Sampler(7).get(p) != Sampler(8).get(p)


def test_choices_and_integer_ranges():
    s = Sampler(1)
    assert s.get(P("mode", choices=["a", "b"])) in {"a", "b"}
    assert 3 <= s.get(P("n", 3, 10, integer=True)) <= 10


@pytest.mark.parametrize("bad", [{"low": 1.0}, {"low": 5.0, "high": 1.0}, {"choices": []}, {"low": 0.0, "high": 1.0, "choices": ["x"]}])
def test_invalid_param_rejected(bad):
    with pytest.raises(ValueError):
        P("x", **bad)


def test_lint_detects_hardcoded_creative_numbers():
    assert creative_literals("speed = 0.37") == [0.37]
    assert creative_literals("speed = s.get(P('speed', 0.2, 0.9))") == []


def test_no_creative_literals_in_creative_package():
    offenders = {}
    for path in CREATIVE.rglob("*.py"):
        if path.name == "params.py":
            continue
        found = creative_literals(path.read_text(encoding="utf-8"))
        if found:
            offenders[path.name] = found
    assert not offenders, f"creative numeric literals must use P(): {offenders}"
