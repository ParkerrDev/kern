"""Check the complete application measurements, including order, output and SDK identity."""
from functools import lru_cache
import json
from math import isfinite
from statistics import median

from build import SRC
from counter_memory import identity
from normalize import CASES, ENGINES, HERE, LABELS, OLD, ROUNDS, edges, fingerprints, fixture, oracle

ALL = (*LABELS, "JavaScript")
TITLES = dict(lf="LF", crlf="CRLF", binary="Binary", dense="Dense")


def read(name):
    return json.loads((SRC / name).read_text())


def order(reverse):
    state = 0x3617c3fd
    result = {}
    for mode in (reversed(CASES) if reverse else CASES):
        result[mode] = []
        for r in range(-3, ROUNDS):
            group = list(ALL[::-1] if reverse else ALL)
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
def expected():
    sizes = {}
    for case, mib in CASES.items():
        tile = fixture(case)
        if len(tile) != 131072 or tile[0] == 10:
            raise ValueError("Fixture must repeat without creating new pairs")
        sizes[case] = (mib << 20, len(oracle(tile)) * 8 * mib)
    checks = len(ALL) * (3 + len(CASES) * (ROUNDS + 3))
    warm = len(oracle(fixture("crlf")[:65536])) + len(oracle(b"".join(edges())))
    verified = len(ALL) * (warm + sum(out for _, out in sizes.values()) * (ROUNDS + 3))
    return sizes, checks, verified


def valid(v):
    return type(v) in (float, int) and isfinite(v) and v >= 0


def check_engine(engine, schedule, version):
    sizes, checks, verified = expected()
    if engine["version"] != version or (engine["checks"], engine["verified"]) != (checks, verified):
        raise ValueError("Conversion checks or runtime changed")
    if set(engine["startup"]) != set(ALL) or not all(map(valid, engine["startup"].values())):
        raise ValueError("Incomplete first-use observations")
    memory = {label: 196608 for label in LABELS}
    memory.update({OLD: 327680, "JavaScript": 0})
    if engine["memory"] != memory or list(engine["cases"]) != list(schedule):
        raise ValueError("Conversion layout or workload order changed")
    for mode, row in engine["cases"].items():
        if (row["input"], row["output"]) != sizes[mode] or row["order"] != schedule[mode]:
            raise ValueError("Conversion order or size changed")
        if set(row["samples"]) != set(ALL):
            raise ValueError("Missing converter")
        for series in row["samples"].values():
            if len(series) != ROUNDS or not all(valid(v) and v > 0 for v in series):
                raise ValueError("Invalid elapsed time")


def check_modules(modules, rebuilt):
    native = read("normalize-v8.json")
    sdk_code = read("sdk-v8.json")
    old_code = read(f"history/{OLD}/sdk-v8.json")
    if any(native[k] != record[k] for k in ("node", "v8", "machine") for record in (sdk_code, old_code)):
        raise ValueError("Inconsistent V8 diagnostics")
    sdk = read("footprint.json")["current"]["modules"]
    prior = read(f"history/{OLD}/footprint.json")["current"]["modules"]
    if set(modules) != set(LABELS) or modules["C"] != modules["C++"]:
        raise ValueError("Missing module or changed Clang control")
    if set(native["modules"]) != set(LABELS) or native["source"] != identity(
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
        if name not in LABELS[:3]:
            continue
        if row["simd"] is not (name == "Kern SIMD"):
            raise ValueError("Unexpected Kern SIMD variant")
        file = "normalize-chunks" + ("-vector" if row["simd"] else "") + ".wasm"
        record = (prior if name == OLD else sdk)[file]
        code = (old_code if name == OLD else sdk_code)["runs"]["current"][file]
        if any(codes[k] != code[k] for k in code if k != "instruction_bytes") or any(
                record[k] != value for k, value in expected_binary.items()):
            raise ValueError("Converter differs from SDK")


def validate(runs, rebuilt=False):
    if len(runs) != 2:
        raise ValueError("Expected both conversion schedules")
    check_modules(runs[0]["modules"], rebuilt)
    prior = read("records-normal.json")
    # Only the record drivers assemble WAT. Both studies disassemble Wasm.
    versions = prior["versions"].copy()
    versions.pop("wat2wasm")
    sources = fingerprints()
    for i, run in enumerate(runs):
        if run["sources"] != sources or run["modules"] != runs[0]["modules"]:
            raise ValueError("Changed source or unmatched modules")
        if run["versions"] != versions or run["reverse"] is not bool(i):
            raise ValueError("Changed toolchain or direction")
        host = run["conditions"]
        if (host["samples"] < 2 or len(run["affinity"]) != 1 or not host["observer"]
                or set(host["observer"]).intersection(run["affinity"]) or host["acceptance"] != "NOT_RUN"):
            raise ValueError("Missing independent host observation")
        if tuple(run["engines"]) != (ENGINES[::-1] if i else ENGINES):
            raise ValueError("Unexpected conversion engine order")
        schedule = order(i)
        for name, engine in run["engines"].items():
            check_engine(engine, schedule, prior["engines"][name]["literal"]["version"])


def compare(times):
    # Exclude both other Kern builds. Compare at the precision printed in the table.
    current, best = round(times[0], 3), round(min(times[3:]), 3)
    return "lower" if current < best else "higher" if current > best else "tied"


def tables(table, runtimes, rebuilt=False):
    runs = [read(f"normalize-{name}.json") for name in ("forward", "reverse")]
    validate(runs, rebuilt)
    yield "## Streaming line endings"
    yield ("Milliseconds from a compiled module to the last owned output. Each cell is a median of "
           "22 complete conversions. The previous version is `4118124`. "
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
