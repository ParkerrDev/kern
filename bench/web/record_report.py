"""Check the complete record study before generating its tables."""
import json
from math import isfinite
from statistics import median

from build import SRC
from counter_memory import identity
from records import BASE, ENGINES, HERE, MODES, NAMES, ROUNDS, ROWS, VARIABLE, sources

ORDER = ("normal", "reversed")
TITLES = dict(literal="64 bytes known at compile time", dynamic="64 bytes passed at runtime",
              mixed="All lengths from 0 through 127")
CALLERS = ("js", "wasm")


def read(name):
    return json.loads((SRC / name).read_text())


def labels(mode):
    return (*NAMES, BASE) if mode == "literal" else tuple(n+" variable" for n in NAMES)


def schedule(mode, reverse, *, names=None, rounds=ROUNDS):
    # Independent replay of the JS xorshift32 draws, including input creation
    # and the three warmups. Each pass uses a fresh runtime for every mode.
    seed = 0x257b19cf

    def draw():
        nonlocal seed
        seed ^= (seed << 13) & 0xffffffff
        seed ^= seed >> 17
        seed ^= (seed << 5) & 0xffffffff
        return seed

    for i in range(262144):
        if i % 11:
            draw()
    if names is None:
        names = labels(mode)
    if reverse:
        names = names[::-1]
    block = [n + "/" + caller for n in names for caller in CALLERS]
    salts, orders = [], []
    for i in range(-3, rounds):
        salt = draw() & 255
        order = block.copy()
        for j in range(len(order)-1, 0, -1):
            k = draw() % (j+1)
            order[j], order[k] = order[k], order[j]
        if i >= 0:
            salts.append(salt)
            orders.append(order)
    return salts, orders


def timings(row):
    if len(row) != ROUNDS or any(not isfinite(v) or v <= 0 for v in row):
        raise ValueError("Missing or invalid record time")


def validate_trial(trial, mode, version, expected):
    names = labels(mode)
    calls = len(names) * len(CALLERS) * ROWS
    replies = 12 * 2 * 4096 if mode == "literal" else 0
    if (trial["version"], trial["rounds"], trial["rows"], trial["checks"]) != (
            version, ROUNDS, ROWS, (ROUNDS+3)*(calls+replies)):
        raise ValueError("Record engine, rows or check count changed")
    if list(trial["results"]) != [mode] or set(trial["stream"]) != {"Kern", BASE}:
        raise ValueError("Unexpected record workloads")
    for values in trial["stream"].values():
        if mode == "literal":
            timings(values)
        elif values:
            raise ValueError("Unexpected stream measurements")
    sample = trial["results"][mode]
    if (sample["salts"], sample["order"]) != expected:
        raise ValueError("Record keys or timing order changed")
    if set(sample["samples"]) != set(expected[1][0]):
        raise ValueError("Missing record caller")
    for values in sample["samples"].values():
        timings(values)


def validate_modules(modules, rebuilt):
    if set(modules) != set(labels("literal")+labels("dynamic")):
        raise ValueError("Missing record module")
    if modules["C"] != modules["C++"] or modules["C variable"] != modules["C++ variable"]:
        raise ValueError("Expected byte-identical C and C++")
    known = {**read("count.json")["drivers"], **read("count-matched.json")["drivers"]}
    paths = {label: HERE / f"{label}.wasm" for label in labels("literal")}
    for label, source in zip(labels("dynamic"), VARIABLE, strict=True):
        paths[label] = HERE.parent / "count" / f"{source}.driver.input.wasm"
        item = {k: known[source][k] for k in ("bytes", "sha256")}
        if modules[label]["original"] != item:
            raise ValueError("The variable-width binary changed")
    for name, item in modules.items():
        if item["caller"] != (3 if name == BASE else 2):
            raise ValueError("Unexpected batch function index")
        if rebuilt:
            for field, path in (("original", paths[name]), ("driver", HERE / f"{name}.driver.wasm")):
                if identity(path.read_bytes()) != item[field]:
                    raise ValueError(f"Changed record binary {path}")


def validate_native(modules, version):
    data = read("records-v8.json")
    if data["source"] != identity((SRC / "records_native.py").read_bytes()) or data["node"] != version:
        raise ValueError("Unexpected V8 diagnostic runtime or script")
    if set(data["callers"]) != set(modules):
        raise ValueError("Incomplete record disassembly")
    for name, row in data["callers"].items():
        if any(row[k] != modules[name][k] for k in ("caller", "driver")) or row["instruction_bytes"] <= 0:
            raise ValueError(f"Unexpected record caller for {name}")


def validate(runs, rebuilt):
    if len(runs) != 2:
        raise ValueError("Expected both record runs")
    pilot = read("records-first.json")
    prior = read("count.json")
    validate_modules(pilot["modules"], rebuilt)
    validate_native(pilot["modules"], prior["engines"]["node"]["version"])
    fingerprints = sources()
    for reverse, data in enumerate(runs):
        if data["sources"] != fingerprints or data["modules"] != pilot["modules"]:
            raise ValueError("Changed record harness or drivers")
        if data["versions"] != prior["versions"] or data["reverse"] is not bool(reverse):
            raise ValueError("Changed record toolchain or run direction")
        host = data["conditions"]
        if data["affinity"] != host["affinity"] or len(data["affinity"]) != 1 or host["samples"] < 2:
            raise ValueError("Invalid record host observation")
        if set(data["engines"]) != set(ENGINES):
            raise ValueError("Missing record engine")
        for mode in MODES:
            expected = schedule(mode, reverse)
            for engine, trials in data["engines"].items():
                if tuple(trials) != (MODES[::-1] if reverse else MODES):
                    raise ValueError("Record workload order changed")
                validate_trial(trials[mode], mode, prior["engines"][engine]["version"], expected)


def tables(table, runtimes, rebuilt=False):
    runs = [read(f"records-{key}.json") for key in ORDER]
    validate(runs, rebuilt)
    rows = []
    for engine, title in runtimes.items():
        trials = [d["engines"][engine]["literal"]["stream"] for d in runs]
        row = [title]
        for name in (BASE, "Kern"):
            row.extend(f"{median(t[name]):.3f}" for t in trials)
        rows.append(row)
    yield "## Counting fixed records in a full Kern program"
    yield ("Milliseconds for 12 fresh transactions, each processing 4,096 records of 64 bytes. "
           "The columns keep both runs separate. [Protocol and results](#record-study).")
    yield table(["Engine", f"{BASE} first", f"{BASE} second", "Kern first", "Kern second"], rows)
    yield "## Calling a counter from JavaScript or Wasm"
    yield ("Milliseconds per 1,048,576 answers. Each cell is the median of the 30 retained blocks. "
           "JS makes one host call per answer. Wasm makes one host call per block.")
    for mode in MODES:
        yield "### " + TITLES[mode]
        rows = []
        for engine, title in runtimes.items():
            samples = [d["engines"][engine][mode]["results"][mode]["samples"] for d in runs]
            for caller in CALLERS:
                row = [title, "JS" if caller == "js" else "Wasm"]
                for name in labels(mode):
                    key = name + "/" + caller
                    row.append(f"{median(samples[0][key]+samples[1][key]):.3f}")
                rows.append(row)
        yield table(["Engine", "Caller", *NAMES, *([BASE] if mode == "literal" else [])], rows)
