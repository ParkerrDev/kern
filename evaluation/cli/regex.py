"""Eight byte regex searches on the pinned source tree, with full ordered stream checks."""
from contextlib import contextmanager
import csv
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import re

from evaluation.blood import published as upstream
from evaluation.cli import measure, paired

ARCHIVE = Path("bench/cli-regex.json")
NAMES = ("SlopLang", "Blood", "ripgrep")
JOBS = {
    "fn": ("tree", r"fn [a-z_]+\("),
    "trait": ("tree", r"pub (trait|struct|enum) [A-Z][a-zA-Z0-9_]*"),
    "derive": ("tree", r"#\[derive\([^]]+\)\]"),
    "result": ("tree", r"-> (Result|Option)<[A-Za-z_]+"),
    "comment": ("tree", r"^[ \t]*/// .*[.!?]$"),
    "impl": ("tree", r"impl<[^>]+> [A-Za-z_]+"),
    "constant": ("tree", r"const [A-Z][A-Z0-9_]{2,}:"),
    "unsafe": ("tree", r"\bunsafe\s+fn\s+\w+"),
}


def commands(jobs=JOBS):
    flags = ["--no-config", "--no-unicode", "--sort", "path", "-a", "-H", "-j1"]
    return {key: dict(SlopLang=["/lgrep", "-E", "-H", "-j1", "--", pattern],
                      Blood=["/bgrep", *flags, "--", pattern],
                      ripgrep=["/rg", *flags, "--", pattern])
            for key, (_, pattern) in jobs.items()}


def pcre_commands(jobs):
    pairs = commands(jobs)
    for group in pairs.values():
        group["SlopLang"][1] = "-P"
        for name in ("Blood", "ripgrep"):
            group[name].insert(1, "-P")
    return pairs


def pattern_report(study):
    summary, sheet = study.export()
    for key, (_, pattern) in study.jobs.items():
        summary["detail"][key]["pattern"] = pattern
    rows = csv.reader(StringIO(sheet))
    report = StringIO()
    writer = csv.writer(report, lineterminator="\n")
    writer.writerow([*next(rows), "pattern", "matching_lines"])
    for row in rows:
        detail = summary["detail"][row[0]]
        writer.writerow([*row, detail["pattern"], detail["count"]])
    return summary, report.getvalue()


def inputs(root, paths, jobs=JOBS):
    """Reference semantics use LF records, even for a final unterminated line."""
    matchers = {k: re.compile(p.encode(), re.ASCII) for k, (_, p) in jobs.items()}
    hashes = {k: sha256() for k in jobs}
    counts = dict.fromkeys(jobs, 0)
    rows = size = 0
    for name in paths:
        raw = (root / name).read_bytes()
        size += len(raw)
        lines = raw.split(b"\n")
        if not lines[-1]:
            lines.pop()
        rows += len(lines)
        prefix = os.fsencode(name) + b":"
        for key, matcher in matchers.items():
            for line in lines:
                if matcher.search(line):
                    hashes[key].update(prefix + line + b"\n")
                    counts[key] += 1
    files = dict(tree=dict(size=size, rows=rows, files=len(paths), sha256=upstream.CORPUS[0],
                           operands=sha256(b"".join(os.fsencode(p)+b"\n" for p in paths)).hexdigest()))
    return files, {k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in jobs}


class Expressions(paired.Study):
    flags = ["--io", "--workers", "--opt", "--no-solver"]

    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        rg = tools["rg"] = measure.TOOLS["rg"]
        pins[rg] = paired.digest(rg)
        info["binaries"]["rg"] = [pins[rg], rg.stat().st_size]
        return tools, pins, info

    @contextmanager
    def prepare(self, work, tools, cpus):
        paths = upstream.fixture_files()
        files, expected = self.inputs(upstream.WORK, paths)
        box = paired.sandbox(tools, cpus[0])
        box[-1:] = ["--ro-bind", str(upstream.WORK / "tree"), "/w/tree", "--chdir", "/w", "/measure"]
        yield files, expected, dict.fromkeys(self.jobs, (box, paths))
        if upstream.fixture_files() != paths:
            raise ValueError("source operands changed")

    def trial(self, context, work, pair, key, name, expected):
        # Archive the common ordered list once by digest. Pass it to every executable.
        box, paths = context
        return paired.sample(box, work, {name: [*pair[name], *paths]}, key, name, expected)


REVISION = "09f4fc04bdb99c61d0833a684a567869ccfdf127"
PINS = {
    "compiler_image": "8b78ebc2b0a876739212d19fb2f7155f4e27549e0464cb75536152d16d0714e9",
    "sources": "7a858892f53e6909e3ce84dbf11bfc79edb3ff8eb5a99bc6b7ef094e2da84dc4",
    "binaries": "b5395fa11c84109cbf8094f786101b0e638c6cc080d51bc6ad6237f22430f6b1",
    "inputs": "a20e4dd7816e9c4405a313397f17b9a08de88b6fe1186f550de7bead42f5c2d5",
    "fixture": "d4cb773b409632d21a4d82b2b40e568e0a63fbe22682ada1ff5be5fb863c73e2",
    "commands": "8ce2db627ca9d5c31e66f4f9057e67646181fdcc6ad2bdb2b202e66bf326ea4a"
}
study = Expressions(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
