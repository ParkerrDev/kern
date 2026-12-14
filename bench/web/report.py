"""Regenerate or check the published tables. Never select runs or drop outliers."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median

from build import CASES, OUT, SRC
from paired import BEFORE, TASKS
from transport import ENGINES, hashes

LANGUAGES = ("Kern", "C", "C++", "Rust", "Zig", "AssemblyScript")
RUNTIMES = dict(node="Node", chromium="Chromium", firefox="Firefox", webkit="WebKit")
START = "<!-- web results -->"
END = "<!-- end web results -->"


def read(name):
    data = json.loads((SRC / name).read_text())
    if "conditions" not in data or data.get("missing"):
        raise ValueError(f"Missing host or compiler coverage in {name}")
    return data


def require_keys(mapping, keys):
    if set(mapping) != set(keys):
        raise ValueError(f"Unexpected coverage {list(mapping)}. Expected {list(keys)}")


def check(row, rounds, path=None):
    if len(row["ms"]) != rounds or not all(math.isfinite(x) and x > 0 for x in row["ms"]):
        raise ValueError(f"Missing or invalid measurement in {row}")
    if not re.fullmatch("[0-9a-f]{64}", row["sha256"]) or row["bytes"] <= 0:
        raise ValueError("Invalid module identity")
    if path:
        code = path.read_bytes()
        if len(code) != row["bytes"] or hashlib.sha256(code).hexdigest() != row["sha256"]:
            raise ValueError(f"Rebuilt bytes differ from the recorded module in {path}")


def table(labels, rows):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"
    return "\n".join([line(labels), line(["---"] + ["---:"] * (len(labels)-1)),
                      *[line(row) for row in rows]])


def costs(identities):
    builds, startup = read("cost.json"), read("startup.json")
    if builds["versions"] != startup["versions"]:
        raise ValueError("Tool versions changed between builds and startup")
    for suite, rounds, mode in ((builds, 15, "build"), (startup, 31, "startup")):
        require_keys(suite["samples"], LANGUAGES)
        if suite["mode"] != mode or suite["rounds"] != rounds or len(suite["order"]) != rounds:
            raise ValueError(f"Unexpected {mode} protocol")
        for order in suite["order"]:
            if sorted(order) != sorted(LANGUAGES):
                raise ValueError(f"Incomplete {mode} block")
        for name, sample in suite["samples"].items():
            if len(sample["runs"]) != rounds or sample["leaf"] != identities["ripples", name][1]:
                raise ValueError(f"Incomplete or mismatched {name} {mode} records")
            for row in sample["runs"]:
                if any(type(v) is not int or v < 0 for v in row.values()):
                    raise ValueError(f"Invalid {mode} cost for {name}")
                if mode == "startup" and row["total_ns"] != sum(
                        row[k] for k in ("module_ns", "instance_ns", "call_ns")):
                    raise ValueError(f"Inconsistent startup total for {name}")
    build_rows, cold_rows = [], []
    for name in LANGUAGES:
        code, first = (suite["samples"][name] for suite in (builds, startup))
        if not all(code[k] == first[k] for k in ("sha256", "gzip", "bytes")):
            raise ValueError(f"Startup used a different artifact for {name}")
        ms = [row["ns"] / 1e6 for row in code["runs"]]
        cpu = [row["cpu_us"] / 1e3 for row in code["runs"]]
        rss = [row["maxrss_kib"] / 1024 for row in code["runs"]]
        build_rows.append([name, f"{median(ms):.2f}", f"{min(ms):.2f} to {max(ms):.2f}",
                           f"{median(cpu):.2f}", f"{median(rss):.1f}", code["bytes"], code["gzip"]])
        us = [row["total_ns"] / 1e3 for row in first["runs"]]
        cold_rows.append([name, f"{median(us):.2f}", f"{min(us):.2f} to {max(us):.2f}",
                          first["runs"][0]["exported_memory_bytes"]])
    return ["## Build and download for one pixel function",
            table(["Language", "Build ms", "Range ms", "CPU ms", "Peak MiB", "Bytes", "Gzip bytes"], build_rows),
            f"## First pixel on Node {startup['versions']['node']}",
            table(["Language", "Median µs", "Range µs", "Exported memory bytes"], cold_rows)]


def count_trial(file, rebuilt, *, legacy=False, vary=False):
    data = read(file)
    variants = ("", " SIMD", " wide") if legacy else ("", " SIMD", " wide", " aligned")
    labels = ["Kern", "Kern SIMD", *(base + v for base in ("C", "C++") for v in variants),
              "Rust", "Zig", "Zig SIMD", "AssemblyScript", "AssemblyScript SIMD"]
    passes = ({"64": 524288, "1021": 131072, "65536": 4096, "524309": 512} if vary else
              {"4093": 65536, "1048576": 256})
    validation = 9946 if legacy else 16926 if vary else 11550
    inputs = (65536, 15, 0x5ec1b9d3) if vary else (65539, 0, 0x41424344)
    require_keys(data["engines"], RUNTIMES)
    require_keys(data["modules"], labels)
    for engine, trial in data["engines"].items():
        if not legacy and (trial["pointer"], trial["mask"], trial["startSeed"]) != inputs:
            raise ValueError(f"Wrong byte count input in {engine}")
        if (trial["rounds"], trial["validationChecks"], trial["passes"]) != (15, validation, passes):
            raise ValueError(f"Incomplete byte count protocol in {engine}")
        if trial["checks"] != validation + 18 * len(labels) * sum(passes.values()):
            raise ValueError(f"Wrong number of byte count checks in {engine}")
        require_keys(trial["samples"], passes)
        require_keys(trial["order"], passes)
        for size, rows in trial["samples"].items():
            order = trial["order"][size]
            if len(order) != 15 or any(sorted(block) != sorted(labels) for block in order):
                raise ValueError(f"Missing byte count implementation in {engine}")
            require_keys(rows, labels)
            for name, values in rows.items():
                module = data["modules"][name]
                path = OUT / "count" / f"{name}.driver.wasm" if rebuilt else None
                check(dict(module, ms=values), 15, path)
                if rebuilt:
                    original = name if name.startswith("Kern") else name.split()[0]
                    binary = (OUT / "count" / f"{original}.wasm").read_bytes()
                    if hashlib.sha256(binary).hexdigest() != module["original_sha256"]:
                        raise ValueError(f"Changed {name} source module")
    return labels, data


def counts(rebuilt):
    labels, final = count_trial("count.json", rebuilt)
    _, varied = count_trial("count-offsets.json", rebuilt, vary=True)
    _, previous = count_trial(f"history/{BEFORE}/count.json", False)
    _, offsets = count_trial(f"history/{BEFORE}/count-offsets.json", False, vary=True)
    old_labels, paired = count_trial("count-paired.json", False, legacy=True)
    _, first = count_trial("count-first.json", False, legacy=True)
    _, busy = count_trial("count-contention.json", False, legacy=True)
    for field in ("modules", "versions", "system", "machine"):
        if (busy[field] != paired[field] or varied[field] != final[field] or
                offsets[field] != previous[field]):
            raise ValueError(f"Byte counter repeat changed {field}")
    for label in labels:
        if label != "Kern SIMD" and previous["modules"][label] != final["modules"][label]:
            raise ValueError(f"Unexpected change to {label} counter")
    for key in RUNTIMES:
        if any(other["engines"][key]["version"] != final["engines"][key]["version"]
               for other in (busy, first, paired, varied, previous, offsets)):
            raise ValueError(f"Different {key} versions across byte count runs")
        if busy["engines"][key]["order"] != paired["engines"][key]["order"]:
            raise ValueError(f"Different run order in {key}")
    if any(v["versions"] != final["versions"] for v in (first, paired, previous)):
        raise ValueError("Different compilers between byte counter runs")
    for label in old_labels:
        if label == "Kern SIMD":
            if len({d["modules"][label]["sha256"] for d in (first, paired, previous, final)}) != 4:
                raise ValueError("Expected four different SIMD implementations")
        elif (first["modules"][label] != paired["modules"][label] or
              paired["modules"][label]["sha256"] != final["modules"][label]["sha256"]):
            raise ValueError(f"The {label} byte counter changed between runs")
    return [*count_tables(final, labels, "fixed start"), *count_tables(varied, labels, "rotating starts")]


def count_tables(data, labels, mode):
    for size, passes in data["engines"]["node"]["passes"].items():
        rows = []
        for label in labels:
            module = data["modules"][label]
            row = [label, "yes" if module["vector"] else "no", module["bytes"]]
            for key in RUNTIMES:
                samples = data["engines"][key]["samples"][size][label]
                row.append(f"{median(samples):.2f}")
            rows.append(row)
        yield f"## Byte count at {int(size):,} bytes, {mode}"
        yield f"Median milliseconds for {passes:,} calls. Lower is faster."
        yield table(["Implementation", "Vector", "Driver bytes", *RUNTIMES.values()], rows)


def same_binary(row, expected):
    if any(row[k] != expected[k] for k in ("sha256", "bytes")):
        raise ValueError("The measurement refers to a different binary")


def check_pair(data, key, reference, originals):
    labels = (BEFORE, "Kern")
    scalar, count = (data["engines"][key][k] for k in ("scalar", "count"))
    version = reference["engines"][key]["version"]
    if (scalar["version"], scalar["rows"], scalar["passes"], scalar["rounds"]) != (version,32768,768,15):
        raise ValueError(f"Unknown scalar protocol in {key}")
    require_keys(scalar["samples"], TASKS)
    for task, peers in scalar["samples"].items():
        require_keys(peers, labels)
        for label, row in peers.items():
            check(row, 15)
            same_binary(row, originals[label][task]["Kern"])
    baseline = reference["engines"][key]
    for field in ("passes", "pointer", "mask", "startSeed", "rounds", "version"):
        if count[field] != baseline[field]:
            raise ValueError(f"Changed paired counter protocol in {key}")
    if count["validationChecks"] != 2372 or count["checks"] != 2372 + 36 * sum(count["passes"].values()):
        raise ValueError(f"Unexpected paired counter checks in {key}")
    require_keys(count["order"], count["passes"])
    require_keys(count["samples"], count["passes"])
    for size, peers in count["samples"].items():
        require_keys(peers, labels)
        order = count["order"][size]
        if len(order) != 15 or any(sorted(b) != sorted(labels) for b in order):
            raise ValueError(f"Bad paired round in {key}")
        for label, values in peers.items():
            check(dict(data["modules"][label], ms=values), 15)
    return {**{task: [row[label]["ms"] for label in labels] for task, row in scalar["samples"].items()},
            **{size: [row[label] for label in labels] for size, row in count["samples"].items()}}


def paired_tables():
    paths = {BEFORE: f"history/{BEFORE}/", "Kern": ""}
    originals = {k: read(p + "samples.json")["engines"]["node"]["samples"] for k,p in paths.items()}
    counters = {k: read(p + "count-offsets.json") for k,p in paths.items()}
    trials = [read(f"paired{suffix}.json") for suffix in ("", "2", "3")]
    for data in trials:
        require_keys(data["modules"], paths)
        require_keys(data["engines"], RUNTIMES)
        for label, module in data["modules"].items():
            same_binary(module, counters[label]["modules"]["Kern SIMD"])
    native = json.loads((SRC / "v8.json").read_text())
    if native["node"] != counters["Kern"]["engines"]["node"]["version"]:
        raise ValueError("Changed V8 runtime")
    for task in (*TASKS, "count"):
        current = counters["Kern"]["modules"] if task == "count" else originals["Kern"][task]
        old = trials[0]["modules"][BEFORE] if task == "count" else originals[BEFORE][task]["Kern"]
        require_keys(native["tasks"][task], [BEFORE, *current])
        for label, item in {BEFORE: old, **current}.items():
            same_binary(native["tasks"][task][label], item)
    rows = []
    for key, name in RUNTIMES.items():
        repeats = [check_pair(t, key, counters["Kern"], originals) for t in trials]
        for task in repeats[0]:
            pairs = [p for run in repeats for p in zip(*run[task], strict=True)]
            old, new = (median(column) for column in zip(*pairs))
            wins = sum(a > b for a,b in pairs)
            ties = sum(a == b for a,b in pairs)
            label = task.capitalize() if task in TASKS else f"Count {int(task):,} B"
            rows.append([name, label, f"{old:.3f}", f"{new:.3f}", f"{100*(new/old-1):+.1f}%",
                         wins, ties, len(pairs)-wins-ties])
    return ["## Same-run comparison with the previous compiler",
            "Each row pools three runs of 15 paired rounds. Times are block medians in milliseconds. "
            "The percentage compares medians. The last three columns count individual rounds for the new compiler.",
            table(["Engine", "Task", BEFORE, "Current", "Change", "Faster", "Equal", "Slower"], rows)]


def transport(rebuilt):
    modes = ("local", "clone", "transfer", "buffer", "stream", "blob")
    rows = []
    for filename in ("transport-first.json", f"history/{BEFORE}/transport.json", "transport.json"):
        current = filename == "transport.json"
        reference = "count.json" if current else f"history/{BEFORE}/count.json"
        identity = read(reference)["modules"]["Kern SIMD"]["original_sha256"]
        data = read(filename)
        names = modes[:-1] if filename == "transport-first.json" else modes
        require_keys(data["engines"], ENGINES)
        if data["setup"] != dict(length=8 << 20, calls=4, seed=0x7b41ac53, rounds=15):
            raise ValueError("Unexpected transport protocol")
        if data["sha256"] != identity:
            raise ValueError("Transport test used a different counter")
        if current and rebuilt and data["sources"] != hashes():
            raise ValueError("The transport benchmark or SDK changed")
        path = OUT / "count" / "Kern SIMD.wasm" if current and rebuilt else None
        for key in ENGINES:
            trial = data["engines"][key]
            if "blob" in names and trial["sourceReads"] != (72 if key == "webkit" else 0):
                raise ValueError(f"Review which thread read the Blob in {key}")
            if trial["checks"] != 18 * 4 * len(names) or trial["expected"] != [32744, 32660, 32897, 32953]:
                raise ValueError(f"Invalid transport check count or reference for {key}")
            if len(trial["order"]) != 15 or any(sorted(x) != sorted(names) for x in trial["order"]):
                raise ValueError(f"Missing transport measurement for {key}")
            require_keys(trial["samples"], names)
            row = [f"{RUNTIMES[key]} {trial['version']}"]
            for mode in names:
                values = trial["samples"][mode]
                check(dict(sha256=identity, bytes=data["bytes"], ms=values), 15, path)
                row.append(f"{median(values):.2f}")
            if current:
                rows.append(row)
    return ["## Browser input time in milliseconds",
            "Median for four consecutive 8 MiB inputs, including computation and output. Lower is faster.",
            table(["Browser", "Local", "Clone", "Transfer", "Buffer Blob", "Stream chunks", "Send Blob"], rows)]


FILE_LABELS = ("Kern SIMD", "Kern read", "C aligned", "C++ aligned", "Rust", "Zig SIMD",
               "AssemblyScript SIMD", "JavaScript")


def check_file_trial(data, previous, rebuilt):
    wasm = FILE_LABELS[:-1]
    if previous:
        wasm = tuple(label for label in wasm if label != "Kern read")
    labels = (*wasm, "JavaScript")
    modes = ("file", "resident")
    require_keys(data["engines"], RUNTIMES)
    require_keys(data["modules"], wasm)
    if data["rounds"] != 15:
        raise ValueError("Expected 15 file rounds")
    for key, trial in data["engines"].items():
        if trial["checks"] != 18 * 5 * len(labels):
            raise ValueError(f"Incomplete file checks in {key}")
        require_keys(trial["memory"], wasm)
        for label, size in trial["memory"].items():
            copied = label == "Kern read" or (previous and label == "Kern SIMD")
            if size != (3 if copied else 2) * 65536:
                raise ValueError(f"Unexpected Wasm capacity for {label} in {key}")
        for field in ("order", "samples", "chunks"):
            require_keys(trial[field], modes)
        for mode in modes:
            order = trial["order"][mode]
            if len(order) != 15 or any(sorted(x) != sorted(labels) for x in order):
                raise ValueError(f"Incomplete file order in {key}")
            require_keys(trial["samples"][mode], labels)
            require_keys(trial["chunks"][mode], labels)
            for label, values in trial["samples"][mode].items():
                counts = trial["chunks"][mode][label]
                if len(counts) != 15 or any(not isinstance(n,int) or n < 256 or
                        n > (16 << 20) or (mode == "resident" and n != 1024) for n in counts):
                    raise ValueError(f"Invalid chunk history for {label} in {key}")
                if label == "JavaScript":
                    if len(values) != 15 or not all(math.isfinite(x) and x > 0 for x in values):
                        raise ValueError(f"Incomplete JS measurements in {key}")
                    continue
                if label.startswith("Kern"):
                    binary = OUT / ("copied.wasm" if previous or label == "Kern read" else "linecount.wasm")
                else:
                    binary = OUT / "count" / (label.split()[0] + ".wasm")
                check(dict(data["modules"][label], ms=values), 15, binary if rebuilt else None)


def file_tables(rebuilt):
    first = read("files-first.json")
    previous = read(f"history/{BEFORE}/files.json")
    data = read("files.json")
    reference = read("count.json")
    fixture = dict(bytes=16 << 20, expected=65971, block=65536,
                   sha256="082e90ba55b4d537889c3985655591c91d7ff8be26a457882cd064bb6c859689")
    for trial in (first, previous, data):
        if trial["fixture"] != fixture or trial["versions"] != reference["versions"]:
            raise ValueError("Changed file input or toolchain")
        check_file_trial(trial, trial is first, rebuilt and trial is data)
        for key in RUNTIMES:
            if trial["engines"][key]["version"] != reference["engines"][key]["version"]:
                raise ValueError(f"Changed engine in file trial for {key}")
    for label, module in first["modules"].items():
        current = "Kern read" if label == "Kern SIMD" else label
        if previous["modules"][current] != module:
            raise ValueError(f"Changed {current} in file comparison")
        if current != "Kern read" and (data["modules"][current] != module or
                module["sha256"] != reference["modules"][label]["original_sha256"]):
            raise ValueError(f"Changed {current} file implementation")
    if rebuilt:
        raw = (OUT / "lines.dat").read_bytes()
        if (len(raw), raw.count(b"\n"), hashlib.sha256(raw).hexdigest()) != (
                fixture["bytes"], fixture["expected"], fixture["sha256"]):
            raise ValueError("Rebuilt file differs from recorded input")
    for mode, title in (("file", "One 16 MiB file"), ("resident", "Four resident 16 MiB inputs")):
        rows = []
        for label in FILE_LABELS:
            capacity = data["engines"]["node"]["memory"].get(label)
            row = [label, str(capacity // 1024) if capacity else "n/a"]
            for key in RUNTIMES:
                values = data["engines"][key]["samples"][mode][label]
                row.append(f"{median(values):.3f}")
            rows.append(row)
        yield f"## {title}"
        yield "Median milliseconds per block. Lower is faster."
        yield table(["Implementation", "Wasm KiB", *RUNTIMES.values()], rows)


def paint(rebuilt):
    data = read("paint.json")
    require_keys(data["modules"], ("paint", "linear"))
    require_keys(data["engines"], RUNTIMES)
    for key, module in data["modules"].items():
        for suffix, prefix in ((".wasm", ""), (".kn", "source_")):
            expected = module[prefix + "sha256"]
            size = module[prefix + "bytes"]
            if not re.fullmatch("[0-9a-f]{64}", expected) or size <= 0:
                raise ValueError(f"Invalid {key} identity")
            if rebuilt:
                raw = (OUT / (key + suffix)).read_bytes()
                if hashlib.sha256(raw).hexdigest() != expected or len(raw) != size:
                    raise ValueError(f"Different {key}{suffix} in rebuild")
    scenes = ("mark", "transforms", "blur", "images", "backdrop")
    rows = []
    for key, label in RUNTIMES.items():
        trial = data["engines"][key]
        if (trial["checks"], trial["rejects"], trial["bytes"], trial["rounds"]) != (560, 125, 5262380, 15):
            raise ValueError(f"Incomplete paint replay for {key}")
        if trial["worker"] != (key != "node") or trial["storage"] != data["engines"]["node"]["storage"]:
            raise ValueError(f"Wrong transport or memory layout for {key}")
        require_keys(trial["samples"], scenes)
        row = [f"{label} {trial['version']}"]
        for name in scenes:
            values = trial["samples"][name]
            if len(values) != 15 or not all(math.isfinite(x) and x > 0 for x in values):
                raise ValueError(f"Incomplete {name} replay for {key}")
            row.append(f"{median(values):.2f}")
        rows.append(row)
    module = data["modules"]["paint"]
    return ["## Rune Paint worker round trips in milliseconds",
            f"The renderer uses {module['bytes']:,} bytes ({module['gzip']:,} bytes gzipped). "
            "Both programs together passed 560 cases per engine. Node ran on the calling thread. Browsers used a worker.",
            table(["Runtime", "Geometry", "Transforms", "Blur", "Images", "Backdrop"], rows)]


def render(rebuilt):
    kernels = read("samples.json")
    frames = read("frames.json")
    batch = read("batch.json")
    if kernels["versions"] != frames["versions"]:
        raise ValueError("Compiler versions changed between suites")
    for suite in (kernels, frames):
        require_keys(suite["engines"], RUNTIMES)
    sizes, times, full = [], [], []
    identities = {}
    for key, name in RUNTIMES.items():
        trial = kernels["engines"][key]
        frame = frames["engines"][key]
        if (trial["rows"], trial["passes"], trial["rounds"]) != (32768, 768, 15):
            raise ValueError(f"Unexpected scalar protocol in {key}")
        if (frame["width"], frame["height"], frame["passes"], frame["rounds"]) != (960, 400, 12, 15):
            raise ValueError(f"Unexpected renderer protocol in {key}")
        if trial["version"] != frame["version"]:
            raise ValueError(f"Engine version changed in {key}")
        require_keys(trial["samples"], CASES)
        observations = []
        for task in CASES:
            peers = trial["samples"][task]
            require_keys(peers, LANGUAGES)
            for lang in LANGUAGES:
                row = peers[lang]
                check(row, 15, OUT / f"{task}-{lang}.driver.leaf.wasm" if rebuilt else None)
                identity = (row["bytes"], row["sha256"])
                if identities.setdefault((task, lang), identity) != identity:
                    raise ValueError(f"Different {lang} {task} module in {key}")
            if key == "node":
                sizes.append([task.capitalize(), *[peers[i]["bytes"] for i in LANGUAGES]])
            observations.append([task.capitalize(), *[f"{median(peers[i]['ms']):.3f}" for i in LANGUAGES]])
        times.extend([f"### {name} {trial['version']}", table(["Task", *LANGUAGES], observations)])
        require_keys(frame["samples"], LANGUAGES)
        values = [name]
        for lang in LANGUAGES:
            row = frame["samples"][lang]
            path = OUT / f"frame-{lang}.wasm" if rebuilt else None
            check(row, 15, Path("docs/web/ripples.wasm") if lang == "Kern" else path)
            if row["leaf"] != identities["ripples", lang][1] or row["memoryBytes"] != 1572864:
                raise ValueError(f"Unexpected {lang} shader or memory in {key}")
            if identities.setdefault(("frame", lang), row["sha256"]) != row["sha256"]:
                raise ValueError(f"Different {lang} renderer in {key}")
            values.append(f"{median(row['ms']) / frame['passes']:.3f}")
        full.append(values)
    require_keys(batch["tasks"], ["clamp", "median", "between", "mask"])
    if (batch["rounds"], batch["rows"]) != (31, 524289):
        raise ValueError("Unexpected SIMD protocol")
    simd = []
    for task, peers in batch["tasks"].items():
        require_keys(peers, ["scalar", "simd"])
        for variant, row in peers.items():
            check(row, 31, OUT / f"{task}.{variant}.wasm" if rebuilt else None)
        pair = (peers["scalar"], peers["simd"])
        simd.append([task.capitalize(), *[f"{median(v['ms']):.3f}" for v in pair],
                     *[v["bytes"] for v in pair]])
    return "\n\n".join([START, "## Frame compute time in milliseconds",
                        table(["Runtime", *LANGUAGES], full), *costs(identities),
                        "## Normalized module size in bytes", table(["Task", *LANGUAGES], sizes),
                        "## Scalar time in milliseconds per block", *times,
                        f"## Kern batch time in milliseconds on Node {batch['runtime']}",
                        table(["Task", "Scalar", "SIMD", "Scalar bytes", "SIMD bytes"], simd),
                        *paint(rebuilt), *transport(rebuilt), *file_tables(rebuilt), *counts(rebuilt),
                        *paired_tables(), END])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--rebuilt", action="store_true", help="also compare freshly built module bytes")
    args = cli.parse_args()
    doc = SRC / "README.md"
    raw = doc.read_text()
    before, rest = raw.split(START)
    _, after = rest.split(END)
    expected = before + render(args.rebuilt) + after
    if args.write:
        doc.write_text(expected)
    elif expected != raw:
        raise SystemExit("Results changed. Review them and run python3 bench/web/report.py --write")
    print("Verified 4 runtimes, 6 languages, 7 scalar tasks, 1 shared renderer, 4 SIMD pairs, "
          "90 builds, 186 first calls, 2240 paint checks, 3672 transport checks, "
          "8280 file counts, six byte count sizes and 1260 paired rounds")
