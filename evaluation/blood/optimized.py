"""Collect fresh ordered utility trials with the optimized task backend."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from . import ordered, published


def collect(path):
    # Use private builds, leaving the default profile and archives untouched.
    saved = dict(published.TOOLS)
    with tempfile.TemporaryDirectory(dir=published.ROOT/"build") as work:
        ordered.SOURCES.append("evaluation/blood/optimized.py")
        try:
            for tool in ("lfind", "lgrep"):
                image = Path(work)/tool
                subprocess.run(["./kern", "build", f"utilities/{tool}.kn", "--io", "--workers",
                                "--opt", "--no-solver", "-o", image], cwd=published.ROOT,
                               check=True, timeout=30)
                published.TOOLS[tool] = image
            ordered.collect(path)
        finally:
            ordered.SOURCES.pop()
            published.TOOLS.update(saved)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, required=True)
    collect(parser.parse_args().collect)
