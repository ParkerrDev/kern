"""Discover the published comparison groups each language actually appears in."""

import csv
from collections import defaultdict
import json
from math import isfinite
from pathlib import Path

SITE = Path("docs")
# Named responses in the 2026 Stack Overflow language table, with common display names.
SURVEY = """JavaScript|SQL|HTML/CSS|Python|Bash/Shell|TypeScript|Java|C#|PowerShell|C++|C|Rust|PHP|Go|Kotlin|Lua|Assembly|Swift|Ruby|Dart|R|Nix|GDScript|Visual Basic (.NET)|VBA|Groovy|Perl|MATLAB|Zig|MicroPython|Common Lisp|Elixir|Objective-C|Haskell|Scala|Delphi|Fortran|Erlang|Julia|Clojure|Gleam|Ada|F#|OCaml|COBOL|Prolog|Solidity|Mojo|Odin|Elm""".split(
    "|"
)
EXTRA = """APL|AWK|Apex|Ballerina|BASIC|Cairo|CFML|CoffeeScript|CUDA|Eiffel|Emacs Lisp|Forth|Hack|Haxe|Idris|J|LabVIEW|Logo|Luau|MQL5|Octave|Pascal|PL/SQL|PureScript|Racket|Raku|Roc|SAS|Scratch|Smalltalk|Standard ML|Stata|SystemVerilog|Tcl|VHDL|WebAssembly|Wolfram Language|ABAP""".split(
    "|"
)
ALIASES = {
    "Kern": "Metal",
    "Lisp": "Common Lisp",
    "Strict": "Metal",
    "Clang": "C",
    "GCC": "C",
    "ASM": "Assembly",
    "Node": "JavaScript",
    "Deno": "JavaScript",
    "Bun": "JavaScript",
    "ObjC": "Objective-C",
    "Zero": "ZeroLang",
    "dust": "Rust",
    "diskus": "Rust",
    "dua": "Rust",
}
MEASURES = {
    "wall_ms": ("Elapsed", "ms"),
    "cpu_ms": ("CPU", "ms"),
    "peak_kib": ("Peak RSS", "KiB"),
    "sampled_group_rss_kib": ("Sampled group RSS", "KiB"),
    "sampled_group_pss_kib": ("Sampled group PSS", "KiB"),
    "executable_bytes": ("Executable", "B"),
}


def utility_rows(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    if "program" in rows[0]:
        groups = defaultdict(dict)
        for r in rows:
            groups[r["workload"]][r["program"]] = r
        for task, group in groups.items():
            for key, metric in zip(
                (
                    "median_ms",
                    "median_cpu_ms",
                    "median_peak_rss_kib",
                    "executable_bytes",
                ),
                ("wall_ms", "cpu_ms", "peak_kib", "executable_bytes"),
            ):
                yield task, metric, group["SlopLang"][key], group["Blood"][key]
    elif "reference" in rows[0]:
        for r in rows:
            if r["reference"] == "Blood":
                yield (
                    r["seed"] + " · " + r["command"],
                    r["metric"],
                    r["new_median"],
                    r["reference_median"],
                )
    else:
        for r in rows:
            if r.get("baseline", "Blood") == "Blood":
                yield (
                    r["workload"],
                    r["metric"],
                    r["sloplang_median"],
                    r.get("blood_median") or r["baseline_median"],
                )


def utilities():
    out = []
    seen = set()
    for path in sorted(SITE.glob("blood-*.csv")):
        if path.name == "blood-utilities.csv":  # Already in the five-job explorer.
            continue
        prefix = path.stem.removeprefix("blood-").replace("-", " ").capitalize()
        for task, metric, metal, blood in utility_rows(path):
            title = prefix + " · " + task.replace("_", " ")
            key = (title, metric)
            if key in seen or not all(
                isfinite(float(v)) and float(v) > 0 for v in (metal, blood)
            ):
                raise ValueError((path, key))
            seen.add(key)
            out.append(
                [title, *MEASURES[metric], float(metal), float(blood), path.name]
            )
    return out


def directory(languages, tools, archive):
    choices = {name: {} for name in SURVEY + EXTRA + list(languages)}
    studies = json.loads(
        (SITE / "leaderboard-data.js")
        .read_text()
        .removeprefix("const languageData = ")
        .rstrip(";\n")
    )
    for record in studies["catalog"] + archive:
        for raw, _ in record["rows"]:
            name = raw.split()[0]
            canonical = ALIASES.get(name, name)
            choices.setdefault(canonical, {}).setdefault(
                record["area"], [record["task"], record["metric"]]
            )
    for name in ("Blood", "Metal"):
        choices[name]["Blood utilities"] = tools[0][:2]
    return dict(sorted(choices.items(), key=lambda item: item[0].casefold()))


def historical():
    from statistics import median

    pilot = json.loads(Path("bench/results.json").read_text())
    aliases = {
        "Kern": "Metal",
        "Kern+laws": "Metal · laws",
        "Branches": "Metal · branches",
        "Strict": "Metal · strict",
        "Zero": "ZeroLang",
    }
    archive = []
    for key, metric, unit in [
        ("run_us", "Launch", "µs"),
        ("build_ms", "Build", "ms"),
        ("elf_bytes", "Executable", "B"),
        ("rss_at_output_kib", "RSS at output", "KiB"),
    ]:
        field = []
        for name, record in pilot.items():
            raw = record[key]
            value = (
                raw
                if key == "elf_bytes"
                else median(raw)
                if raw and None not in raw
                else None
            )
            if value is not None:
                field.append([aliases.get(name, name), value])
        archive.append(
            dict(
                area="Clamp pilot",
                task="Clamp",
                metric=metric,
                unit=unit,
                rows=field,
                file="https://github.com/ParkerrDev/metal-lang/blob/master/bench/results.json",
                note="Historical pilot. ZeroLang 0.3.4 imported a projection before each build. RSS was sampled at output. Interpreted scripts have no executable size.",
            )
        )
    programs = defaultdict(list)
    with (SITE / "program-costs.csv").open() as stream:
        for row in csv.DictReader(stream):
            programs[row["task"]].append(row)
    for task, rows in programs.items():
        for key, unit in [
            ("Single", "µs"),
            ("Startup", "µs"),
            ("Build", "ms"),
            ("Batch", "µs/input"),
            ("Large", "µs/input"),
            ("o200k_base", "tokens"),
            ("cl100k_base", "tokens"),
            ("p50k_base", "tokens"),
        ]:
            name = {
                "Single": "One input",
                "Batch": "256 inputs",
                "Large": "4,096 inputs",
            }.get(key, key)
            archive.append(
                dict(
                    area="Original programs",
                    task=task.replace("_", " "),
                    metric=name,
                    unit=unit,
                    rows=[[r["language"], float(r[key])] for r in rows],
                    file="program-costs.csv",
                    note="Earlier six-language study. Separate executables and two sessions. Token counts include the driver.",
                )
            )
    return archive
