"""Build temporary variants of the actual search task, keeping shipping checkpoints valid."""

import struct
import subprocess
from pathlib import Path
from time import perf_counter_ns

if __package__:
    from . import data as kn
    from .encoding import LIMIT, Program
else:
    import data as kn
    from encoding import LIMIT, Program

HERE = Path(__file__).resolve().parent
ENGINE = HERE / "engine.kn"
ORIGINS = (
    "initial",
    "fresh",
    "cross",
    "extend",
    "insert",
    "delete",
    "edit",
    "multi",
    "wrap",
    "branch",
    "backward",
)
HEADER = struct.Struct("<4BIQ")


def variant(policy=0, trace=False, cut=False):
    kn.require(0 <= policy < 8 and not (trace and cut), "invalid variant")
    source = ENGINE.read_text()

    def change(old, new):
        nonlocal source
        kn.require(source.count(old) == 1, f"engine hook changed: {old}")
        source = source.replace(old, new)

    if policy:
        start = "  proc immigrant()"
        change(start, (HERE / "variation.kn").read_text() + "\n" + start)
        if policy & 1:
            change("return insertGene();", "return wrapUse();")
        if policy & 2:
            change(
                "change<2 { return extend(); }",
                "change<2 { if draw(2)==0 { return branchPair(); } return extend(); }",
            )
        if policy & 4:
            change("return immigrant();", "return growBackwards();")
        for name in ("insertGene", "immigrant", "wrapUse", "branchPair", "growBackwards"):
            if source.count(name + "(") == 1:
                start = source.index("  proc " + name + "(")
                end = source.index("\n  }", start) + 4
                change(source[start:end], "")
    if cut:
        # Keep replay, resume and custom losses exact. Only admit() uses a bound.
        source = (HERE / "cut.kn").read_text() + "\n" + source
        change("proc evaluate()", "proc evaluate(bound)")
        change("let score=evaluate();", "let score=evaluate(scores[slot]);")
        change("save(slot,evaluate());", "save(slot,evaluate(-1));")
        change("emit(evaluate());", "emit(evaluate(-1));")
        change(
            "total=total+delta;",
            """total=total+delta;
      if metric!=3 && stopLoss(total,bound)==1 { return total; }""",
        )
    if trace:
        change("  proc packet()", (HERE / "trace.kn").read_text() + "\n  proc packet()")
        change(
            "    simplify();\n    let slot=cell();",
            """    rawLength=lengthNow;
    simplify();
    let slot=cell();""",
        )
        change("skipped=skipped+1;", "skipped=skipped+1; outcome=0; observe(scores[slot]);")
        change(
            "scored=scored+1;",
            """scored=scored+1;
    outcome=1;
    if score==scores[slot] { outcome=2; }""",
        )
        change(
            "save(slot,score);",
            """outcome=3;
      if scores[slot]<0 { outcome=4; }
      save(slot,score);""",
        )
        change(
            "    return 0;\n  }\n\n  proc parent()",
            """    observe(score);
    return 0;
  }

  proc parent()""",
        )
        for i, proc in enumerate(
            (
                "immigrant",
                "crossover",
                "extend",
                "insertGene",
                None,
                "editGene",
                None,
                "wrapUse",
                "branchPair",
                "growBackwards",
            ),
            1,
        ):
            if proc and f"  proc {proc}(" in source:
                prefix = f"  proc {proc}("
                head = prefix + source.split(prefix)[1].split("\n")[0]
                change(head, head + f"\n    origin={i};")
        change("if change<6 {", "if change<6 { origin=5;")
        change("mutate(); mutate();", "mutate(); mutate(); origin=7;")
        change("return report();", "write(1,trace,0,pos); return report();")
    return source


def build(folder, policy=0, trace=False, cut=False):
    name = f"p{policy}" + ("-trace" if trace else "-cut" if cut else "")
    exe = folder / name
    path = exe.with_suffix(".kn")
    path.write_text(variant(policy, trace, cut))
    kn.run(kn.KERN, "build", path, "--io", "--opt", "-o", exe)
    return exe


def packet(rows, seed, budget, random=False, length=12):
    words = [len(rows[0]) - 1, len(rows), length, budget, int(random), 0, seed]
    words.extend(x + LIMIT for row in rows for x in row)
    words.extend((0, 0))
    return struct.pack(f"<{len(words)}Q", *words)


def timed(exe, data):
    start = perf_counter_ns()
    reply = subprocess.run([exe], input=data, capture_output=True, timeout=60, check=True)
    return reply.stdout, perf_counter_ns() - start


def champion(reply, width):
    header, *lines = reply.splitlines()
    counters = tuple(map(int, header.split()))
    archive = {}
    for line in lines:
        cell, loss, *tokens = map(int, line.split())
        kn.require(cell not in archive, "duplicate cell")
        archive[cell] = (loss, Program(width, tuple(tokens)))
    score, best = archive[counters[8]]
    kn.require(
        (score, len(best.tokens)) == min((s, len(p.tokens)) for s, p in archive.values()),
        "wrong champion",
    )
    return counters, score, best
