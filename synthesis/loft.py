"""Bounded Kern recipes for closed lofts. Input and OBJ coordinates use millimetres."""
from dataclasses import dataclass
from itertools import product
from math import copysign, cos, pi, sin, sqrt

if __package__:
    from . import data as kn
else:
    import data as kn

require = kn.require
FIELDS = ("x", "width", "floor", "roof")
SIDES = 48


def table(rows, columns):
    require(isinstance(rows, list) and rows and all(tuple(r) == columns for r in rows),
            "expected table columns " + " ".join(columns))
    return [tuple(r.values()) for r in rows]


@dataclass(frozen=True)
class Recipe:
    kind: str
    values: tuple
    keep: tuple = ()
    ranges: tuple = ()

    @classmethod
    def read(cls, raw):
        data = kn.load(raw)
        ranges = data.pop("vary", None)
        keep = data.pop("cargo", ())
        require(len(data) == 1 and set(data) <= {"body", "wing", "params"},
                "expected one wing, body or params declaration")
        kind, shape = data.popitem()
        if kind == "wing":
            require(isinstance(shape, tuple) and 4 <= len(shape) <= 19 and not keep,
                    "wing needs span, area and 2 to 17 chord weights")
            values = shape
        elif kind == "params":
            require(isinstance(shape, tuple) and 1 <= len(shape) <= 128 and not keep,
                    "expected 1 to 128 generator parameters")
            values = shape
        else:
            stations = table(shape, FIELDS)
            require(2 <= len(stations) <= 33, "expected 2 to 33 body stations")
            values = tuple(x for row in stations for x in row)
            require(isinstance(keep, tuple) and (not keep or len(keep) == 5 and
                    values[0] <= keep[0] < keep[1] <= values[-4] and keep[2] > 0 and
                    keep[3] < keep[4]), "invalid cargo box")
        axes = () if ranges is None else tuple(table(ranges, ("at", "lo", "hi", "step")))
        require(len(axes) <= 16 and len({a[0] for a in axes}) == len(axes), "bad or repeated axis")
        low, high = list(values), list(values)
        for i, lo, hi, step in axes:
            require(0 <= i < len(values) and 0 < step <= hi-lo and (hi-lo) % step == 0 and
                    lo <= values[i] <= hi and (values[i]-lo) % step == 0, "invalid search grid")
            require(kind == "params" or (i >= 2 if kind == "wing" else i % 4 != 0),
                    "span, area and station x are fixed")
            low[i], high[i] = lo, hi
        if kind == "wing":
            require(100 <= values[0] <= 100000 and 1 <= values[1] <= 10**10 and
                    min(low[2:]) >= 1 and max(high[2:]) <= 10000, "invalid span, area or chord")
            require(10 <= values[1]/values[0] <= 50000, "invalid mean chord")
        elif kind == "body":
            require(max(map(abs, low+high)) <= 100000 and
                    all(a < b for a, b in zip(values[::4], values[4::4])),
                    "expected bounded increasing stations")
            require(all(low[i+1] > 0 and high[i+2] < low[i+3] for i in range(0, len(values), 4)),
                    "width and height must stay positive")
        return cls(kind, values, keep, axes)

    def encode(self):
        if self.kind != "body":
            return kn.vector(self.kind, self.values)
        return kn.table("body", FIELDS, zip(*[iter(self.values)]*4))

    def grid(self):
        sizes, start, count = [], 0, 1
        for i, lo, hi, step in self.ranges:
            sizes.append(1+(hi-lo)//step)
            start += count*((self.values[i]-lo)//step)
            count *= sizes[-1]
        require(count < 2**62, "more than 62 bits of geometry choices")
        return sizes, start, count

    def decode(self, index):
        require(index >= 0, "negative shape index")
        result = list(self.values)
        for i, lo, hi, step in self.ranges:
            index, value = divmod(index, 1+(hi-lo)//step)
            result[i] = lo + step*value
        require(index == 0, "shape index out of bounds")
        return Recipe(self.kind, tuple(result), self.keep)

    def chords(self):
        span, area, *weights = self.values
        scale = area*(len(weights)-1)/(span*(sum(weights)-(weights[0]+weights[-1])/2))
        return [scale*w for w in weights]


def section(angle):
    # Closed trailing edge, symmetric 12 percent four-digit thickness distribution.
    x = (1-cos(angle))/2
    t = .6*(.2969*sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
    return x-.25, t if angle <= pi else -t


def rounded(x):
    return 0.0 if abs(x) < 1e-12 else copysign(sqrt(abs(x)), x)


ANGLES = tuple(2*pi*i/SIDES for i in range(SIDES))
FOIL = tuple(section(a) for a in ANGLES)
OVAL = tuple((rounded(cos(a)), rounded(sin(a))) for a in ANGLES)


def rings(recipe):
    if recipe.kind == "wing":
        chords = recipe.chords()
        n = len(chords)-1
        for i in range(-n, n+1):
            c, y = chords[abs(i)], recipe.values[0]*i/(2*n)
            yield [(x*c, y, z*c) for x, z in FOIL], (0, y, 0)
    else:
        for x, width, bottom, top in zip(*[iter(recipe.values)]*4):
            z = (top+bottom)/2
            yield [(x, u*width/2, z+v*(top-bottom)/2) for u, v in OVAL], (x, 0, z)


def normal(a, b, c):
    x, y, z = b[0]-a[0], b[1]-a[1], b[2]-a[2]
    u, v, w = c[0]-a[0], c[1]-a[1], c[2]-a[2]
    return y*w-z*v, z*u-x*w, x*v-y*u


def dot(a, b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]


def contains(triangles, vertices, keep, begin, end):
    # Conservative per-slab half-space check against the actual triangulated skin.
    x0, x1, w, z0, z1 = keep
    lo, hi = max(x0, begin), min(x1, end)
    if lo >= hi:
        return True
    corners = list(product((lo, hi), (-w/2, w/2), (z0, z1)))
    for i, j, k in triangles:
        a = vertices[i]
        n = normal(a, vertices[j], vertices[k])
        if max(dot(n, p) for p in corners) > dot(n, a) + 1e-6:
            return False
    return True


@dataclass
class Mesh:
    vertices: list
    faces: list
    fits: bool

    def measure(self, audit=False):
        area = six = 0.0
        links = [{} for _ in self.vertices] if audit else None
        for i, j, k in self.faces:
            a, b, c = self.vertices[i], self.vertices[j], self.vertices[k]
            n = normal(a, b, c)
            weight = sqrt(dot(n, n))
            require(weight > 0, "degenerate triangle")
            area += weight
            six += dot(a, n)
            if audit:
                for u, v, w in ((i, j, k), (j, k, i), (k, i, j)):
                    require(v not in links[u], "duplicate directed edge")
                    links[u][v] = w
        if audit:
            check_links(links)
        require(six > 0, "inverted mesh")
        length, width, height = (round(max(q)-min(q)) for q in zip(*self.vertices))
        return dict(volume=round(six/6), skin=round(area/2), length=length, width=width, height=height)

    def obj(self):
        return ("".join(f"v {x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in self.vertices)
                + "".join(f"f {i+1} {j+1} {k+1}\n" for i, j, k in self.faces))


def check_links(links):
    # A closed oriented surface has one cyclic fan around each vertex.
    for i, ring in enumerate(links):
        require(ring and all(i in links[j] for j in ring), "unused vertex or open edge")
        v = next(iter(ring))
        seen = set()
        while v not in seen:
            seen.add(v)
            require(v in ring, "open vertex fan")
            v = ring[v]
        require(len(seen) == len(ring) and v == next(iter(ring)), "multiple vertex fans")
    reached, stack = {0}, [0]
    while stack:
        for j in links[stack.pop()]:
            if j not in reached:
                reached.add(j)
                stack.append(j)
    require(len(reached) == len(links), "disconnected mesh")


def mesh(recipe, generator=None):
    require((recipe.kind == "params") == (generator is not None),
            "supply --generator only with list params")
    if generator is not None:
        return generate(recipe, generator)
    sections = list(rings(recipe))
    vertices = [tuple(round(v, 6) for v in p) for ring, _ in sections for p in ring]
    first = len(vertices)
    vertices.extend((sections[0][1], sections[-1][1]))
    faces, fits = [], True
    for row in range(len(sections)-1):
        start = len(faces)
        for k in range(SIDES):
            a, b = row*SIDES+k, row*SIDES+(k+1)%SIDES
            faces.extend(((a, b, b+SIDES), (a, b+SIDES, a+SIDES)))
        if recipe.keep:
            fits &= contains(faces[start:], vertices, recipe.keep,
                             sections[row][1][0], sections[row+1][1][0])
    end = first-SIDES
    for i in range(SIDES):
        j = (i+1)%SIDES
        faces.extend(((first, j, i), (first+1, end+i, end+j)))
    return Mesh(vertices, faces, fits)


def generate(recipe, source):
    """Only the fixed adapter below receives I/O authority."""
    body = """
    let meshV=vertices();
    let meshF=faces();
    if meshV<4 || meshV>4096 || meshF<4 || meshF>8192 { fail("invalid mesh size"); }
    number(1,meshV); byte(1,32); number(1,meshF); byte(1,10);
    var meshI=0;
    while meshI<meshV {
      number(1,vertex(meshI,0)); byte(1,32);
      number(1,vertex(meshI,1)); byte(1,32);
      number(1,vertex(meshI,2)); byte(1,10);
      meshI=meshI+1;
    }
    meshI=0;
    while meshI<meshF {
      number(1,corner(meshI,0)); byte(1,32);
      number(1,corner(meshI,1)); byte(1,32);
      number(1,corner(meshI,2)); byte(1,10);
      meshI=meshI+1;
    }
    """
    header, *rows = kn.materialize(recipe.encode()+source, body, pure=True)
    count, triangles = header
    points, faces = rows[:count], rows[count:]
    require(len(faces) == triangles and len(set(points)) == count, "missing or duplicate vertices")
    require(all(abs(v) <= 100000 for p in points for v in p), "coordinate exceeds 100000 mm")
    require(all(0 <= v < count for t in faces for v in t), "invalid vertex index")
    result = Mesh(points, faces, True)
    result.measure(audit=True)
    return result
