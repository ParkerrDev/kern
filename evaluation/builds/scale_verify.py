"""Reconstruct the unscored build comparison and its simultaneous intervals."""
import argparse
import json
from pathlib import Path
import re

from evaluation.stats import load, require
from evaluation.stats.timings import ratios
from . import archive, replay
from . import sha, source
from . import scale as s

CAPACITY = {
    "BS-BUILD-0070": dict(engine="Previous", exit=1, stderr="chain10000.kn:2049: E01 capacity exceeded\n"),
    "BS-BUILD-0074": dict(engine="Kern", exit=1, stderr="chain100000.kn:1: E01 capacity exceeded\n")
}


def artifact(value):
    require(type(value["bytes"]) is int and value["bytes"] > 0 and
            re.fullmatch("[a-f0-9]{64}", value["sha256"]), "invalid artifact")


def environment(data):
    require(data["plan"] == s.PLAN and data["capacity"] == CAPACITY, "changed scope or capacity")
    drivers = [Path(s.__file__), s.HERE / "history/names-scale.py"]
    require(data["driver"] in {sha(p.read_bytes()) for p in drivers}, "driver changed")
    return inputs(data, s.workloads)


def inputs(data, workloads):
    require(data["machine"]["arch"] == "x86_64" and data["machine"]["cpu"] >= 0, "host")
    require(set(data["tools"]) == set(s.EXT), "tool set")
    for tool, value in data["tools"].items():
        artifact(value)
        if tool not in ("Kern", "Previous"):
            require(value["version"].strip(), "compiler version")
    library = data["library"]
    artifact(library)
    require(re.fullmatch(r"libanyhow-[a-f0-9]+\.rlib", library["name"]), "library name")
    require(data["sources"] == {a: s.describe(archive.recorded_input(source(a))) for a in s.APPS},
            "utility source changed")
    jobs = workloads(library["name"])
    require(data["jobs"] == jobs and set(data["images"]) == set(jobs), "workload mismatch")
    return jobs


def validate_images(data, jobs):
    refs = s.references()
    for engine in ("Kern", "Previous"):
        require(data["tools"][engine]["sha256"] == refs[engine], "compiler mismatch")
    for case, job in jobs.items():
        rows = data["images"][case]
        require(set(rows) == set(job), "missing image")
        n = data["projects"].get(case, {}).get("units")
        for entry in rows.values():
            artifact(entry["image"])
            if n:
                require(entry["full"] == s.oracle(n, True), "incomplete or incorrect oracle")
            else:
                require(entry == dict(image=refs[case]), "CLI artifact changed")
        if "Previous" in rows:
            require(rows["Kern"] == rows["Previous"], "code generation changed")


def pairs(data, jobs):
    cells = {f"{case}/{k}": [] for case, job in jobs.items() for k in job if k != "Kern"}
    for row, (block, case, order) in zip(data["runs"], s.schedule(jobs), strict=True):
        require(row == dict(case=case, block=block, order=order, ns=row["ns"]), "schedule changed")
        times = row["ns"]
        require(set(times) == set(order) and all(type(x) is int and x > 0 for x in times.values()),
                "invalid observation")
        if block < 0:
            continue
        for peer in order:
            if peer != "Kern":
                first = "candidate" if order.index("Kern") < order.index(peer) else "baseline"
                cells[f"{case}/{peer}"].append(dict(block=str(block), first=first,
                    candidate=times["Kern"], baseline=times[peer], candidate_ok=True, baseline_ok=True))
    return cells


def analyze(data):
    jobs = environment(data)
    samples = pairs(data, jobs)
    validate_images(data, jobs)
    require(data["projects"] == replay.projects(), "source or graph mismatch")
    return ratios(samples, list(samples), False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", nargs="?", type=Path, default=s.REPORT)
    result = analyze(load(parser.parse_args().trace)[0])
    print(json.dumps(dict(result, scored=False, status="NOT_RUN"), sort_keys=True))
