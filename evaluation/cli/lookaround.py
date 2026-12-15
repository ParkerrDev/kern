"""Twelve lookaround searches with an independent byte oracle."""
from functools import partial
from pathlib import Path

from evaluation.cli import regex

ARCHIVE = Path("bench/cli-lookaround.json")
NAMES = regex.NAMES
JOBS = {
    "behind": ("tree", r"(?<=fn )\w+"),
    "ahead": ("tree", r"pub(?= fn )"),
    "nonpub": ("tree", r"(?<!pub )fn \w+"),
    "nontest": ("tree", r"fn (?!test_)\w+\("),
    "methods": ("tree", r"(?<=fn )\w+(?=\(&self\b)"),
    "types": ("tree", r"\bimpl(?=<[^>]+>)"),
    "todo": ("tree", r"//(?=.*TODO)"),
    "comments": ("tree", r"//(?!/)[^\n]+"),
    "unsafe": ("tree", r"(?<![A-Za-z0-9_])unsafe\b"),
    "impl": ("tree", r"impl(?!\s+.*\bfor\b)\s+\w+"),
    "public": ("tree", r"\bpub (?=(?:unsafe )?fn )\w+"),
    "names": ("tree", r"fn (?=[a-z_]+\()(?!.{0,16}_test\b)\w+"),
}


commands = partial(regex.pcre_commands, JOBS)
REVISION = "7aa5c149433b5922dc8d9734a2905aef93a1b366"
PINS = {
    "compiler_image": "f5189f9052eb2cf6067872289cfbdb6d4158e82931cea736c7706d7dec5b6318",
    "sources": "22f2764e74dd5b4a3b7ad086967e93edcdc04d122263b4eb21e575e6747197ec",
    "binaries": "9fde8496bcc080bdd75e4891c6ca96fc6d56084344ee0ea0d7d65418cf776de3",
    "inputs": "a20e4dd7816e9c4405a313397f17b9a08de88b6fe1186f550de7bead42f5c2d5",
    "fixture": "274bafd268d657ae67b525341803ea6a1613dab49d423c0d9ef140a6b9cf10a1",
    "commands": "e626e0c81060dfd58654a3bd7073b0dc6c7646dfa29ac1df5b1f766aad9a2ce0"
}
study = regex.Expressions(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands,
                          partial(regex.inputs, jobs=JOBS), names=NAMES)
checked = study.checked
export = partial(regex.pattern_report, study)

if __name__ == "__main__":
    study.run(__doc__)
