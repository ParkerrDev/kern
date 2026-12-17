"""Descriptive rank checks. Never select weights or samples using their results."""
import csv
import io
from statistics import fmean

from . import score
from .analysis import session_costs

COLUMNS = ("session_1", "session_2", "omit_time", "omit_memory", "omit_source", "equal_programs")


def ranks(rows, tasks):
    # Session estimates recompute the C denominator within the same session.
    sessions = session_costs(rows)
    scenarios = []
    for session in (1, 2):
        costs = {
            task: {n: sessions[session, task, n] + v[3:] for n, v in entries.items()}
            for task, entries in tasks.items()
        }
        scenarios.append(score.positions(score.index(costs)["overall"]))

    by_program = {
        t: {n: score.program(v, field["C"]) for n, v in field.items()}
        for t, field in tasks.items()
    }
    names = list(next(iter(tasks.values())))
    for excluded in (1, 2, 3, None):
        results = {}
        for n in names:
            if any(field[n] is None for field in by_program.values()):
                results[n] = None
                continue
            if excluded is None:
                points = fmean(field[n][0] for field in by_program.values())
            else:
                points = fmean(
                    fmean(
                        fmean(by_program[t][n][i] for i in (1, 2, 3) if i != excluded)
                        for t in members
                    )
                    for members in score.FAMILIES.values()
                )
            results[n] = [points]
        scenarios.append(score.positions(results))
    return {n: dict(zip(COLUMNS, (s[n] for s in scenarios), strict=True)) for n in names}


def spreadsheet(base, checks):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["implementation", "index_rank", *COLUMNS])
    for name, rank in base.items():
        writer.writerow([name, rank, *(checks[name][key] for key in COLUMNS)])
    return stream.getvalue().encode()
