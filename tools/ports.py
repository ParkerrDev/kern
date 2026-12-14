"""Check desktop receipts against the source and replay the switch for the site."""
import csv
import json
import re
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from bench.desktop import TARGETS, checks, digest, manifest, programs
from native.desktop.replay import PROGRAMS
from rune.hello.build import SPEC, compose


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


def desktop():
    with Path("docs/desktop.csv").open(newline="") as stream:
        table = list(csv.DictReader(stream))
    runs = json.loads(Path("docs/desktop-replay.json").read_bytes())["results"]
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        work = Path(tmp)
        return {"sizes": validate(table, runs, work), "travel": travel(work)}
