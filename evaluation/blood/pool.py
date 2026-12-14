"""Record all eight utility comparisons with the bounded worker pool."""
import argparse
from pathlib import Path

from . import optimized, ordered


def collect(path):
    sources = list(ordered.SOURCES)
    ordered.SOURCES += ["native/task/pool-x86_64.s","evaluation/blood/pool.py",
                        "src/task.s","src/task_native.s","src/task_expr.s"]
    try:
        optimized.collect(path)
    finally:
        ordered.SOURCES[:] = sources


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", required=True, type=Path)
    collect(parser.parse_args().collect)
