"""Fifteen searches with a repeated capture and assertions on its context."""
from functools import partial
from pathlib import Path

from evaluation.cli import regex

ARCHIVE = Path("bench/cli-guards.json")
NAMES = regex.NAMES
JOBS = {
    "scope": ("tree", r"(?<!\w)(\w+)::\1\b"),
    "call": ("tree", r"\b(\w+)::\1(?=\()"),
    "equality": ("tree", r"\b(\w+) == \1(?!\w)"),
    "assignment": ("tree", r"(?<= )(\w+) = \1\b"),
    "space": ("tree", r"(?<!\w)(\w+)\s+\1(?!\w)"),
    "field": ("tree", r"\b(\w+): \1\b(?!:)"),
    "path": ("tree", r"(?<=/)(\w+)/\1(?!\w)"),
    "range": ("tree", r"(?<![0-9])(\d+)\.\.\1(?![0-9])"),
    "member": ("tree", r"(?<!\.)\b(\w+)\.\1(?!\w)"),
    "letters": ("tree", r"(?<!\w)([a-z]+)\s+\1(?![a-z])"),
    "colon": ("tree", r"(?<!:)(\w+)::\1(?!:)"),
    "hyphen": ("tree", r"(?<!-)(\w+)-\1(?!-)"),
    "same": ("tree", r"(?<= )(\w+) == \1(?!\w)"),
    "scoped": ("tree", r"(?<!:)(\w+)::\1(?=::)"),
    "struct": ("tree", r"(?<= )(\w+): \1(?=,)"),
}


commands = partial(regex.pcre_commands, JOBS)
REVISION = "fa581e0d7b2e885ec41f49425199e8ce1dfe92bb"
PINS = {
    "compiler_image": "47380c6153395cc33527f19ac8ca40e015285e7934f44602df0832e028c45b34",
    "sources": "adec97224c03af734625578cd2ad64da182592c5e60561db725e9225f9124e14",
    "binaries": "beeae32f696820c643dc266840d7b3bc0962bb721a947b0ea3ad98509e04268f",
    "inputs": "a20e4dd7816e9c4405a313397f17b9a08de88b6fe1186f550de7bead42f5c2d5",
    "fixture": "dfb46f79210f33de6a497d4a36c1f2bac4a0965cd2cbc3572d30ae49152df906",
    "commands": "c83ae1b62f38b7453ca0cbec1ddd1dcb08ae0bdd956a5696eab657aafda50442"
}
study = regex.Expressions(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands,
                          partial(regex.inputs, jobs=JOBS), names=NAMES)
checked = study.checked
export = partial(regex.pattern_report, study)

if __name__ == "__main__":
    study.run(__doc__)
