"""Validate all distinct images from the two smoothing comparisons."""
from pathlib import Path
import tempfile

from evaluation.signals.check import replay
from .run import TASK, sources
from .summary import archive


if __name__ == "__main__":
    records = dict(archive("run", 1)["programs"][TASK])
    records.update(archive("prior", 1)["programs"][TASK])
    with tempfile.TemporaryDirectory(dir="build") as folder:
        work = Path(folder)
        sources(work, TASK)
        replay(work, TASK, records)
