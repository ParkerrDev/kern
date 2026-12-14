"""Bind the paired timings to the replays and the objects actually in the Linux kits."""
import json
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile

SITE = Path(__file__).resolve().parents[2] / "docs"
REVIEWED = "0b7fea5b740d422862b0c9a69794f03a0db83d4fbeda6700212690782f00e7a4"


def summarize(row):
    batches = row["alternating_batches_ns"]
    if (len(batches) != 32 or row["repetitions"] != 16 or row["hardware"] is not True or
            any(len(pair) != 2 or any(type(t) is not int or t <= 0 for t in pair) for pair in batches)):
        raise ValueError("incomplete hardware CRC comparison")
    pairs = [values if i % 2 == 0 else values[::-1] for i, values in enumerate(batches)]
    scalar, fast = zip(*pairs, strict=True)
    return {"scalar": median(scalar) / 16000, "fast": median(fast) / 16000,
            "speedup": median(a/b for a, b in pairs)}


def timings():
    data = (SITE / "bridge.json").read_bytes()
    if sha256(data).hexdigest() != REVIEWED:
        raise ValueError("review the paired scene measurements")
    report = json.loads(data)
    result = {}
    for app, key, calls in (("lights", "application", 21), ("todo", "todo", 28)):
        runs = json.loads((SITE / f"{app}-replay.json").read_bytes())
        if runs["revision"] != report["revision"] or runs["url"] != report["runs"][app]:
            raise ValueError(f"wrong application run for {app}")
        result[key] = []
        for cpu in ("x86_64", "aarch64"):
            target = f"{cpu}-linux"
            row, = (r for r in report["results"] if (r["app"], r["target"]) == (app, target))
            receipt, = (r for r in runs["results"] if r["target"] == target)
            stem = f"{app}-{target}"
            with ZipFile(SITE / "downloads" / app / f"{stem}.zip") as kit:
                module = kit.read(f"{stem}/module.kpm")
                obj = kit.read(f"{stem}/bridge.o")
            if (row["calls"] != calls or len(module) != row["module_bytes"] or
                    sha256(obj).hexdigest() != row["bridge_sha256"] or obj.count(module) != 1 or
                    receipt["module_sha256"] != row["module_sha256"] or
                    sha256(module).hexdigest() != row["module_sha256"] or receipt["job"] != row["job"]):
                raise ValueError(f"mismatched scene update for {app} on {cpu}")
            faults = row["emulated_faults"]
            if (faults["single_bit_rejections"] != 8*len(module) or faults["healthy_controls"] != 2):
                raise ValueError(f"incomplete module fault checks for {app} on {cpu}")
            result[key].append(summarize(row))
    if len(report["results"]) != 4:
        raise ValueError("expected four scene timings")
    return result
