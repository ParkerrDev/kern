"""Share one three-byte index across folded patterns in 22 searches."""
import csv
from io import StringIO
import json
from pathlib import Path

from evaluation.cli import phrases
from evaluation.cli.index_inputs import JOBS, RESERVED, commands, inputs

ARCHIVE = Path("bench/cli-indexed.json")
NAMES = phrases.NAMES
REVISION = "668494225437773bab8303cba496bef9dc2b179e"
PINS = {
    "compiler_image": "46269ecb7444329dc8fe36967bcc3bc50ea65aabe456394d04562f26f12439cb",
    "sources": "6a411b75f9c6ddbbfcb676278377a3bb31ba675fcbaf15dedaad3a377c8b3a72",
    "binaries": "c2f56d652efcde17b6a13b0da192809ccaa67b9bd5c5711379b9ee8cf8684aaf",
    "inputs": "0afc5ab67f6cbd52fecd9559710dc4505e86e393359fa7573b898384e5c52782",
    "fixture": "f14f64d20f150dc6b4c989a390d95985b372b0be185c6916fd6958faaee0658a",
    "commands": "a78c00b5caa330c28f659b4786fe8e7d05471c39a1dad09c0ef52984674db06f"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export(source=study):
    summary, sheet = source.export()
    for key, record in summary["detail"].items():
        record["patterns"] = list(JOBS[key][1])
        record["reservedFirstRun"] = key in RESERVED
    rows = csv.reader(StringIO(sheet))
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow([*next(rows), "patterns", "matching_lines", "reserved_first_run"])
    for row in rows:
        record = summary["detail"][row[0]]
        writer.writerow([*row, json.dumps(record["patterns"], ensure_ascii=False),
                         record["count"], int(record["reservedFirstRun"])])
    return summary, output.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
