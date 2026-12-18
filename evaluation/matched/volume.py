"""Paired process-size sensitivity study, separate from the Language Index."""
import argparse
import csv
import io
from statistics import mean, median
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import platform
import random
import subprocess

from evaluation.observe import Capture
from .analysis import FAMILIES
from .build import sha
from .cases import TASKS, cases
from .run import LANGS, ENV, field_for
from .startup import existing, measure

VERSION = "volume-v1"
SIZES = (160, 1280)


def panel():
    # One deterministic draw per family, independent of the observed timings.
    return [
        min(tasks, key=lambda task: sha(f"{VERSION}/{family}/{task}".encode()))
        for family, tasks in FAMILIES.items()
    ]


def plan(names, field=LANGS):
    for session in (1, 2):
        rng = random.Random(f"{VERSION}/{session}")
        for task in rng.sample(panel(), len(FAMILIES)):
            for block in (-1, 0, 1):
                if block <= 0:
                    order = rng.sample(list(field), len(field))
                    small_first = rng.choice((True, False))
                else:
                    order.reverse()
                for i, name in enumerate(order):
                    if name not in names:
                        continue
                    # Alternate by position in the shuffled order. On reversal each
                    # implementation sees the other size first, whatever the field size.
                    first = i if block <= 0 else len(order) - 1 - i
                    sizes = SIZES if ((first % 2 == 0) == small_first) == (block <= 0) else SIZES[::-1]
                    for size in sizes:
                        yield session, task, block, name, size


def fixture(session, task, block, size):
    values = cases(task)
    if size not in SIZES or size % len(values):
        raise ValueError("Invalid fixture size")
    sample = values * (size // len(values))
    random.Random(f"{VERSION}/{session}/{task}/{block}/{size}").shuffle(sample)
    args = [str(list(TASKS).index(task)), *(s for s, _ in sample)]
    return args, "".join(f"{v}\n" for _, v in sample).encode()


def run(root, meter, tools, observer=None):
    rows = []
    fixtures = {}
    for session, task, block, name, size in plan(tools):
        if (session, task, block) not in fixtures:
            fixtures = {(session, task, block): {
                n: fixture(session, task, block, n) for n in SIZES
            }}
        args, wanted = fixtures[session, task, block][size]
        def launch():
            return measure(meter, tools[name][1], root / LANGS[name], args, wanted, timeout=180, name=name)
        try:
            if observer:
                with observer.trial(name, f"{task}/{size}", block):
                    trial = launch()
            else:
                trial = launch()
        except Exception as exc:
            raise ValueError(f"{session} {task} {block} {name} {size}: {exc}") from exc
        rows.append([session, task, block, name, size, *trial])
        if len(rows) % (len(tools) * 6) == 0:
            print(session, task, len(rows), datetime.now(timezone.utc).isoformat(), flush=True)
    return rows


def summarize(rows, names, field=LANGS):
    """Average the two session medians, then take the median across the panel."""
    if not names or set(names) - LANGS.keys() or len(set(names)) != len(names):
        raise ValueError("Invalid batch field")
    samples = {}
    expected = {}
    for row, spec in zip(rows, plan(names, field), strict=True):
        session, task, block, name, size = spec
        key = session, task, block, size
        if key not in expected:
            expected[key] = sha(fixture(*key)[1])
        if (len(row) != 12 or tuple(row[:5]) != spec or row[-1] != expected[key]
                or any(type(x) is not int or x < 0 for x in row[5:11])
                or min(row[5:8]) <= 0):
            raise ValueError(f"Invalid batch trial {spec}")
        if block >= 0:
            samples.setdefault((session, task, name, size), []).append(row[5])
    tasks = panel()
    return {
        name: [
            median(mean(median(samples[s, task, name, size]) for s in (1, 2))
                   for task in tasks) / (1000 * size)
            for size in SIZES
        ]
        for name in names
    }


def spreadsheet(costs):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["implementation", *(f"us_per_input_{n}" for n in SIZES)])
    for n, values in costs.items():
        writer.writerow([n, *values])
    return stream.getvalue().encode()


def validate(raw, batch, archive_sha):
    info = json.loads(gzip.decompress(raw))
    field = field_for(batch["protocol"]["edition"])
    start, stop = (datetime.fromisoformat(info[key]) for key in ("started", "finished"))
    if (info["version"] != VERSION or info["panel"] != panel() or info["archive"] != archive_sha
            or any(info[key] != batch[key] for key in ("meter", "cpu", "model", "system", "env", "nice"))
            or set(batch["entries"]) != set(field) or not info.get("monitor")
            or info["cpu"] in info["monitor"] or "observer_shares_target_cpu" in info["host"]["risks"]
            or info["host"]["samples"] < 1 or start.tzinfo != timezone.utc
            or stop.tzinfo != timezone.utc or not datetime.fromisoformat(batch["finished"]) <= start < stop):
        raise ValueError("Batch sensitivity run does not match the published field")
    # An entry that cannot finish the larger size is named with its reason and
    # left out of this study. It stays in the index, which uses 160 inputs.
    skipped = info.get("skipped", {})
    if set(skipped) - set(batch["entries"]) or not all(type(v) is str and v for v in skipped.values()):
        raise ValueError("Invalid skipped entries")
    costs = summarize(info["rows"], [n for n in batch["entries"] if n not in skipped], field)
    return dict(costs=costs, sizes=SIZES, host=info["host"], finished=info["finished"],
                panel=panel(), sha256=sha(raw), timed=sum(r[2] >= 0 for r in info["rows"]),
                skipped=skipped)


def collect(root, out):
    raw = (root / "trial.json.gz").read_bytes()
    batch = json.loads(gzip.decompress(raw))
    os.environ.update(ENV)
    meter = root / "meter"
    cpu = batch["cpu"]
    model = next(line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name"))
    if (sha(meter.read_bytes()), model, platform.platform(), ENV) != (
        batch["meter"], batch["model"], batch["system"], batch["env"]
    ):
        raise ValueError("The meter, environment or host changed")
    tools = existing(root, batch["entries"])
    if set(tools) != set(LANGS):
        raise ValueError("Incomplete field")
    skipped = {}
    for name, (_, cmd) in tools.items():
        try:
            for task in ("words_ascii", "squared"):
                measure(meter, cmd, root / LANGS[name], *fixture(1, task, -1, SIZES[-1]), timeout=180, name=name)
        except (ValueError, subprocess.SubprocessError) as exc:
            skipped[name] = f"did not finish {SIZES[-1]} inputs of {task}: {type(exc).__name__}"
            print("skipped", name, skipped[name], flush=True)
            continue
        print("checked", name, flush=True)
    tools = {name: tool for name, tool in tools.items() if name not in skipped}
    info = dict(version=VERSION, archive=sha(raw), model=model, system=platform.platform(),
                cpu=cpu, meter=batch["meter"], env=ENV, nice=os.nice(0), panel=panel(),
                started=datetime.now(timezone.utc).isoformat(), skipped=skipped)
    host = out / "volume-host.json"
    with Capture(host, exclude=[cpu]) as observer:
        # Start the sampler with a wider CPU set before pinning the measured tasks.
        monitor = sorted(os.sched_getaffinity(observer.child.pid))
        if not monitor or cpu in monitor:
            raise ValueError("Reserve a separate core for the host sampler")
        os.sched_setaffinity(0, {cpu})
        info["rows"] = run(root, meter, tools, observer)
    info["monitor"] = observer.report["observer"]["affinity"]
    if info["monitor"] != monitor or "observer_shares_target_cpu" in observer.report["risks"]:
        raise ValueError("Host sampler placement changed")
    info["host"] = {k: observer.report[k] for k in ("samples", "risks", "gaps", "review")}
    info["host"]["sha256"] = sha(host.read_bytes())
    info["finished"] = datetime.now(timezone.utc).isoformat()
    with (out / "volume.json.gz").open("xb") as f:
        f.write(gzip.compress(json.dumps(info, separators=(",", ":")).encode(), mtime=0))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    collect(args.folder.resolve(), args.out)
