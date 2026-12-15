"""Repeat the 24-command suite with type-restricted size filters."""
from pathlib import Path

from evaluation.cli import joint, utilities

ARCHIVE = Path("bench/cli-typed.json")
REVISION = "4c83209e9bba6ef741f9ebe375e2c32d550413ac"
PINS = {
    **utilities.PINS,
    "binaries": "519e99e5197508a61a7d8804f4fd2ed12a4d0e7a3a1a65e698f07f636a7933ed",
    "sources": "c95804c173865badc63a093159c71b70622bee172cfbe5f7b5cbbf0d74885217",
}
DESIGN = utilities.DESIGN._replace(archive=ARCHIVE, revision=REVISION, pins=PINS)


if __name__ == "__main__":
    joint.main(DESIGN, __doc__)
