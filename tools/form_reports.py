"""Validate the supplemental format measurements before publishing the site."""
import csv
import io
from hashlib import sha256
from pathlib import Path
from statistics import median

DIGESTS = {
    "icon-optimized.csv": "c2fa23c86bab557631f7d4d3ca0aac83e893aa97adfa60d159f300f704936293",
    "table-storage.csv": "0c5242f23aabb24cac4cd55c66d1a10cb7b622587c69cdcfd95f4534ecb2527b",
    "table-decode.csv": "1fa4498b3db207783dea4d260b891bd22f9bd33185a3a97cf17b6d4a67d4e3f9",
}


def report(name):
    data = (Path("docs") / name).read_bytes()
    if sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Repeat and review the format comparison for {name}")
    return csv.DictReader(io.StringIO(data.decode()))


def optimized(icons, encodings):
    for row in report("icon-optimized.csv"):
        scores = icons[row["case"]]
        tokens = [int(row[key]) for key in encodings]
        if row["format"] == "SVGO":
            scores["SVGO"] = tokens
        elif scores[row["format"]] != tokens:
            raise ValueError(f"icon baselines changed for {row['case']}")


def storage():
    tables = {}
    sizes = report("table-storage.csv")
    times = report("table-decode.csv")
    for size, timing in zip(sizes, times, strict=True):
        name, label = size["case"], size["format"]
        if (name, label) != (timing["case"], timing["format"]):
            raise ValueError("table timings and sizes disagree")
        runs = [int(timing[f"run_{i}_ns"]) for i in range(1, 8)]
        ns = int(timing["median_ns"])
        if min(runs) <= 0 or ns != median(runs):
            raise ValueError(f"invalid timings for {name} {label}")
        entry = tables.setdefault(name, {"rows": int(size["rows"]), "columns": int(size["columns"]), "scores": {}})
        entry["scores"][label] = [int(size["bytes"]), ns]
    return tables
