"""Package and verify the native animation replay against the tested files."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream.build import CPUS, HEADER, TARGETS
from rune import bundle

from .build import HERE, source
from .capture import REVISION
from .cases import write_cases
from .kits import PROGRAMS

COMMON = ("protocol.py", "replay.py", "cases.json")
STATS = {
    "timelines": 159,
    "samples": 2080,
    "draws": 18,
    "pixels": 10996,
    "rejected": 37,
}


def shared():
    with TemporaryDirectory() as tmp:
        corpus = Path(tmp) / "cases.json"
        write_cases(corpus)
        return {
            "timing.kn": source().encode(),
            "gif.kn": source(gif=True).encode(),
            "LICENSE": (HERE.parent / "LICENSE").read_bytes(),
            "cases.json": corpus.read_bytes(),
            "protocol.py": (HERE / "protocol.py").read_bytes(),
            "replay.py": (HERE / "replay.py").read_bytes(),
        }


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


def verify(report, files):
    rows = bundle.receipts(report, REVISION)
    common = shared()
    if any(files[name] != data for name, data in common.items()):
        raise ValueError("changed replay, corpus or source")
    names = set(common)
    modules = {}
    for target, (cpu, system) in TARGETS.items():
        hashes = {name: bundle.digest(common[name]) for name in COMMON}
        for name in PROGRAMS:
            exe = name + (".exe" if system == "windows" else "")
            path = f"{target}/{exe}"
            names.add(path)
            image = files[path]
            bundle.check_target(image, target)
            module = embedded(image, cpu)
            if modules.setdefault((cpu, name), module) != module:
                raise ValueError(f"changed {name} module for {target}")
            hashes[exe] = bundle.digest(image)
        if rows[target]["files"] != hashes or rows[target]["stats"] != STATS:
            raise ValueError(f"wrong receipt for {target}")
    if names != files.keys():
        raise ValueError("unexpected archive member")


def package(folder, receipts, output):
    files = shared()
    for target, (_, system) in TARGETS.items():
        kit = folder / target
        if any((kit / name).read_bytes() != files[name] for name in COMMON):
            raise ValueError(f"replay changed on {target}")
        for name in PROGRAMS:
            exe = name + (".exe" if system == "windows" else "")
            files[f"{target}/{exe}"] = (kit / exe).read_bytes()
    verify(json.loads(receipts.read_bytes()), files)
    bundle.write(output, files, PROGRAMS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    cli.add_argument("receipts", type=Path)
    cli.add_argument("archive", type=Path)
    args = cli.parse_args()
    package(args.kits, args.receipts, args.archive)
