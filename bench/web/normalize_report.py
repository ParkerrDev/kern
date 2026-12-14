"""Check the complete application measurements, including order, output and SDK identity."""
from functools import lru_cache
import json
from math import isfinite
from statistics import median

import normalize_control as control
from prior_sdk import before_arrays
from build import SRC
from counter_memory import identity
from normalize import BASELINE, CASES, ENGINES, HERE, LABELS, OLD, ROUNDS, edges, fingerprints, fixture, oracle

ALL = (*LABELS, "JavaScript")
FIRST = "4118124"
PAIR = "c43dc7b"
COMPACT = "f4e7df9"
BASELINES = {None: OLD, OLD: COMPACT, COMPACT: PAIR, PAIR: FIRST}
COMPACT_BUILDER = "df5616a57fb730a00004f3c7da843af7ea33e0a1cc91e4c9f0b7456bf71bbbc1"
COMPACT_CONTROL = "961620233e93902e9fefd6ba2273e5b3a44802e07c6b77370214f348bd39a6e6"
EARLY_CASES = {**CASES, "dense": 2}
PAIR_BUILDER = "22a23cdb1735c0f47648fa7b9f012485019ae5e65b249b461008310d56f99830"
PAIR_CONTROL = "399349e5aa577954c551f9c963a14ff014e7a17d0312d5c72a5add10072f8cb3"
HISTORY = f"history/{OLD}/"
# Hash of the original build script at c43dc7b. The harness and peers are unchanged.
FIRST_BUILDER = "51ee187be6aabce2a855a65a088cd12c12ebe4577ac369abd68efd3a5501cae9"
TITLES = dict(lf="LF", crlf="CRLF", binary="Binary", dense="Dense")


def read(name):
    return json.loads((SRC / name).read_text())


def order(reverse, labels, cases=CASES):
    state = 0x3617c3fd
    result = {}
    for mode in (reversed(cases) if reverse else cases):
        result[mode] = []
        for r in range(-3, ROUNDS):
            group = list(labels[::-1] if reverse else labels)
            for i in reversed(range(1, len(group))):
                state ^= (state << 13) & 0xffffffff
                state ^= state >> 17
                state ^= (state << 5) & 0xffffffff
                j = state % (i + 1)
                group[i], group[j] = group[j], group[i]
            if r >= 0:
                result[mode].append(group)
    return result


@lru_cache
def expected(cases, count):
    sizes = {}
    for case, mib in cases:
        tile = fixture(case)
        if len(tile) != 131072 or tile[0] == 10:
            raise ValueError("Fixture must repeat without creating new pairs")
        sizes[case] = (mib << 20, len(oracle(tile)) * 8 * mib)
    checks = count * (3 + len(cases) * (ROUNDS + 3))
    warm = len(oracle(fixture("crlf")[:65536])) + len(oracle(b"".join(edges())))
    verified = count * (warm + sum(out for _, out in sizes.values()) * (ROUNDS + 3))
    return sizes, checks, verified


def valid(v):
    return type(v) in (float, int) and isfinite(v) and v >= 0


def check_engine(engine, schedule, version, labels, cases=CASES):
    sizes, checks, verified = expected(tuple(cases.items()), len(labels))
    if engine["version"] != version or (engine["checks"], engine["verified"]) != (checks, verified):
        raise ValueError("Conversion checks or runtime changed")
    if set(engine["startup"]) != set(labels) or not all(map(valid, engine["startup"].values())):
        raise ValueError("Incomplete first-use observations")
    memory = {label: 196608 for label in labels}
    if "JavaScript" in labels:
        memory["JavaScript"] = 0
    if FIRST in labels:
        memory[FIRST] = 327680
    if engine["memory"] != memory or list(engine["cases"]) != list(schedule):
        raise ValueError("Conversion layout or workload order changed")
    for mode, row in engine["cases"].items():
        if (row["input"], row["output"]) != sizes[mode] or row["order"] != schedule[mode]:
            raise ValueError("Conversion order or size changed")
        if set(row["samples"]) != set(labels):
            raise ValueError("Missing converter")
        for series in row["samples"].values():
            if len(series) != ROUNDS or not all(valid(v) and v > 0 for v in series):
                raise ValueError("Invalid elapsed time")


def check_modules(modules, rebuilt, labels, revision):
    prefix = f"history/{revision}/" if revision else ""
    baseline = labels[2]
    native = read(prefix + "normalize-v8.json")
    sdk_code = read(prefix + "sdk-v8.json")
    old_code = read(f"history/{baseline}/sdk-v8.json")
    if any(native[k] != record[k] for k in ("node", "v8", "machine") for record in (sdk_code, old_code)):
        raise ValueError("Inconsistent V8 diagnostics")
    sdk = read(prefix + "footprint.json")["current"]["modules"]
    prior = read(f"history/{baseline}/footprint.json")["current"]["modules"]
    if set(modules) != set(labels) or modules["C"] != modules["C++"]:
        raise ValueError("Missing module or changed Clang control")
    if set(native["modules"]) != set(labels) or native["source"] != identity(
            (SRC / "normalize_native.py").read_bytes()):
        raise ValueError("Incomplete normalization diagnostics")
    for name, row in modules.items():
        expected_binary = {k: row[k] for k in ("bytes", "sha256")}
        codes = native["modules"][name]
        if any(codes[k] != value for k, value in expected_binary.items()):
            raise ValueError("Unexpected native-code input")
        if min(codes["functions"], codes["no_inlining"]) < 1 or row["simd"] != (codes["vpcmpeqb"] > 0):
            raise ValueError("Unexpected converter code generation")
        if rebuilt and identity((HERE / f"{name}.wasm").read_bytes()) != expected_binary:
            raise ValueError("Rebuilt converter differs from timing input")
        if name not in labels[:3]:
            continue
        if row["simd"] is not (name == "Kern SIMD" or (name == baseline and baseline != FIRST)):
            raise ValueError("Unexpected Kern SIMD variant")
        file = "normalize-chunks" + ("-vector" if row["simd"] else "") + ".wasm"
        record = (prior if name == baseline else sdk)[file]
        code = (old_code if name == baseline else sdk_code)["runs"]["current"][file]
        if any(codes[k] != code[k] for k in code if k != "instruction_bytes") or any(
                record[k] != value for k, value in expected_binary.items()):
            raise ValueError("Converter differs from SDK")


def archived_sdk():
    return identity((SRC / HISTORY / "chunks.mjs").read_bytes())["sha256"]


def sources_at(revision):
    sources = before_arrays(fingerprints())
    if revision:
        sources.pop(str(BASELINE))
        sources["docs/web/chunks.mjs"] = archived_sdk()
        if revision in (PAIR, COMPACT):
            source = SRC / "history" / COMPACT / "normalize.kn"
            sources["examples/normalize.kn"] = identity(source.read_bytes())["sha256"]
        builders = {PAIR: FIRST_BUILDER, COMPACT: PAIR_BUILDER, OLD: COMPACT_BUILDER}
        sources[str(SRC / "normalize.py")] = builders[revision]
        baseline = SRC / "history" / BASELINES[revision]
        source = baseline / ("normalize.kn" if revision == PAIR else "normalize.wat")
        sources[str(source)] = identity(source.read_bytes())["sha256"]
    return sources


def validate(runs, rebuilt=False, *, revision=None):
    if len(runs) != 2:
        raise ValueError("Expected both conversion schedules")
    baseline = BASELINES[revision]
    cases = EARLY_CASES if revision in (PAIR, COMPACT) else CASES
    labels = tuple(baseline if k == OLD else k for k in ALL)
    check_modules(runs[0]["modules"], rebuilt, labels[:-1], revision)
    prior = read("records-normal.json")
    versions = prior["versions"].copy()
    sources = sources_at(revision)
    if revision == PAIR:
        versions.pop("wat2wasm")
    for i, run in enumerate(runs):
        if run["sources"] != sources or run["modules"] != runs[0]["modules"]:
            raise ValueError("Changed source or unmatched modules")
        if run["versions"] != versions or run["reverse"] is not bool(i):
            raise ValueError("Changed toolchain or direction")
        check_host(run, i, ENGINES)
        schedule = order(i, labels, cases)
        for name, engine in run["engines"].items():
            check_engine(engine, schedule, prior["engines"][name]["literal"]["version"], labels, cases)


def check_host(run, reverse, engines):
    host = run["conditions"]
    if (host["samples"] < 2 or len(run["affinity"]) != 1 or not host["observer"]
            or set(host["observer"]).intersection(run["affinity"]) or host["acceptance"] != "NOT_RUN"):
        raise ValueError("Missing independent host observation")
    if tuple(run["engines"]) != (engines[::-1] if reverse else engines):
        raise ValueError("Unexpected conversion engine order")


def check_control(run, reference, reverse, *, revision=None):
    sources = before_arrays(control.sources())
    engines, cases = control.ENGINES, control.CASES
    if revision:
        builder = {COMPACT: PAIR_CONTROL, OLD: COMPACT_CONTROL}[revision]
        sources = {**sources_at(revision), "normalize_control.py": builder}
        engines = ("firefox", "webkit")
        cases = {"binary": 16, "dense": 8 if revision == COMPACT else 32}
    copies = {k: BASELINES[revision] if v == OLD else v for k, v in control.COPIES.items()}
    check_host(run, reverse, engines)
    if (run["reverse"] is not reverse or run["sources"] != sources
            or run["copies"] != copies or set(run["modules"]) != set(copies.values())):
        raise ValueError("Changed normalization control")
    for name, row in run["modules"].items():
        if row != {k: reference["modules"][name][k] for k in ("bytes", "sha256")}:
            raise ValueError("Unexpected normalization binary")
    labels = tuple(control.COPIES)
    schedule = order(reverse, labels, cases)
    for name, engine in run["engines"].items():
        check_engine(engine, schedule, reference["engines"][name]["version"], labels, cases)


def control_tables(table, runtimes, reference):
    rows, pooled = [], {}
    for direction in ("forward", "reverse"):
        run = read(f"normalize-control-{direction}.json")
        check_control(run, reference, direction == "reverse")
        for name in control.ENGINES:
            for mode, mib in control.CASES.items():
                samples = run["engines"][name]["cases"][mode]["samples"]
                key = runtimes[name], f"{TITLES[mode]} {mib} MiB"
                pair = pooled.setdefault(key, {"Kern SIMD": [], OLD: []})
                for label, module in control.COPIES.items():
                    pair[module].extend(samples[label])
                rows.append([*key, direction, *(f"{median(samples[k]):.3f}" for k in control.COPIES)])
    yield table(["Engine", "Input", "Order", *control.COPIES], rows)
    yield ("Pooled median milliseconds for 44 observations per version. "
           "Each pool contains both copy labels in both orders. The same input tiles repeat.")
    yield table(["Engine", "Input", "Kern SIMD", OLD], [
        [*key, f"{median(pair['Kern SIMD']):.3f}", f"{median(pair[OLD]):.3f}"]
        for key, pair in pooled.items()])


def compare(times):
    # Exclude both other Kern builds. Compare at the precision printed in the table.
    current, best = round(times[0], 3), round(min(times[3:]), 3)
    return "lower" if current < best else "higher" if current > best else "tied"


def tables(table, runtimes, rebuilt=False):
    paths = ("normalize-forward.json", "normalize-reverse.json")
    runs = [read(path) for path in paths]
    validate(runs, rebuilt)
    studies = {None: runs[0]["modules"]}
    for revision in (PAIR, COMPACT, OLD):
        prefix = f"history/{revision}/"
        archive = [read(prefix + path) for path in paths]
        validate(archive, revision=revision)
        studies[revision] = archive[0]["modules"]
        if revision in (COMPACT, OLD):
            for i, direction in enumerate(("forward", "reverse")):
                trial = read(prefix + f"normalize-control-{direction}.json")
                check_control(trial, archive[0], bool(i), revision=revision)
    for revision in (COMPACT, OLD, None):
        baseline = BASELINES[revision]
        for label in ("Kern SIMD", *LABELS[3:]):
            key = baseline if label == "Kern SIMD" else label
            if studies[baseline][label] != studies[revision][key]:
                raise ValueError(f"Changed comparison module {label}")
    if studies[PAIR]["Kern"] != studies[COMPACT]["Kern"]:
        raise ValueError("Unexpected scalar change during pair search optimization")
    yield "## Streaming line endings"
    yield ("Milliseconds from a compiled module to the last owned output. Each cell is a median of "
           f"22 complete conversions. The previous SIMD version is `{OLD}`. "
           "[Protocol, controls and limits](#conversion-study).")
    rows, speedups, comparisons = [], [], []
    for mode, mib in CASES.items():
        for name, title in runtimes.items():
            samples = [run["engines"][name]["cases"][mode]["samples"] for run in runs]
            values = [median(samples[0][n] + samples[1][n]) for n in ALL]
            speedups.append(values[2] / values[0])
            orders = [compare([median(s[n]) for n in ALL]) for s in samples]
            comparisons.append([title, TITLES[mode], *orders, compare(values)])
            rows.append([title, f"{TITLES[mode]} {mib} MiB", *(f"{v:.3f}" for v in values)])
    yield table(["Engine", "Input", *ALL], rows)
    pooled = [row[-1] for row in comparisons]
    lower, tied, higher = (pooled.count(v) for v in ("lower", "tied", "higher"))
    yield (f"Previous time divided by Kern SIMD time ranged from {min(speedups):.2f}× "
           f"to {max(speedups):.2f}× using unrounded medians. Compared with the lowest individual "
           f"peer median at the displayed precision, Kern SIMD was lower in {lower} cells, tied in "
           f"{tied} and higher in {higher}. C and C++ use identical Wasm.")
    yield table(["Engine", "Input", "Forward", "Reverse", "Pooled"], comparisons)
    yield "### Paired converter results"
    yield ("Each cell counts rounds where the new SIMD time was lower / tied / higher than "
           f"`{OLD}` on the same input. Times are rounded to 0.001 ms before comparing.")
    rows = []
    for mode in CASES:
        for name, title in runtimes.items():
            row = [title, TITLES[mode]]
            for run in runs:
                data = run["engines"][name]["cases"][mode]["samples"]
                pairs = [(round(x, 3), round(y, 3)) for x, y in zip(data["Kern SIMD"], data[OLD])]
                row.append(" / ".join(str(sum((x > y) - (x < y) == sign for x, y in pairs))
                                      for sign in (-1, 0, 1)))
            rows.append(row)
    yield table(["Engine", "Input", "Forward", "Reverse"], rows)
    yield "### Longer converter controls"
    yield ("Median milliseconds over 11 rounds. Each version occupies two slots with identical Wasm. "
           "The input repeats the same tile four times as often. Each call starts a fresh instance.")
    yield from control_tables(table, runtimes, runs[0])
    yield "### Converter startup and memory"
    yield ("First-use milliseconds in forward / reverse order, including compilation for Wasm, "
           "instantiation and one 64 KiB input through EOF. These are single observations. "
           "A zero means the timer did not advance. Host code and inputs were already loaded. "
           "Memory is the linear capacity after opening a session. Native code sizes come from a "
           "separate V8 run with inlining disabled.")
    native = read("normalize-v8.json")["modules"]
    rows = []
    for name in ALL:
        program = native.get(name)
        size = [program["bytes"], program["no_inlining"],
                runs[0]["engines"]["node"]["memory"][name] // 1024] if program else ["n/a"]*3
        start = [" / ".join(f"{s['engines'][e]['startup'][name]:.3f}" for s in runs) for e in runtimes]
        rows.append([name, *size, *start])
    yield table(["Converter", "Wasm B", "V8 B", "Linear KiB", *runtimes.values()], rows)
