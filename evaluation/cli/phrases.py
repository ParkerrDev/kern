"""Long Unicode fixed strings. Rebuild both lgrep versions with one compiler."""
from dataclasses import replace
from functools import partial
import json
from pathlib import Path

from evaluation.cli import listing, paired, regex, runs
from evaluation.cli.phrase_inputs import JOBS, commands, inputs

ARCHIVE = Path("bench/cli-phrases.json")
NAMES = runs.NAMES


class Resampled:
    """Keep the ordinary intervals and resolve smaller tails in a separate table."""
    local_draws: int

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



class Phrases(runs.Runs):
    prepare = paired.Study.prepare
    trial = staticmethod(paired.sample)


REVISION = "f18a932e60916eba76e9451cdd0e38318934a410"
PINS = {
    "compiler_image": "7b4f0de52ed184e66425608472217b18eb27b73f75f7035b7d17eef7a5b4ec20",
    "sources": "4ab8f49170454c25289be48ccbb0b4ba7423cad7a3646255201108f26218b3d5",
    "binaries": "a72614e84d7c02758046ea61259540a7dd3e09b6ab5e83825dee93c7ae633c7a",
    "inputs": "9740573d943a0d944ab615cf290d3a7fc06220c185d4f12bf8c71e1bdf586176",
    "fixture": "b42e567ea6d7c091293ba4cddcf12da79d309d03c313d01ce32ddeaf4d6ce010",
    "commands": "e3d4a3b6a24319f8970d534362a0fa933ee59e4870140a4df1fce530674e7960"
}
study = Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
# Both lgrep versions use the same compiler within each run. The second
# compiler also includes the change to the native substring scan.
before = replace(study, archive=Path("bench/cli-phrases-before.json"),
                 revision="8bdb3d308b35d0db0bc2fbc4a6705d351d00b1d4",
                 pins={**PINS,
                       "compiler_image": "c1935e08060ea942e36fedc5d0c5490a9975fc4ec7a4142c54704d5f9e5a7488",
                       "sources": "fefbd4b15dc53d430c4377f049dc47c84429259afa1c276db06d64fce5911da5",
                       "binaries": "3e682a3ee9a0de2a0293be55f5e64673dd7d48126e3d30ea9d5f14a9dff25ca2"})
checked = study.checked
export = partial(regex.pattern_report, study)


if __name__ == "__main__":
    study.run(__doc__)
