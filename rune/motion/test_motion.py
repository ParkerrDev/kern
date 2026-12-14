"""Check Rune's hello switch against the critical solution at every frame."""

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

TRACK = 160000
INVALID = -(2**63)


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def sample(x, v, target, frames):
    # Rune Layer::spring_unbounded, critical branch, elapsed time in seconds.
    t = frames / 60
    w = math.tau / 0.25
    a = x - target
    b = v + w * a
    decay = math.exp(-w * t)
    return (a + b * t) * decay, (v - w * b * t) * decay


def check(run):
    def advance(x, v, target):
        result = run(x, v, target, 0), run(x, v, target, 1)
        offset, speed = sample(x, v, target, 1)
        expected = target + int(offset), int(speed)
        require(result == expected, (x, v, target, result, expected))
        require(0 <= result[0] <= TRACK and abs(result[1]) <= 2_000_000, result)
        return result

    for value in (INVALID, 2**63 - 1):
        for index in range(4):
            args = [0, 0, 0, 0]
            args[index] = value
            require(run(*args) == INVALID, args)
    for x, v, t, c in [
        (-1, 0, 0, 0), (TRACK + 1, 0, 0, 1), (0, -81, 0, 0), (TRACK, 81, 0, 1),
        (80000, 2000001, 0, 0), (80000, -2000001, 0, 1),
        (0, 0, -1, 0), (0, 0, TRACK + 1, 1), (0, 0, 0, -1), (0, 0, 0, 2),
    ]:
        require(run(x, v, t, c) == INVALID, (x, v, t, c))
    for x, v in [(0, -80), (TRACK, 80), (80000, 2000000), (80000, -2000000)]:
        for target in (0, TRACK):
            advance(x, v, target)

    x = v = 0
    for frame in range(1, 67):
        previous = x
        x, v = advance(x, v, TRACK)
        offset, speed = sample(0, 0, TRACK, frame)
        require(previous <= x <= TRACK and v >= 0, (frame, x, v))
        require(abs(x - TRACK - offset) < 4 and abs(v - speed) < 40, (frame, x, v))
        if frame == 6:
            require(0 < x < TRACK, (frame, x))
    require((x, v) == (TRACK, 0), (x, v))

    # Retarget without resetting either component. Carry the analytic state
    # separately so errors cannot be erased by using Kern's previous sample.
    exact_x, exact_v = x, v
    for t in [0] * 3 + [TRACK] * 4 + [0, TRACK, TRACK // 3, 1] * 8 + [0] * 45:
        x, v = advance(x, v, t)
        residual, exact_v = sample(exact_x, exact_v, t, 1)
        exact_x = t + residual
        require(abs(x - exact_x) < 6 and abs(v - exact_v) < 60, (t, x, v))
    require((x, v) == (0, 0), (x, v))


def main():
    for program in programs(HERE / "spring.kn", build_timeout=15):
        check(program.value)
        print(f"motion {program.arch} passed")


if __name__ == "__main__":
    main()
