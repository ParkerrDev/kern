"""Keep both frame timing windows, including identical-code controls."""
import re
from math import isfinite
from statistics import median

import columns_probe as probe
import span_control
from counter_memory import identity
from events_report import check_runs, check_sdk, paired, schedule
from normalize_report import check_host, read
from pixels import BASE, HEIGHT, HERE, LABELS, LONG, NAMES, PASSES, PEERS, WIDTH, fingerprints
from pixels import CACHED, COLUMNS, CONTROL, CURRENT, DIRECT, NARROW, SHAPES, SMALL, WIDE_SHAPES
from pixels import PRIOR, REPEATED, SPANS, SPAN_PASSES
from pixels import CACHED_BASE, OLDER, PACKED, QUOTIENTS
from pixels import LANES, LANE_BASE, PAIRED, PRECEDING
from pixels import BATCHED, LOOPS, LOOP_BASE, SINGLES

# This version of the measurement script used the original archive name.
FOOTPRINT = "66871664902bb1fab1844e37cff6edada520ffd426493ee27055d06e6ac52fcd"

# These studies predate the second Rust entry in the timing harness.
SPAN_JS = "655dd1606d952acabc915e8f0dc90df884e981d531dd0313b85c9cdc7afa810d"
SPAN_DRIVER = "e0ff7ec167f5d96e606816a0ec5818b534ccbef508f07f70e2fe1b6b810e24aa"


def validate(rebuilt):
    studies = {}
    for prefix, size in (("", PASSES), ("long-", LONG)):
        runs = [read(f"pixels-{prefix}{side}.json") for side in ("forward", "reverse")]
        files = fingerprints()
        files["bench/web/footprint.py"] = FOOTPRINT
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


def columns(table, runtimes, previous, rebuilt, narrow=False, spans=False, quotients=False, lanes=False, loops=False):
    rows, paired_rows, spreads = [], [], []
    risks = set()
    reference = None
    prefix = f"history/{NARROW}/" if narrow else ""
    files = fingerprints(True, narrow=narrow, spans=spans, quotients=quotients, lanes=lanes, loops=loops)
    files["bench/web/footprint.py"] = FOOTPRINT
    if not (loops or lanes or quotients):
        files["bench/web/pixels.js"] = SPAN_JS
    if loops:
        names, stem, directory = BATCHED, "loops", LOOPS
        rivals = (*PEERS, *SINGLES, *PRECEDING, *OLDER)
    elif lanes:
        files["bench/web/pixels.py"] = "9ff4ff4622706cf90f7ec095a9c27fa6629c49248bda713495bf860ce6df9186"
        names, stem, directory = PAIRED, "lanes", LANES
        rivals = (*PEERS, *PRECEDING, *OLDER)
    elif quotients:
        names, stem, directory = PACKED, "quotients", QUOTIENTS
        rivals = (*PEERS, *OLDER)
        files["bench/web/pixels.py"] = "bd9a95d377a12560fad0a7393f2cf298849f52233ce52996cf82f8c617cda5fc"
    elif spans:
        names, stem, directory = REPEATED, "spans", SPANS
        rivals = (*PEERS, "Column AS")
        files["bench/web/pixels.py"] = SPAN_DRIVER
    else:
        names, stem, directory = (CACHED if narrow else CURRENT), "columns", (SMALL if narrow else COLUMNS)
        rivals = (*PEERS, "Direct AS")
        # Before the width sweep the driver built just the 16 KiB column variant.
        files["bench/web/pixels.py"] = (
            "e6e242facca1ea7e92a99240b722db9097c1e4500367dcd4cfed28e91d7e4eb0" if narrow else
            "da8b25a872d1982c46d512bace6ee14a4d1af0c326609555b6214deb576d2f74")
    labels = [*names, CONTROL]
    for shape, (width, height) in (SHAPES if narrow else WIDE_SHAPES).items():
        passes = SPAN_PASSES[shape] if loops or lanes or spans or quotients else LONG
        runs = [read(f"{prefix}{stem}-{shape}-{side}.json") for side in ("forward", "reverse")]
        if reference is None:
            reference = runs[0]
        modules = reference["modules"]
        check_runs(runs, labels, width*height, reference, modules, files)
        for run in runs:
            risks.update(run["conditions"]["risks"])
            for engine in run["engines"].values():
                if (engine["width"], engine["height"], engine["passes"]) != (width, height, passes):
                    raise ValueError(f"Incorrect column benchmark geometry for {shape}")
        for key, title in runtimes.items():
            samples = {name: [v for run in runs for v in run["engines"][key]["samples"][name]] for name in labels}
            ms = {name: median(values)/passes for name, values in samples.items()}
            best = min(ms[name] for name in rivals)
            result = "lower" if ms["Kern SIMD"] < best else "higher" if ms["Kern SIMD"] > best else "tied"
            label = [f"{width} × {height}", title]
            rows.append([*label, *(f"{ms[name]:.4f}" for name in labels), result])
            paired_rows.append([*label, *(paired(samples, "Kern SIMD", name) for name in labels[1:])])
            peers = [name for name in rivals if ms[name] == best]
            spread = []
            for name in ("Kern SIMD", peers[0]):
                values = sorted(samples[name])
                spread.append(f"{median(values[:11])/passes:.4f} to {median(values[11:])/passes:.4f}")
            spreads.append([*label, ", ".join(peers), *spread])
    check_code(modules, names, directory, rebuilt)
    if loops:
        prior = read("lanes-scene-forward.json")["modules"]
        if (modules[LOOP_BASE] != prior["Kern SIMD"] or
                any(modules["Lane " + key] != prior[key] for key in PEERS) or
                any(modules[key] != prior[key] for key in (*PRECEDING, *OLDER))):
            raise ValueError("Four-vector comparison lost a previous build")
        # The four-vector and canvas trials used 8ada99d.
        frozen = dict(bytes=2738, functions=3, optimized=9492, no_inlining=8556,
                      sha256="957a8d1d5e59dae4ada13e9bc45f8e29609e5776abac5c7c2f8a747bab948b3b")
        if modules["Kern SIMD"] != frozen:
            raise ValueError("Historical renderer changed")
    elif lanes:
        prior = read("quotients-scene-forward.json")["modules"]
        if (modules[LANE_BASE] != prior["Kern SIMD"] or
                any(modules["Quotient " + key] != prior[key] for key in PEERS) or
                any(modules[key] != prior[key] for key in OLDER)):
            raise ValueError("Paired lane comparison lost a previous build")
    elif quotients:
        prior = read("spans-scene-forward.json")["modules"]
        if modules[CACHED_BASE] != prior["Kern SIMD"] or any(
                modules["Span " + key] != prior[key] for key in PEERS):
            raise ValueError("Packed comparison lost an earlier implementation")
    elif spans:
        prior = read("columns-scene-forward.json")["modules"]
        if modules[PRIOR] != prior["Kern SIMD"] or modules["Column AS"] != prior["AssemblyScript"]:
            raise ValueError("Unmatched column controls")
    elif modules[DIRECT] != previous["Kern SIMD"] or modules["Direct AS"] != previous["AssemblyScript"]:
        raise ValueError("Unmatched direct frame controls")
    elif not narrow:
        earlier = read(f"history/{NARROW}/columns-scene-forward.json")
        if modules[NARROW] != earlier["modules"]["Kern SIMD"]:
            raise ValueError("Unmatched 16 KiB column control")
    sizes = [[name, r["bytes"], r["functions"], r["optimized"], r["no_inlining"]]
             for name, r in modules.items()]
    engines = ", ".join(title+" "+reference["engines"][key]["version"] for key, title in runtimes.items())
    if loops:
        title, label = "Four-vector results", "loop"
        introduction = (f"Kern SIMD and five peers process up to 16 pixels per step and reuse the final row. "
                        f"{LOOP_BASE} and the Lane entries process four pixels per step. The Quotient and Span "
                        "entries retain two earlier loops. All 20 peer builds compete for the lowest median.")
        block = f"{LONG} frames ({SPAN_PASSES['panorama']} at 48,000 × 8)"
    elif lanes:
        title, label = "Paired lane results", "lane"
        introduction = (f"Kern SIMD and five hand-written peers use paired halfwords and a byte table. "
                        f"{LANE_BASE} and the Quotient entries use the preceding algorithm. The Span entries "
                        "retain the still earlier loops. The fastest peer can come from any of the three sets.")
        block = f"{LONG} frames ({SPAN_PASSES['panorama']} at 48,000 × 8)"
    elif quotients:
        title, label = "Cached quotient results", "quotient"
        introduction = (f"Kern SIMD and five hand-written peers move the second division out of the "
                        f"cached loop. {CACHED_BASE} and the Span entries are the earlier six builds. "
                        "Both versions of every peer compete for the lowest median.")
        block = f"{LONG} frames ({SPAN_PASSES['panorama']} at 48,000 × 8)"
    elif spans:
        title, label = "Constant span results", "span"
        introduction = (f"Kern SIMD and all five peers fill the repeated suffix. {PRIOR} and Column AS "
                        "retain the earlier Kern and AssemblyScript loops.")
        block = f"{LONG} frames ({SPAN_PASSES['panorama']} at 48,000 × 8)"
    else:
        title, label = ("Earlier column limit" if narrow else "Column reuse results"), "column"
        budget = "16 KiB" if narrow else f"up to 128 KiB. {NARROW} retains the 16 KiB limit"
        introduction = (f"Kern SIMD and the hand-written loops used {budget}. Direct AS and {DIRECT} "
                        "keep the previous loops.")
        block = f"{LONG} frames"
    return [
        f"## {title}",
        introduction,
        f"Median milliseconds per frame on {engines}. Lower is faster. Each cell uses 11 blocks of {block} "
        "in each of two orders, after three warmup blocks per order. The comparison uses unrounded medians. "
        "The copy loads identical Kern bytes. C and C++ also share identical bytes.",
        table(["Size", "Engine", *labels, "Kern SIMD vs fastest peer"], rows),
        f"### Paired {label} blocks",
        "Counts of blocks where Kern SIMD was faster, tied or slower in the same round.",
        table(["Size", "Engine", *labels[1:]], paired_rows),
        f"### Variation across {label} blocks",
        "The ranges cover the middle half of each sample, using the medians of the lower and upper 11 blocks. "
        "For tied medians the range uses the first listed peer. These ranges are descriptive.",
        table(["Size", "Engine", "Lowest peer median", "Kern SIMD (ms)", "Peer (ms)"], spreads),
        f"### {label.title()} code sizes",
        "V8 instruction bytes cover the entire module, including Kern's scalar and map exports.",
        table(["Build", "Wasm bytes", "Functions", "V8 bytes", "No inlining"], sizes),
        f"Host flags include {', '.join(sorted(risks)) or 'none'}. These observations lack independent acceptance.",
    ]


def span_control_tables(table, runtimes):
    labels = [*REPEATED, CONTROL]
    baseline = read("spans-scene-forward.json")
    runs = [read(f"spans-control-{side}.json") for side in ("forward", "reverse")]
    files = span_control.sources()
    files["bench/web/footprint.py"] = FOOTPRINT
    files["bench/web/pixels.py"] = SPAN_DRIVER
    files["bench/web/pixels.js"] = SPAN_JS
    check_runs(runs, labels, WIDTH*HEIGHT, baseline, baseline["modules"], files)
    rows, counts = [], []
    for key, title in runtimes.items():
        for run in runs:
            engine = run["engines"][key]
            if (engine["width"], engine["height"], engine["passes"]) != (WIDTH, HEIGHT, span_control.PASSES):
                raise ValueError("Unexpected span control geometry or block length")
        samples = {name: [t for run in runs for t in run["engines"][key]["samples"][name]] for name in labels}
        ms = {name: median(values) / span_control.PASSES for name, values in samples.items()}
        rows.append([title, *(f"{ms[name]:.4f}" for name in labels)])
        counts.append([title, *(paired(samples, "Kern SIMD", name) for name in labels[1:])])
    risks = {flag for run in runs for flag in run["conditions"]["risks"]}
    return [
        "### Longer blocks without a repeated suffix",
        f"Milliseconds per 960 × 400 frame with {span_control.PASSES} frames per block. Both orders used "
        "the same modules and input schedule as the primary comparison. This follow-up checks the two "
        "observed regressions against the earlier Kern build. The primary results above retain their original samples.",
        table(["Engine", *labels], rows),
        "Blocks faster, tied or slower than each comparison module in the same round.",
        table(["Engine", *labels[1:]], counts),
        f"Host flags include {', '.join(sorted(risks)) or 'none'}.",
    ]


def probe_table(table, runtimes, rebuilt):
    run = read("columns-probe.json")
    check_host(run, False, probe.ENGINES)
    expected = {str(p): identity(p.read_bytes()) for p in (probe.NARROW_WAT, probe.SRC / "pixels.js")}
    expected["bench/web/pixels.js"] = dict(bytes=3895, sha256=SPAN_JS)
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
        *columns(table, runtimes, reference["modules"], rebuilt, loops=True),
        *columns(table, runtimes, reference["modules"], rebuilt, lanes=True),
        *columns(table, runtimes, reference["modules"], rebuilt, quotients=True),
        *columns(table, runtimes, reference["modules"], rebuilt, spans=True),
        *span_control_tables(table, runtimes),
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
