"""Compare Unicode pattern files on the character database and localized names."""
from contextlib import contextmanager
import csv
from io import StringIO
from pathlib import Path

from evaluation.cli import paired, phrases
from evaluation.cli.catalog_inputs import JOBS, commands, inputs

ARCHIVE = Path("bench/cli-catalog.json")
NAMES = phrases.NAMES
REVISION = "668494225437773bab8303cba496bef9dc2b179e"
PINS = {
    "compiler_image": "46269ecb7444329dc8fe36967bcc3bc50ea65aabe456394d04562f26f12439cb",
    "sources": "6a411b75f9c6ddbbfcb676278377a3bb31ba675fcbaf15dedaad3a377c8b3a72",
    "binaries": "c2f56d652efcde17b6a13b0da192809ccaa67b9bd5c5711379b9ee8cf8684aaf",
    "inputs": "ee0685cd6cd3fe5b037f9b456941da364b5c1ea424ed0d626a99e5e1f9bd6902",
    "fixture": "faf516b441c08dca6c009011dc39edce051e84690449098a37a55be8d8068066",
    "commands": "8976687b4e42147dcd30469617722a290eb3cbddec9a00e5beb7314fd4640964"
}


class Catalog(phrases.Phrases):
    @contextmanager
    def prepare(self, work, tools, cpus):
        patterns = work / "patterns"
        with super().prepare(work, {**tools, "patterns": patterns}, cpus) as prepared:
            _, fixture, _ = prepared
            yield prepared
            for key, group in self.commands().items():
                if "-f" in group["SlopLang"] and paired.digest(patterns / key) != fixture[key]["pattern_sha256"]:
                    raise ValueError(f"pattern file changed during measurement {key}")


study = Catalog(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export(source=study):
    summary, sheet = source.export()
    for key, row in summary["detail"].items():
        row.update(patterns=source.jobs[key][1], inverted=key == "exclude")
        if row["inverted"]:
            row["unit"] = "returned lines"
    rows = csv.reader(StringIO(sheet))
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow([*next(rows), "patterns", "returned_lines", "inverted"])
    for row in rows:
        record = summary["detail"][row[0]]
        writer.writerow([*row, record["patterns"], record["count"], int(record["inverted"])])
    return summary, output.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
