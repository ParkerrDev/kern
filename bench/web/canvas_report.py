"""Verify canvas runs against the 8ada99d modules and loader sources."""
from math import isfinite
from statistics import median
from zipfile import ZipFile

import bitmap_probe as probe
import canvas
from counter_memory import identity
from events_report import paired, schedule
from footprint import ARCHIVE
from normalize_report import check_host, read
from pixels_report import check_code


def check_samples(name, data, reference, labels, passes, reverse):
    if (not data["version"] or data["version"] != reference["version"] or
            (data["width"], data["height"], data["passes"]) != (canvas.WIDTH, canvas.HEIGHT, passes) or
            data["verified"] != canvas.WIDTH * canvas.HEIGHT * len(labels) * (canvas.ROUNDS + 3) or
            data["order"] != schedule(reverse, labels) or list(data["samples"]) != labels):
        raise ValueError(f"Invalid canvas schedule, version or coverage for {name}")
    for label, values in data["samples"].items():
        if len(values) != canvas.ROUNDS or any(
                type(x) not in (int, float) or x <= 0 or not isfinite(x) for x in values):
            raise ValueError(f"Invalid canvas samples for {label} on {name}")


def validate(rebuilt, original=False):
    folder = "history/canvas/" if original else "canvas-"
    runs = [read(f"{folder}{side}.json") for side in ("forward", "reverse")]
    prior = read("loops-scene-forward.json")["modules"]
    modules = {key: prior[key] for key in canvas.NAMES}
    check_code(modules, canvas.NAMES, canvas.LOOPS, rebuilt)
    sources = canvas.sources()
    versions = probe.variants()
    with ZipFile(ARCHIVE) as archive:
        for name in canvas.BINDINGS:
            raw = (canvas.SDK / name).read_bytes()
            if raw != archive.read("kern-web/" + name):
                raise ValueError(f"Stale canvas binding in SDK for {name}")
            # Pin the actual timed code independently of later SDK revisions.
            measured = versions[("canvas/" if original else "hint/") + name].encode()
            sources[str(canvas.SDK / name)] = identity(measured)["sha256"]
    for reverse, run in enumerate(runs):
        check_host(run, reverse, canvas.ENGINES)
        if (run["reverse"] is not bool(reverse) or run["affinity"] != runs[0]["affinity"] or
                run["modules"] != modules or run["sources"] != sources):
            raise ValueError("Changed canvas sources, modules, order or CPU")
        for name, data in run["engines"].items():
            check_samples(name, data, runs[0]["engines"][name], list(canvas.LABELS), canvas.PASSES, reverse)
    return runs


def bitmap_table(table, runtimes):
    data = read("bitmap.json")
    prior = read("loops-scene-forward.json")["modules"]["Kern SIMD"]
    if (data["module"] != {k: prior[k] for k in ("bytes", "sha256")} or
            data["sources"] != probe.sources() or list(data["engines"]) != ["forward", "reverse"]):
        raise ValueError("Changed bitmap trial inputs")
    labels = list(probe.LABELS)
    rows = []
    for reverse, engines in enumerate(data["engines"].values()):
        check_host({**data, "engines": engines}, reverse, canvas.ENGINES)
        for name, run in engines.items():
            check_samples(name, run, data["engines"]["forward"][name], labels, probe.PASSES, reverse)
    for key in canvas.ENGINES:
        samples = [d[key]["samples"] for d in data["engines"].values()]
        times = [median(samples[0][k] + samples[1][k]) / probe.PASSES for k in labels]
        rows.append([runtimes[key], *(f"{t:.4f}" for t in times)])
    flags = sorted(data["conditions"]["risks"])
    return [
        "### Bitmap delivery alternatives",
        f"The follow-up uses {probe.PASSES} frames per block and a new worker per route. "
        "It uses the same renderer and final readback. The smaller blocks make timer resolution more visible. "
        "Compare routes within this run.",
        table(["Runtime", "Bytes", "Canvas", "Read hint", "Worker image", "Main image"], rows),
        f"Host flags include {', '.join(flags) or 'none'}. These observations lack independent acceptance.",
    ]


def tables(table, runtimes, rebuilt):
    runs = validate(rebuilt)
    original = validate(False, original=True)
    comparisons, controls, workers = [], [], []
    versions, first = [], []
    for key in canvas.ENGINES:
        name = runtimes[key]
        old = [run["engines"][key] for run in original]
        if any(d["version"] != runs[0]["engines"][key]["version"] for d in old):
            raise ValueError("Changed browser between canvas studies")
        first.append([name, *(f"{median(old[0]['samples'][k] + old[1]['samples'][k]) / canvas.PASSES:.4f}"
                              for k in canvas.LABELS)])
        versions.append(name + " " + runs[0]["engines"][key]["version"])
        blocks = [run["engines"][key]["samples"] for run in runs]
        samples = {k: blocks[0][k] + blocks[1][k] for k in canvas.LABELS}
        ms = {k: median(v) / canvas.PASSES for k, v in samples.items()}
        best = min(ms[k] for k in canvas.PEERS)
        result = "lower" if ms["Kern SIMD"] < best else "higher" if ms["Kern SIMD"] > best else "tied"
        fastest = ", ".join(k for k in canvas.PEERS if ms[k] == best)
        comparisons.append([name, *(f"{ms[k]:.4f}" for k in canvas.NAMES), fastest, result])
        controls.append([name, *(f"{ms[k]:.4f}" for k in ("Kern SIMD", "Kern fresh", "Kern copy")),
                         paired(samples, "Kern SIMD", "Kern fresh"), paired(samples, "Kern SIMD", "Kern copy")])
        workers.append([name, f"{ms['Worker bytes']:.4f}", f"{ms['Worker bitmap']:.4f}",
                        paired(samples, "Worker bitmap", "Worker bytes")])
    flags = sorted({flag for run in runs for flag in run["conditions"]["risks"]})
    return [
        "## Canvas frame delivery",
        f"Median milliseconds per frame on {', '.join(versions)}. Each block draws {canvas.PASSES} "
        f"changing {canvas.WIDTH} × {canvas.HEIGHT} frames and reads back the last canvas once. "
        f"Each order retains {canvas.ROUNDS} blocks after three warmups. The comparison uses unrounded "
        "pooled medians. Lower is faster.",
        table(["Runtime", *canvas.NAMES, "Fastest peer", "Kern vs peer"], comparisons),
        "### Preparing a local frame",
        "Prepared and Copy reuse the pixel view and ImageData in separate instances. Fresh constructs "
        "both for every frame. Counts show faster, equal and slower blocks for Prepared.",
        table(["Runtime", "Prepared", "Fresh", "Copy", "vs Fresh", "vs Copy"], controls),
        "### Returning a frame from a worker",
        "Both paths use the same Kern module and one request per frame. Counts show faster, equal and "
        "slower blocks for the bitmap path.",
        table(["Runtime", "RGBA bytes", "ImageBitmap", "Bitmap vs bytes"], workers),
        f"Host flags include {', '.join(flags) or 'none'}. These observations lack independent acceptance.",
        "### First canvas run",
        "The first worker used a default 2D context. Each block also contained 32 frames. "
        "Only the worker canvas option changed between the two complete studies. Compare implementations "
        "within each run to account for variation over time.",
        table(["Runtime", *canvas.LABELS], first),
        "Host flags include " + ", ".join(sorted({flag for run in original for flag in run["conditions"]["risks"]})) + ".",
        *bitmap_table(table, runtimes),
    ]
