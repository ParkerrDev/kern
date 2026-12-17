"""Inference is paired at the family level, never the launch level."""

from itertools import combinations
from math import comb, exp, log
from statistics import geometric_mean, median

from .cases import TASKS
from .ports import LANGS

FAMILIES = {
    f: [t for t in TASKS if TASKS[t] == f] for f in dict.fromkeys(TASKS.values())
}
METRICS = ("elapsed_ms", "cpu_ms", "rss_kib")
ALPHA = 0.05


def tail(n, k, p=0.5):
    return sum(comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k + 1))


def cutoff(n, comparisons):
    return max(
        (k for k in range(n // 2 + 1) if 2 * tail(n, k) * comparisons <= ALPHA),
        default=-1,
    )


def power(n, k, p):
    # Two tails at the strictest Holm threshold, assuming no ties.
    return tail(n, k, p) + tail(n, k, 1 - p)


def first_design(comparisons, win_probability=0.8, target=0.8):
    # Discrete critical values make power nonmonotone. Search every size.
    for n in range(1, 201):
        k = cutoff(n, comparisons)
        chance = power(n, k, win_probability)
        if chance >= target:
            return dict(families=n, needed=n - k, power=round(chance, 6))
    return None


def sensitivity(n, comparisons):
    k = cutoff(n, comparisons)
    return dict(
        needed=n - k if k >= 0 else None,
        power=[round(power(n, k, p), 6) for p in (0.8, 0.9)],
    )


def holm(values):
    adjusted = {}
    bound = 0
    for i, key in enumerate(sorted(values, key=values.get)):
        bound = max(bound, (len(values) - i) * values[key])
        adjusted[key] = min(1, bound)
    return adjusted


def log_median(values):
    """Symmetric center for exploratory pairs, including even sample sizes."""
    return exp(median(log(v) for v in values))


def paired(ratios, sessions, comparisons, center=median):
    ordered = sorted(ratios)
    n = len(ordered)
    wins = sum(a < 1 for a in ordered)
    losses = sum(a > 1 for a in ordered)
    p = min(1, 2 * tail(wins + losses, min(wins, losses)))
    k = cutoff(n, comparisons)
    # Retain ties for the median interval, drop only for the sign test.
    omitted = [center(ordered[:i] + ordered[i + 1 :]) for i in range(n)]
    return dict(
        ratio=center(ordered),
        interval=[ordered[k], ordered[-1 - k]] if k >= 0 else None,
        wins=wins,
        ties=n - wins - losses,
        p=p,
        sessions=sessions,
        omit=[min(omitted), max(omitted)],
    )


def direction(test):
    if test["adjusted"] <= ALPHA and test["interval"]:
        bounds = test["interval"] + test["sessions"]
        if max(bounds) < 1:
            return "lower"
        if min(bounds) > 1:
            return "higher"
    return "uncertain"


def geo(values):
    values = list(values)
    return geometric_mean(values) if None not in values else None


def typical(values):
    values = list(values)
    return median(values) if None not in values else None


def session_costs(rows):
    samples = {}
    for session, task, block, name, wall, cpu, rss, *_ in rows:
        if block >= 0:
            samples.setdefault((session, task, name), []).append(
                (wall / 1e6, cpu / 1e3, rss)
            )
    return {
        key: [typical(x if x else None for x in group) for group in zip(*trials)]
        for key, trials in samples.items()
    }


def fold(rows, field=LANGS, *, compare_all=False):
    sessions = session_costs(rows)
    tasks = {
        task: {
            lang: [
                typical(group)
                for group in zip(sessions[1, task, lang], sessions[2, task, lang])
            ]
            for lang in field
        }
        for task in TASKS
    }
    families = {
        family: {
            lang: [geo(tasks[t][lang][i] for t in members) for i in range(len(METRICS))]
            for lang in field
        }
        for family, members in FAMILIES.items()
    }
    overall = {
        lang: [
            typical(f[lang][i] for f in families.values()) for i in range(len(METRICS))
        ]
        for lang in field
    }

    def ratios(lang, session=None):
        def cost(t, n):
            return (sessions[session, t, n] if session else tasks[t][n])[0]

        return [
            geo(cost(t, lang) / cost(t, "C") for t in members)
            for members in FAMILIES.values()
        ]

    width = len(field) - 1
    tests = {
        lang: paired(ratios(lang), [median(ratios(lang, s)) for s in (1, 2)], width)
        for lang in field
        if lang != "C"
    }
    for name, p in holm({k: v["p"] for k, v in tests.items()}).items():
        tests[name]["adjusted"] = p
        tests[name]["direction"] = direction(tests[name])
    result = dict(
        overall=overall,
        families=families,
        tasks=tasks,
        tests=tests,
        sensitivity=sensitivity(len(families), width),
        planning=first_design(width),
    )

    if compare_all:
        result["pairs"] = comparisons(sessions, families, field)
    return result


def comparisons(sessions, families, field):
    """Separate exploratory family. Never replace the planned comparisons to C."""
    groups = [
        [family for family in families.values()],
        *[
            [
                {n: [geo(sessions[s, t, n][0] for t in tasks)] for n in field}
                for tasks in FAMILIES.values()
            ]
            for s in (1, 2)
        ],
    ]
    pairs = {}
    width = comb(len(field), 2)
    for a, b in combinations(sorted(field), 2):
        values = [[f[a][0] / f[b][0] for f in group] for group in groups]
        test = paired(values[0], [log_median(v) for v in values[1:]], width, log_median)
        test["reverse"] = 1 / test["ratio"]
        pairs[a, b] = test
    for key, adjusted in holm({k: v["p"] for k, v in pairs.items()}).items():
        test = pairs[key]
        test["adjusted"] = adjusted
        test["direction"] = direction(test)
    return [[a, b, test] for (a, b), test in pairs.items()]
