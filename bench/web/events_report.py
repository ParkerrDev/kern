"""Verify the rolling sum fixtures and summarize every retained observation."""
from math import isfinite
from statistics import median
import re

from counter_memory import identity
from events import BASELINE, COUNT, ENGINES, HERE, LABELS, MODULES, OLD, ROUNDS, sources
from events import NUMBERS, NUMBER_LABELS, NUMBER_MODULES, SRC
import events_control as control
import signs
from footprint import verify as sdk
from prior_sdk import before_arrays
from normalize_report import check_host, read

PEERS = ("C", "C++", "Zig", "AssemblyScript", "Rust")


def schedule(reverse, labels):
    seed = 0x431bb1
    result = []
    for _ in range(ROUNDS + 3):
        group = list(labels)
        for i in reversed(range(1, len(group))):
            seed ^= (seed << 13) & 0xffffffff
            seed ^= seed >> 17
            seed ^= (seed << 5) & 0xffffffff
            j = seed % (i+1)
            group[i], group[j] = group[j], group[i]
        result.append(group[::-1] if reverse else group)
    return result[3:]


def before_batches(files):
    before_arrays(files)
    loader = SRC / "history/63022c6/library.mjs"
    files["docs/web/library.mjs"] = identity(loader.read_bytes())["sha256"]
    return files


def archived(files):
    before_arrays(files)
    # The i64 runs predate the new build mode and the width-aware loader.
    files["bench/web/events.py"] = "60937747acd77e072ff7e6d7c11ddb416daf9d4d1f4f6d8deca4c884790a43f1"
    loader = SRC / "history/a801805/library.mjs"
    files["docs/web/library.mjs"] = identity(loader.read_bytes())["sha256"]
    return files


def check_code(runs, expected, directory, rebuilt):
    if len(runs) != 2:
        raise ValueError("Missing rolling sum schedule")
    modules = runs[0]["modules"]
    if tuple(modules) != expected or modules["C"] != modules["C++"]:
        raise ValueError("Unexpected rolling sum modules")
    for name, row in modules.items():
        if (not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or
                any(type(row[k]) is not int or row[k] < 1
                    for k in ("bytes", "functions", "optimized", "no_inlining"))):
            raise ValueError(f"Missing code measurements for {name}")
        binary = {key: row[key] for key in ("bytes", "sha256")}
        # These recorded schedules predate the signed comparison lowering.
        path = directory / f"{name}.wasm"
        if name == "Kern":
            path = directory / f"{signs.BASE}.wasm"
        elif name == "Kern i64":
            path = HERE / f"{signs.BASE}.wasm"
        if rebuilt and identity(path.read_bytes()) != binary:
            raise ValueError(f"Rebuilt rolling sum differs for {name}")
    return modules


def check_sdk(module, name):
    archive = sdk()[1][name]
    native = read("sdk-v8.json")["runs"]["current"][name]
    for key in ("sha256", "bytes"):
        if module[key] != archive[key]:
            raise ValueError("Measured rolling sum differs from the SDK")
    if any(module[key] != native["instruction_bytes" if key == "optimized" else key]
           for key in ("sha256", "functions", "optimized", "no_inlining")):
        raise ValueError("Unexpected optimized rolling sum code")


def check_previous(module, width):
    if module != read("signs-forward.json")["modules"][width][signs.BASE]:
        raise ValueError(f"Previous {width} build differs from the paired comparison")


def validate(runs, rebuilt):
    modules = check_code(runs, MODULES, HERE, rebuilt)
    check_previous(modules["Kern"], "i64")
    historical = [read(f"history/{OLD}/events-{side}.json") for side in ("forward", "reverse")]
    original = archived(sources())
    del original[str(BASELINE)]
    original["bench/web/events.py"] = "948616f4ad2184b5a96d481021169e0294ef782b5a19afd09acd59934b395dd1"
    prior = {name: modules[OLD if name == "Kern" else name] for name in MODULES if name != OLD}
    check_runs(historical, [k for k in LABELS if k != OLD], COUNT, runs[0], prior, original)
    check_runs(runs, list(LABELS), COUNT, runs[0], modules, archived(sources()))


def check_runs(runs, labels, count, reference, modules, fingerprints, *, allow_zero=False):
    for reverse, run in enumerate(runs):
        if (run["reverse"] is not bool(reverse) or run["sources"] != fingerprints or
                run["modules"] != modules or run.get("versions") != reference.get("versions") or
                run["affinity"] != reference["affinity"]):
            raise ValueError("Unmatched rolling sum sources, builds or schedules")
        check_host(run, reverse, ENGINES)
        for name, engine in run["engines"].items():
            if (not engine["version"] or engine["version"] != reference["engines"][name]["version"] or
                    engine["order"] != schedule(reverse, labels) or engine["count"] != count or
                    engine["verified"] != count * len(labels) * (ROUNDS+3) or
                    list(engine["samples"]) != labels):
                raise ValueError(f"Missing or unmatched event checks in {name}")
            for label, times in engine["samples"].items():
                if len(times) != ROUNDS or any(type(t) not in (float, int) or not isfinite(t) or
                                               t < 0 or (t == 0 and not allow_zero) for t in times):
                    raise ValueError(f"Invalid event times in {name} for {label}")


def paired(samples, a, b):
    pairs = list(zip(samples[a], samples[b], strict=True))
    return "/".join(str(sum(test(x, y) for x, y in pairs)) for test in
                    (lambda x, y: x < y, lambda x, y: x == y, lambda x, y: x > y))


def copies(table, runtimes, reference):
    runs = [read(f"events-control-{side}.json") for side in ("forward", "reverse")]
    modules = {name: {k: reference["modules"][name][k] for k in ("bytes", "sha256")}
               for name in ("Kern", OLD, "Chunks")}
    for reverse, run in enumerate(runs):
        if (run["copies"] != control.COPIES or run["allocation"] != control.allocation(reverse)
                or len(set(run["allocation"])) != len(control.COPIES)):
            raise ValueError("Unexpected event module allocation")
    check_runs(runs, list(control.COPIES), control.SIZE, {**reference, "versions": None},
               modules, archived(control.fingerprints()))
    rows = []
    for key, title in runtimes.items():
        for side, run in zip(("forward", "reverse"), runs, strict=True):
            sample = run["engines"][key]["samples"]
            values = [round(median(sample[k]), 3) for k in ("Kern", "new B", "old A", "old B")]
            rows.append([title + " " + side, *values, paired(sample, "Kern", "old A"),
                         paired(sample, "new B", "old B")])
    risks = sorted({risk for run in runs for risk in run["conditions"]["risks"]})
    return [
        "### Rolling sum order controls",
        f"Median milliseconds for {control.SIZE:,} calls. A and B are separate instances made from identical "
        f"bytes within each build. The reverse run swaps the creation order within each pair. The final "
        "columns count lower, equal and higher elapsed times for the new compiler against the previous one. "
        "Compare the spread within a build before interpreting differences between builds.",
        table(["Run", "New A", "New B", "Old A", "Old B", "A paired", "B paired"], rows),
        f"Host flags in the controls include {', '.join(risks) or 'none'}.",
    ]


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
        controls.append([title, *(ms[k] for k in ("Kern memory", "Kern wrapper", OLD, "Kern", "SDK a5f7827",
                                                  "Kern SDK", "Chunks", "Batched"))])
        paired_rows.append([title, paired(pooled, "Kern wrapper", "Kern memory"),
                            paired(pooled, OLD, "Kern wrapper"), paired(pooled, "Kern", OLD),
                            paired(pooled, "Kern SDK", "SDK a5f7827"), paired(pooled, "Kern SDK", "Chunks")])
    risks = sorted({risk for run in runs for risk in run["conditions"]["risks"]})
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    return [
        "## Rolling sum",
        "This full-width study used the compiler at `a801805`. The same binary is the i64 baseline in the "
        "[paired study](#signed-overflow-comparisons).",
        f"{versions}. Median milliseconds for {COUNT:,} calls. Each call receives one signed 64-bit sample "
        "and returns the sum of up to 64 valid samples. The last column compares raw Kern against the "
        "lowest Wasm peer median. C and C++ compiled to identical bytes. JavaScript uses BigInt.",
        table(["Run", "Kern", *PEERS, "JavaScript", "Kern vs best Wasm peer"], direct),
        "### Event delivery",
        "Pooled medians in milliseconds. Memory keeps the scalars in linear memory. Wrapper moves them into "
        f"globals. {OLD} also guards eligible exports in place. Kern then removes checks proved redundant "
        "from private writes. Both SDK columns bind the same "
        "current module. Chunks sends one little-endian word per call. Batched sends 8,192 and delays results "
        "until the block is ready. These are different ways to deliver events to the same Kern algorithm.",
        table(["Engine", "Memory", "Wrapper", OLD, "Kern", "SDK a5f7827", "Kern SDK", "Chunks", "Batched"], controls),
        "Matched rounds with lower, equal and higher elapsed time for the first method in each pair. "
        "Counts include both schedules. They describe the recorded runs and give no confidence guarantee.",
        table(["Engine", "Wrapper vs memory", f"{OLD} vs wrapper", f"Kern vs {OLD}", "SDK vs previous SDK", "SDK vs chunks"], paired_rows),
        f"Host flags across these runs include {', '.join(risks) or 'none'}. Treat small differences as uncertain.",
        *copies(table, runtimes, runs[0]),
        "### Rolling sum code size",
        "Complete module sizes and V8 optimized instruction bytes for all defined functions on this host.",
        table(["Module", "Wasm bytes", "Functions", "Optimized bytes", "Without inlining"],
              [[name, *(row[k] for k in ("bytes", "functions", "optimized", "no_inlining"))]
               for name, row in modules.items()]),
    ]


def number_tables(table, runtimes, rebuilt=False):
    runs = [read(f"numbers-{side}.json") for side in ("forward", "reverse")]
    modules = check_code(runs, NUMBER_MODULES, NUMBERS, rebuilt)
    check_previous(modules["Kern"], "i32")
    check_previous(modules["Kern i64"], "i64")
    check_runs(runs, list(NUMBER_LABELS), COUNT, runs[0], modules, before_batches(sources(True)))
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    risks = sorted({risk for run in runs for risk in run["conditions"]["risks"]})
    methods = ("Kern", *PEERS, "JavaScript")
    direct, fixed, checks, controls, pairs = [], [], [], [], []
    for key, title in runtimes.items():
        samples = [r["engines"][key]["samples"] for r in runs]
        pooled = {name: samples[0][name] + samples[1][name] for name in NUMBER_LABELS}
        for side, times in zip(("forward", "reverse", "pooled"), [*samples, pooled], strict=True):
            ms = {k: round(median(v), 3) for k, v in times.items()}
            for rows, prefix in ((direct, ""), (fixed, "Fixed ")):
                best = min(ms[prefix + p] for p in PEERS)
                value = ms[prefix + "Kern"]
                result = "lower" if value < best else "higher" if value > best else "tied"
                rows.append([title + " " + side, *(ms[prefix + m] for m in methods), result])
        checks.append([title, *(ms[k] for k in ("Fixed Kern", "Convert", "Kern SDK", "Convert SDK",
                                                "BigInt", "Fixed BigInt"))])
        controls.append([title, *(ms[k] for k in ("Identity i32", "Fixed Identity i32",
                                                  "Identity i64", "Fixed Identity i64"))])
        pairs.append([title, paired(pooled, "Kern SDK", "Convert SDK"), paired(pooled, "Fixed Kern", "Convert"),
                      *(paired(pooled, "Fixed Kern", "Fixed " + k) for k in PEERS)])
    headers = ["Run", *methods, "Kern vs fastest Wasm peer"]
    return [
        "## JavaScript Number calls",
        "These measurements use the compiler at `3f69ee1`. See [private totals](#private-totals) "
        "for the current build.",
        f"Median milliseconds for {COUNT:,} events on {versions}. Each schedule retains {ROUNDS} rounds "
        "after three warmups. The pooled rows use every sample from both schedules.",
        "### One shared call site",
        table(headers, direct),
        "### A separate call site for each method",
        "The same loop calls a JavaScript wrapper with one fixed target. Each implementation gets its own wrapper.",
        table(headers, fixed),
        "### Conversions and argument checks",
        "Pooled medians. Convert and Convert SDK take Numbers, use the i64 module and convert each result back "
        "to Number. The SDK columns include argument validation. The two BigInt controls start and end with "
        "BigInt64Array data, so their input and output costs differ.",
        table(["Engine", "Fixed i32", "Convert", "SDK i32", "Convert SDK", "BigInt", "Fixed BigInt"], checks),
        "The identity controls return their argument unchanged. These times include array access and call dispatch.",
        table(["Engine", "Shared i32", "Fixed i32", "Shared i64", "Fixed i64"], controls),
        "Counts of lower, equal and higher times in matched rounds. The first column compares the two SDK bindings. "
        "Every other comparison uses the fixed Kern i32 call site against the named fixed target.",
        table(["Engine", "SDK vs Convert SDK", "Convert", *PEERS], pairs),
        f"Host flags include {', '.join(risks) or 'none'}. Small differences are uncertain.",
        "### Number module sizes",
        "V8 instruction bytes cover all defined functions. The i64 control is the unmodified rolling sum.",
        table(["Module", "Wasm bytes", "Functions", "Optimized bytes", "Without inlining"],
              [[name, *(row[k] for k in ("bytes", "functions", "optimized", "no_inlining"))]
               for name, row in modules.items()]),
    ]
