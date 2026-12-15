"""Validate both schedules, caller outputs, controls and published Slop field tables."""
import argparse
from collections import Counter
from functools import cache
import json
from math import isfinite
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from build import SRC
from counter_memory import identity
from field_runs import ORDERS
import field_runs
import fields
from record_report import CALLERS, schedule
from records import ENGINES, ROWS
import short_counts
import short_tail
import short_groups

STUDIES = (
    (short_counts, short_counts.VARIANTS, field_runs.PROBES, field_runs.sources),
    (short_tail, short_tail.NAMES, short_tail.MODES, short_tail.sources),
    (short_groups, short_groups.NAMES, short_tail.MODES, short_groups.sources),
    (fields, fields.NAMES, short_tail.MODES+fields.LONG, fields.sources))
HISTORY = SRC / "history"
WORK = dict(dynamic="64 bytes", mixed="0 to 127 bytes", middle="128 to 255 bytes")
PEERS = ("C", "C++", "AssemblyScript", "Rust", "Zig")
LABELS = dict(node="Node", chromium="Chromium", firefox="Firefox", webkit="WebKit")
ORDER = ("Slop", "Prior", *PEERS, "Copy")


def read(path):
    return json.loads(path.read_text())


def check_times(sample, labels, rounds):
    if set(sample) != set(labels):
        raise ValueError("Missing caller or driver")
    for values in sample.values():
        if len(values) != rounds or any(type(x) not in (int, float) or not isfinite(x) or x <= 0 for x in values):
            raise ValueError("Invalid or incomplete timing block")


@cache
def draws(names, rounds, reverse):
    return schedule("dynamic", reverse, names=names, rounds=rounds)


def check_short(data, names, mode, rounds, reverse):
    labels = tuple(n+" variable" for n in names)
    expected = list(labels[::-1] if reverse else labels)
    checks = (rounds+3)*len(labels)*len(CALLERS)*ROWS
    if (data["creation"], data["rounds"], data["rows"], data["checks"]) != (expected, rounds, ROWS, checks):
        raise ValueError("Changed record order, calls or validation count")
    if list(data["results"]) != [mode]:
        raise ValueError("Unexpected length set")
    row = data["results"][mode]
    if (row["salts"], row["order"]) != draws(labels, rounds, reverse):
        raise ValueError("Changed row order or keys")
    check_times(row["samples"], row["order"][0], rounds)


@cache
def long_order(mode):
    # Replay count.js, including every random input byte and warmup.
    vary = mode == "rotating"
    seed = 0x5ec1b9d3 if vary else 0x41424344

    def draw():
        nonlocal seed
        seed ^= (seed << 13) & 0xffffffff
        seed ^= seed >> 17
        seed ^= (seed << 5) & 0xffffffff
        return seed

    passes = ({"64":524288, "1021":131072, "65536":4096, "524309":512} if vary
              else {"4093":65536, "1048576":256})
    setup = dict(pointer=65536 if vary else 65539, mask=15 if vary else 0, startSeed=seed, passes=passes)
    for i in range(1 << 20):
        if i % 79 != 78:
            draw()
    order = {}
    for size in passes:
        order[size] = []
        for r in range(-3, fields.ROUNDS):
            indices = list(range(len(fields.NAMES)))
            for j in range(len(indices)-1, 0, -1):
                k = draw() % (j+1)
                indices[j], indices[k] = indices[k], indices[j]
            draw()
            if r >= 0:
                order[size].append(indices)
    return setup, order


def check_long(data, mode, reverse):
    names = fields.NAMES[::-1] if reverse else fields.NAMES
    setup, order = long_order(mode)
    expected = {k:[[names[i] for i in row] for row in rows] for k, rows in order.items()}
    allocation = dict(layout="common", construction=list(names), occupied=0, memories=1)
    if data["order"] != expected or data["allocation"] != allocation:
        raise ValueError("Changed input memory, construction or order")
    validation = len(names)*(1186 if setup["mask"] else 802)
    checks = validation + (fields.ROUNDS+3)*len(names)*sum(setup["passes"].values())
    if (data["validationChecks"], data["checks"], data["rounds"]) != (validation, checks, fields.ROUNDS):
        raise ValueError("Changed count checks")
    if any(data[k] != v for k, v in setup.items()) or set(data["samples"]) != set(order):
        raise ValueError("Changed scan parameters")
    for sample in data["samples"].values():
        check_times(sample, names, fields.ROUNDS)


def validate(data, names, mode, rounds, versions, script):
    host = data["conditions"]
    if (host["samples"] < 2 or len(data["affinity"]) != 1 or host["acceptance"] != "NOT_RUN"
            or not isinstance(host["risks"], list) or not isinstance(host["gaps"], list)):
        raise ValueError("Missing host observations")
    if list(data["modules"]) != list(names) or list(data["engines"]) != list(ORDERS):
        raise ValueError("Changed module coverage or schedule")
    if mode in WORK and data["script"] != script:
        raise ValueError("Changed measurement script")
    for side, trials in data["engines"].items():
        if set(trials) != set(ENGINES):
            raise ValueError("Incomplete runtime coverage")
        for engine, trial in trials.items():
            if not trial["version"] or versions.setdefault(engine, trial["version"]) != trial["version"]:
                raise ValueError("Engine version mismatch")
            if mode in WORK:
                check_short(trial, names, mode, rounds, side == "reversed")
            else:
                check_long(trial, mode, side == "reversed")


def subset(row):
    return {k:row[k] for k in ("bytes", "sha256")}


def check_sdk(previous, current):
    # The older counter, file and record studies refer to the original
    # SIMD pair. Check them against the last identical archived SDK.
    manifest = read(HISTORY / "fields/manifest.json")
    for tag, rows in (("previous", previous), ("current", current)):
        if {f:subset(rows[f]) for f in fields.SDK} != manifest[tag]:
            raise ValueError("Unmatched Slop field counter in the SDK")


def validate_manifest(manifest, modules, versions):
    if (manifest["modules"] != modules or manifest["sources"] != fields.sources()
            or manifest["target"] != fields.TARGET or manifest["versions"]["node"] != versions["node"]):
        raise ValueError("Unexpected counter manifest")
    known = read(short_counts.PRIOR)
    for tool, version in known["versions"].items():
        if manifest["versions"][tool] != version:
            raise ValueError(f"Changed peer compiler {tool}")
    if set(manifest["native"]) != set(fields.NAMES):
        raise ValueError("Incomplete batch disassembly")
    for name, spec in modules.items():
        key = ("Kern" if name == "Prior" else name)+" variable"
        if name not in ("Slop", "Copy") and spec != known["modules"][key]:
            raise ValueError(f"Changed control {name}")
        diag = manifest["native"][name]
        if (diag["driver"] != spec["driver"] or diag["caller"] != spec["caller"]
                or diag["instruction_bytes"] < 1
                or any(diag[k] < 0 for k in ("comparisons", "masks", "popcounts"))):
            raise ValueError("Unexpected machine code record")
    if modules["Slop"] != modules["Copy"] or modules["C"] != modules["C++"]:
        raise ValueError("Changed duplicate control")


def verify_rebuild(manifest):
    from count import DIR
    from counter_memory import verify_pair
    from records import HERE, NAMES, VARIABLE

    if manifest != read(fields.HERE / "manifest.json"):
        raise ValueError("Rebuilt fields or machine code differ")
    if fields.sdk(short_counts.PREVIOUS) != manifest["previous"]:
        raise ValueError("Wrong prior SDK")
    if fields.sdk(Path("docs/downloads/slop-web.zip")) != manifest["current"]:
        raise ValueError("Wrong current SDK")
    labels = dict(zip(("Slop", *NAMES[1:]), VARIABLE, strict=True))
    labels.update(Prior="Prior", Copy=labels["Slop"])
    for name, label in labels.items():
        spec = manifest["modules"][name]
        private = DIR / (label+".driver.wasm")
        common = private.with_suffix(".input.wasm")
        if subset(verify_pair(private.read_bytes(), common.read_bytes())) != spec["original"]:
            raise ValueError(f"Changed resident scan for {name}")
        if identity((HERE / (name+" variable.driver.wasm")).read_bytes()) != spec["driver"]:
            raise ValueError(f"Changed field driver for {name}")
    if identity((DIR / "Kern SIMD.wasm").read_bytes()) != manifest["current"][fields.SDK[0]]:
        raise ValueError("Wrong rebuilt SDK counter")


def collect(root, rebuilt=False):
    studies, versions, seen = {}, {}, {}
    with TemporaryDirectory() as tmp:
        script = identity(field_runs.script(Path(tmp)).read_bytes())
    for study, names, modes, sources in STUDIES:
        dirname = study.HERE.name
        folder = root / dirname
        records = studies[dirname] = {mode:read(folder / (mode+".json")) for mode in modes}
        specs = records[modes[0]]["modules"]
        if specs["Prior"]["driver"] != read(short_counts.PRIOR)["modules"]["Kern variable"]["driver"]:
            raise ValueError("Changed baseline")
        if study == fields:
            validate_manifest(read(folder / "manifest.json"), specs, versions)
            if specs["Slop"]["driver"] != seen[fields.TARGET]["driver"]:
                raise ValueError("Compiled code differs from selected variant")
            if rebuilt:
                verify_rebuild(read(folder / "manifest.json"))
        else:
            if specs["Prior"] != specs["Copy"]:
                raise ValueError("Changed probe control")
            if rebuilt and study.modules()[1] != specs:
                raise ValueError("Rebuilt probe bytes differ")
            for n, spec in specs.items():
                if seen.setdefault(n, spec) != spec:
                    raise ValueError(f"Probe changed across trials for {n}")
        for mode, data in records.items():
            if data["modules"] != specs or data["sources"] != sources():
                raise ValueError("Different builds within study")
            rounds = fields.ROUNDS if study == fields else field_runs.ROUNDS
            validate(data, names, mode, rounds, versions, script)
    return studies, versions


def table(head, rows):
    def line(cols):
        return "| " + " | ".join(map(str, cols)) + " |"
    return "\n".join([line(head), line(["---"] * len(head)), *map(line, rows)])


def values(data, engine, mode, kind, name, orders=ORDERS):
    result = []
    for side in orders:
        trial = data["engines"][side][engine]
        if mode in WORK:
            result.extend(trial["results"][mode]["samples"][name+" variable/"+kind])
        else:
            result.extend(trial["samples"][kind][name])
    return result


def standing(left, right):
    return "lead" if left < right else "loss" if left > right else "tie"


def compare(row, peer):
    return standing(row["Slop"], min(row[v] for v in peer))


def outcome(data, engine, mode, kind):
    samples = {n:values(data, engine, mode, kind, n) for n in ORDER}
    med = {n:median(v) for n, v in samples.items()}
    verdict = compare(med, PEERS)
    prior = compare(med, ["Prior"])
    stable = True
    for side in ORDERS:
        block = {n:median(values(data, engine, mode, kind, n, [side])) for n in ORDER}
        if compare(block, PEERS) != verdict:
            stable = False
    peer = min(PEERS, key=med.get)
    pair = Counter(standing(a, b) for a, b in zip(samples["Slop"], samples[peer], strict=True))
    gap = max(abs(med[a]-med[b]) for a, b in (("Slop","Copy"), ("C","C++")))
    lead = abs(med["Slop"]-med[peer])
    return med, verdict, prior, stable, peer, pair, gap, lead


def summarize(verdicts):
    def label(word, plural):
        n = verdicts[word]
        return f"{n} {word if n == 1 else plural}"

    return f"{label('lead', 'leads')}, {label('tie', 'ties')} and {label('loss', 'losses')}"


def comparisons(group, modes):
    rows, details = [], []
    peers, old = Counter(), Counter()
    same, uncertain = 0, 0
    for mode in modes:
        data = group[mode]
        kinds = CALLERS if mode in WORK else data["engines"]["normal"]["node"]["passes"]
        for kind in kinds:
            if mode in WORK:
                title = WORK[mode]+" "+("JS" if kind=="js" else "Wasm")
            else:
                title = f"{int(kind):,} bytes {mode}"
            for engine in ENGINES:
                key = [title, LABELS[engine]]
                med, result, before, stable, peer, pair, gap, lead = outcome(data, engine, mode, kind)
                peers[result] += 1
                old[before] += 1
                same += stable
                uncertain += lead <= gap
                rows.append([*key, *(f"{med[n]:.3f}" for n in ORDER)])
                names = ", ".join(n for n in PEERS if med[n] == med[peer])
                counts = "/".join(str(pair[k]) for k in ("lead", "tie", "loss"))
                delta = (med["Slop"]/med["Prior"]-1)*100
                change = "tie" if delta == 0 else f"{delta:+.1f}%"
                if 0 < abs(delta) < 0.05:
                    change = "under 0.05% " + ("lower" if delta < 0 else "higher")
                details.append([*key, change, names, result, "yes" if stable else "no",
                                counts, f"{gap:.3f}", "yes" if lead <= gap else "no"])
    count = len(rows)
    yield (f"Against the lowest peer median, Slop recorded **{summarize(peers)}**. "
           f"The ranking held in both orders for {same} of {count} cases. In {uncertain} cases "
           "the gap was no larger than the difference between identical builds. "
           f"Against 5c3fc81, Slop recorded {summarize(old)}.")
    yield table(["Input", "Engine", *ORDER], rows)
    yield table(["Input", "Engine", "vs prior", "Lowest peer", "Slop", "Both orders", "Paired", "Copy gap", "Within gap"], details)


def tables(root=HISTORY, rebuilt=False):
    studies, versions = collect(root, rebuilt)
    yield "## Recorded engines"
    yield ", ".join(f"{LABELS[k]} {versions[k]}" for k in ENGINES)+"."
    group = studies["fields"]
    yield "## Calls on short fields"
    yield from comparisons(group, short_tail.MODES)
    yield "## Resident scans"
    passes = []
    for mode in fields.LONG:
        for size, count in group[mode]["engines"]["normal"]["node"]["passes"].items():
            passes.append((mode, f"{int(size):,}", f"{count:,}"))
    yield table(["Alignment", "Bytes", "Calls per block"], passes)
    yield from comparisons(group, fields.LONG)
    yield "## Optimized batch loop in Node"
    manifest = read(root / "fields/manifest.json")
    yield table(["Build", "Driver bytes", "Loop bytes", "Byte compares", "Masks", "Population counts"],
                [[n, diag["driver"]["bytes"], diag["instruction_bytes"], diag["comparisons"],
                  diag["masks"], diag["popcounts"]] for n, diag in manifest["native"].items()])
    for study, names, modes, _ in STUDIES[:-1]:
        records = studies[study.HERE.name]
        yield "## "+{"short-counts":"Wrappers and loops", "short-tail":"Short loop and threshold",
                     "short-groups":"Handling the first 128 bytes"}[study.HERE.name]
        rows = []
        for mode, data in records.items():
            for caller in CALLERS:
                for engine in ENGINES:
                    rows.append([WORK[mode], caller, LABELS[engine],
                                 *(f"{median(values(data, engine, mode, caller, n)):.3f}" for n in names)])
        yield table(["Input", "Caller", "Engine", *names], rows)
    yield "## Local conditions and raw samples"
    rows = []
    for dirname, group in studies.items():
        for mode, data in group.items():
            c = data["conditions"]
            checks = sum(block["checks"] for side in data["engines"].values() for block in side.values())
            path = f"history/{dirname}/{mode}.json"
            rows.append([f"[{dirname} {mode}]({path})", data["affinity"][0], f"{checks:,}",
                         c["samples"], ", ".join(c["risks"]) or "none recorded"])
    yield table(["Result", "CPU", "Checked outputs", "Host samples", "Observation flags"], rows)


def render(root=HISTORY, rebuilt=False):
    return "\n\n".join(tables(root, rebuilt))


def published():
    doc = (SRC / "fields.md").read_text()
    expected = doc.split("<!-- measured fields -->\n\n", 1)[1]
    if render()+"\n" != expected:
        raise ValueError("Changed field tables")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt", action="store_true")
    args = cli.parse_args()
    print(render(args.input, args.rebuilt))
