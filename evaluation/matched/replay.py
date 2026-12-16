"""Pass raw timings and published claims to a separate base R calculation."""

import csv
import gzip
import json
from pathlib import Path
import subprocess
import tempfile


def main():
    site = Path("docs")
    published = json.loads(
        (site / "matched-data.js").read_text().split(" = ", 1)[1].rstrip(";\n")
    )
    path = site / "matched-runs" / next(iter(published["history"]))
    with gzip.open(path) as f:
        data = json.load(f)
    with tempfile.TemporaryDirectory() as folder:
        raw, estimates = [Path(folder) / name for name in ("raw.csv", "estimates.csv")]
        with raw.open("w") as f:
            out = csv.writer(f)
            out.writerow(["session", "family", "task", "block", "language", "elapsed"])
            for session, task, block, name, cost, *_ in data["rows"]:
                out.writerow(
                    [
                        session,
                        data["protocol"]["families"][task],
                        task,
                        block,
                        name,
                        cost,
                    ]
                )
        with estimates.open("w") as f:
            out = csv.writer(f)
            out.writerow(
                [
                    "language",
                    "ratio",
                    "low",
                    "high",
                    "p",
                    "adjusted",
                    "first",
                    "second",
                    "omit_min",
                    "omit_max",
                ]
            )
            for name, test in published["tests"].items():
                out.writerow(
                    [
                        name,
                        test["ratio"],
                        *test["interval"],
                        test["p"],
                        test["adjusted"],
                        *test["sessions"],
                        *test["omit"],
                    ]
                )
        subprocess.run(
            ["Rscript", Path(__file__).with_name("verify.R"), raw, estimates],
            check=True,
        )


if __name__ == "__main__":
    main()
