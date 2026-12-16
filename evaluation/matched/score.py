"""Language Index v1. The comparison field cannot change an entry's score."""

from math import isfinite
from statistics import fmean

from .analysis import FAMILIES
from .cases import TASKS

VERSION = 1
COLUMNS = ("index_score", "time_score", "memory_score", "source_score")


def program(costs, baseline):
    """A missing measure makes the program ineligible. Never renormalize weights."""
    if len(costs) != 6 or len(baseline) != 6:
        raise ValueError("expected two time measures, memory and three token counts")
    if not all(x is not None and isfinite(x) and x > 0 for x in (*costs, *baseline)):
        return None
    points = [100 * c / (c + x) for x, c in zip(costs, baseline)]
    categories = [fmean(points[:2]), points[2], fmean(points[3:])]
    return [fmean(categories), *categories]


def average(rows):
    values = list(rows)
    if not values or None in values:
        return None
    return [fmean(column) for column in zip(*values)]


def positions(scores):
    """Competition ranks at the published precision, leaving gaps after ties."""
    valid = {n: round(v[0], 2) for n, v in scores.items() if v is not None}
    order = sorted(valid, key=lambda n: (-valid[n], n))
    ranks = {}
    previous = None
    for i, name in enumerate(order, 1):
        if valid[name] != previous:
            rank = i
            previous = valid[name]
        ranks[name] = rank
    return {**ranks, **{n: None for n in sorted(scores.keys() - valid.keys())}}


def displayed(field):
    return {
        n: [round(v, 2) for v in values] if values is not None else None
        for n, values in field.items()
    }


def index(tasks):
    if tasks.keys() != TASKS.keys():
        raise ValueError("incomplete program set")
    names = tasks[next(iter(tasks))].keys()
    if "C" not in names or any(row.keys() != names for row in tasks.values()):
        raise ValueError("inconsistent field or missing C")
    programs = {
        task: {name: program(row[name], row["C"]) for name in names}
        for task, row in tasks.items()
    }
    families = {
        group: {n: average(programs[t][n] for t in members) for n in names}
        for group, members in FAMILIES.items()
    }
    scores = {n: average(values[n] for values in families.values()) for n in names}
    eligible = [n for n in names if scores[n] is not None]
    omissions = []
    for excluded in families:
        remaining = [v for k, v in families.items() if k != excluded]
        omissions.append(
            positions({n: average(v[n] for v in remaining) for n in eligible})
        )
    ranges = {
        n: [min(r[n] for r in omissions), max(r[n] for r in omissions)]
        for n in eligible
    }
    return {
        "version": VERSION,
        "overall": displayed(scores),
        "families": {k: displayed(v) for k, v in families.items()},
        "tasks": {k: displayed(v) for k, v in programs.items()},
        "rankRange": ranges,
    }


def cells(index_data, name):
    scores = index_data["overall"][name]
    return [*(scores or [None] * 4), *index_data["rankRange"].get(name, [None, None])]


HEADERS = [*COLUMNS, "omit_rank_min", "omit_rank_max"]
