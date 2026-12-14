"""Recover a single straight extrusion from an independently ordered integer OBJ mesh."""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
import re

MAX_BYTES = 65536
MAX_COORD = 1000000
INTEGER = re.compile(r"0|-?[1-9][0-9]{0,6}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Measurements:
    profile: tuple[tuple[int, int], ...]
    height: int
    z: int
    tilt: tuple[int, int]
    area2: int
    volume_whole: int
    volume_half: int


def orient(a, b, c):
    return (a[0]-c[0])*(b[1]-c[1]) - (b[0]-c[0])*(a[1]-c[1])


def arcs(face):
    return zip(face, face[1:] + face[:1])


def check_projection(edges):
    # Each segment joins two different vertices. No intervening vertex
    # can lie on it, including one from an adjacent collinear edge.
    segments = list({tuple(sorted(edge)) for edge in edges})
    points = {p for edge in segments for p in edge}
    for a, b in segments:
        for p in points:
            if p != a and p != b and orient(a, b, p) == 0:
                require(not (a < p < b), "unsplit cap edge")
    for (a, b), (c, d) in combinations(segments, 2):
        if orient(a, b, c)*orient(a, b, d) < 0 and orient(c, d, a)*orient(c, d, b) < 0:
            raise ValueError("crossed cap edges")


def cap(triangles, count):
    require(len(triangles) == count - 2, "incorrect cap triangle count")
    area = 0
    edges = set()
    for face in triangles:
        signed = orient(*face)
        require(signed > 0, "inverted or degenerate cap")
        area += signed
        for pair in arcs(face):
            require(pair not in edges, "repeated directed cap edge")
            edges.add(pair)
    boundary = [(a, b) for a, b in edges if (b, a) not in edges]
    follow = dict(boundary)
    require(len(boundary) == len(follow) == len(set(follow.values())) == count
            and follow.keys() == set(follow.values()), "incomplete cap boundary")
    start = min(follow)
    p = start
    ring = []
    for _ in range(count):
        require(p in follow, "multiple boundary cycles")
        ring.append(p)
        p = follow.pop(p)
    require(p == start, "open cap")
    for i, point in enumerate(ring):
        require(orient(ring[i-2], ring[i-1], point) != 0, "redundant corner")
    check_projection(edges)
    return tuple(ring), area


def cycle(a, b, c):
    # Cyclic permutations preserve a triangle's orientation.
    return min((a, b, c), (b, c, a), (c, a, b))


def check_walls(walls, bottom, top, z, upper):
    require(len(walls) == 2*len(bottom), "incorrect side count")
    for i in range(len(bottom)):
        a, b = (*bottom[i-1], z), (*bottom[i], z)
        c, d = (*top[i], upper), (*top[i-1], upper)
        # Either diagonal can split this quadrilateral.
        if cycle(a, b, c) in walls:
            pair = cycle(a, b, c), cycle(a, c, d)
        else:
            pair = cycle(a, b, d), cycle(b, c, d)
        require(all(f in walls for f in pair), "incorrect wall or winding")
        walls.difference_update(pair)
    require(not walls, "extra wall faces")


def measure(vertices, faces):
    """Check zero-based triangles without relying on the compiler's triangulation."""
    require(6 <= len(vertices) <= 256 and len(vertices) % 2 == 0, "invalid vertex count")
    n = len(vertices)//2
    require(len(faces) == 4*n-4, "invalid face count")
    require(all(len(v) == 3 and all(type(x) is int and abs(x) <= MAX_COORD for x in v)
                for v in vertices), "invalid vertex")
    points = tuple(map(tuple, vertices))
    require(len(set(points)) == 2*n, "duplicate vertex")
    heights = {v[2] for v in points}
    require(len(heights) == 2, "expected two horizontal rings")
    z, upper = sorted(heights)
    require(sum(p[2] == z for p in points) == n, "unequal rings")
    edges = Counter()
    caps = {z: [], upper: []}
    walls = set()
    six_volume = 0
    for face in faces:
        require(len(face) == 3 and all(type(i) is int and 0 <= i < 2*n for i in face)
                and len(set(face)) == 3, "invalid face indices")
        edges.update(arcs(face))
        a, b, c = (points[i] for i in face)
        # Integrate z over the signed xy projection. This does not use
        # the compiler's determinant expansion or the profile's height.
        six_volume += orient(a, b, c)*(a[2]+b[2]+c[2])
        if a[2] == b[2] == c[2]:
            triangle = a[:2], b[:2], c[:2]
            caps[a[2]].append(triangle if a[2] == upper else triangle[::-1])
        else:
            walls.add(cycle(a, b, c))
    require(all(k == 1 and edges[b, a] == 1 for (a, b), k in edges.items()),
            "each edge needs two opposing uses")
    bottom, base_area = cap(caps[z], n)
    top, top_area = cap(caps[upper], n)
    dx, dy = (u-x for u, x in zip(top[0], bottom[0]))
    require(tuple((x+dx, y+dy) for x, y in bottom) == top, "top is not a translation")
    check_walls(walls, bottom, top, z, upper)
    area2 = sum((a[0]-b[0])*(a[1]+b[1]) for a, b in arcs(bottom))
    height = upper-z
    require(area2 == base_area == top_area and six_volume == 3*height*area2,
            "inconsistent cap area or enclosed volume")
    whole, rem = divmod(six_volume, 6)
    return Measurements(bottom, height, z, (dx, dy), area2, whole, rem//3)


def decode_obj(text):
    """Read integer vertices followed by one-based triangular faces."""
    require(isinstance(text, str) and len(text) <= MAX_BYTES and text.isascii(),
            "expected at most 65536 ASCII bytes")
    vertices, faces = [], []
    for line in text.splitlines():
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        require(len(fields) == 4 and all(INTEGER.fullmatch(s) for s in fields[1:]),
                "expected three canonical integer fields")
        xyz = tuple(map(int, fields[1:]))
        if fields[0] == "v":
            require(not faces and len(vertices) < 256, "extra or misplaced vertex")
            vertices.append(xyz)
        else:
            require(fields[0] == "f" and len(faces) < 508, "expected a triangle")
            faces.append(tuple(i-1 for i in xyz))
    return tuple(vertices), tuple(faces)


def parse_obj(text):
    return measure(*decode_obj(text))
