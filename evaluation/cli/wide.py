"""Search 16 to 256 folded strings with a bounded queue of verified hits."""
import csv
from io import StringIO
import json
from pathlib import Path

from evaluation.cli import phrases
from evaluation.cli.wide_inputs import JOBS, RESERVED, commands, inputs

ARCHIVE = Path("bench/cli-wide.json")
NAMES = phrases.NAMES
REVISION = "c849f938f175eb92b5a302765e7ed7623c3f8cee"
PINS = {
    "compiler_image": "c3317e0d57d39f4db9dc2124c3eeb9e1ba65f6c580f175aaed18fc2d3b5c5229",
    "sources": "ed97383e74dc525853affed8b2d2b2432e66277a044634b9bbbeb802320541b6",
    "binaries": "df8a243f042985a8dc4810dbe7c134c56f13d54c2684f973a72eb430c9cfd52c",
    "inputs": "bdb2a44f369fdf08a9e1abd2370f1fb7540210efd9f08936968020694e323357",
    "fixture": "c78c8b8e91843d208674be758e901925e4f72195f44c6afe8cf3b3ac06365efa",
    "commands": "2e6da638e3007014b825faf625e21db5e4f34fc123ad9a3e085abf24c68d063f"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    summary, sheet = study.export()
    for key, record in summary["detail"].items():
        record["patterns"] = list(JOBS[key][1])
        record["reserved"] = key in RESERVED
    rows = csv.reader(StringIO(sheet))
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow([*next(rows), "patterns", "matching_lines", "reserved"])
    for row in rows:
        record = summary["detail"][row[0]]
        writer.writerow([*row, json.dumps(record["patterns"], ensure_ascii=False),
                         record["count"], int(record["reserved"])])
    return summary, output.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
