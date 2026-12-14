#!/usr/bin/env python3
"""Example external veto. Recover planform from OBJ, solve both halves with 95 modes."""
from collections import defaultdict
from math import cos, pi, sin
from pathlib import Path
import sys


def full_span(chords, n=95):
    stations = sorted(chords)
    b = stations[-1]-stations[0]
    area = sum((y-x)*(chords[x]+chords[y])/2 for x, y in zip(stations, stations[1:]))
    # Full-span Fourier collocation. Multiply rows by sin(theta) before elimination.
    rows = []
    for i in range(1, n+1):
        t = i*pi/(n+1)
        y = b/2*cos(t)
        k = next(j for j, edge in enumerate(stations) if edge >= y)
        left, right = stations[k-1:k+1]
        chord = ((y-left)*chords[right]+(right-y)*chords[left])/(right-left)
        mu = pi*chord/(2*b)
        rows.append([sin(j*t)*(sin(t)+mu*j) for j in range(1, n+1)] + [mu*sin(t)])
    for i in range(n):
        pivot = max(range(i, n), key=lambda j: abs(rows[j][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        row = [v/rows[i][i] for v in rows[i]]
        for j in range(n):
            if j != i:
                f = rows[j][i]
                rows[j] = [a-f*b for a, b in zip(rows[j], row)]
        rows[i] = row
    a = [r[-1] for r in rows]
    drag = 0.6**2*area/(pi*b*b)*sum(i*(x/a[0])**2 for i, x in enumerate(a, 1))
    return area, round(drag*1e9)


def check(path):
    widths = defaultdict(list)
    for line in path.read_text().splitlines():
        if line.startswith("v "):
            x, y, _ = map(float, line.split()[1:])
            widths[y].append(x)
    if min(widths) != -6000 or max(widths) != 6000:
        return 0, 0, 0
    area, cost = full_span({y: max(x)-min(x) for y, x in widths.items()})
    _, control = full_span({-6000: 1500, 6000: 1500})
    return int(abs(area-18000000) < .1 and cost <= control), cost, round(area)


if __name__ == "__main__":
    print(*check(Path(sys.argv[1])))
