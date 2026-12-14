"""Check the loop bound probes against the original compiler output."""
from hashlib import sha256
import json
from math import isfinite
from statistics import median

from events_report import schedule
from bound_probe import ENGINES, PASSES, SOURCE, SRC, modules


def validate(stem, files, hashes, geometry):
    data = json.loads((SRC / f"bound-probe-{stem}.json").read_text())
    paths = (SOURCE, SRC / "bound_probe.py", SRC / "pixels.js", SRC / "bench.py")
    sources = {str(p): sha256(p.read_bytes()).hexdigest() for p in paths}
    if data["sha256"] != hashes or data["sources"] != sources:
        raise ValueError(f"Changed {stem} inputs")
    for reverse, side in enumerate(("forward", "reverse")):
        engines = data["engines"][side]
        if tuple(engines) != (ENGINES[::-1] if reverse else ENGINES):
            raise ValueError(f"Wrong engine order for {stem} {side}")
        for key, stats in engines.items():
            if ((stats["width"], stats["height"], stats["passes"]) != geometry or
                    stats["verified"] != geometry[0] * geometry[1] * len(files) * 10 or
                    stats["order"] != schedule(bool(reverse), list(files))[:7] or
                    list(stats["samples"]) != list(files) or
                    any(len(row) != 7 or any(v <= 0 or not isfinite(v) for v in row)
                        for row in stats["samples"].values())):
                raise ValueError(f"Invalid measurements for {stem} {side} {key}")
    for key in ENGINES:
        first, second = [data["engines"][side][key]["samples"] for side in ("forward", "reverse")]
        times = [median(first[name] + second[name]) / geometry[2] for name in files]
        print("|", stem, "|", key, "|", " | ".join(f"{ms:.5f}" for ms in times), "|")


if __name__ == "__main__":
    # A bias of 256 cancels the fixed-point rounding increment. Sign
    # extension and halfword wrap change only bits above the mask.
    for bits in range(1 << 16):
        signed = ((bits - 256 + 32768) & 65535) - 32768
        scaled = (signed * 64 + 16384) >> 15
        if not -32768 <= scaled < 32768 or (scaled & 31) != ((bits >> 9) & 31):
            raise ValueError("Incorrect fixed-point field")
    files, hashes = modules()
    validate("wide", files, hashes, (2400, 160, PASSES))
    validate("scene", files, hashes, (960, 400, PASSES))
    validate("panorama", files, hashes, (48000, 8, 600))
