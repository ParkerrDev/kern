"""Character class runs with no mandatory literal. Full ordered source tree results."""
from functools import partial
from pathlib import Path
import subprocess

from evaluation.cli import paired, regex

ARCHIVE = Path("bench/cli-runs.json")
NAMES = (*regex.NAMES, "Previous")
JOBS = {
    "digits": ("tree", r"\d{5,}"),
    "upper": ("tree", r"\b[A-Z]{5,}\b"),
    "indent": ("tree", r"^[ \t]{28,}[^ \t]"),
    "bytes": ("tree", r"[\x80-\xff]{3,}"),
    "punct": ("tree", r"[!?@#$%&*]{3,}"),
    "camel": ("tree", r"[a-z][A-Z]{3}[a-z]"),
    "enum": ("tree", r"\b[A-Z][A-Z0-9_]{4,}[0-9]\b"),
    "tail": ("tree", r"[!-/:-@\[-`{-~]{4,}$"),
}


def commands():
    pairs = regex.commands(JOBS)
    for args in pairs.values():
        args["Previous"] = ["/previous", *args["SlopLang"][1:]]
    return pairs


class Runs(regex.Expressions):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        source = frozen / "previous.kn"
        pins[source] = paired.digest(source)
        info["sources"]["previous"] = pins[source]
        binary = tools["previous"] = work / "previous"
        subprocess.run([frozen / "slop", "build", source, *self.flags, "-o", binary], check=True)
        pins[binary] = paired.digest(binary)
        info["binaries"]["previous"] = [pins[binary], binary.stat().st_size]
        return tools, pins, info


REVISION = "8a175eb11110690d4f8048879d9cfea322099456"
PINS = {
    "compiler_image": "5f9c616cc530cacbed8cb90ef54a39416d1f2215db046df8c931321291d412ea",
    "sources": "b3259c7a3b061634a41b3427fdf44a947a0113f452fd2e69dd104f05580868e2",
    "binaries": "a43ef04cb43bf1a9431a8a1f4d0e7eeffb398360ea0db7f1ea142b03c4b450bf",
    "inputs": "a20e4dd7816e9c4405a313397f17b9a08de88b6fe1186f550de7bead42f5c2d5",
    "fixture": "bac2b59a53dbe9a09b295a682eb4d4003d9cdda36d312f3144051d4c9f91f408",
    "commands": "202445b2559425a13c9c8ce7fa60b20785769aef689d9b899a5fba4af19bec23"
}
study = Runs(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, partial(regex.inputs, jobs=JOBS), names=NAMES)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
