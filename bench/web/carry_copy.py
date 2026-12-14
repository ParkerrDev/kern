"""Measure each phase of a 32 MiB Node copy using the recorded i64 builds."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys

from bench import measure
from carry import BASE, COUNT, HERE, SRC, rows
from counter_memory import identity
from events import ROUNDS
from normalize_report import read

LABELS = ["Kern", BASE, "Kern B", "Old B"]


def sources():
    return {f"carry_copy.{ext}": identity((SRC / f"carry_copy.{ext}").read_bytes())["sha256"]
            for ext in ("py", "js")}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    files, modules = [], {}
    records = read("carry-forward.json")["modules"]["i64"]
    for key, root in (("Kern", rows.HERE), (BASE, HERE)):
        data = (root / "i64" / (key + ".wasm")).read_bytes()
        modules[key] = identity(data)
        if modules[key] != {k: records[key][k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Changed i64 binary for {key}")
        files.append(base64.b64encode(data).decode())
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = HERE / "copy.host.json"
    runs = []
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        for side in (False, True):
            with session.trial("web", "carry_copy", int(side)):
                inputs = dict(files=files, labels=LABELS, count=COUNT, rounds=ROUNDS, reverse=side)
                runs.append(measure("node", inputs, "carry_copy.js"))
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, sources=sources(), affinity=[args.cpu], engines={"node": runs},
                conditions=conditions)
    (HERE / "copy.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
