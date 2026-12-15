"""One repeated capture in eight byte searches, including both bgrep examples."""
from functools import partial
from pathlib import Path

from evaluation.cli import regex

ARCHIVE = Path("bench/cli-backrefs.json")
NAMES = regex.NAMES
JOBS = {
    "equality": ("tree", r"(\w+) == \1"),
    "doubled": ("tree", r"(\w+)\s+\1\b"),
    "words": ("tree", r"\b(\w+)\s+\1\b"),
    "scope": ("tree", r"(\w+)::\1"),
    "member": ("tree", r"(\w+)\.\1\b"),
    "inequality": ("tree", r"(\w+) != \1"),
    "assignment": ("tree", r"\b(\w+) = \1\b"),
    "hyphen": ("tree", r"(\w+)-\1\b"),
}


commands = partial(regex.pcre_commands, JOBS)
REVISION = "e16135b305cf28970436ff27cd385834b39f40c7"
PINS = {
    "compiler_image": "5f9c616cc530cacbed8cb90ef54a39416d1f2215db046df8c931321291d412ea",
    "sources": "8127748d101a57c64e4beb30e5b8d1821172a4912160475011f8b0711013e1b7",
    "binaries": "ea3a0e1e110bd17babef1c1850df7eefce63c06eb62e0da0cb44557c89600cd7",
    "inputs": "a20e4dd7816e9c4405a313397f17b9a08de88b6fe1186f550de7bead42f5c2d5",
    "fixture": "7da3957035f5912e9f89285c8311e2943a68e1acc47f0d47f8bab52c7acee822",
    "commands": "0c595205785821c081f452dd2c1d8affc4edc92d3f9b168bfab49feb92a260a8"
}
study = regex.Expressions(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands,
                          partial(regex.inputs, jobs=JOBS), names=NAMES)
checked = study.checked
export = partial(regex.pattern_report, study)

if __name__ == "__main__":
    study.run(__doc__)
