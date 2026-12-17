"""Collect on request, then publish the complete study through the existing site build."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    opt = cli.parse_args()
    when = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("build") / ("matched-" + when)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["make", "metal"], check=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "evaluation.matched.run",
            folder,
            "--cpu",
            str(opt.cpu),
            "--revision",
            revision,
        ],
        check=True,
    )
    for module, args in (
        ("startup", [folder]),
        ("correctness", [folder]),
        ("volume", [folder, folder]),
        ("kit", [folder]),
    ):
        subprocess.run(
            [sys.executable, "-m", f"evaluation.matched.{module}", *args], check=True
        )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "evaluation.matched.report",
            "--import-run",
            folder / "trial.json.gz",
        ],
        check=True,
    )
    subprocess.run(["make", "site"], check=True)


if __name__ == "__main__":
    main()
