"""Package multi-page Paint programs after verifying all six native receipts."""

import argparse
import json
from pathlib import Path

from native.stream.build import CPUS, HEADER, TARGETS
from rune import bundle
from rune.paint.capture import REVISION
from rune.paint.page_kits import shared
from rune.paint.page_replay import PROGRAMS, digest, programs
from rune.paint.replay import embedded


def filenames(target):
    suffix = ".exe" if TARGETS[target][1] == "windows" else ""
    return {name: name + suffix for name in programs(TARGETS[target][1])}


def verify(report, files):
    rows = bundle.receipts(report, REVISION)
    common = shared()
    if any(files[name] != data for name, data in common.items()):
        raise ValueError("changed source or page fixtures")
    corpus = json.loads(common["pages.json"])
    pixels = 0
    for case in corpus.values():
        data = bytes.fromhex(case["cpu"])
        pixels += int.from_bytes(data[4:8], "little") * int.from_bytes(
            data[8:12], "little"
        )
    modules = {}
    expected = set(common)
    for target, (cpu, _) in TARGETS.items():
        row = rows[target]
        hashes = {name: digest(data) for name, data in common.items()}
        metadata = target + "/kit.json"
        expected.add(metadata)
        results = {}
        ids = {}
        for name, filename in filenames(target).items():
            path = target + "/" + filename
            expected.add(path)
            image = files[path]
            bundle.check_target(image, target)
            if name in PROGRAMS:
                module = embedded(image, row["modules"][name])
                if (
                    HEADER.unpack_from(module)[1] != CPUS[cpu]
                    or modules.setdefault((cpu, name), module) != module
                ):
                    raise ValueError(f"wrong module for {path}")
                ids[name] = digest(module)
            hashes[filename] = digest(image)
            results[name] = {
                "frames": len(corpus),
                "pixels": pixels,
                "limits": 3,
                "rejected": 25 if name.startswith("paint-small") else 26,
            }
        kit = {"target": target, "revision": REVISION, "files": hashes, "modules": ids}
        if (
            json.loads(files[metadata]) != kit
            or any(row[key] != v for key, v in kit.items())
            or row["results"] != results
        ):
            raise ValueError(f"incorrect page receipt for {target}")
    if files.keys() != expected:
        raise ValueError("unexpected files in archive")


def package(folder, receipts, output):
    files = {name: (folder / name).read_bytes() for name in shared()}
    for target in TARGETS:
        for name in (*filenames(target).values(), "kit.json"):
            files[f"{target}/{name}"] = (folder / target / name).read_bytes()
    verify(json.loads(receipts.read_bytes()), files)
    bundle.write(output, files, programs("linux"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    package(args.kits, args.receipts, args.archive)
