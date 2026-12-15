"""Search multiple folded strings, emitting each selected line once."""
import csv
from io import StringIO
import json
from pathlib import Path

from evaluation.cli import multi_inputs, phrases

JOBS = multi_inputs.ALL
ADDED = multi_inputs.FRESH
inputs = multi_inputs.expanded


def commands():
    return multi_inputs.commands(JOBS)


ARCHIVE = Path("bench/cli-multiple.json")
NAMES = phrases.NAMES
REVISION = "fd01f2a4d1a7f60cb204406bc544a659906534d1"
PINS = {
    "compiler_image": "812ff0567311b585f4f92553f29940b3b808eadf88c77870f315f2f26a979cd3",
    "sources": "53adee288d176def21f64d8b2124f79877f174e37644c6694d954d163a56106f",
    "binaries": "e69d6ef05a96e68ca71529758666a7e89bd48cb7d558dfca05bfc50de4579b31",
    "inputs": "dd0e9e323be3649ff7277e261a9cf0763062e0f61736d4dd6c17beeb246a35d9",
    "fixture": "883500a12c63bea3e4977d6b7782874e87ca17b470d943f0ec3fb8f172b3ee98",
    "commands": "4810da7cbfd70352b50e0495e8f9e553bb123451d18d2a13d65615e9bc482513"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    summary, sheet = study.export()
    for key, record in summary["detail"].items():
        record["patterns"] = list(JOBS[key][1])
        record["added_in_second_run"] = key in ADDED
    rows = csv.reader(StringIO(sheet))
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow([*next(rows), "patterns", "matching_lines", "added_in_second_run"])
    for row in rows:
        record = summary["detail"][row[0]]
        writer.writerow([*row, json.dumps(record["patterns"], ensure_ascii=False),
                         record["count"], int(record["added_in_second_run"])])
    return summary, output.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
