"""Package and verify the native animation replay against the tested files."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream.build import CPUS, HEADER, TARGETS
from rune import bundle
from rune.apng import cases as png_cases
from rune.apng import replay_apng
from rune.webp import cases as webp_cases
from rune.webp import replay_webp

from .build import HERE
from .capture import REVISION
from .cases import write_cases
from .kits import PROGRAMS, sources

COMMON = ("protocol.py", "replay.py")
STATS = {
    "timelines": 159,
    "samples": 2080,
    "draws": 18,
    "pixels": 10996,
    "rejected": 37,
}


SUITES = {
    "animated": (PROGRAMS, STATS, write_cases, "cases.json"),
    "apng": (
        replay_apng.PROGRAMS,
        replay_apng.STATS,
        png_cases.write_cases,
        "apng.json",
    ),
    "webp": (
        webp_cases.PROGRAMS,
        replay_webp.STATS,
        webp_cases.write_cases,
        "webp.json",
    ),
}


def shared(suite):
    names, _, generate, filename = SUITES[suite]
    code = sources()
    with TemporaryDirectory() as tmp:
        corpus = Path(tmp) / filename
        generate(corpus)
        files = {name: (HERE / name).read_bytes() for name in COMMON}
        files[filename] = corpus.read_bytes()
        if suite != "animated":
            entry = f"replay_{suite}.py"
            files[entry] = (HERE.parent / suite / entry).read_bytes()
        inputs = tuple(files)
        files["LICENSE"] = (HERE.parent / "LICENSE").read_bytes()
        for name in names:
            files[f"{name}.kn"] = code[name].encode()
        return files, inputs, names


def embedded(image, cpu):
    pos = image.find(b"KSM1")
    if pos < 0 or pos + HEADER.size > len(image):
        raise ValueError("missing stream module")
    _, machine, _, entry, size, _ = HEADER.unpack_from(image, pos)
    if (
        machine != CPUS[cpu]
        or not HEADER.size <= entry < size - 8
        or pos + size > len(image)
        or image.count(b"KSM1") != 1
    ):
        raise ValueError("invalid stream module")
    return image[pos : pos + size]


def verify(report, files, *, suite="animated"):
    rows = bundle.receipts(report, REVISION)
    common, inputs, programs = shared(suite)
    stats = SUITES[suite][1]
    if any(files[name] != data for name, data in common.items()):
        raise ValueError("changed replay, corpus or source")
    names = set(common)
    modules = {}
    for target, (cpu, system) in TARGETS.items():
        hashes = {name: bundle.digest(common[name]) for name in inputs}
        for name in programs:
            exe = name + (".exe" if system == "windows" else "")
            path = f"{target}/{exe}"
            names.add(path)
            image = files[path]
            bundle.check_target(image, target)
            module = embedded(image, cpu)
            if modules.setdefault((cpu, name), module) != module:
                raise ValueError(f"changed {name} module for {target}")
            hashes[exe] = bundle.digest(image)
        if rows[target]["files"] != hashes or rows[target]["stats"] != stats:
            raise ValueError(f"wrong receipt for {target}")
    if names != files.keys():
        raise ValueError("unexpected archive member")


def package(folder, receipts, output, *, suite="animated"):
    files, inputs, programs = shared(suite)
    for target, (_, system) in TARGETS.items():
        kit = folder / target
        if any((kit / name).read_bytes() != files[name] for name in inputs):
            raise ValueError(f"replay changed on {target}")
        for name in programs:
            exe = name + (".exe" if system == "windows" else "")
            files[f"{target}/{exe}"] = (kit / exe).read_bytes()
    verify(json.loads(receipts.read_bytes()), files, suite=suite)
    bundle.write(output, files, programs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    cli.add_argument("receipts", type=Path)
    cli.add_argument("archive", type=Path)
    mode = cli.add_mutually_exclusive_group()
    for suite in ("apng", "webp"):
        mode.add_argument(f"--{suite}", action="store_const", dest="suite", const=suite)
    cli.set_defaults(suite="animated")
    args = cli.parse_args()
    package(args.kits, args.receipts, args.archive, suite=args.suite)
