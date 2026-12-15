"""Time the native pair filter and visible line tracking with six reserved searches."""
from pathlib import Path

from evaluation.cli import phrases, regex
from evaluation.cli.stream_inputs import JOBS, RESERVED, commands, inputs

ARCHIVE = Path("bench/cli-streams.json")
NAMES = phrases.NAMES
REVISION = "26990e6c08d1801ea84aa76d4afc34e78e6b3bdb"
PINS = {
    "compiler_image": "c8c13ffb88a566bca05e5948ba033e3d7f856688f47673f514d51d9f76a39d9b",
    "sources": "f14e7975ea6f2353099760dea8745825c3860c9c3321f746b54957e7f5ca1959",
    "binaries": "25541b1b26d1ac68d23040633e7f26b67b1bbbf69f5ff0e8888f928dbe972168",
    "inputs": "2eb9cd10edaa584db19f709d891f8f79606a3e008734e7ea4508e3c0156b42f8",
    "fixture": "7e5ddfa4b62da38e2f45958785fb4123e99a31b877971a77ffdeb6729067c27f",
    "commands": "1b10eaa96452c439d5fcb0e766ac0c8c8d543bf3faaf6364c3c4e38953839f22"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    summary, sheet = regex.pattern_report(study)
    for key, record in summary["detail"].items():
        record["reserved"] = key in RESERVED
    return summary, sheet


if __name__ == "__main__":
    study.run(__doc__)
