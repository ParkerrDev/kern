"""Build the public CLI comparison from checked-in observations."""

import csv
import io
import json
from hashlib import sha256
from pathlib import Path
from statistics import median

from evaluation.builds.archive import PINS, recorded_input


def summarize(utilities):
    report = json.loads(Path("bench/cli.json").read_text())
    for path, digest in report["source"].items():
        data = recorded_input(path) if digest == PINS.get(path) else Path(path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"CLI fixture source changed: {path}")
    data = {}
    if report["rounds"] != 7 or utilities.keys() & report["cases"].keys():
        raise ValueError("Unexpected CLI trial count or duplicate workload")
    for key, case in report["cases"].items():
        if case["commands"].keys() != case["samples"].keys() or not case["sha256"]:
            raise ValueError(f"Missing results for {key}")
        data[key] = {}
        for tool, samples in case["samples"].items():
            if len(samples) != report["rounds"] or min(s["ms"] for s in samples) <= 0:
                raise ValueError(f"Incomplete samples for {key}/{tool}")
            data[key][tool] = {
                "wall": median(s["ms"] for s in samples),
                "cpu": median(s["cpu"] for s in samples),
                "rss": median(s["rss"] for s in samples),
            }
    out = io.StringIO()
    sheet = csv.writer(out, lineterminator="\n")
    sheet.writerow(
        ["workload", "implementation", "rounds", "median_ms", "peak_rss_median_kib", "binary_bytes", "median_cpu_ms"]
    )
    for key, case in utilities.items():
        for tool in ("Kern", "Rust", "Blood"):
            sheet.writerow([key, tool, 30, case[tool]["wall"], "", case[tool]["bytes"], case[tool]["cpu"]])
    for key, case in data.items():
        for tool, row in case.items():
            sheet.writerow([key, tool, report["rounds"], row["wall"], row["rss"], "", row["cpu"]])
    return data, out.getvalue()
