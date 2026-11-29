from pathlib import Path

import numpy as np
import pytest

from shorts_engine.creative import Sampler
from shorts_engine.g3d import primitives
from shorts_engine.g3d.camera import SHIFT_X, SHIFT_Y, beat_pulse, camera_at, sample_camera
from shorts_engine.g3d.inflate import InflateParams, inflate_image, letter_is_legible, letter_picture, sample_inflate
from shorts_engine.g3d.motion import pose_at, sample_dance, spring_pop
from shorts_engine.g3d.stage import AMBIENT_KINDS, Ambient, ambient_picture, sample_stage

ROOT = Path(__file__).resolve().parents[1]


def blob(size=120):
    yy, xx = np.mgrid[:size, :size]
    inside = (xx - size / 2) ** 2 + (yy - size / 2) ** 2 < (size * 0.4) ** 2
    rgba = np.zeros((size, size, 4), np.uint8)
    rgba[inside] = (200, 80, 60, 255)
    return rgba


FLAT = InflateParams(0.2, 0.7, 0.1, 0.9, 0.1, 0.0, 0.0, 0.0, 4.0, False, "solid")


def test_inflate_makes_a_closed_puffy_solid():
    mesh = inflate_image(blob(), FLAT, 1, 1.0)
    size = mesh.size()
    assert 0.9 < size[1] < 1.1 and size[2] > 0.15 and mesh.n_triangles > 500
    assert np.isfinite(mesh.pos).all() and mesh.col[:, 3].max() == 1.0
    assert mesh.pos[:, 2].min() < -0.1 < 0.1 < mesh.pos[:, 2].max()


def test_inflate_eyes_and_variation():
    a = inflate_image(blob(), sample_inflate(1, eyes=True), 1, 1.0)
    b = inflate_image(blob(), sample_inflate(2, eyes=False), 2, 1.0)
    assert a.n_vertices > b.n_vertices - 1 and a.size()[2] != b.size()[2]
    assert len({round(sample_inflate(s).thickness, 3) for s in range(30)}) == 30


def test_empty_picture_is_rejected():
    with pytest.raises(ValueError):
        inflate_image(np.zeros((40, 40, 4), np.uint8), FLAT)


def test_real_art_and_letters_inflate():
    from shorts_engine.g3d.inflate import find_font, load_picture
    apple = ROOT / "assets" / "real_png" / "A" / "apple.png"
    if not apple.exists() or apple.stat().st_size < 2000:
        pytest.skip("art library not checked out (LFS)")
    mesh = inflate_image(load_picture(apple), sample_inflate(3, eyes=False), 3, 1.0)
    assert mesh.n_triangles > 10000
    for char in "ABGQ":
        assert letter_is_legible(inflate_image(letter_picture(char, find_font(ROOT), (255, 120, 60)), FLAT, 1, 1.0, res=160))


def test_vendored_primitives_are_watertight():
    assert primitives.sphere(1.0, 12, 16).is_closed_manifold()


def test_stage_varies_and_is_deterministic():
    assert sample_stage(4) == sample_stage(4)
    assert len({sample_stage(s).scheme for s in range(40)}) == 4
    assert len({sample_stage(s).ambient_kind for s in range(60)}) == len(AMBIENT_KINDS)
    assert len({sample_stage(s).palette_family for s in range(60)}) >= 5


@pytest.mark.parametrize("kind", AMBIENT_KINDS)
def test_ambient_items_move_and_stay_bounded(kind):
    assert ambient_picture(kind)[..., 3].max() == 255
    stage = sample_stage(1)
    stage.ambient_kind = kind
    amb = Ambient(stage, 1)
    item = amb.items[0]
    ys = [amb.placement(item, t / 10)[1] for t in range(80)]
    assert len(set(np.round(ys, 2))) > 20 and -1 < min(ys) and max(ys) < 7


def test_camera_is_beat_pulsed_and_shifted_out_of_ui_zone():
    cam = sample_camera(2)
    view, proj, eye = camera_at(cam, 1.0, 0.5, 9 / 16)
    assert view.shape == proj.shape == (4, 4) and eye[2] > 3
    assert proj[0, 2] == pytest.approx(-SHIFT_X) and proj[1, 2] == pytest.approx(-SHIFT_Y)
    assert beat_pulse(0.0, 0.5) > beat_pulse(0.4, 0.5)
    assert len({sample_camera(s).style for s in range(30)}) == 4


def test_dance_is_periodic_with_the_beat_and_pop_overshoots():
    g = sample_dance(1)
    spb = 0.5
    a, b = pose_at(g, 0.3, spb), pose_at(g, 0.3 + spb * g.beats_per_move * 2, spb)
    assert a.dy == pytest.approx(b.dy, abs=1e-6) and a.sx == pytest.approx(b.sx, abs=1e-6)
    pops = [spring_pop(u / 100) for u in range(80)]
    assert pops[0] == 0.0 and max(pops) > 1.05 and pops[-1] == pytest.approx(1.0, abs=0.05)


def test_no_creative_numbers_leak_into_sampler_log():
    s = Sampler(1)
    sample_stage(1)
    assert s.log == {}


def test_headless_gl_renders_something():
    try:
        from shorts_engine.g3d.gl import GL, GLUnavailableError
        gl = GL(64, 64, 2)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no OpenGL here: {exc}")
    gl.begin((0.1, 0.2, 0.9, 1))
    gl.end()
    frame = gl.read()
    assert frame.shape == (64, 64, 3) and frame[..., 2].mean() > 150
    del GLUnavailableError
