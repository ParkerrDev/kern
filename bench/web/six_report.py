"""Verify the six-language trials and derive both SIMD scorecards from complete paired blocks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from six import (CONTROLS, COPIES, HISTORY, LANGS, MODES, NAMES, PASSES, SRC, WIDE_SHAPES,
                 modules, sources, versions)
from stack_frames_report import code_rows
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/six"
DIGESTS = {
    "scene": "22dee429439b41c0a2526888052ac44959495db158027d5ae98e2750bffae204",
    "odd": "b1f9625ffccb9ddf28ada9e0c23d340f1f8680dbe4519e499ce1d9f9a0d84528",
    "wide": "ce09626460950c34965362cfece8a3cea317779e5bf5f9f69819a7f9e7949c4c",
    "panorama": "cf766158f5cedf1490a6d45b1bf6fabcaa987626900c42306bd93420cce1547a",
    "tiers": "04b76ab4ea1475ec6b524a168ba1a20eef7a592245297aedc759f035079ef270"
}
COLUMNS = (*LANGS, "Hoisted", "Copy")


def validate(data, shape, hashes, inputs, tools, entries):
    check_trials(data, shape, hashes, inputs, NAMES, shapes=WIDE_SHAPES, passes=PASSES[shape], tools=tools)
    if (tuple(data["sha256"]) != NAMES or data["entries"] != entries or
            set(entries) != {"Rust "+mode for mode in MODES} or
            any(not value for value in entries.values())):
        raise ValueError(f"Check {shape} module order and entry names")
    if any(hashes[copy] != hashes[base] for copy,base in COPIES.items()):
        raise ValueError(f"Changed Slop copy in {shape}")


def table(header, rows):
    rule = ["---", "---", *(["---:"]*(len(header)-2))]
    return "\n".join("| " + " | ".join(row) + " |" for row in [header, rule, *rows])


def compare(a, b):
    return (a > b) - (a < b)


def tally(scores):
    return [str(scores.count(result)) for result in (-1, 0, 1)]


def analyze(mode, rows, *, passes=PASSES):
    names = [f"{name} {mode}" for name in COLUMNS]
    times, pairs, scores = [], [], []
    for shape, engine, pooled, schedules in rows:
        elapsed = [median(pooled[name]) for name in names]
        primary = elapsed[0]
        best = min(elapsed[1:len(LANGS)])
        hoisted, copy = elapsed[-2:]
        positions = [shape, engine]
        times.append([*positions, *(f"{ms/passes[shape]:.6f}" for ms in elapsed)])
        pairs.append([*positions, *(paired(pooled[names[0]],pooled[name]) for name in names[1:])])
        # Count a stable source result only when every schedule gives the same sign.
        signs = [compare(median(run[names[0]]), min(median(run[n]) for n in names[1:len(LANGS)]))
                 for run in schedules.values()]
        scores.append((compare(primary,best), compare(primary,hoisted), compare(primary,min(best,hoisted)),
                       all(s == compare(primary,best) for s in signs), abs(primary-best) <= abs(primary-copy)))
    source, edited, combined, stable, within = zip(*scores, strict=True)
    summary = [[mode, "Fastest source", *tally(source)],
               [mode, "Hoisted AS", *tally(edited)],
               [mode, "Fastest including hoisted AS", *tally(combined)]]
    uncertainty = [mode, str(sum(stable)), str(sum(within))]
    return summary, uncertainty, table(["Frame", "Engine", *COLUMNS], times), table(["Frame", "Engine", *COLUMNS[1:]], pairs)


def tables(folder, hashes, inputs, tools, entries):
    def check(data, shape, digests):
        validate(data, shape, digests, inputs, tools, entries)

    rows = list(measurements(folder, hashes, NAMES, check, shapes=WIDE_SHAPES))
    summary, uncertainty, details = [], [], []
    for mode in MODES:
        scores, variation, times, pairs = analyze(mode, rows)
        summary.extend(scores)
        uncertainty.append(variation)
        details.extend((times, pairs))
    yield table(["SIMD","Peer","Slop faster","Equal","Slop slower"], summary)
    yield table(["SIMD","Same result in all four orders","Gap no larger than copy spread"], uncertainty)
    yield from details


def published():
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed six-language observations for {key}")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    hashes = scene["sha256"]
    original = json.loads(HISTORY.read_text())["sha256"]
    if any(hashes[label] != original[name] for label,name in CONTROLS.items()):
        raise ValueError("The archived SDK or hoisted control changed")
    doc = (SRC / "six.md").read_text()
    expected = tables(ARCHIVE, hashes, scene["sources"], scene["tools"], scene["entries"])
    if any(item not in doc for item in expected) or "\n".join(code_rows(ARCHIVE, NAMES, hashes)) not in doc:
        raise ValueError("The six-language comparison tables changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes, entries = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources(), versions(), entries), sep="\n\n")
