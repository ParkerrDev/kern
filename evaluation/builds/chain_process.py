"""Whole-process costs of the exact development binaries from the chain builds."""
import argparse
from decimal import Decimal
import json
import os
from pathlib import Path
import platform
import random
import re
import subprocess
import tempfile

from evaluation.stats import load, require
from evaluation.stats.timings import ratios
from . import ROOT, chains, scale, scale_verify, sha

REPORT = ROOT / "bench/chain-process.json"
TIMER = ROOT / "evaluation/distance/measure.c"
PLAN = dict(version="KERN-CHAIN-EXEC1", warmups=2, blocks=30, seed=scale.PLAN["seed"],
            clock="CLOCK_MONOTONIC", scope="fork through wait4, one CLI argument, warm filesystem",
            memory="wait4 ru_maxrss in KiB", status="NOT_RUN", scored=False)
METRICS = ("wall_ns", "maxrss_kib")


def inputs(builds):
    # Regenerate insertion order even if an archive was serialized with sorted keys.
    jobs = chains.workloads(builds["library"]["name"])
    images = {}
    for n, key in scale.COUNTS.items():
        require(builds["jobs"][key] == jobs[key], "changed build")
        images[key] = {engine: builds["images"][key][engine]["image"] for engine in jobs[key]}
    return images


def schedule(images):
    rng = random.Random(PLAN["seed"] + 1)
    for block, case, order in scale.schedule(images):
        n = next(n for n, key in scale.COUNTS.items() if key == case)
        # Every engine sees the same argument in each paired block.
        arg = scale.inputs(n, False)[block] if 0 <= block < 7 else rng.randrange(n)
        yield dict(block=block, case=case, order=order, arg=arg, answer=-arg-1 if 0 <= arg < n else arg)


def observe(timer, program, row):
    p = subprocess.run([timer, program, str(row["arg"])], stdin=subprocess.DEVNULL,
                       capture_output=True, check=True, timeout=15, env={"LC_ALL": "C"})
    require(p.stdout == f'{row["answer"]}\n'.encode(), "wrong result")
    match = re.fullmatch(rb"(\d+\.\d{6}) (\d+\.\d{3}) (\d+)\n", p.stderr)
    require(match, "unexpected diagnostics or timer output")
    wall, cpu, rss = (v.decode() for v in match.groups())
    return dict(wall_ns=int(Decimal(wall)*1000000), cpu_us=int(Decimal(cpu)*1000),
                maxrss_kib=int(rss), output=sha(p.stdout))


def pins():
    return dict(timer=sha(TIMER.read_bytes()), driver=sha(Path(__file__).read_bytes()))


def collect(folder, builds):
    images = inputs(builds)
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    model = next(x.split(":", 1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                 if x.startswith("model name"))
    machine = dict(cpu=cpu, model=model, kernel=platform.release(), arch=platform.machine())
    programs = {}
    for n, key in scale.COUNTS.items():
        for tool, image in images[key].items():
            program = folder/f"image-{n}-{tool}"
            require(scale.describe(program.read_bytes()) == image, "different executable")
            programs[key, tool] = program
    rows = []
    with tempfile.TemporaryDirectory() as work:
        timer = Path(work)/"timer"
        subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", TIMER, "-o", timer],
                       check=True, timeout=30)
        for row in schedule(images):
            times = {t: observe(timer, programs[row["case"], t], row) for t in row["order"]}
            rows.append(dict(row, measurements=times))
        binary = scale.describe(timer.read_bytes())
    for (key, tool), program in programs.items():
        require(scale.describe(program.read_bytes()) == images[key][tool], "executable changed")
    return dict(plan=PLAN, machine=machine, drivers=pins(), launcher=binary, images=images, runs=rows)


def analyze(data, builds):
    images = inputs(builds)
    require(data["plan"] == PLAN and data["drivers"] == pins(), "measurement protocol changed")
    require(data["images"] == images, "wrong build archive")
    scale_verify.artifact(data["launcher"])
    machine = data["machine"]
    require(machine["cpu"] >= 0 and all(machine[k] == builds["machine"][k]
            for k in ("arch", "model", "kernel")), "different host")
    cells = {f"{case}/{peer}/{metric}": [] for case, job in images.items()
             for peer in job if peer != "Kern" for metric in METRICS}
    for row, expected in zip(data["runs"], schedule(images), strict=True):
        values = row["measurements"]
        require(row == dict(expected, measurements=values), "wrong order or input")
        order = row["order"]
        require(set(values) == set(order), "missing measurement")
        for info in values.values():
            require(info["output"] == sha(f'{row["answer"]}\n'.encode()), "wrong CLI reply")
            require(all(type(info[k]) is int and info[k] > 0 for k in METRICS), "invalid observation")
            require(type(info["cpu_us"]) is int and info["cpu_us"] >= 0, "invalid CPU time")
        if row["block"] < 0:
            continue
        for peer in order:
            if peer == "Kern":
                continue
            first = "candidate" if order.index("Kern") < order.index(peer) else "baseline"
            for metric in METRICS:
                cell = cells[f'{row["case"]}/{peer}/{metric}']
                cell.append(dict(block=str(row["block"]), first=first, candidate=values["Kern"][metric],
                                 baseline=values[peer][metric], candidate_ok=True, baseline_ok=True))
    return ratios(cells, list(cells), False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--out", type=Path, default=REPORT)
    parser.add_argument("--builds", type=Path, default=chains.REPORT)
    args = parser.parse_args()
    builds = load(args.builds)[0]
    raw = collect(args.collect.resolve(), builds) if args.collect else load(args.out)[0]
    result = analyze(raw, builds)
    if args.collect:
        with args.out.open("x") as stream:
            json.dump(raw, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
    print(json.dumps(dict(result, scored=False, status="NOT_RUN"), sort_keys=True))
