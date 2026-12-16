"""Frozen public sampling frame and differently structured answer checks."""

import bisect
from collections import Counter
from functools import lru_cache
from itertools import accumulate, combinations, groupby, pairwise
import math
import random
import string
import zlib

from evaluation.field import cases as field

ADDED = {
    "Checksums": "adler fletcher isbn",
    "Bit operations": "ones trailing mirror",
    "Ordering": "insertion inversions select_k",
    "Search": "lower_bound first_pair find_wild",
    "Geometry": "area diameter manhattan",
    "Finance": "drawdown trades interest",
    "Graphs": "components reach max_degree",
    "Scheduling": "makespan waiting backlog",
    "Statistics": "squared dot variance",
    "Encoding": "run_bytes varint delta",
    "Combinatorics": "catalan choose partition",
    "Modular arithmetic": "residue inverse polynomial",
    "Letters": "caesar pangram vowels",
    "State machines": "walk carpark debounce",
    "Filtering": "convolution autocorr threshold",
    "Histograms": "unique mode collisions",
}
TASKS = {
    **field.TASKS,
    **{task: group for group, tasks in ADDED.items() for task in tasks.split()},
}
LIMITS = dict(
    ones=16777215,
    trailing=16777215,
    mirror=16777215,
    varint=99999999,
    catalan=22,
    choose=512,
    partition=128,
    residue=1024,
    inverse=1008,
)
NUMERIC = field.NUMERIC | set(LIMITS)


def inputs(t):
    rng = random.Random("matched/1/" + t)
    if t in LIMITS:
        top = LIMITS[t]
        return list(
            map(
                str,
                [1, top, top - 1, 2, 5, 8] + [rng.randint(1, top) for _ in range(34)],
            )
        )
    alpha = string.ascii_lowercase if TASKS[t] == "Letters" else string.digits
    rows = []
    for i in range(40):
        n = 12 if t == "isbn" else (2, 4, 8, 16, 24, 32, 48, 64)[i % 8]
        row = rng.choices(alpha, k=n)
        if i < 2:
            row = [alpha[0 if i == 0 else -1]] * n
        if t == "pangram" and i == 7:
            row[:26] = alpha
        if t == "lower_bound":
            row.sort()
        rows.append("".join(row))
    return rows


@lru_cache(None)
def partitions(n, k):
    if n == 0:
        return 1
    if k == 0 or n < 0:
        return 0
    return partitions(n, k - 1) + partitions(n - k, k)


def reference(t, s):
    if t in LIMITS:
        n = int(s)
        if t == "ones":
            return n.bit_count()
        if t == "trailing":
            return (n & -n).bit_length() - 1
        if t == "mirror":
            return int(f"{n:024b}"[::-1], 2)
        if t == "varint":
            return math.ceil(n.bit_length() / 7)
        if t == "catalan":
            return math.comb(2 * n, n) // (n + 1)
        if t == "choose":
            return math.comb(n, 5)
        if t == "partition":
            return partitions(n, n) % 1000003
        if t == "residue":
            return math.factorial(n) % 1000003
        if t == "inverse":
            return pow(n, -1, 1009)
    b = s.encode()
    x = [i - 48 for i in b]
    n = len(x)
    pairs = list(zip(x[::2], x[1::2]))
    if t == "adler":
        return zlib.adler32(b)
    if t == "fletcher":
        return 256 * (sum(accumulate(b)) % 255) + sum(b) % 255
    if t == "isbn":
        return -(sum(x) + 2 * sum(x[1::2])) % 10
    if t == "insertion":
        return sum(i * v for i, v in enumerate(sorted(b)))
    if t == "inversions":
        return sum(a > c for a, c in combinations(x, 2))
    if t == "select_k":
        return sorted(x)[n // 2]
    if t == "lower_bound":
        return bisect.bisect_left(x, 5)
    if t == "first_pair":
        return s.find("37")
    if t == "find_wild":
        return next((i for i in range(n - 2) if x[i] == x[i + 2] != x[i + 1]), -1)
    if t == "area":
        return abs(
            sum((a - c) * (v + w) for (a, v), (c, w) in pairwise(pairs + pairs[:1]))
        )
    if t == "diameter":
        return max(
            (round(math.dist(a, c) ** 2) for a, c in combinations(pairs, 2)), default=0
        )
    if t == "manhattan":
        return sum(abs(a - c) for a, c in zip(x, x[2:]))
    if t == "drawdown":
        return max([0] + [a - c for a, c in combinations(x, 2)])
    if t == "trades":
        return sum(max(0, c - a) for a, c in pairwise(x))
    if t == "interest":
        p = 10000
        for v in x:
            p = p * (100 + v) // 100
        return p
    if t in ("components", "reach"):
        graph = [{i} for i in range(10)]
        for a, c in pairs:
            graph[a].add(c)
            if t == "components":
                graph[c].add(a)
        for k in range(10):
            for row in graph:
                if k in row:
                    row.update(graph[k])
        if t == "reach":
            return int(9 in graph[0])
        return len(set(map(frozenset, graph)))
    if t == "max_degree":
        return max(Counter(x).values())
    if t == "makespan":
        slots = [0, 0]
        for v in x:
            slots[slots.index(min(slots))] += v
        return max(slots)
    if t == "waiting":
        return sum(v * (n - i - 1) for i, v in enumerate(x))
    if t == "backlog":
        return max(
            sum(x[i:j]) - 5 * (j - i) for j in range(n + 1) for i in range(j + 1)
        )
    if t == "squared":
        return sum((a - c) ** 2 for a, c in pairs)
    if t == "dot":
        return sum(a * c for a, c in pairs)
    if t == "variance":
        return sum((a - c) ** 2 for a, c in combinations(x, 2))
    if t == "run_bytes":
        return 2 * len(list(groupby(x)))
    if t == "delta":
        d = [c - a for a, c in pairwise([0] + x)]
        return (
            sum(((v << 1) ^ (v >> 31)) * 19**i for i, v in enumerate(reversed(d)))
            % 1000003
        )
    if t == "polynomial":
        return sum(v * 31**i for i, v in enumerate(reversed(b))) % 65537
    if t == "caesar":
        import codecs

        return (
            sum(
                (ord(c) - 97) * 26**i
                for i, c in enumerate(reversed(codecs.decode(s, "rot13")))
            )
            % 1000003
        )
    if t == "pangram":
        return int(len(set(s)) == 26)
    if t == "vowels":
        return sum(s.count(c) for c in "aeiou")
    if t == "walk":
        return next(
            (
                i
                for i, v in enumerate(accumulate(1 if a > 4 else -1 for a in x), 1)
                if not v
            ),
            -1,
        )
    if t == "carpark":
        v = 0
        for a in x:
            v = max(0, min(8, v + (1 if a >= 5 else -1)))
        return v
    if t == "debounce":
        selected = []
        for i, a in enumerate(x):
            if a > 4 and (not selected or i - selected[-1] >= 3):
                selected.append(i)
        return len(selected)
    if t == "convolution":
        return sum((c - a) ** 2 for a, c in pairwise([v - u for u, v in pairwise(x)]))
    if t == "autocorr":
        return sum((a - 5) * (c - 5) for a, c in zip(x, x[3:]))
    if t == "threshold":
        return sum(a < 5 < c or a > 5 > c for a, c in pairwise(x))
    if t == "unique":
        return len(set(x))
    if t == "mode":
        return min(x, key=lambda a: (-x.count(a), a))
    if t == "collisions":
        return sum(math.comb(v, 2) for v in Counter(x).values())
    raise KeyError(t)


@lru_cache(None)
def cases(task):
    if task in field.TASKS:
        return field.fixtures(task)
    return [(s, reference(task, s)) for s in inputs(task)]
