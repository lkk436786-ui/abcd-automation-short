"""Create a headless OpenGL context and render one frame; exit 1 if that is impossible (used as a CI step)."""
from __future__ import annotations

from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    started = time.time()
    try:
        from shorts_engine.g3d.gl import GL, look_at, perspective
        from shorts_engine.g3d.material import Material
        from shorts_engine.g3d.primitives import sphere
        from shorts_engine.g3d.toy import ToyRenderer
        gl = GL(270, 480, 4)
        toy = ToyRenderer(gl)
        toy.set_camera(look_at((0, 1, 4), (0, 0.5, 0)), perspective(40, 270 / 480, 0.1, 50), (0, 1, 4))
        gl.begin((0.2, 0.3, 0.5, 1))
        toy.draw_sky((0.3, 0.5, 0.9), (0.7, 0.85, 1.0), (0.9, 0.95, 1.0))
        toy.draw(toy.upload(sphere(1.0).colored((1, 0.4, 0.2))), __import__("numpy").eye(4, dtype="float32"), Material())
        gl.end()
        frame = gl.read()
    except Exception as exc:  # noqa: BLE001
        print(f"GL UNAVAILABLE: {exc}", file=sys.stderr)
        return 1
    drawn = int((frame.reshape(-1, 3).std(axis=0) > 5).any())
    print(f"GL OK renderer={gl.info['renderer']} version={gl.info['version']} samples={gl.info['samples_used']} frame_has_content={bool(drawn)} in {time.time() - started:.2f}s")
    return 0 if drawn else 1


if __name__ == "__main__":
    raise SystemExit(main())
