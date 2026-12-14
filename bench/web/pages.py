"""Time stages and count process-wide minor page faults for 32 MiB results."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys

from bench import measure
from build import OUT, SRC
from carry import COUNT, HERE as LOOPS
from counter_memory import identity
from events import ROUNDS
from normalize_report import read
import rows

HERE = OUT / "unroll"
NAMES = ("Kern", "Grouped", "AssemblyScript loop", "Zig loop")
LABELS = [*NAMES, *(name + " B" for name in NAMES)]


def sources():
    return {name: identity((SRC / name).read_bytes())["sha256"]
            for name in ("pages.py", "pages.mjs", "readings.mjs", "bench.py")}


def binaries(names):
    reference = read("unroll-forward.json")["modules"]["i64"]
    modules, files = {}, []
    for key in names:
        directory = HERE if key == "Grouped" else LOOPS if key.endswith(" loop") else rows.HERE
        data = (directory / "i64" / (key + ".wasm")).read_bytes()
        modules[key] = identity(data)
        if modules[key] != {k: reference[key][k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Changed binary for {key}")
        files.append(base64.b64encode(data).decode())
    return modules, files


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    cpu = cli.parse_args().cpu
    if cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    modules, files = binaries(NAMES)
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = HERE / "pages.host.json"
    results = []
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for reverse in (False, True):
            with session.trial("web", "pages", int(reverse)):
                args = dict(files=files, labels=LABELS, count=COUNT, rounds=ROUNDS, reverse=reverse)
                results.append(measure("node", args, "pages.mjs"))
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, sources=sources(), affinity=[cpu], engines={"node": results},
                conditions=conditions)
    (HERE / "pages.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
