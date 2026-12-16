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
        raw = Path(folder) / "raw.csv"
        with raw.open("w") as f:
            out = csv.writer(f)
            out.writerow(
                [
                    "session",
                    "family",
                    "task",
                    "block",
                    "language",
                    "elapsed",
                    "cpu",
                    "rss",
                ]
            )
            for session, task, block, name, cost, cpu, rss, *_ in data["rows"]:
                out.writerow(
                    [
                        session,
                        data["protocol"]["families"][task],
                        task,
                        block,
                        name,
                        cost,
                        cpu,
                        rss,
                    ]
                )
        comparisons = json.loads(
            (site / "matched-pairs.js").read_text().split(" = ", 1)[1].rstrip(";\n")
        )
        pairs = Path(folder) / "pairs.csv"
        with pairs.open("w") as f:
            out = csv.writer(f)
            out.writerow(
                [
                    "a",
                    "b",
                    "ratio",
                    "reverse",
                    "low",
                    "high",
                    "first",
                    "second",
                    "p",
                    "adjusted",
                    "wins",
                    "ties",
                    "direction",
                ]
            )
            for a, b, test in comparisons:
                out.writerow(
                    [
                        a,
                        b,
                        test["ratio"],
                        test["reverse"],
                        *test["interval"],
                        *test["sessions"],
                        test["p"],
                        test["adjusted"],
                        test["wins"],
                        test["ties"],
                        test["direction"],
                    ]
                )
        extra = []
        if published.get("startup"):
            probe = Path(folder) / "startup.csv"
            with gzip.open(site / "matched-startup" / path.name) as f:
                rows = json.load(f)["rows"]
            with probe.open("w") as f:
                writer = csv.writer(f)
                writer.writerow(["session", "block", "language", "ns", "answer"])
                writer.writerows(rows)
            extra.append(probe)
        subprocess.run(
            [
                "Rscript",
                "--vanilla",
                Path(__file__).with_name("verify.R"),
                raw,
                site / "matched-overall.csv",
                pairs,
                site / "matched.csv",
                *extra,
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
