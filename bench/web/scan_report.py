"""Replay the Slop source-loop comparison and check the published tables."""
import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from build import SRC
import scan_probes as p
import scan_sums as sums
import scan_tiny as tiny
import scan_build as first
import scan_compare as final

HISTORY = final.HISTORY
STUDIES = {
    "loops":(p.NAMES, p.MODES, p.sources, p.HERE),
    "sums":(sums.NAMES, p.MODES, sums.sources, sums.HERE),
    "tiny":(tiny.NAMES, tiny.MODES, tiny.sources, tiny.HERE),
    "initial":(first.NAMES, first.MODES, first.sources, p.HERE / "compiled"),
    "final":(first.NAMES, first.MODES, final.sources, final.HERE),
    "repeat":(first.NAMES, first.MODES, final.sources, final.HERE),
}
SHORT = ("loops", "sums", "tiny")
PEERS = ("C", "C++", "Rust", "AssemblyScript", "Zig")
COLUMNS = ("Slop", "Prior", *PEERS, "Copy")
LABELS = dict(node="Node", chromium="Chromium", firefox="Firefox", webkit="WebKit")
CASES = dict(aligned="64", mixed="0 to 127", middle="128 to 255", tiny="0 to 15", wide="384 to 511")


def read(path):
    return json.loads(path.read_text())


def schedule(names, rounds):
    seed = 0x5adea7d3

    def draw():
        nonlocal seed
        seed ^= (seed << 13) & 0xffffffff
        seed ^= seed >> 17
        seed ^= (seed << 5) & 0xffffffff
        return seed

    salts, orders = [], []
    for i in range(-3, rounds):
        block, salt = list(names), draw() & 255
        for j in range(len(names)-1, 0, -1):
            other = draw() % (j+1)
            block[j], block[other] = block[other], block[j]
        if i >= 0:
            salts.append(salt)
            orders.append(block)
    return salts, orders


def validate(tag, data, versions):
    names, modes, sources, _ = STUDIES[tag]
    rounds = p.ROUNDS if tag in SHORT else first.ROUNDS
    check_run(data, versions, names, modes, sources, rounds, tag in SHORT)


def check_run(data, versions, names, modes, sources, rounds, probe):
    if (data["sources"] != sources() or data["modes"] != {k:list(v) for k,v in modes.items()}
            or data["rounds"] != rounds or list(data["modules"]) != list(names)):
        raise ValueError("Row sources, modules or workloads changed")
    control = "Prior" if probe else "Slop"
    modules = data["modules"]
    if modules[control] != modules["Copy"] or (not probe and modules["C"] != modules["C++"]):
        raise ValueError("Changed duplicate control")
    if list(data["engines"]) != list(p.SIDES):
        raise ValueError("Missing schedule")
    host = data["conditions"]
    if (len(data["affinity"]) != 1 or host["samples"] < 2 or host["acceptance"] != "NOT_RUN"
            or not isinstance(host["risks"], list) or not isinstance(host["gaps"], list)):
        raise ValueError("Missing host observations")
    for i, side in enumerate(p.SIDES):
        tests = data["engines"][side]
        labels = list(names[::-1] if i else names)
        expected = schedule(labels, rounds)
        if list(tests) != list(p.ENGINES[::-1] if i else p.ENGINES):
            raise ValueError("Changed engine order")
        for engine, trial in tests.items():
            if not trial["version"] or versions.setdefault(engine, trial["version"]) != trial["version"]:
                raise ValueError("Changed engine")
            if (trial["creation"] != labels or trial["rows"] != p.ROWS
                    or list(trial["results"]) != list(modes)[::(-1 if i else 1)]
                    or trial["checks"] != (rounds+3)*p.ROWS*len(names)*len(modes)):
                raise ValueError("Changed creation, workload order or output coverage")
            for group in trial["results"].values():
                if (group["salts"], group["order"]) != expected or list(group["samples"]) != labels:
                    raise ValueError("Changed keys, build order or sample coverage")
                for values in group["samples"].values():
                    if len(values) != rounds or any(type(t) not in (int,float) or not isfinite(t) or t <= 0 for t in values):
                        raise ValueError("Incomplete or invalid scan times")


def builds(tag, info, data, versions, baseline=p.BASE, names=first.NAMES):
    if (info["baseline"] != baseline or info["modules"] != data["modules"] or info["sources"] != data["sources"]
            or info["versions"]["node"] != versions["node"] or set(info["native"]) != set(names)
            or set(info["original"]) != set(names) or info["original"]["Slop"] != info["original"]["Copy"]):
        raise ValueError(f"Changed {tag} build manifest")
    for name, spec in info["modules"].items():
        row = info["native"][name]
        if (row["driver"] != spec["driver"] or row["caller"] != spec["caller"]
                or row["instruction_bytes"] < 1 or any(row[k] < 0 for k in ("comparisons","masks","popcounts"))):
            raise ValueError(f"Unexpected native record for {name}")


def rebuild(tag):
    # Probe Copy is the baseline, compiled Copy is Slop. Keep the measured
    # files intact so a repeat still checks the same driver after reporting.
    original = p.HERE
    generate = dict(loops=p.probes, sums=sums.variants, tiny=tiny.variants)[tag]
    with TemporaryDirectory(dir=original) as scratch:
        try:
            p.HERE = Path(scratch)
            return generate()[1]
        finally:
            p.HERE = original


def collect(root=HISTORY, rebuilt=False):
    runs, manifests, versions, seen = {}, {}, {}, {}
    for tag, (_, _, _, directory) in STUDIES.items():
        data = runs[tag] = read(root / tag / "runs.json")
        validate(tag, data, versions)
        specs = data["modules"]
        if tag in SHORT:
            for n, spec in specs.items():
                if seen.setdefault(n, spec) != spec:
                    raise ValueError("Probe changed across experiments")
            if rebuilt and rebuild(tag) != specs:
                raise ValueError("Different rebuilt prototype")
        else:
            info = manifests[tag] = read(root / ("final" if tag == "repeat" else tag) / "builds.json")
            builds(tag, info, data, versions)
            if specs["Prior"] != seen["Prior"] or specs["Slop"] != seen["Each" if tag == "initial" else "Small"]:
                raise ValueError("Prototype differs from compiled loop")
            if rebuilt and read(directory / "builds.json") != info:
                raise ValueError("Changed binaries or diagnostic machine code")
    if runs["final"]["engines"] == runs["repeat"]["engines"]:
        raise ValueError("Missing independent repeat")
    a, b = manifests["initial"], manifests["final"]
    if (a["versions"], a["machine"]) != (b["versions"], b["machine"]):
        raise ValueError("Changed toolchain or host architecture")
    for name in ("Prior", *PEERS):
        if any(a[k][name] != b[k][name] for k in ("modules","original")):
            raise ValueError(f"Changed control {name}")
    return runs, manifests, versions


def line(cols):
    return "| " + " | ".join(map(str, cols)) + " |"


def table(cols, rows):
    return "\n".join([line(cols), line(["---"]*len(cols)), *map(line,rows)])


def timings(data, engine, mode, name, sides=p.SIDES):
    return [v for side in sides for v in data["engines"][side][engine]["results"][mode]["samples"][name]]


def rank(x, other):
    return "lead" if x < other else "loss" if x > other else "tie"


def compare(samples):
    med = {n:median(x) for n,x in samples.items()}
    best = min(PEERS, key=med.get)
    result = rank(med["Slop"], med[best])
    paired = [rank(x,y) for x,y in zip(samples["Slop"], samples[best], strict=True)]
    gap = max(abs(med["Slop"]-med["Copy"]), abs(med["C"]-med["C++"]))
    uncertain = abs(med["Slop"]-med[best]) <= gap
    return med, best, result, paired, gap, uncertain


def verdicts(data, engine, mode, columns=COLUMNS):
    def trial(sides):
        return {n:timings(data, engine, mode, n, sides) for n in columns}
    med, best, result, paired, gap, uncertain = compare(trial(p.SIDES))
    stable = all(compare(trial([side]))[2] == result for side in p.SIDES)
    prior = rank(med["Slop"], med["Prior"])
    return med, best, result, paired, gap, uncertain, stable, prior


def brief(results):
    return "/".join(str(results.count(k)) for k in ("lead", "tie", "loss"))


def comparisons(data, modes=first.MODES, labels=CASES, baseline="b700700", columns=COLUMNS):
    rows, details, peers, prior = [], [], [], []
    same, close = 0, 0
    for mode in modes:
        for engine in p.ENGINES:
            med, best, result, paired, gap, uncertain, stable, previous = verdicts(data,engine,mode,columns)
            peers.append(result)
            prior.append(previous)
            same += stable
            close += uncertain
            start = [labels[mode], LABELS[engine]]
            rows.append([*start, *(f"{med[n]:.3f}" for n in columns)])
            names = ", ".join(n for n in PEERS if med[n] == med[best])
            delta = 100*(med["Slop"]/med["Prior"]-1)
            change = "tie" if delta == 0 else f"{delta:+.1f}%"
            if 0 < abs(delta) < 0.05:
                change = "under 0.05% "+("lower" if delta < 0 else "higher")
            details.append([*start, change, names, result, "yes" if stable else "no", brief(paired),
                            f"{gap:.3f}", "yes" if uncertain else "no"])
    yield (f"Slop recorded **{brief(peers)}** against the lowest peer median and "
           f"**{brief(prior)}** against {baseline}, in faster/equal/slower order. "
           f"The peer result held in both schedules in {same} of {len(rows)} cases. "
           f"In {close} cases the difference was within the copy gap.")
    yield table(["Bytes","Engine",*columns],rows)
    yield table(["Bytes","Engine","vs prior","Fastest peer","Slop","Both orders",
                 "Paired","Copy gap","Within gap"],details)


def render(root=HISTORY, rebuilt=False):
    runs, builds, versions = collect(root, rebuilt)
    parts = ["## Timed results", ", ".join(f"{LABELS[k]} {versions[k]}" for k in p.ENGINES)+"."]
    for tag, title in (("final","Compiled short loads"), ("repeat","Repeat of the same binaries"),
                       ("initial","First build with a scalar fallback below 16 bytes")):
        parts += ["## "+title, *comparisons(runs[tag])]
    native = []
    for tag in ("initial", "final"):
        info = builds[tag]
        for n in (("Slop",) if tag=="initial" else COLUMNS):
            row = info["native"][n]
            native.append([tag, n, info["original"][n]["bytes"], row["driver"]["bytes"],
                           row["instruction_bytes"], row["comparisons"], row["masks"], row["popcounts"]])
    parts += ["## Node machine code",
              table(["Build","Name","Program","Driver","Loop","Compares","Masks","Population counts"],native)]
    for tag, title in zip(SHORT, ("Vector loops", "Group exits", "Tiny fields"), strict=True):
        data = runs[tag]
        names = list(data["modules"])
        rows = []
        for mode in data["modes"]:
            for engine in p.ENGINES:
                rows.append([CASES[mode], LABELS[engine],
                             *(f"{median(timings(data, engine, mode, n)):.3f}" for n in names)])
        parts += ["## "+title, table(["Bytes","Engine",*names],rows)]
    rows = []
    for tag, data in runs.items():
        checks = sum(t["checks"] for engines in data["engines"].values() for t in engines.values())
        host = data["conditions"]
        rows.append([f"[{tag}](history/row-scans/{tag}/runs.json)",data["affinity"][0],
                     f"{checks:,}",host["samples"], ", ".join(host["risks"]) or "none recorded"])
    parts += ["## Samples and local conditions",table(["Study","CPU","Checks","Host samples","Flags"],rows)]
    return "\n\n".join(parts)


def published():
    text = (SRC / "scan-rows.md").read_text().split("<!-- scan results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed source loop results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt", action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
