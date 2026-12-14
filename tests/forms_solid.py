"""Independent geometry and OBJ checks for compact solids."""
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path

from forms.icon import parse as icon
from forms.solid import Solid, encode, extrude, obj, parse

FIXTURES = Path(__file__).resolve().parents[1] / "forms/solids"
VOLUME = {
    "brick": 2304, "channel": 264, "cross": 72, "cube": 1728, "diamond": 192,
    "house": 240, "octagon": 882, "slant": 72, "stairs": 190, "wedge": Fraction(135, 2),
}


def normal(a, b, c):
    x, y, z = (j - i for i, j in zip(a, b))
    u, v, w = (j - i for i, j in zip(a, c))
    return y*w - z*v, z*u - x*w, x*v - y*u


class Solids(unittest.TestCase):
    def check_mesh(self, solid, volume):
        points = []
        triangles = []
        for line in obj(solid).splitlines():
            kind, a, b, c = line.split()
            if kind == "v":
                points.append((int(a), int(b), int(c)))
            else:
                self.assertEqual(kind, "f")
                face = tuple(int(v) - 1 for v in (a, b, c))
                self.assertTrue(all(0 <= i < len(points) for i in face))
                triangles.append(face)
        self.assertEqual(tuple(points), solid.vertices)
        self.assertEqual(tuple(triangles), solid.faces)
        self.assertEqual(len(set(points)), len(points))
        directed = Counter()
        six_volume = 0
        for i, j, k in triangles:
            directed.update(((i, j), (j, k), (k, i)))
            a, b, c = points[i], points[j], points[k]
            n = normal(a, b, c)
            self.assertNotEqual(n, (0, 0, 0))
            six_volume += sum(x*y for x, y in zip(a, n))
            if a[2] == b[2] == c[2]:
                self.assertGreater(n[2] if a[2] > solid.z else -n[2], 0)
        for edge, count in directed.items():
            self.assertEqual(count, 1)
            self.assertEqual(directed[edge[::-1]], 1)
        self.assertEqual(len(points) - len(directed)//2 + len(triangles), 2)
        self.assertEqual(Fraction(six_volume, 6), volume)

    def test_fixtures(self):
        for name, expected in VOLUME.items():
            with self.subTest(name=name):
                s = parse((FIXTURES / f"{name}.solid").read_text())
                self.check_mesh(s, expected)
                self.assertEqual(parse(encode(s)), s)
                for start in range(len(s.profile)):
                    rotated = s.profile[start:] + s.profile[:start]
                    self.assertEqual(Solid(rotated[::-1], s.height, s.z, s.tilt), s)

    def test_compact_placement(self):
        # The two minimum coordinates need not occur at the same vertex.
        body = "prism 7 0 2 3 0 6 4 2 5 at -902314 815027 -5 tilt 3 -6"
        s = parse(body)
        self.assertEqual(encode(s), body)
        previous = encode(s, relative=False)
        self.assertLess(len(body), len(previous))
        self.assertEqual(parse(previous), s)
        self.assertEqual(encode(parse(previous)), body)
        for name in VOLUME:
            fixture = parse((FIXTURES/f"{name}.solid").read_text())
            self.assertEqual(encode(fixture), encode(fixture, relative=False))

    def test_placement(self):
        s = parse("wedge 4 6 8 at -3 -2 -1 tilt -5 4")
        self.assertEqual(s.vertices, ((-3, -2, -1), (1, -2, -1), (-3, 4, -1),
                                      (-8, 2, 7), (-4, 2, 7), (-8, 8, 7)))
        self.check_mesh(s, 96)

    def test_polygon_extrusion(self):
        p = ((4, 1), (4, 0), (2, 0), (0, 0), (0, 4), (4, 4), (4, 1))
        self.assertEqual(encode(extrude(p, 4)), "cube 4")
        # A fan from the first vertex would fill part of this U-shaped opening.
        u = extrude(((0, 0), (8, 0), (8, 7), (7, 7), (7, 1), (1, 1), (1, 7), (0, 7)), 5)
        self.check_mesh(u, 100)
        for face in u.faces:
            points = [u.vertices[i] for i in face]
            if all(z == 5 for _, _, z in points):
                self.assertTrue(all(y <= 1 for _, y, _ in points) or
                                all(x <= 1 for x, _, _ in points) or
                                all(x >= 7 for x, _, _ in points))

    def test_from_icon(self):
        outline = icon("M0 0H8V3H5V6H0Z")
        s = extrude(outline.polygon, 4)
        self.assertEqual(s, parse("prism 4 0 0 8 0 8 3 5 3 5 6 0 6"))
        self.check_mesh(s, (8*3 + 5*3)*4)
        self.assertEqual(encode(extrude(icon("R2 3 4 6").polygon, 4)), "box 4 6 4 at 2 3 0")
        with self.assertRaises(ValueError):
            extrude(icon("O10 10 5").polygon, 4)

    def test_limits_and_exact_arithmetic(self):
        large = parse("cube 2000000 at -1000000 -1000000 -1000000")
        self.check_mesh(large, 8 * 10**18)
        self.assertEqual(parse(encode(large)), large)
        thin = extrude(((0, 0), (1000000, 999999), (999999, 999998)), 1)
        self.check_mesh(thin, Fraction(1, 2))
        ring = tuple((x, x*x) for x in range(128))
        self.assertEqual(len(extrude(ring, 1).vertices), 256)
        with self.assertRaises(ValueError):
            extrude(ring + ((128, 128*128),), 1)

    def test_rejected_profiles(self):
        for points in (
            ((0, 0), (2, 0), (1, 0)),
            ((0, 0), (1, 1), (0, 0)),
            ((0, 0), (2, 0), (1, 1), (2, 0), (1, 2)),
            ((0, 0), (2, 0), (1, 0), (2, 2), (0, 2)),
            ((0, 0), (3, 0), (3, 3), (1, 0), (0, 2)),
            ((0, 0), (3, 3), (0, 3), (1, 0)),
            ((0, 0), (1, 0), (0, True)),
            ((0, 0), (1, 0), (0, 1.5)),
        ):
            with self.subTest(points=points), self.assertRaises(ValueError):
                extrude(points, 1)

    def test_rejected_syntax_and_limits(self):
        for body in ("", "at 0 0 0", "tilt 0 0", "cube", "cube 1 2 3", "cube 01",
                     "wedge 0 1 1", "box 1 -1 1", "prism -1 0 0 1 0 1 1", "prism 1 0 0 1 0 1 1 5",
                     "cube 1 at 1 2", "box 1 2 3 tilt 0 1 at 0 0 0", "cube 1000001",
                     "cube 1 at 0 0 1000000", "cube 1 tilt 1000000 0", "cube 1 at -2000001 0 0",
                     "cube 1.0", "cube 1; cube 2", "cube ١", "cube 1" + " " * 8192):
            with self.subTest(body=body[:50]), self.assertRaises(ValueError):
                parse(body)
