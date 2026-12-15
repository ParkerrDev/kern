"""Alternation on a pinned source tree. Rebuild both lgrep programs with one compiler."""
from functools import partial
from pathlib import Path

from evaluation.cli import regex, runs

ARCHIVE = Path("bench/cli-choices.json")
NAMES = runs.NAMES
JOBS = {
    "todos": ("tree", r"TODO|FIXME|HACK"),
    "errors": ("tree", r"panic!|unreachable!|unimplemented!|todo!"),
    "abi": ("tree", r'extern "(C|system|Rust)"'),
    "bounds": ("tree", r"\b(usize|isize)\b"),
    "types": ("tree", r"\b(u|i)(8|16|32|64|128)\b"),
    "test": ("tree", r"#\[(test|bench|ignore|should_panic)\]"),
    "fields": ("tree", r"pub (struct|enum|trait) [A-Z]\w+"),
    "docs": ("tree", r"^[ \t]*(///|//!) [A-Z]"),
    "results": ("tree", r"\b(Ok|Err|Some|None)\("),
    "imports": ("tree", r"(use|mod) [a-z_]+;"),
    "suffix": ("tree", r"\.(unwrap|expect|clone)\("),
    "links": ("tree", r"https?://(github\.com|doc\.rust-lang\.org|crates\.io)/"),
}


def commands():
    pairs = regex.commands(JOBS)
    for args in pairs.values():
        args["Previous"] = ["/previous", *args["SlopLang"][1:]]
    return pairs


REVISION = "2e2722e4a482abdafd43afe102f46e0ae761fc12"
PINS = {
    "compiler_image": "5d7a91fcc373b2e210b4ccb4d3a18da887c9c0db7582beacb20d7f25401d6bdb",
    "sources": "4055722048e1296be929bf2bc999b637e3fb20d7a7180cbd90b9570d20990ca4",
    "binaries": "0cc4178483bbb6eb85b5e6b39aebda41d4dcfc31e56f7548cb83644a6e85ff39",
    "inputs": "a20e4dd7816e9c4405a313397f17b9a08de88b6fe1186f550de7bead42f5c2d5",
    "fixture": "e0b0621cc0911c4b109bc1017127044fe0cd5c13bf2c2c41a921f9fa148ca438",
    "commands": "d5d53f853279afce3187ffa1895b7f85334dfdb122cb69a3281f37a665cba760"
}
study = runs.Runs(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands,
                  partial(regex.inputs, jobs=JOBS), names=NAMES)
checked = study.checked
export = partial(regex.pattern_report, study)

if __name__ == "__main__":
    study.run(__doc__)
