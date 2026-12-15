"""Repeat the 24-command suite with deferred directory device lookups."""
from pathlib import Path

from evaluation.cli import joint, utilities

ARCHIVE = Path("bench/cli-lookup.json")
REVISION = "92c0e3c78f0e4e43af1f300660ea5093ba7451ab"
PINS = {
    **utilities.PINS,
    "binaries": "918526c763b906c48fc296d0deae554d664dfd66d0aa7fb385def9ebdb186ab8",
    "sources": "dcc058e1b6dace7fbd96d3a70bef91b1049f7b392780a07f9f7c8c877d5652d4",
}
DESIGN = utilities.DESIGN._replace(archive=ARCHIVE, revision=REVISION, pins=PINS)


if __name__ == "__main__":
    joint.main(DESIGN, __doc__)
