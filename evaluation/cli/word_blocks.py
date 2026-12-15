"""Replay two paired trials of the 128-byte word scan cutoff."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from random import Random
from statistics import median

from evaluation.cli import paired, word_inputs as words
from evaluation.contract import require
from evaluation.stats.timings import ratios

ARCHIVE = Path("bench/cli-word-blocks.json")
TABLE = Path("docs/blood-word-blocks.csv")
PIN = "5e65cbdfd6b3320520fa2ff3376760f70345c9f4fa965ec5d58abb27b4c9a685"
NAMES = ["SlopLang", "Pair", "Blood"]
METRICS = ("wall_ms", "cpu_ms", "peak_kib")
RUNS = ((26, 617923), (24, 982370))


def schedule(seed):
    rng = Random(seed)
    for _ in range(32):
        yield {k: rng.sample(NAMES, 3) for k in rng.sample(list(words.JOBS), len(words.JOBS))}


def commands():
    jobs = words.commands()
    require(paired.fingerprint(jobs) == words.PINS["commands"], "changed commands")
    for job in jobs.values():
        job["Pair"] = ["/pair", *job["SlopLang"][1:]]
    return jobs


def analyze(run, seed):
    require(run["commands"] == commands() and run["acceptance"] == "NOT_RUN"
            and (run["seed"], run["warm"], run["measured"]) == (seed, 2, 30),
            "changed trial design")
    cells = {(peer, k, unit): [] for peer in ("SlopLang", "Blood")
             for k in words.JOBS for unit in METRICS}
    for block, (order, results) in enumerate(zip(schedule(seed), run["blocks"], strict=True)):
        require(list(order) == list(results), "job order")
        for k, sample in results.items():
            require(list(sample) == order[k], "binary order")
            for values in sample.values():
                require(len(values) == 3 and all(v > 0 for v in values), "sample missing")
            if block < 2:
                continue
            for peer in ("SlopLang", "Blood"):
                first = "candidate" if order[k].index("Pair") < order[k].index(peer) else "baseline"
                for i, unit in enumerate(METRICS):
                    cells[peer, k, unit].append(dict(block=str(block), first=first,
                        candidate=sample["Pair"][i], baseline=sample[peer][i],
                        candidate_ok=True, baseline_ok=True))
    family = {"/".join(key): rows for key, rows in cells.items()}
    estimates = ratios(family, list(family), False)["cells"]
    for (peer, k, unit), rows in cells.items():
        estimate = estimates["/".join((peer, k, unit))]
        values = [median(row[key] for row in rows) for key in ("candidate", "baseline")]
        yield [seed, k, unit, peer, *values, estimate["ratio"], *estimate["simultaneous95"]]


def replay():
    raw = ARCHIVE.read_bytes()
    require(sha256(raw).hexdigest() == PIN, "changed archive")
    data = json.loads(raw)
    for key in ("inputs", "fixture"):
        require(paired.fingerprint(data[key]) == words.PINS[key], f"changed {key}")
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["seed", "command", "metric", "reference", "new_median", "reference_median",
                     "new_over_reference", "simultaneous_low", "simultaneous_high"])
    for run, (cpu, seed) in zip(data["runs"], RUNS, strict=True):
        require(run["cpu"] == cpu and run["tools"] == data["runs"][0]["tools"], "changed tools or CPU")
        writer.writerows(analyze(run, seed))
    return data, output.getvalue()


def repeat(work, cpu, seed, data):
    work = work.resolve()
    tools = {name: work/name for name in data["runs"][0]["tools"]}
    def versions():
        return {key: [paired.digest(path), path.stat().st_size] for key, path in tools.items()}
    require(versions() == data["runs"][0]["tools"], "wrong executables")
    inputs, expected = words.inputs(work)
    require(inputs == data["inputs"] and expected == data["fixture"], "changed fixtures")
    box = paired.sandbox(tools, cpu)
    jobs = commands()
    blocks = []
    for order in schedule(seed):
        blocks.append({k: {name: paired.sample(box, work, jobs[k], k, name, expected[k])
                           for name in names} for k, names in order.items()})
    require(versions() == data["runs"][0]["tools"], "tool changed")
    for key, info in inputs.items():
        require(paired.digest(work/key) == info["sha256"], "input changed")
    run = dict(commands=jobs, tools=versions(), cpu=cpu, blocks=blocks, seed=seed,
               acceptance="NOT_RUN", warm=2, measured=30)
    with (work/"local.json").open("x") as out:
        json.dump(run, out)
    with (work/"local.csv").open("x", newline="") as out:
        csv.writer(out).writerows(analyze(run, seed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--seed", type=int, choices=[seed for _, seed in RUNS], default=RUNS[0][1])
    args = parser.parse_args()
    archive, table = replay()
    require(TABLE.read_text() == table, "published comparisons changed")
    print("Two runs, 2,880 launches and 180 comparisons replayed")
    if args.repeat:
        if args.cpu is None:
            parser.error("--repeat requires --cpu")
        repeat(args.repeat, args.cpu, args.seed, archive)
