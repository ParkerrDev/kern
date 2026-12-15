"""One root per command. Time directory discovery, filtering and ordered output."""
from contextlib import contextmanager
import csv
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import re
import shlex

from evaluation.blood import published as upstream
from evaluation.cli import paired, regex

ARCHIVE = Path("bench/cli-recursive.json")
NAMES = regex.NAMES
JOBS = {
    "files": ("tree", ("--files",)),
    "hidden": ("tree", ("--files", "--hidden", "--no-ignore")),
    "lit": ("tree", ("-F", "TODO")),
    "listing": ("tree", ("-Fl", "unsafe")),
    "numbered": ("tree", ("-Fn", "pub struct ")),
    "function": ("tree", ("-E", r"fn [a-z_]+\(")),
    "ref": ("tree", ("-P", r"(\w+) == \1")),
    "context": ("tree", ("-P", r"(?<=fn )\w+(?=\(&self\b)")),
    "project": ("project", ("--files",)),
    "projectall": ("project", ("--files", "--hidden", "--no-ignore")),
    "projectlit": ("project", ("-F", "TODO")),
    "projectfn": ("project", ("-E", r"fn [a-z_]+\(")),
    "rust": ("tree", ("--files", "-g", "*.rs")),
    "modules": ("tree", ("-g", "**/mod.rs", "-F", "TODO")),
    "filter": ("tree", ("-g", "*.rs", "-g", "!**/tests/**", "-F", "TODO")),
    "select": ("project", ("-g", "project/src/**/mod.rs", "-F", "fn ")),
}
# Bind the same pinned tree at project/src. Materialize only the overlay.
OVERLAY = {
    ".gitignore": b"/src/vendor/\n/src/stdarch/\n**/tests/\n*.md\n",
    ".ignore": b"!src/**/README.md\n/src/backtrace/\n/src/core/src/num/\n",
    ".rgignore": b"!src/core/src/num/\n/src/**/benches/\n",
    "demo/.ignore": b"*.skip\n!keep.skip\n",
    "demo/gone.skip": b"TODO\n",
    "demo/keep.skip": b"fn example() {}\n",
    "demo/.hidden": b"TODO\n",
    "demo/plain": b"TODO\n",
    "demo/extra.md": b"fn hidden() {}\n",
}
LINKS = {"demo/alias": "plain", "demo/loop": ".."}


def commands():
    flags = ["--no-config", "--no-unicode", "--sort", "path", "-a", "-H", "-j1"]
    pairs = {}
    for key, (root, args) in JOBS.items():
        peer = [*flags, *(a for a in args if a != "-E"), root]
        pairs[key] = dict(SlopLang=["/lgrep", "-r", "-H", "-j1", *args, root],
                          Blood=["/bgrep", *peer], ripgrep=["/rg", *peer])
    return pairs


def setup(project):
    for sub in (".git", "src", "demo"):
        (project / sub).mkdir(parents=True)
    for path, raw in OVERLAY.items():
        (project / path).write_bytes(raw)
    for path, dest in LINKS.items():
        (project / path).symlink_to(dest)
    os.mkfifo(project / "demo/pipe")


def selected(key, name):
    """Direct membership predicates for this fixture, independent of the glob parser."""
    root, rel = name.split("/", 1)
    if key in ("hidden", "projectall"):
        return True
    parts = rel.split("/")
    if any(p.startswith(".") for p in parts):
        return False
    if root == "project":
        if parts[0] != "src":
            return rel in ("demo/plain", "demo/keep.skip") and key != "select"
        if parts[1] in ("vendor", "stdarch", "backtrace") or {"tests", "benches"}.intersection(parts[:-1]):
            return False
        if parts[-1].endswith(".md") and parts[-1] != "README.md":
            return False
    if key in ("modules", "select"):
        return parts[-1] == "mod.rs"
    if key in ("rust", "filter"):
        return name.endswith(".rs") and (key == "rust" or "tests" not in parts[:-1])
    return True


def inputs(root, paths):
    patterns = {key: re.compile(args[-1].encode(), re.ASCII) for key, (_, args) in JOBS.items()
                if "-E" in args or "-P" in args}
    hashes = {k: sha256() for k in JOBS}
    counts = dict.fromkeys(JOBS, 0)
    files = {}
    for group in ("tree", "project"):
        sources = {name if group == "tree" else "project/src/" + name[5:]: root / name for name in paths}
        if group == "project":
            sources.update({"project/" + path: raw for path, raw in OVERLAY.items()})
        manifest = sha256()
        size = rows = 0
        for name in sorted(sources, key=lambda p: os.fsencode(p).split(b"/")):
            entry = sources[name]
            raw = entry if isinstance(entry, bytes) else entry.read_bytes()
            path = os.fsencode(name)
            manifest.update(path + b"\0" + sha256(raw).digest())
            size += len(raw)
            lines = raw.split(b"\n")
            if not lines[-1]:
                lines.pop()
            rows += len(lines)
            for key, (source, args) in JOBS.items():
                if group != source or not selected(key, name):
                    continue
                if "--files" in args or "-Fl" in args:
                    if "-Fl" not in args or args[-1].encode() in raw:
                        hashes[key].update(path + b"\n")
                        counts[key] += 1
                    continue
                needle = args[-1].encode()
                for i, line in enumerate(lines, 1):
                    if key == "ref" and b" == " not in line:
                        continue
                    if patterns[key].search(line) if key in patterns else needle in line:
                        number = str(i).encode() + b":" if "-Fn" in args else b""
                        hashes[key].update(path + b":" + number + line + b"\n")
                        counts[key] += 1
        files[group] = dict(size=size, rows=rows, files=len(sources), sha256=manifest.hexdigest())
    return files, {k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in JOBS}


class Recursive(regex.Expressions):
    trial = staticmethod(paired.sample)

    @contextmanager
    def prepare(self, work, tools, cpus):
        paths = upstream.fixture_files()
        project = work / "project"
        setup(project)
        files, expected = self.inputs(upstream.WORK, paths)
        box = paired.sandbox(tools, cpus[0])
        tree = str((upstream.WORK / "tree").resolve())
        box[-1:] = ["--ro-bind", tree, "/w/tree", "--ro-bind", str(project.resolve()), "/w/project",
                    "--ro-bind", tree, "/w/project/src", "--chdir", "/w", "/measure"]
        yield files, expected, dict.fromkeys(self.jobs, box)
        if upstream.fixture_files() != paths or any((project / k).read_bytes() != v for k, v in OVERLAY.items()):
            raise ValueError("recursive fixture changed")


REVISION = "42e563951013ac94e58e6c6fb13900cd22bc262f"
PINS = {
    "compiler_image": "f5189f9052eb2cf6067872289cfbdb6d4158e82931cea736c7706d7dec5b6318",
    "sources": "7f3f17e712e86ae3e340cf1044f951bcdbfa8129f33303c33df2ba340731fa13",
    "binaries": "2ef91cada0e1b71bf9622817e0c0dcfb9453d8ab505300e3ad108a58266d790c",
    "inputs": "b581300812d088c043ccc5c77a88afdd174d4b1245080f19ff5e7b717167a022",
    "fixture": "280758e74d2b4c43830ad6618c174f6bd5077e98d81b3cbfe0384da734470583",
    "commands": "218001e0b05656d8a219bbb92535e20fbc5770470a679a4cee64900bc2e47e52"
}
study = Recursive(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    summary, sheet = study.export()
    for key, (root, args) in JOBS.items():
        unit = "paths" if "--files" in args or "-Fl" in args else "matching lines"
        summary["detail"][key].update(pattern=shlex.join([*args, root]), unit=unit)
    rows = csv.reader(StringIO(sheet))
    report = StringIO()
    writer = csv.writer(report, lineterminator="\n")
    writer.writerow([*next(rows), "arguments", "output_unit", "output_count"])
    for row in rows:
        detail = summary["detail"][row[0]]
        writer.writerow([*row, detail["pattern"], detail["unit"], detail["count"]])
    return summary, report.getvalue()


if __name__ == "__main__":
    study.run(__doc__)
