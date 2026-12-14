"""Verify the rolling sum fixtures and summarize every retained observation."""
from math import isfinite
from statistics import median
import re

from counter_memory import identity
from events import COUNT, ENGINES, HERE, LABELS, MODULES, ROUNDS, sources
from footprint import verify as sdk
from normalize_report import check_host, read

PEERS = ("C", "C++", "Zig", "AssemblyScript", "Rust")


def schedule(reverse):
    seed = 0x431bb1
    result = []
    for _ in range(ROUNDS + 3):
        group = list(LABELS)
        for i in reversed(range(1, len(group))):
            seed ^= (seed << 13) & 0xffffffff
            seed ^= seed >> 17
            seed ^= (seed << 5) & 0xffffffff
            j = seed % (i+1)
            group[i], group[j] = group[j], group[i]
        result.append(group[::-1] if reverse else group)
    return result[3:]


def validate(runs, rebuilt):
    if len(runs) != 2:
        raise ValueError("Missing rolling sum schedule")
    modules = runs[0]["modules"]
    if tuple(modules) != MODULES or modules["C"] != modules["C++"]:
        raise ValueError("Unexpected rolling sum modules")
    for name, row in modules.items():
        if (not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or
                any(type(row[k]) is not int or row[k] < 1
                    for k in ("bytes", "functions", "optimized", "no_inlining"))):
            raise ValueError(f"Missing code measurements for {name}")
        binary = {key: row[key] for key in ("bytes", "sha256")}
        if rebuilt and identity((HERE / f"{name}.wasm").read_bytes()) != binary:
            raise ValueError(f"Rebuilt rolling sum differs for {name}")
    archive = sdk()[1]["rolling.wasm"]
    native = read("sdk-v8.json")["runs"]["current"]["rolling.wasm"]
    for key in ("sha256", "bytes"):
        if modules["Kern"][key] != archive[key]:
            raise ValueError("Measured rolling sum differs from the SDK")
    if any(modules["Kern"][key] != native["instruction_bytes" if key == "optimized" else key]
           for key in ("sha256", "functions", "optimized", "no_inlining")):
        raise ValueError("Unexpected optimized rolling sum code")
    for reverse, run in enumerate(runs):
        if (run["reverse"] is not bool(reverse) or run["sources"] != sources() or
                run["modules"] != modules or run["versions"] != runs[0]["versions"] or
                run["affinity"] != runs[0]["affinity"]):
            raise ValueError("Unmatched rolling sum sources, builds or schedules")
        check_host(run, reverse, ENGINES)
        for name, engine in run["engines"].items():
            if (not engine["version"] or engine["version"] != runs[0]["engines"][name]["version"] or
                    engine["order"] != schedule(reverse) or engine["count"] != COUNT or
                    engine["verified"] != COUNT * len(LABELS) * (ROUNDS+3) or
                    tuple(engine["samples"]) != LABELS):
                raise ValueError(f"Missing or unmatched event checks in {name}")
            for label, times in engine["samples"].items():
                if len(times) != ROUNDS or any(type(t) not in (float, int) or not isfinite(t) or t <= 0 for t in times):
                    raise ValueError(f"Invalid event times in {name} for {label}")


def paired(samples, a, b):
    pairs = list(zip(samples[a], samples[b], strict=True))
    return "/".join(str(sum(test(x, y) for x, y in pairs)) for test in
                    (lambda x, y: x < y, lambda x, y: x == y, lambda x, y: x > y))


def tables(table, runtimes, rebuilt=False):
    runs = [read(f"events-{side}.json") for side in ("forward", "reverse")]
    validate(runs, rebuilt)
    modules = runs[0]["modules"]
    direct, controls, paired_rows = [], [], []
    for key, title in runtimes.items():
        samples = [r["engines"][key]["samples"] for r in runs]
        pooled = {name: samples[0][name] + samples[1][name] for name in LABELS}
        for side, times in zip(("forward", "reverse", "pooled"), [*samples, pooled], strict=True):
            ms = {name: round(median(values), 3) for name, values in times.items()}
            fastest = min(ms[p] for p in PEERS)
            relation = "lower" if ms["Kern"] < fastest else "higher" if ms["Kern"] > fastest else "tied"
            direct.append([title + " " + side, ms["Kern"], *(ms[p] for p in PEERS), ms["JavaScript"], relation])
        controls.append([title, *(ms[k] for k in ("Kern memory", "Kern wrapper", "Kern", "SDK a5f7827",
                                                  "Kern SDK", "Chunks", "Batched"))])
        paired_rows.append([title, paired(pooled, "Kern wrapper", "Kern memory"),
                            paired(pooled, "Kern", "Kern wrapper"), paired(pooled, "Kern SDK", "SDK a5f7827"),
                            paired(pooled, "Kern SDK", "Chunks")])
    risks = sorted({risk for run in runs for risk in run["conditions"]["risks"]})
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    return [
        "## Rolling sum",
        f"{versions}. Median milliseconds for {COUNT:,} calls. Each call receives one signed 64-bit sample "
        "and returns the sum of up to 64 valid samples. The last column compares raw Kern against the "
        "lowest Wasm peer median. C and C++ compiled to identical bytes. JavaScript uses BigInt.",
        table(["Run", "Kern", *PEERS, "JavaScript", "Kern vs best Wasm peer"], direct),
        "### Event delivery",
        "Pooled medians in milliseconds. Memory keeps the scalars in linear memory. Wrapper moves them into "
        "globals. The current compiler also guards eligible exports in place. Both SDK columns bind the same "
        "current module. Chunks sends one little-endian word per call. Batched sends 8,192 and delays results "
        "until the block is ready. These are different ways to deliver events to the same Kern algorithm.",
        table(["Engine", "Memory", "Wrapper", "Kern", "SDK a5f7827", "Kern SDK", "Chunks", "Batched"], controls),
        "Matched rounds with lower, equal and higher elapsed time for the first method in each pair. "
        "Counts include both schedules. They describe the recorded runs and give no confidence guarantee.",
        table(["Engine", "Wrapper vs memory", "Kern vs wrapper", "SDK vs previous SDK", "SDK vs chunks"], paired_rows),
        f"Host flags across these runs include {', '.join(risks) or 'none'}. Treat small differences as uncertain.",
        "### Rolling sum code size",
        "Complete module sizes and V8 optimized instruction bytes for all defined functions on this host.",
        table(["Module", "Wasm bytes", "Functions", "Optimized bytes", "Without inlining"],
              [[name, *(row[k] for k in ("bytes", "functions", "optimized", "no_inlining"))]
               for name, row in modules.items()]),
    ]
