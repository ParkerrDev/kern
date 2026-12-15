"""Check all three folded bytes before full verification on long Unicode searches."""
import csv
from io import StringIO
import json
from pathlib import Path

from evaluation.cli import listing, phrases, regex
from evaluation.cli.triple_inputs import JOBS, RESERVED, commands, inputs

ARCHIVE = Path("bench/cli-triples.json")
NAMES = phrases.NAMES
REVISION = "d112376ef5d438411a7a30446190ed16fb632802"
PINS = {
    "compiler_image": "c8c13ffb88a566bca05e5948ba033e3d7f856688f47673f514d51d9f76a39d9b",
    "sources": "d6f8ad474dfc3456d10922cab9275b984a8dc673623646b3975dc63e24dff8f4",
    "binaries": "6a6d8333e4cef4848a4331a2c1a4e28ea4d676270873b208945e29361def0ac6",
    "inputs": "5532246a6171c10737897c760368935cba7c763c7f2a83ec7766ed83855d4bf0",
    "fixture": "c08900cb14e0609134fbd34304a451cb66d06c3e41707734fba6b8a11b142ca8",
    "commands": "a8f238bb4ec45d14f5708254e41edb14d5d52dc05f2fcf1c8d4da866098044ef"
}


class Triples(phrases.Phrases):
    # The ordinary 10,000 draws cannot resolve a 1/10,080 tail.
    # Preserve that result. Use five ranks per tail for the local table.
    local_draws = 50_400

    def local_intervals(self, data):
        return listing.intervals(data, tuple(self.jobs), self.names, draws=self.local_draws)

    def collect(self, work, frozen, progress):
        data = super().collect(work, frozen, progress)
        data["supplemental"] = self.local_intervals(data)
        return data

    def export(self):
        data = json.loads(self.archive.read_bytes())
        local = data["supplemental"]
        if local["draws"] != self.local_draws or data["intervals"]["draws"] != 10_000:
            raise ValueError("changed bootstrap resolution")
        return self.report({**data, "intervals": local})


study = Triples(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    summary, sheet = regex.pattern_report(study)
    for key, record in summary["detail"].items():
        record["reserved"] = key in RESERVED
    rows = csv.reader(StringIO(sheet))
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow([*next(rows), "supplemental_bootstrap_draws", "reserved"])
    for row in rows:
        writer.writerow([*row, study.local_draws, int(row[0] in RESERVED)])
    return summary, output.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
