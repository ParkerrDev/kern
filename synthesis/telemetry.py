"""Measure exactly repeated programs and prediction vectors within one search."""

import tempfile
from pathlib import Path

if __package__:
    from . import cli
    from . import data as kn
    from .instrument import HEADER, ORIGINS, build, champion, packet, timed
else:
    import cli
    import data as kn
    from instrument import HEADER, ORIGINS, build, champion, packet, timed

FIELDS = (
    "attempts",
    "skip",
    "worse",
    "tie",
    "replace",
    "fill",
    "lead",
    "raw",
    "dead",
    "trimmed",
    "repeat",
    "alias",
    "novel",
    "zero",
)
STEPS = ("at", "loss", "length", "distinct", "behaviors", "cells", "last_lead")


def analyze(data, budget, rows, width):
    kn.require(1 <= budget <= 100000 and 1 <= rows <= 4096, "bad trace size")
    by_op = [[0] * len(FIELDS) for _ in ORIGINS]
    seen, vectors = {}, set()
    pos = first = cells = last = 0
    steps = []
    best = None
    for attempt in range(1, budget + 1):
        op, raw, size, event, at, score = HEADER.unpack_from(data, pos)
        kn.require(size <= raw <= 24 and event <= 4 and op < len(ORIGINS), "bad event")
        pos += HEADER.size
        code = data[pos : pos + 4 * size]
        pos += 4 * size
        m = by_op[op]
        m[0] += 1
        m[1 + event] += 1
        m[7] += raw
        m[8] += raw - size
        m[9] += raw != size
        cells += event == 4
        if event:
            vector = data[pos : pos + 4 * rows]
            pos += 4 * rows
            if code in seen:
                m[10] += 1
                kn.require(seen[code] == vector, "same program changed its outputs")
            elif vector in vectors:
                m[11] += 1
            else:
                m[12] += 1
            seen.setdefault(code, vector)
            vectors.add(vector)
            m[13] += score == 0
        else:
            kn.require(code in seen, "skipped unseen code")
        if best is None or (score, size) < best:
            kn.require(event >= 3, "lost leader")
            best = (score, size)
            m[6] += 1
            last = attempt
        kn.require(last == at, "bad best_at")
        if not first and score == 0:
            first = attempt
        if attempt & (attempt - 1) == 0 or attempt in (budget, first):
            steps.append((attempt, *best, len(seen), len(vectors), cells, last))
    archive = data[pos:]
    stats, loss, winner = champion(archive, width)
    totals = dict(zip(FIELDS, map(sum, zip(*by_op)), strict=True))
    kn.require(
        (loss, len(winner.tokens)) == best
        and stats[:3] == (budget, totals["repeat"] + totals["alias"] + totals["novel"], totals["skip"])
        and stats[6:8] == (cells + totals["replace"], last),
        "accounting mismatch",
    )
    return archive, winner, totals, by_op, steps, first


def profile(rows, policy, seed, budget):
    kn.require(
        1 <= budget <= 100000 and budget * (len(rows) + 28) <= 16000000,
        "limit the trace to 100000 proposals and 64 MB",
    )
    kn.require(1 <= seed < 2**63, "invalid seed")
    with tempfile.TemporaryDirectory() as work:
        request = packet(rows, seed, budget)
        trace, _ = timed(build(Path(work), policy, True), request)
        plain, _ = timed(build(Path(work), policy), request)
        archive, winner, totals, ops, steps, first = analyze(trace, budget, len(rows), len(rows[0]) - 1)
        kn.require(archive == plain, "instrumentation changed the archive")
        data = kn.record(
            "settings",
            {"policy": policy, "seed": seed, "budget": budget, "samples": len(rows), "first_fit": first},
        )
        data += cli.fingerprint("engine", cli.digest((Path(work) / f"p{policy}.kn").read_bytes()))
        data += cli.fingerprint("compiler", cli.digest(kn.KERN.read_bytes()))
        data += cli.fingerprint("training", cli.row_digest(rows))
        data += kn.record("totals", totals)
        data += kn.table("operations", ("op", *FIELDS), [(i, *v) for i, v in enumerate(ops)])
        data += kn.table("progress", STEPS, steps)
        data += kn.vector("kgp1", [winner.inputs, *winner.tokens])
        path = Path(work) / "profile.kn"
        path.write_text(data)
        kn.run(kn.KERN, "check", path, "--no-solver")
        return data
