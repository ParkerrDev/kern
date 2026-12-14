"""Check desktop receipts against the source and replay the switch for the site."""
import csv
import json
import re
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from bench.bridge.report import timings
from bench.desktop import TARGETS, checks, digest, manifest, programs
from native.desktop.replay import PROGRAMS
from rune.hello.build import SPEC, compose
from tools.todo_downloads import desktop_sizes


def validate(table, runs, work):
    expected = {}
    for target, (cpu, system) in sorted(TARGETS.items()):
        for name, source, spec, good in programs(cpu, work):
            filename = name + (".exe" if system == "windows" else "")
            expected[target, filename] = (name, digest(source), digest(spec), checks(good))
    if len(table) != len(expected) or len(runs) != len(TARGETS):
        raise ValueError("incomplete desktop report")
    indexed = {(row["target"], row["program"]): row for row in table}
    receipts = {row["target"]: row for row in runs}
    if indexed.keys() != expected.keys() or receipts.keys() != TARGETS.keys():
        raise ValueError("duplicate or missing desktop program or receipt")
    sizes = {name: {} for name in PROGRAMS}
    for target in TARGETS:
        records = []
        for key, (name, source, spec, cases) in expected.items():
            if target != key[0]:
                continue
            row = indexed[key]
            size = int(row["bytes"])
            if (size <= 0 or not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or
                    (source, spec) != (row["source_sha256"], row["spec_sha256"])):
                raise ValueError(f"stale desktop measurement for {key}")
            sizes[name][target] = size
            records.append({"name": key[1], "bytes": size, "sha256": row["sha256"],
                                "source_sha256": source, "spec_sha256": spec, "cases": cases})
        stamp = sha256(manifest(target, records)).hexdigest()
        hashes = {row["cases_sha256"] for row in table if row["target"] == target}
        receipt = receipts[target]
        count = sum(len(item["cases"]) for item in records)
        if hashes != {stamp} or receipt["cases_sha256"] != stamp or receipt["passed"] != count:
            raise ValueError(f"desktop replay does not match {target}")
    return sizes


def travel(work):
    exe = work / "lights"
    subprocess.run(["./kern", "build", compose(work), "--spec", SPEC, "-o", exe],
                   timeout=20, check=True)

    def event(state, kind):
        return tuple(int(subprocess.check_output([exe, *map(str, state), str(kind), str(field),
                                                   "160", "116"], timeout=5)) for field in range(3))

    state = event((0, 0, 0), 1)
    positions = [state[1]]
    for _ in range(66):
        state = event(state, 0)
        positions.append(state[1])
    if positions[0] != 0 or positions[6] != 114468 or state != (1, 160000, 0):
        raise ValueError("Lights no longer matches the reported motion")
    return positions


def applications(work):
    data = Path("docs/lights-replay.json").read_bytes()
    if sha256(data).hexdigest() != "b1beabfc633a615f3b9adf58b8748494e11e6a52f02bd09bdc65e1ec491459ae":
        raise ValueError("Review the native Lights application receipts")
    source, spec = digest(compose(work)), digest(SPEC)
    folder = Path("docs/downloads/lights")
    sums = folder / "SHA256SUMS"
    if digest(sums) != "095479d20ac988a14aa5a3d6778c356cff505fc33aea5237ad5d19f82614605c":
        raise ValueError("Review the Lights kit hashes")
    expected = "".join(f"{digest(folder / name)}  {name}\n"
                       for name in sorted(f"lights-{key}.zip" for key in TARGETS))
    if sums.read_text() != expected:
        raise ValueError("Lights download no longer matches the reviewed application kit")
    sizes, modules = {}, {}
    for row in json.loads(data)["results"]:
        name = row["target"]
        cpu, _ = TARGETS[name]
        module = modules.setdefault(cpu, row["module_sha256"])
        if (row["scene"] != "passed" or name in sizes or row["bytes"] <= 0 or
                (row["source_sha256"], row["spec_sha256"], row["module_sha256"]) != (source, spec, module)):
            raise ValueError(f"mismatched Lights result for {name}")
        sizes[name] = row["bytes"]
    if sizes.keys() != TARGETS.keys():
        raise ValueError("incomplete Lights replay")
    return sizes


def desktop():
    with Path("docs/desktop.csv").open(newline="") as stream:
        table = list(csv.DictReader(stream))
    runs = json.loads(Path("docs/desktop-replay.json").read_bytes())["results"]
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        work = Path(tmp)
        sizes = validate(table, runs, work)
        sizes["application"] = applications(work)
        sizes["todo"] = desktop_sizes()
        return {"sizes": sizes, "travel": travel(work), "timings": timings()}
