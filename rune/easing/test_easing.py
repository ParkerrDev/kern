"""Replay upstream Rune's easing and tweens through the Kern kernel.

reference.txt comes from replay.rs at the pinned revision. Progress, handles,
eased values and slopes are integers where 2^30 is 1.0; positions are 1/64
point, velocities 1/64 point per second and times microseconds.

  c x1 y1 x2 y2 x y slope       CubicBezier::eval_with_slope, f32 bits
  s x n position y              Easing::Steps(n, position).eval, f32 bits
  t start target d kind p1 p2 p3 p4 t0
  r target d kind p1 p2 p3 p4 t0 value velocity
                                Animated::animate_to on a tween, after
                                sampling the value and velocity it starts from
  p now value velocity          Animated::sample and velocity, f32 points

Kern solves x(t) = x exactly where Rune runs f32 Newton and bisection steps.
Every cubic case is checked twice. Against the exact curve, Kern must land
within 2^-25 of y(t) for a t whose x is within 2^-26 of the input (or at t = x
when Rune's first Newton test accepts it). Against Rune, the gap must fit
Rune's own error: its solver stops at an x error of 1e-7, and its f32
polynomial and coefficient rounding is bounded by 2^-22 times the sum of the
coefficient magnitudes. Ends, steps and f32 rounding must match exactly.
"""

import math
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

BAD = -4611686018427387904
ONE = 1 << 30
UNIT = 2.0 ** -30
INVALID = [
    (0, 1 << 41, 0, 0, 0, 0, 0), (0, 0, (1 << 32) + 1, 0, 0, 0, 0), (0, 0, 0, 0, 0, 0, 2),
    (0, 0, 0, 0, 0, -(1 << 41), 1), (1, 0, 65536, 1, 0), (1, 0, 3, 4, 0), (1, 0, 3, 1, 2),
    (2, 3, 0, 0, 0, 0, 64, 0, 150000, 0, 0), (2, 0, 0, 0, 0, 0, (1 << 24) + 1, 0, 150000, 0, 0),
    (2, 0, 0, 0, 0, 0, 64, (1 << 36) + 1, 150000, 0, 0), (2, 0, 0, 0, 0, 0, 64, 0, 999, 0, 0),
    (2, 2, 65536, 0, 0, 0, 64, 0, 150000, 0, 0), (2, 1, 0, (1 << 32) + 1, 0, 0, 64, 0, 150000, 0, 1),
    (3, 1 << 60, 0), (4, 0, 0),
]


def f32(v):
    return struct.unpack('<f', struct.pack('<f', v))[0]


def unbits(h):
    return struct.unpack('<f', struct.pack('<I', int(h, 16)))[0]


def f32_fraction(fr):
    """The correctly rounded f32 of a non-negative fraction."""
    if fr == 0:
        return 0.0
    e = fr.numerator.bit_length() - fr.denominator.bit_length() - 24
    while fr / Fraction(2) ** e >= 1 << 24:
        e += 1
    while fr / Fraction(2) ** e < 1 << 23:
        e -= 1
    m = fr / Fraction(2) ** e
    q = m.numerator // m.denominator
    if m - q > Fraction(1, 2) or (m - q == Fraction(1, 2) and q % 2):
        q += 1
    return float(q * Fraction(2) ** e)


def args(*values):
    return (*values, *([0] * (11 - len(values))))


def bez(a1, a2, t):
    u = 1 - t
    return 3 * u * u * t * a1 + 3 * u * t * t * a2 + t * t * t


def dbez(a1, a2, t):
    u = 1 - t
    return 3 * (u * u * a1 + 2 * u * t * (a2 - a1) + t * t * (1 - a2))


def coefficients(a1, a2):
    c = 3 * a1
    b = 3 * (a2 - a1) - c
    return 1 - c - b, b, c


def solve(a1, a2, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(64):
        mid = (lo + hi) / 2
        if bez(a1, a2, mid) <= x:
            lo = mid
        else:
            hi = mid
    return lo


def window(a1, b1, a2, b2, x, eps, steps=32):
    """y and dy/dx over every t whose x lies within eps of x, and the least |dx|."""
    lo, hi = solve(a1, a2, x - eps), solve(a1, a2, x + eps)
    ys, ss, least = [], [], math.inf
    for k in range(steps + 1):
        t = lo + (hi - lo) * k / steps
        ys.append(bez(b1, b2, t))
        dx, dy = dbez(a1, a2, t), dbez(b1, b2, t)
        least = min(least, abs(dx))
        if dx != 0:
            ss.append(dy / dx)
    return min(ys), max(ys), min(ss, default=0.0), max(ss, default=0.0), least


def at(a1, b1, a2, b2, t):
    dx, dy = dbez(a1, a2, t), dbez(b1, b2, t)
    s = (0.0 if dy == 0 else math.copysign(1000.0, dy)) if abs(dx) < 1e-6 else dy / dx
    return bez(b1, b2, t), s


def check_cubic(case, yk, sk):
    c, yu, su = case
    a1 = min(max(f32(c[0] / ONE), 0.0), 1.0)
    a2 = min(max(f32(c[2] / ONE), 0.0), 1.0)
    b1, b2, x = f32(c[1] / ONE), f32(c[3] / ONE), f32(c[4] / ONE)
    y, s = yk * UNIT, sk * UNIT
    if x <= 0 or x >= 1:
        assert yk == (0 if x <= 0 else ONE) and yu == (0.0 if x <= 0 else 1.0), (c, yk, yu)
        # Kern emulates Rune's f32 dx and dy here and divides exactly; Rune
        # rounds the quotient to f32, and Kern truncates it to 2^-30.
        assert abs(s - su) <= abs(su) * 2 ** -24 + 2 * UNIT, (c, s, su)
        return 'edge'
    # Kern against the exact curve: at t = x when Rune's first Newton test
    # holds, otherwise at the root. Near the 1e-7 test either is allowed.
    residual = abs(bez(a1, a2, x) - x)
    options = []
    if residual < 1e-7 + 2 ** -26:
        options.append(at(a1, b1, a2, b2, x) + (None,))
    if residual >= 1e-7 - 2 ** -26:
        options.append(window(a1, b1, a2, b2, x, 2 ** -26))
    # Kern's Bernstein weights are floored to 2^-30, so its x' and y' carry up
    # to 2^-25 and 2^-21 of error, which a small x' magnifies in the slope.
    def near(st, lo, hi, dx):
        slack = 2 ** -20 * max(1, abs(st)) + (2 ** -21 + abs(st) * 2 ** -25) / max(dx - 2 ** -25, 2 ** -40)
        return lo - slack <= s <= hi + slack or (dx < 1e-6 + 2 ** -25 and s in (0.0, 1000.0, -1000.0))
    ok = False
    for opt in options:
        if opt[-1] is None:
            yt, st, _ = opt
            dx, dy = abs(dbez(a1, a2, x)), dbez(b1, b2, x)
            if dx < 1e-6 - 2 ** -24 and abs(dy) > 2 ** -40:
                ok |= abs(y - yt) <= 2 ** -25 and s == math.copysign(1000.0, dy)
            else:
                ok |= abs(y - yt) <= 2 ** -25 and near(st, st, st, dx)
        else:
            ylo, yhi, slo, shi, least = opt
            ok |= ylo - 2 ** -25 <= y <= yhi + 2 ** -25 and near(max(abs(slo), abs(shi)), slo, shi, least)
    assert ok, ('exact', c, y, s, options)
    # Kern against Rune, within Rune's solver stop and f32 rounding.
    ax, bx, cx = coefficients(a1, a2)
    ay, by, cy = coefficients(b1, b2)
    noise_x = 2 ** -22 * (abs(ax) + abs(bx) + abs(cx) + 1)
    noise_y = 2 ** -22 * (abs(ay) + abs(by) + abs(cy) + 1)
    ylo, yhi, slo, shi, least = window(a1, b1, a2, b2, x, 1e-7 + noise_x + 2 ** -26)
    assert ylo - noise_y - 2 ** -25 <= yu <= yhi + noise_y + 2 ** -25, ('rune y', c, yu, ylo, yhi)
    assert abs(y - yu) <= yhi - ylo + noise_y + 2 ** -24, ('gap', c, y, yu)
    dnoise_x = 2 ** -22 * (3 * abs(ax) + 2 * abs(bx) + abs(cx) + 1)
    dnoise_y = 2 ** -22 * (3 * abs(ay) + 2 * abs(by) + abs(cy) + 1)
    if least < 1e-6 + dnoise_x or su in (0.0, 1000.0, -1000.0) and least < 1e-6 + 2 * dnoise_x:
        return 'flat'
    slack = (dnoise_y + max(abs(slo), abs(shi)) * dnoise_x) / (least - dnoise_x)
    assert slo - slack <= su <= shi + slack, ('rune slope', c, su, slo, shi, slack)
    return 'inner'


def check_steps(case, num, den):
    (x, n, pos), yu = case
    assert 0 <= num <= den and f32_fraction(Fraction(num, den)) == yu, (case, num, den)
    xf = f32(x / ONE)
    if 0 < xf < 1:
        exact = math.floor(Fraction(x, ONE) * max(n, 1)) if x < ONE else None
        return exact is not None and math.floor(Fraction(xf) * max(n, 1)) != exact
    return False


def load():
    cubic, steps, scenes = [], [], []
    for line in (HERE / 'reference.txt').read_text().splitlines():
        w = line.split()
        if w[0] == 'c':
            cubic.append(([int(v) for v in w[1:6]], unbits(w[6]), unbits(w[7])))
        elif w[0] == 's':
            steps.append(([int(v) for v in w[1:4]], unbits(w[4])))
        elif w[0] == 't':
            scenes.append(([int(v) for v in w[1:]], []))
        else:
            scenes[-1][1].append((w[0], w[1:]))
    return cubic, steps, scenes


def replay(run, scene):
    """Mirror Animated: one tween layer, sampled through Kern. Each retarget
    starts the next layer from Rune's own value and velocity at that moment."""
    (start, target, d, kind, p1, p2, p3, p4, t0), events = scene
    layer = (kind, p1, p2, p3, p4, start - target, 0, d, t0)
    rows, stopped = [], None

    def sample(now):
        k, q1, q2, q3, q4, a, v, dd, s0 = layer
        o = run(*args(2, k, q1, q2, q3, q4, a, v, dd, now - s0, 0))
        w = run(*args(2, k, q1, q2, q3, q4, a, v, dd, now - s0, 1))
        if o == BAD or w == BAD:
            assert abs(a) > 1 << 24 or abs(v) > 1 << 36, ('rejected in range', layer)
            return None
        return o, w

    for tag, w in events:
        now = int(w[7] if tag == 'r' else w[0])
        got = sample(now)
        if got is None:
            stopped = layer
            break
        ux, uv = (unbits(w[8]), unbits(w[9])) if tag == 'r' else (unbits(w[1]), unbits(w[2]))
        rows.append((target + got[0], got[1], ux * 64, uv * 64, layer, now, target))
        if tag == 'r' and int(w[0]) != target:
            nt, nd, nk, q1, q2, q3, q4 = map(int, w[:7])
            layer = (nk, q1, q2, q3, q4, round(ux * 64) - nt, round(uv * 64), nd, now)
            target = nt
    return rows, stopped


def check_tweens(run, scenes):
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda s: replay(run, s), scenes))
    samples = parked = 0
    for rows, _ in results:
        for x, v, ux, uv, layer, now, target in rows:
            kind, a, vel, d, s0 = layer[0], layer[5], layer[6], layer[7], layer[8]
            # Seeds are Rune's state rounded to whole units, which a steep
            # slope magnifies in the velocity by up to half a unit of offset.
            scale = abs(a) * (1 + max(abs(layer[2]), abs(layer[4])) * UNIT) + abs(vel) * d / 1e6
            assert abs(x - ux) <= 2 + scale * 2 ** -20, ('position', layer, now, x, ux)
            pull = max(abs(v), abs(uv)) + abs(a) * 1e6 / d + abs(vel)
            seed = 0.5 * max(abs(v), abs(uv)) / max(abs(a), 1)
            assert abs(v - uv) <= 2 + pull * 2 ** -16 + seed, ('velocity', layer, now, v, uv)
            samples += 1
            parked += kind == 2 and now - s0 >= d and round(ux) != target
    return samples, parked, sum(1 for _, stop in results if stop)


def test_easing():
    cubic, steps, scenes = load()
    for program in programs(HERE / 'easing.kn', build_timeout=600):
        program.check('rejected', [(a, BAD) for a in map(lambda t: args(*t), INVALID)])
        full = program.arch == 'x86_64'
        run = program.value
        values = [v for k in range(1, 61) for v in (1 << k, (1 << k) + 1, (1 << k) - 1, 3 << max(k - 2, 0), -(5 << max(k - 3, 0)))]
        values = [v for v in values if abs(v) < 1 << 53]
        for v in values:
            assert run(*args(3, v)) == int(f32(float(v))), v
        cases = cubic if full else cubic[::8]
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda a: run(*a), [args(0, *c, f) for c, _, _ in cases for f in (0, 1)]))
        kinds = [check_cubic(case, got[2 * n], got[2 * n + 1]) for n, case in enumerate(cases)]
        rows = steps if full else steps[::8]
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda a: run(*a), [args(1, *c, f) for c, _ in rows for f in (0, 1)]))
        rounded = sum(check_steps(case, got[2 * n], got[2 * n + 1]) for n, case in enumerate(rows))
        samples, parked, stopped = check_tweens(run, scenes if full else scenes[::8])
        print(f"{program.arch} easing matched {len(cases)} cubic cases ({kinds.count('edge')} ends, "
              f"{kinds.count('flat')} at a clamped slope), {len(rows)} steps bit for bit "
              f"({rounded} floored after f32 rounding), {len(values)} f32 roundings and "
              f"{samples} tween samples ({parked} parked one step short, {stopped} scenes left the range)")


if __name__ == '__main__':
    test_easing()
