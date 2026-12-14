"""Measure the Linux desktop binaries' resident memory at a verified output."""

import argparse
import json
import platform
from pathlib import Path
from statistics import median
from tempfile import TemporaryFile

from bench.resident import at_output
from native.stream.build import HEADER
from rune.paint.page_replay import digest, packet, sample
from rune.paint.replay import embedded


def workloads():
    yield "four dots", [(1, 1)] * 4
    yield "four square pages", [(512, 512)] * 4
    yield "full budget", [(2048, 2048)] * 2 + [(1024, 2048)]


def measure(root):
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("requires native Linux x86-64")
    folder = root / "x86_64-linux"
    meta = json.loads((folder / "kit.json").read_bytes())
    programs = {}
    commands = {}
    for name in ("paint", "paint-small"):
        exe = folder / name
        commands[name] = exe
        data = exe.read_bytes()
        if digest(data) != meta["files"][name]:
            raise ValueError(f"changed executable {name}")
        module = embedded(data, meta["modules"][name])
        programs[name] = {
            "sha256": digest(data),
            "task_bytes": HEADER.unpack_from(module)[2],
            "exe_bytes": len(data),
        }
        text = (root / (name + ".kn")).read_bytes()
        if digest(text) != meta["files"][name + ".kn"]:
            raise ValueError(f"changed task {name}")
        direct = name + "-direct"
        binary = folder / direct
        commands[direct] = binary
        raw = binary.read_bytes()
        if digest(raw) != meta["files"][direct]:
            raise ValueError(f"changed executable {direct}")
        programs[direct] = {"sha256": digest(raw), "exe_bytes": len(raw)}
    rows = []
    for label, sizes in workloads():
        page = len(sizes) - 1
        data = packet(sizes, [sample(*sizes[-1], page)])
        expected = bytes((31 + page, 7, 201, 255))
        names = (
            list(programs)
            if max(max(size) for size in sizes) <= 512
            else ["paint", "paint-direct"]
        )
        readings = {name: [] for name in names}
        with TemporaryFile() as input_file:
            input_file.write(data)
            for i in range(7):
                for name in names[:: 1 if i % 2 == 0 else -1]:
                    input_file.seek(0)
                    rss = at_output([commands[name]], expected, stdin=input_file)
                    if rss is None:
                        raise RuntimeError("failed to observe blocked output")
                    readings[name].append(rss)
        rows.append(
            {
                "label": label,
                "pages": sizes,
                "input_sha256": digest(data),
                "rgba": expected.hex(),
                "rss_kib": readings,
                "median_kib": {k: median(v) for k, v in readings.items()},
            }
        )
    return {
        "scope": "Linux smaps_rollup RSS during the first output write. One verified pixel per process. No peak or timing claim.",
        "system": platform.release(),
        "machine": platform.machine(),
        "programs": programs,
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.kit.resolve()), indent=2))
