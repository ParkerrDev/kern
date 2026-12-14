"""Check the streaming task against frozen CLI outputs and measure fresh, paired processes."""

import argparse
import json
import os
import random
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from evaluation.builds.archive import PINS
from evaluation.cli import measure
from evaluation.observe import Capture, write_report
from evaluation.observe.report import audit, digest
from evaluation.stats.timings import ratios

REFERENCE = Path("bench/cli.json")
SOURCES = Path("evaluation/cli")
INPUTS = ("rows", "logs", "entries")
PEERS = ("Kern", "Blood", "C")
UNITS = ("wall_ms", "cpu_ms", "peak_kib")
WARMUP = 2
# The original run predates E77 after fail(). Only the dead return changed.
RECORDS_AFTER = "f79e7563ac92aa099b9e45f5927a453dafdc5074b667de4a1a7d3eef206e5e2d"


def setup(work, reference):
    measure.records_fixtures(work)
    tools = {name: measure.TOOLS[name] for name in ("mawk", "bawk", "bjq")}
    pinned = {tools[name]: reference["tools"][name] for name in tools}
    pinned[Path("/usr/bin/jq")] = reference["system"]["jq"]
    pinned.update({work / name: reference["files"][name] for name in INPUTS})
    records = SOURCES / "records.kn"
    expected = reference["source"][str(records)]
    pinned[records] = RECORDS_AFTER if expected == PINS[str(records)] else expected
    launcher = Path("evaluation/distance/measure.c")
    compiler = Path("kern")
    sources = [launcher, compiler, SOURCES / "stream.kn", REFERENCE]
    pinned.update({path: digest(path) for path in sources})
    subprocess.run(["cc", "-O2", launcher, "-o", work / "measure"], check=True)
    tools["measure"] = work / "measure"
    pinned[tools["measure"]] = reference["files"]["measure"]
    for name in ("records", "stream"):
        tools[name] = work / name
        subprocess.run(
            ["./kern", "build", SOURCES / (name + ".kn"), "--io", "--opt", "-o", tools[name]], check=True
        )
    pinned.update({path: digest(path) for path in tools.values() if path not in pinned})
    verify(pinned)
    box = ["bwrap", *measure.search.SANDBOX, "--setenv", "HOME", "/", "--setenv", "PATH", "/usr/bin"]
    for name, path in tools.items():
        box.extend(["--ro-bind", str(path), "/" + name])
    return box + ["/measure"], pinned


def verify(pinned):
    for path, expected in pinned.items():
        if digest(path) != expected:
            raise ValueError(f"input or tool digest mismatch for {path}")


def jobs(reference):
    for group, key, file, commands in measure.cases():
        if group not in ("text", "json"):
            continue
        case = reference["cases"][key]
        if (group, file, commands) != (case["group"], case["file"], case["commands"]):
            raise ValueError(f"changed command for {key}")
        commands["Stream"] = ["/stream", *commands["Kern"][1:]]
        for name, command in commands.items():
            yield group, key, file, name, command


def checked_field(reference):
    field = list(jobs(reference))
    expected = {
        (k, peer)
        for k, case in reference["cases"].items()
        if case["group"] in ("text", "json")
        for peer in (*PEERS, "Stream")
    }
    if len(field) != 40 or {(key, name) for _, key, _, name, _ in field} != expected:
        raise ValueError("incomplete record comparison")
    return field


def run(work, box, capture, reference, rounds):
    rng = random.Random(measure.SEED)
    field = checked_field(reference)
    for block in range(-WARMUP, rounds):
        for group, key, file, name, command in rng.sample(field, len(field)):
            with capture.trial(key, name, block) as row, (work / file).open("rb") as stream:
                proc = subprocess.run(
                    [*box, *command], stdin=stream, capture_output=True, timeout=60, check=False
                )
                result = measure.normalize(group, key, proc.stdout, name, 0)
                if proc.returncode or sha256(result).hexdigest() != reference["cases"][key]["sha256"]:
                    raise ValueError((block, key, name, proc.returncode, proc.stderr[:300]))
                wall, cpu, peak = proc.stderr.split()
                row.update(wall_ms=float(wall), cpu_ms=float(cpu), peak_kib=int(peak))
        print("Checked block", block, flush=True)


def contrasts(host, reference, rounds):
    rng = random.Random(measure.SEED)
    field = checked_field(reference)
    order = [
        (b, key, name) for b in range(-WARMUP, rounds) for _, key, _, name, _ in rng.sample(field, len(field))
    ]
    trials = host["trials"]
    if not host["window"]["completed"] or not all(t["completed"] for t in trials):
        raise ValueError("incomplete trial")
    if [(t["block"], t["group"], t["case"]) for t in trials] != order:
        raise ValueError("missing or reordered timed process")
    index = dict(zip(order, trials, strict=True))
    cells = {}
    for _, key, _, peer, _ in field:
        if peer not in PEERS:
            continue
        for unit in UNITS:
            pairs = []
            for block in range(rounds):
                x, y = index[block, key, "Stream"], index[block, key, peer]
                pairs.append(
                    {
                        "block": str(block),
                        "candidate": x[unit],
                        "baseline": y[unit],
                        "candidate_ok": True,
                        "baseline_ok": True,
                        "first": "candidate" if x["start_ns"] < y["start_ns"] else "baseline",
                    }
                )
            cells[f"{peer}/{key}/{unit}"] = pairs
    return ratios(cells, list(cells), False)


def main(output, cpu, rounds):
    if not 30 <= rounds <= 1000 or cpu not in os.sched_getaffinity(0) or output.exists():
        raise SystemExit("Choose 30 to 1000 blocks, an available CPU and a fresh output path.")
    Path("build").mkdir(exist_ok=True)
    reference = json.loads(REFERENCE.read_text())
    side = output.with_name(output.name + ".host.json")
    with tempfile.TemporaryDirectory(dir="build") as name:
        work = Path(name)
        box, pinned = setup(work, reference)
        with Capture(side, exclude=[cpu]) as capture:
            os.sched_setaffinity(0, {cpu})
            capture.metadata.update(
                cpu=cpu,
                nice=os.nice(0),
                rounds=rounds,
                warmup=WARMUP,
                seed=measure.SEED,
                flags=["--io", "--opt"],
                candidate="Stream",
                files={str(p): h for p, h in pinned.items()},
                commands=list(jobs(reference)),
            )
            run(work, box, capture, reference, rounds)
            verify(pinned)
    host = audit(side)
    write_report(
        output,
        {
            "scope": "local CLI development",
            "acceptance": "NOT_RUN",
            "host_sha256": digest(side),
            "risks": host["risks"],
            "gaps": host["gaps"],
            "review": host["review"],
            "metadata": host["metadata"],
            "paired_geometric": contrasts(host, reference, rounds),
            "limits": "One build per task, one host, fixed schemas and inputs. Blocks can be correlated.",
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", required=True, type=int)
    parser.add_argument("--rounds", type=int, default=31)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.output, args.cpu, args.rounds)
