"""Integrate an independently logged whole-machine meter over one observed window."""

import csv
import math

from .report import digest


def integrate(rows, start, stop):
    if stop <= start:
        raise ValueError("empty measurement window")
    previous = None
    covered = 0
    joules = 0.0
    max_gap = 0
    for timestamp, watts in rows:
        if not math.isfinite(watts) or watts < 0:
            raise ValueError("invalid meter value")
        if previous:
            before, power = previous
            gap = timestamp - before
            if gap <= 0:
                raise ValueError("meter timestamps must increase")
            left, right = max(start, before), min(stop, timestamp)
            if left < right:
                max_gap = max(max_gap, gap)
                midpoint = ((left - before) + (right - before)) / (2 * gap)
                joules += (power + (watts - power) * midpoint) * ((right - left) / 1e9)
                covered += right - left
        previous = timestamp, watts
    if covered != stop - start or max_gap > min(stop - start, 2_000_000_000):
        raise ValueError("meter does not bracket run at sufficient cadence")
    return dict(
        measured="external meter, whole system during workload",
        estimated_joules=joules,
        mean_watts=joules * 1e9 / covered,
        max_gap_ns=max_gap,
        attribution_to_program=None,
    )


def wall(csv_path, window):
    start, stop = window["start_unix_ns"], window["stop_unix_ns"]
    if abs((stop - start) - (window["stop_ns"] - window["start_ns"])) > 5_000_000:
        raise ValueError("wall and monotonic durations disagree by over 5 ms")
    with csv_path.open(newline="") as f:
        reader = csv.reader(f)
        if next(reader, None) != ["unix_ns", "watts"]:
            raise ValueError("expected unix_ns,watts header")
        result = integrate(((int(t), float(p)) for t, p in reader), start, stop)
    return dict(result, meter_sha256=digest(csv_path))
