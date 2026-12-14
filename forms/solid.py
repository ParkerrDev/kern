"""Compact integer solids with a closed, outward-facing triangle mesh."""
import re
from dataclasses import dataclass, field
from fractions import Fraction

Point = tuple[int, int]
Vertex = tuple[int, int, int]
Face = tuple[int, int, int]
LIMIT = 1_000_000
MAX_POINTS = 128


def _integer(value):
    if type(value) is not int or abs(value) > 2 * LIMIT:
        raise ValueError("expected an integer from -2000000 through 2000000")
    return value


def _pair(point):
    if not isinstance(point, (list, tuple)) or len(point) != 2:
        raise ValueError("expected a pair of planar coordinates")
    return _integer(point[0]), _integer(point[1])


def _turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _intersect(a, b, c, d):
    for x, y, u, v in zip(a, b, c, d):
        if max(x, y) < min(u, v) or max(u, v) < min(x, y):
            return False
    return _turn(a, b, c) * _turn(a, b, d) <= 0 and _turn(c, d, a) * _turn(c, d, b) <= 0


def _outline(points):
    if not isinstance(points, (tuple, list)) or not 3 <= len(points) <= MAX_POINTS:
        raise ValueError(f"a profile requires 3 to {MAX_POINTS} points")
    ring = [_pair(p) for p in points]
    if ring[0] == ring[-1]:
        ring.pop()
    if len(ring) < 3 or len(set(ring)) != len(ring):
        raise ValueError("a profile requires distinct corners")

    edges = list(zip(ring, ring[1:] + ring[:1]))
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 2:]:
            if d != a and _intersect(a, b, c, d):
                raise ValueError("nonadjacent profile edges touch or cross")
    corners = []
    for i, (a, b) in enumerate(edges):
        prev = ring[i - 1]
        if _turn(prev, a, b):
            corners.append(a)
        elif any(not min(x, z) <= y <= max(x, z) for x, y, z in zip(prev, a, b)):
            raise ValueError("a profile edge doubles back")

    # A fixed winding and start also make the cap diagonals reproducible.
    area2 = sum(x * v - y * u for (x, y), (u, v) in edges)
    if not area2:
        raise ValueError("a profile must enclose area")
    if area2 < 0:
        corners.reverse()
    start = corners.index(min(corners))
    return tuple(corners[start:] + corners[:start])


def _contains(p, q, r, s):
    return _turn(p, q, s) >= 0 and _turn(q, r, s) >= 0 and _turn(r, p, s) >= 0


def _triangulate(points):
    ring = list(range(len(points)))
    while len(ring) > 3:
        for i, b in enumerate(ring):
            a, c = ring[i - 1], ring[(i + 1) % len(ring)]
            p, q, r = points[a], points[b], points[c]
            if _turn(p, q, r) <= 0:
                continue
            # Include the diagonal in the test to avoid a vertex on an unsplit edge.
            if any(_contains(p, q, r, points[j]) for j in ring if j not in (a, b, c)):
                continue
            yield a, b, c
            ring.pop(i)
            break
        else:
            raise ValueError("profile has no interior ear")
    yield tuple(ring)


def _faces(points):
    n = len(points)
    for a, b, c in _triangulate(points):
        yield c, b, a
        yield a + n, b + n, c + n
    for i in range(n):
        j = (i + 1) % n
        yield i, j, j + n
        yield i, j + n, i + n


@dataclass(frozen=True)
class Solid:
    profile: tuple[Point, ...]
    height: int
    z: int = 0
    tilt: Point = (0, 0)
    vertices: tuple[Vertex, ...] = field(init=False, repr=False)
    faces: tuple[Face, ...] = field(init=False, repr=False)

    @property
    def area2(self) -> int:
        return sum(x*v - y*u for (x, y), (u, v) in
                   zip(self.profile, self.profile[1:] + self.profile[:1]))

    @property
    def volume(self) -> Fraction:
        return Fraction(self.area2 * self.height, 2)

    def __post_init__(self):
        if _integer(self.height) <= 0:
            raise ValueError("height must be positive")
        z = _integer(self.z)
        dx, dy = _pair(self.tilt)
        base = _outline(self.profile)
        bottom = tuple((x, y, z) for x, y in base)
        top = tuple((x + dx, y + dy, z + self.height) for x, y in base)
        vertices = bottom + top
        if any(abs(value) > LIMIT for point in vertices for value in point):
            raise ValueError("vertex outside the coordinate limit of +/-1000000")
        object.__setattr__(self, "profile", base)
        object.__setattr__(self, "tilt", (dx, dy))
        object.__setattr__(self, "vertices", vertices)
        object.__setattr__(self, "faces", tuple(_faces(base)))


def extrude(points: tuple[Point, ...], height: int) -> Solid:
    return Solid(points, height)


def _number(text):
    if not re.fullmatch(r"0|-?[1-9][0-9]{0,6}", text):
        raise ValueError("expected a decimal integer without leading zeros")
    return _integer(int(text))


def _base(kind, values):
    if kind == "prism" and len(values) >= 7 and len(values) % 2:
        return tuple(zip(values[1::2], values[2::2])), values[0]
    if kind == "cube" and len(values) == 1:
        values *= 3
    elif kind not in ("box", "wedge") or len(values) != 3:
        raise ValueError("expected cube s, box w d h, wedge w d h or prism h x y ...")
    w, d, h = values
    if min(values) <= 0:
        raise ValueError("dimensions must be positive")
    if kind == "wedge":
        return ((0, 0), (w, 0), (0, d)), h
    return ((0, 0), (w, 0), (w, d), (0, d)), h


def parse(body: str) -> Solid:
    if not isinstance(body, str) or len(body) > 8192 or not body.isascii():
        raise ValueError("a solid body accepts up to 8192 ASCII characters")
    words = body.split()
    if not words or len(words) > 2 * MAX_POINTS + 9:
        raise ValueError("missing or oversized solid")
    tilt = (0, 0)
    x = y = z = 0
    if len(words) >= 3 and words[-3] == "tilt":
        tilt = tuple(map(_number, words[-2:]))
        del words[-3:]
    if len(words) >= 4 and words[-4] == "at":
        x, y, z = map(_number, words[-3:])
        del words[-4:]
    if not words:
        raise ValueError("missing solid before placement")
    points, h = _base(words[0], list(map(_number, words[1:])))
    return Solid(tuple((u + x, v + y) for u, v in points), h, z, tilt)


def _position(x: int, y: int, z: int) -> str:
    return f" at {x} {y} {z}" if x or y or z else ""


def _prism(s: Solid, x: int, y: int) -> str:
    coords = " ".join(f"{u-x} {v-y}" for u, v in s.profile)
    return f"prism {s.height} {coords}" + _position(x, y, s.z)


def encode(s: Solid, *, relative: bool = True) -> str:
    """Factor out a prism's common offset when that saves bytes."""
    p, h = s.profile, s.height
    x, y = p[0]
    w, d = p[1][0] - x, p[-1][1] - y
    if p == ((x, y), (x + w, y), (x + w, y + d), (x, y + d)):
        body = (f"cube {w}" if w == d == h else f"box {w} {d} {h}") + _position(x, y, s.z)
    elif p == ((x, y), (x + w, y), (x, y + d)):
        body = f"wedge {w} {d} {h}" + _position(x, y, s.z)
    else:
        body = _prism(s, 0, 0)
        if relative:
            # The coordinate span fits the input limit of two million.
            shifted = _prism(s, x, min(v for _, v in p))
            if len(shifted) < len(body):
                body = shifted
    dx, dy = s.tilt
    return body + (f" tilt {dx} {dy}" if dx or dy else "")


def obj(s: Solid) -> str:
    vertices = (f"v {x} {y} {z}" for x, y, z in s.vertices)
    faces = (f"f {a + 1} {b + 1} {c + 1}" for a, b, c in s.faces)
    return "\n".join((*vertices, *faces))


def from_obj(text: str) -> Solid:
    """Check the mesh first, then regenerate canonical indices and diagonals."""
    from .mesh import parse_obj
    result = parse_obj(text)
    shape = Solid(result.profile, result.height, result.z, result.tilt)
    if (shape.profile != result.profile or shape.area2 != result.area2 or
            2*shape.volume != 2*result.volume_whole + result.volume_half):
        raise ValueError("reconstructed solid differs from mesh")
    return shape
