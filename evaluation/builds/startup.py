"""Remeasure full launches with the new verifier and the archived chain binaries."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

from evaluation.stats import load, require
from evaluation.stats.timings import ratios
from . import ROOT, chain_process as process, chains, scale, sha

REPORT = ROOT / "bench/chain-startup.json"
PLAN = dict(process.PLAN, version="KERN-STARTUP1")
COMPILER = ROOT / "kern"


def protocol():
    return {p.name: sha(p.read_bytes()) for p in (
        Path(__file__), Path(process.__file__), Path(scale.__file__), process.TIMER,
        chains.REPORT, chains.HERE / "development.json")}


def images(builds, replacements):
    cases = process.inputs(builds)
    require(set(replacements) == set(cases), "wrong replacement set")
    return {key: dict(Kern=replacements[key], Previous=row["Kern"],
                      Rust=row["Rust"], GCC=row["GCC"], Clang=row["Clang"])
            for key, row in cases.items()}


def prepare(work, folder, builds):
    replacements, programs = {}, {}
    for n, case in scale.COUNTS.items():
        source = work / f"chain{n}.kn"
        source.write_bytes(scale.sources(n)["kn"])
        require(scale.describe(source.read_bytes()) == builds["projects"][case]["files"]["kn"],
                "chain source changed")
        output = work / f"image-{n}"
        subprocess.run([COMPILER, "build", source, "--no-solver", "-o", output],
                       check=True, timeout=30)
        programs[case, "Kern"] = output
        for engine in ("Previous", "Rust", "GCC", "Clang"):
            peer = "Kern" if engine == "Previous" else engine
            programs[case, engine] = folder / f"image-{n}-{peer}"
        old = programs[case, "Previous"].read_bytes()
        data = output.read_bytes()
        entry = int.from_bytes(old[24:32], "little")
        # Only the two ELF sizes, startup code and seal can have changed.
        require(176 < entry < len(old) and old[:96] == data[:96]
                and old[112:entry] == data[112:entry], "compiled functions changed")
        subprocess.run([COMPILER, "audit", output], check=True, capture_output=True, timeout=10)
        scale.oracle(n, False, [output])
        replacements[case] = scale.describe(data)
    return images(builds, replacements), programs


def collect(folder, builds, work):
    compiler = sha(COMPILER.read_bytes())
    cases, programs = prepare(work, folder, builds)
    timer = work / "timer"
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", process.TIMER, "-o", timer],
                   check=True, timeout=30)
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    model = next(x.split(":", 1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                 if x.startswith("model name"))
    machine = dict(cpu=cpu, model=model, kernel=platform.release(), arch=platform.machine())

    def check():
        require(sha(COMPILER.read_bytes()) == compiler, "compiler changed")
        for (case, name), path in programs.items():
            require(scale.describe(path.read_bytes()) == cases[case][name], "wrong executable")

    check()
    rows = []
    for row in process.schedule(cases):
        measurements = {name: process.observe(timer, programs[row["case"], name], row)
                        for name in row["order"]}
        rows.append(dict(row, measurements=measurements))
    check()
    return dict(plan=PLAN, machine=machine, compiler=compiler, inputs=protocol(), images=cases,
                timer=scale.describe(timer.read_bytes()), runs=rows)


def analyze(raw, builds):
    trace = json.loads((chains.HERE / "development.json").read_bytes())
    require(raw["compiler"] == trace["compiler_sha256"] and raw["inputs"] == protocol()
            and raw["plan"] == PLAN, "incorrect build or protocol")
    cases = images(builds, {key: row["Kern"] for key, row in raw["images"].items()})
    require(cases == raw["images"], "different baseline")
    require(raw["machine"]["arch"] == "x86_64" and raw["machine"]["cpu"] >= 0, "wrong host")
    process.scale_verify.artifact(raw["timer"])
    for row in cases.values():
        process.scale_verify.artifact(row["Kern"])
        require(row["Kern"]["bytes"] == row["Previous"]["bytes"] + 66, "wrong startup size")
    cells = {f"{key}/{name}/{metric}": [] for key, row in cases.items()
             for name in row if name != "Kern" for metric in process.METRICS}
    for expected, actual in zip(process.schedule(cases), raw["runs"], strict=True):
        values, order = actual["measurements"], expected["order"]
        require(actual == dict(expected, measurements=values) and set(values) == set(order),
                "missing or reordered measurement")
        for name, info in values.items():
            require(info["output"] == sha(f'{expected["answer"]}\n'.encode()), "wrong answer")
            require(type(info["cpu_us"]) is int and info["cpu_us"] >= 0 and
                    all(type(info[k]) is int and info[k] > 0 for k in process.METRICS), "invalid sample")
            if expected["block"] < 0 or name == "Kern":
                continue
            first = "candidate" if order.index("Kern") < order.index(name) else "baseline"
            for metric in process.METRICS:
                cells[f'{expected["case"]}/{name}/{metric}'].append(dict(
                    block=str(expected["block"]), first=first, candidate=values["Kern"][metric],
                    baseline=info[metric], candidate_ok=True, baseline_ok=True))
    return ratios(cells, list(cells), False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, help="directory of original chain binaries")
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    builds = load(chains.REPORT)[0]
    with tempfile.TemporaryDirectory() as tmp:
        data = collect(args.collect.resolve(), builds, Path(tmp)) if args.collect else load(args.out)[0]
    result = analyze(data, builds)
    if args.collect:
        with args.out.open("x") as file:
            json.dump(data, file, sort_keys=True, separators=(",", ":"))
            file.write("\n")
    print(json.dumps(dict(result, scored=False, status="NOT_RUN"), sort_keys=True))
