"""Reconstruct the transfer experiment and test every success on additional x86 and Arm inputs."""

import argparse
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from synthesis import data as kn
from synthesis import graph, lab

from .accept import CAP, DEV, FRESH, TASKS, expected, fixtures
from .summary import read


def tournament(folder, training, selected):
    data = kn.load(training)
    summary = kn.single(data, "training")
    tasks = sorted(DEV.glob("*.train.kn"))
    required = set(product(range(5), range(581, 584), range(8)))
    kn.require(
        len(tasks) == summary["tasks"] == 5
        and summary["trials"] == len(required)
        and summary["seeds"] == 3
        and summary["selected"] == selected,
        "wrong development protocol",
    )
    totals = [[p, 0, 0, 0] for p in range(8)]
    for row in data["trials"]:
        task, seed, policy = key = row["task"], row["seed"], row["policy"]
        kn.require(key in required, "unpaired training trial")
        required.remove(key)
        trial = folder / f"t{task}s{seed}p{policy}"
        for field in ("train", "spec"):
            name = tasks[task].name.replace(".train.", f".{field}.")
            kn.require(
                (trial / f"{field}.kn").read_bytes() == (DEV / name).read_bytes(), "task drift"
            )
        info = kn.load((trial / "run.kn").read_bytes())
        stats = kn.single(info, "evolution")
        ok = row["proved"]
        kn.require(
            ok in (0, 1)
            and info["accepted"] == (ok,)
            and 1 <= row["attempts"] <= CAP
            and all(stats[k] == v for k, v in row.items() if k not in ("task", "proved"))
            and (trial / "winner.kn").exists() == bool(ok),
            "bad training receipt",
        )
        if ok:
            kn.run(kn.KERN, "check", trial / "winner.kn", "--spec", trial / "spec.kn")
        totals[policy][1] += ok
        totals[policy][2] += row["attempts"] if ok else CAP
        totals[policy][3] += row["nodes"] if ok else 0
    kn.require(
        not required
        and sum(r["attempts"] for r in data["trials"]) == summary["attempts"]
        and totals == [list(r.values()) for r in data["policies"]],
        "inconsistent policy totals",
    )
    best = min(totals, key=lambda p: (-p[1], p[2], p[3], p[0]))
    kn.require(best[1] > 0 and selected == best[0], "wrong selection")


def history(trial, info, counts, accepted, aggregate):
    events = read(trial / "history/part0.kn")
    kn.require(len(events) == counts["attempts"], "incomplete history")
    actual = [Counter() for _ in range(8)]
    for i, e in enumerate(events, 1):
        op, outcome = e["op"], e["outcome"]
        kn.require(
            e["id"] == i
            and 0 <= e["parent"] < i
            and 0 <= e["donor"] < i
            and 0 <= op < 8
            and 0 <= outcome <= 4
            and (e["loss"] == -1 if outcome < 2 else e["loss"] >= 0),
            "invalid proposal",
        )
        actual[op].update(
            attempts=1,
            invalid=outcome == 0,
            duplicate=outcome == 1,
            evaluated=outcome >= 2,
            entered=outcome >= 3,
            led=outcome == 4,
            proved=i == counts["proved_at"],
            ns=e["ns"],
        )
    kn.require(len(info["operations"]) == len(actual), "missing operators")
    for op, record in enumerate(info["operations"]):
        kn.require(
            record["id"] == op
            and record["evaluated"] == record["alias"] + record["novel"]
            and all(
                record[k] == actual[op][k]
                for k in (
                    "attempts",
                    "invalid",
                    "duplicate",
                    "evaluated",
                    "entered",
                    "led",
                    "proved",
                    "ns",
                )
            ),
            "operator counters disagree with history",
        )
        aggregate[op].update(record)
    kn.require(
        sum(r["proved"] for r in actual) == accepted
        and all(
            sum(r[k] for r in info["operations"]) == counts[k]
            for k in ("novel", "alias", "invalid")
        )
        and sum(r["duplicate"] for r in actual) == counts["duplicates"],
        "inconsistent graph totals",
    )


def audit(folder, work, output=None):
    report = folder / "results.kn"
    data = kn.load(report.read_bytes())
    protocol = kn.single(data, "protocol")
    first = protocol.get("first_seed", 6101)
    tasks = FRESH if first == 7201 else TASKS
    names = list(tasks)
    kn.require(
        first in (6101, 7201)
        and protocol["cap"] == CAP
        and protocol["seeds"] == 12
        and protocol["tasks"] == len(tasks)
        and protocol["passed"] == 1,
        "unexpected protocol",
    )
    selected = protocol["selected"]
    policy = (folder / "learn/policy.kn").read_bytes()
    kn.require(policy == kn.vector("evolution", [1, selected]).encode(), "wrong policy")
    kn.require(
        kn.load(lab.fingerprint("frozen", policy).encode())["frozen_sha256"]
        == data["frozen_sha256"],
        "frozen digest changed",
    )
    training = (folder / "learn/run.kn").read_bytes()
    kn.require(
        kn.load(lab.fingerprint("learning", training).encode())["learning_sha256"]
        == data["learning_sha256"],
        "training digest changed",
    )
    tournament(folder / "learn", training, selected)
    operators = {method: [Counter() for _ in range(8)] for method in (1, 2)}
    effort = {method: Counter() for method in (1, 2)}
    required = set(product(range(len(tasks)), range(first, first + 12), range(3)))
    totals = [[i, 0, 0, 0, 0, 0] for i in range(3)]
    replays = 0
    for name, values in tasks.items():
        fixtures(work, *values)
        for filename in ("spec.kn", "train.kn", "test.kn"):
            kn.require(
                (work / filename).read_bytes() == (folder / name / filename).read_bytes(),
                "fixture drift",
            )
    for row in data["trials"] + data["trials_1"]:
        task, seed, method = (row[k] for k in ("task", "seed", "method"))
        key = (task, seed, method)
        kn.require(key in required, "unexpected or duplicate trial")
        required.remove(key)
        name = names[task]
        width, fn, _ = tasks[name]
        trial = folder / name / f"m{method}s{seed}"
        info = kn.load((trial / "run.kn").read_bytes())
        counts = kn.single(info, "evolution" if method else "counters")
        ok = kn.single(info, "verdict" if method else "result")["accepted"]
        kn.require(
            ok == row["proved"]
            and ok in (0, 1)
            and counts["attempts"] == row["attempts"]
            and counts["evaluated" if method else "evaluations"] == row["evaluated"]
            and counts["duplicates"] == row["duplicates"]
            and counts.get("invalid", 0) == row["invalid"]
            and counts.get("witnesses", 0) == row["witnesses"]
            and row["attempts"] == row["duplicates"] + row["evaluated"] + row["invalid"]
            and 1 <= row["attempts"] <= CAP,
            "bad trial counters",
        )
        if method:
            kn.require(
                counts["policy"] == (selected if method == 2 else 0) and counts["seed"] == seed,
                "wrong policy or seed",
            )
            history(trial, info, counts, ok, operators[method])
            effort[method].update(counts)
        else:
            base = kn.single(info, "protocol")
            kn.require(base["seed_hi"] == 0 and base["seed_lo"] == seed, "wrong KGP1 seed")
        for j, k in enumerate(("proved", "attempts", "evaluated", "checks", "ns"), 1):
            totals[method][j] += row[k]
        source = trial / "winner.kn"
        kn.require(source.exists() == bool(ok), "published wrong trial")
        if not ok:
            continue
        if method:
            root = graph.decode((trial / "graph.kn").read_bytes(), width)
            kn.require(graph.source(root, width) == source.read_text(), "noncanonical source")
        kn.require(
            row["checks"] == 3**width + 2 and row["source"] == source.stat().st_size,
            "bad output sizes",
        )
        pair = lab.compile_pair(source, work, "--spec", folder / name / "spec.kn")
        kn.require(pair[0].stat().st_size == row["binary"], "image size changed")
        rng = Random(910000 + 1000 * task + seed)
        cases = [tuple(rng.randint(-1000000, 1000000) for _ in range(width)) for _ in range(12)]
        cases += [(limit,) + (0,) * (width - 1) for limit in (-1000001, 1000001)]
        for xs in cases:
            actual = lab.exercise(pair, *map(str, xs))
            kn.require(actual == f"{expected(fn, xs)}\n".encode(), "independent replay failure")
            replays += 1
    kn.require(
        not required and totals == [list(r.values()) for r in data["totals"]],
        "missing or wrong totals",
    )
    script = work / "audit.kn"
    script.write_bytes(report.read_bytes() + Path(__file__).with_suffix(".kn").read_bytes())
    kn.run(kn.KERN, "build", script, "-o", work / "audit")
    kn.require(int(kn.run(work / "audit")) == totals[2][1], "Kern audit failed")
    if output:
        keys = (
            "attempts",
            "invalid",
            "duplicates",
            "evaluated",
            "novel",
            "alias",
            "cell_hits",
            "computed",
            "obligations",
            "reused",
            "proofs",
            "witnesses",
            "rescored",
        )
        text = kn.table(
            "effort", ("method", *keys), [(m, *(c[k] for k in keys)) for m, c in effort.items()]
        )
        keys = (
            "attempts",
            "invalid",
            "duplicate",
            "evaluated",
            "novel",
            "alias",
            "entered",
            "led",
            "proved",
            "ns",
        )
        text += kn.table(
            "operators",
            ("method", "op", *keys),
            [
                (m, i, *(c[k] for k in keys))
                for m, ops in operators.items()
                for i, c in enumerate(ops)
            ],
        )
        with output.open("x") as stream:
            stream.write(text)
    print(
        "verified", sum(t[1] for t in totals), "winners,", replays, "extra cases per architecture"
    )
    print("all transfer gates passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="write verified graph effort totals")
    args = parser.parse_args()
    with TemporaryDirectory() as work:
        audit(args.folder, Path(work), args.output)
