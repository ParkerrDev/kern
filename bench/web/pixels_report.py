"""Keep both frame timing windows, including identical-code controls."""
import re
from math import isfinite
from statistics import median

import columns_probe as probe
from counter_memory import identity
from events_report import check_runs, check_sdk, paired, schedule
from normalize_report import check_host, read
from pixels import BASE, HEIGHT, HERE, LABELS, LONG, NAMES, PASSES, PEERS, WIDTH, fingerprints
from pixels import CACHED, COLUMNS, CONTROL, CURRENT, DIRECT, NARROW, SHAPES, SMALL, WIDE_SHAPES


def validate(rebuilt):
    studies = {}
    for prefix, size in (("", PASSES), ("long-", LONG)):
        runs = [read(f"pixels-{prefix}{side}.json") for side in ("forward", "reverse")]
        files = fingerprints()
        # Both runs used the original direct loop and its original set of untimed probes.
        files["bench/web/pixels.py"] = "886bafb98cf6fb71e7e1609fa8ebfbc908fda15dc04f67734a30f226375ad6d9"
        files["bench/web/pixels.js"] = "8d0ce2c0c6207d77800d94fb3681c0be586214f529930f723c6b3e02cf26823c"
        if not prefix:
            # The short run preceded the addition of the --long option.
            files["bench/web/pixels.py"] = "dfa790c0996bace700b94b4ae0e9d814f0c5a3105a50af13ae15e82b2dc2540c"
        reference = studies.get(PASSES, runs)[0]
        modules = reference["modules"]
        check_runs(runs, LABELS, WIDTH*HEIGHT, reference, modules, files)
        for run in runs:
            for engine in run["engines"].values():
                if (engine["width"], engine["height"], engine["passes"]) != (WIDTH, HEIGHT, size):
                    raise ValueError("Unexpected frame geometry or timing window")
        studies[size] = runs
    check_code(modules, NAMES, HERE, rebuilt)
    check_sdk(modules["Kern scalar"], "ripples.wasm")
    return studies


def check_code(modules, names, directory, rebuilt):
    if tuple(modules) != names or modules["C"] != modules["C++"]:
        raise ValueError("Unexpected frame modules or unequal controls")
    for name, row in modules.items():
        if not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or any(
                type(row[k]) is not int or row[k] < 1 for k in ("bytes", "functions", "optimized", "no_inlining")):
            raise ValueError(f"Invalid frame build identity for {name}")
        if rebuilt and identity((directory / f"{name}.wasm").read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Rebuilt frame module differs for {name}")


def columns(table, runtimes, previous, rebuilt, narrow=False):
    rows, paired_rows, spreads = [], [], []
    risks = set()
    reference = None
    names = CACHED if narrow else CURRENT
    labels = [*names, CONTROL]
    prefix = f"history/{NARROW}/" if narrow else ""
    files = fingerprints(True, narrow=narrow)
    if narrow:
        # Before the width sweep the driver built just the 16 KiB column variant.
        files["bench/web/pixels.py"] = "e6e242facca1ea7e92a99240b722db9097c1e4500367dcd4cfed28e91d7e4eb0"
    for shape, (width, height) in (SHAPES if narrow else WIDE_SHAPES).items():
        runs = [read(f"{prefix}columns-{shape}-{side}.json") for side in ("forward", "reverse")]
        if reference is None:
            reference = runs[0]
        modules = reference["modules"]
        check_runs(runs, labels, width*height, reference, modules, files)
        for run in runs:
            risks.update(run["conditions"]["risks"])
            for engine in run["engines"].values():
                if (engine["width"], engine["height"], engine["passes"]) != (width, height, LONG):
                    raise ValueError(f"Incorrect column benchmark geometry for {shape}")
        for key, title in runtimes.items():
            samples = {name: [v for run in runs for v in run["engines"][key]["samples"][name]] for name in labels}
            ms = {name: median(values)/LONG for name, values in samples.items()}
            best = min(ms[name] for name in (*PEERS, "Direct AS"))
            result = "lower" if ms["Kern SIMD"] < best else "higher" if ms["Kern SIMD"] > best else "tied"
            label = [f"{width} × {height}", title]
            rows.append([*label, *(f"{ms[name]:.4f}" for name in labels), result])
            paired_rows.append([*label, *(paired(samples, "Kern SIMD", name) for name in labels[1:])])
            peers = [name for name in (*PEERS, "Direct AS") if ms[name] == best]
            spread = []
            for name in ("Kern SIMD", peers[0]):
                values = sorted(samples[name])
                spread.append(f"{median(values[:11])/LONG:.4f} to {median(values[11:])/LONG:.4f}")
            spreads.append([*label, ", ".join(peers), *spread])
    if modules[DIRECT] != previous["Kern SIMD"] or modules["Direct AS"] != previous["AssemblyScript"]:
        raise ValueError("Unmatched direct frame controls")
    check_code(modules, names, SMALL if narrow else COLUMNS, rebuilt)
    if not narrow:
        earlier = read(f"history/{NARROW}/columns-scene-forward.json")
        if modules[NARROW] != earlier["modules"]["Kern SIMD"]:
            raise ValueError("Unmatched 16 KiB column control")
        check_sdk(modules["Kern SIMD"], "ripples-simd.wasm")
    sizes = [[name, r["bytes"], r["functions"], r["optimized"], r["no_inlining"]]
             for name, r in modules.items()]
    engines = ", ".join(title+" "+reference["engines"][key]["version"] for key, title in runtimes.items())
    return [
        "## Earlier column limit" if narrow else "## Column reuse results",
        ("Kern SIMD and the hand-written loops used 16 KiB." if narrow else
         f"Kern SIMD and the hand-written loops use up to 128 KiB. {NARROW} retains the 16 KiB limit."),
        f"Median milliseconds per frame on {engines}. Lower is faster. Each cell uses 11 blocks of {LONG} "
        "frames in each of two orders, after three warmup blocks per order. The comparison uses unrounded "
        "medians. Direct AS and 56289ca keep the previous loops. The copy loads identical Kern bytes. "
        "C and C++ also share identical bytes.",
        table(["Size", "Engine", *labels, "Kern SIMD vs fastest peer"], rows),
        "### Paired column blocks",
        "Counts of blocks where Kern SIMD was faster, tied or slower in the same round.",
        table(["Size", "Engine", *labels[1:]], paired_rows),
        "### Variation across blocks",
        "The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. "
        "For tied medians the range uses the first listed peer. These ranges are descriptive.",
        table(["Size", "Engine", "Lowest peer median", "Kern SIMD (ms)", "Peer (ms)"], spreads),
        "### Column code sizes",
        "V8 instruction bytes cover the entire module, including Kern's scalar and map exports.",
        table(["Build", "Wasm bytes", "Functions", "V8 bytes", "No inlining"], sizes),
        f"Host flags include {', '.join(sorted(risks)) or 'none'}. These observations lack independent acceptance.",
    ]


def probe_table(table, runtimes, rebuilt):
    run = read("columns-probe.json")
    check_host(run, False, probe.ENGINES)
    expected = {str(p): identity(p.read_bytes()) for p in (probe.NARROW_WAT, probe.SRC / "pixels.js")}
    if run["sources"] != expected or list(run["modules"]) != list(probe.LIMITS):
        raise ValueError("Unexpected width probe inputs")
    if rebuilt and run["modules"] != {k: identity(v) for k, v in probe.build().items()}:
        raise ValueError("Changed width probe binaries")
    order = schedule(False, list(probe.LIMITS))[:probe.ROUNDS]
    checked = probe.COUNT * len(probe.LIMITS) * (probe.ROUNDS+3)
    rows = []
    for width in probe.WIDTHS:
        height = probe.COUNT // width
        row = [f"{width} × {height}"]
        for engine in runtimes:
            frames = run["engines"][engine]
            data = frames[str(width)]
            if (not data["version"] or data["version"] != frames["960"]["version"] or
                    data["order"] != order or data["verified"] != checked or
                    (data["width"], data["height"], data["count"]) != (width, height, probe.COUNT) or
                    data["passes"] != probe.PASSES or list(data["samples"]) != list(probe.LIMITS)):
                raise ValueError(f"Unexpected width probe data for {engine} at {width}")
            pair = []
            for values in data["samples"].values():
                if len(values) != probe.ROUNDS or not all(isfinite(t) and t > 0 for t in values):
                    raise ValueError("Invalid width probe samples")
                pair.append(f"{median(values)/probe.PASSES:.4f}")
            row.append(" / ".join(pair))
        rows.append(row)
    return [
        "## Choosing a column limit",
        f"Direct / reuse in milliseconds per frame. The probe changes only the width guard in {NARROW}. "
        f"Each median covers {probe.ROUNDS} blocks of {probe.PASSES} frames in one order after three warmups. "
        "Width and height vary together at fixed area. These samples guided the choice of limit and are "
        "excluded from the comparison with other languages.",
        table(["Size", *runtimes.values()], rows),
        f"Host flags include {', '.join(run['conditions']['risks']) or 'none'}.",
    ]


def tables(table, runtimes, rebuilt):
    studies = validate(rebuilt)
    reference = studies[PASSES][0]
    versions = ", ".join(title+" "+reference["engines"][key]["version"] for key, title in runtimes.items())
    flags = sorted({risk for runs in studies.values() for run in runs for risk in run["conditions"]["risks"]})
    rows, comparisons = [], []
    for passes, runs in studies.items():
        for key, title in runtimes.items():
            samples = {name: [t for run in runs for t in run["engines"][key]["samples"][name]] for name in LABELS}
            ms = {name: median(values) / passes for name, values in samples.items()}
            best = min(ms[name] for name in PEERS)
            result = "lower" if ms["Kern SIMD"] < best else "higher" if ms["Kern SIMD"] > best else "tied"
            rows.append([title, passes, *(f"{ms[name]:.3f}" for name in LABELS), result])
            comparisons.append([title, passes, *(paired(samples, "Kern SIMD", name)
                                                  for name in ("Kern scalar", BASE, *PEERS, "Kern copy"))])
    sizes = [[name, r["bytes"], r["functions"], r["optimized"], r["no_inlining"]]
             for name, r in reference["modules"].items()]
    return [
        *columns(table, runtimes, reference["modules"], rebuilt),
        *probe_table(table, runtimes, rebuilt),
        *columns(table, runtimes, reference["modules"], rebuilt, narrow=True),
        "## Packed pixel results",
        "This earlier comparison used the direct renderer from `56289ca`.",
        f"Median milliseconds per {WIDTH} × {HEIGHT} frame on {versions}. Lower is faster. "
        "Each window pools 11 blocks from each order after three warmups per order. The last column compares "
        "unrounded medians. The copy uses identical Kern bytes in a separate instance. C and C++ also match byte for byte.",
        table(["Engine", "Frames per block", *LABELS, "Kern SIMD vs fastest peer"], rows),
        "### Paired frame blocks",
        "Counts of blocks where Kern SIMD took less, equal or more time than each comparison in the same round. "
        "A tied time can reflect timer resolution.",
        table(["Engine", "Frames per block", "Kern scalar", BASE, *PEERS, "Kern copy"], comparisons),
        "### Frame code sizes",
        "V8 bytes cover every optimized function in the module. Kern exports main, map and render. "
        "Peer modules only expose the frame entry and memory.",
        table(["Build", "Wasm bytes", "Functions", "V8 bytes", "No inlining"], sizes),
        f"Host flags include {', '.join(flags) or 'none'}. These observations lack independent acceptance.",
    ]
