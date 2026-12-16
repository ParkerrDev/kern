"""Build the local studies on the homepage from the same records as the reports."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median
from string import Template

from evaluation.cli import sparse_fields
from evaluation.micro import byte_prefix, single_search, two_fields
from forms import source, table
from rune.color.test_legible import CASES as contrast_rows
from rune.color.test_multi import cases as contrast_cases
from rune.rtl_nav.accents import batches as accent_batches, inventory
from rune.rtl_nav.cases import batches as nav_batches, steps
from rune.transport.replay import corpus


def rows(tables, name):
    parsed = tables[name].value
    return [dict(zip(parsed.columns, values, strict=True)) for values in parsed.rows]


def proofs():
    methods = {0: "Original", 1: "First round", 2: "Third, fixed", 5: "Third, recursive"}
    results = {}
    for suite in ("transfer", "confirmation"):
        path = f"evaluation/recursive/evidence/{suite}.kn"
        tables, _ = source.read(Path(path))
        trials = rows(tables, "trials")
        summary = {row["method"]: row["proved"] for row in rows(tables, "transfer")}
        expected = {(r["task"], r["seed"]) for r in trials if r["method"] == 0}
        for method, label in methods.items():
            batch = [r for r in trials if r["method"] == method]
            proved = sum(r["proved"] for r in batch)
            keys = {(r["task"], r["seed"]) for r in batch}
            if len(batch) != 32 or len(keys) != 32 or keys != expected or proved != summary[method]:
                raise ValueError(f"Inconsistent proof count in {path} for {label}")
            results.setdefault(label, {})[suite] = proved
    return results


def renderer():
    peers = ("C", "C++", "Rust", "Zig", "AssemblyScript")
    rivals = tuple(prefix + name for prefix in ("", "Lane ", "Quotient ", "Span ") for name in peers)
    # Pin the timed artifact so updating the live SDK cannot relabel old measurements.
    digest = "957a8d1d5e59dae4ada13e9bc45f8e29609e5776abac5c7c2f8a747bab948b3b"
    previous = "60b2d0252f9582c48e7cda5d2adc6e79b9297808f47e2bf95f419c8c24a914dc"
    results, risks = [], set()
    sizes = {"scene": (960, 400), "odd": (1535, 250), "wide": (2400, 160), "panorama": (48000, 8)}
    modules = None
    for shape, size in sizes.items():
        runs = [json.loads(Path(f"bench/web/loops-{shape}-{order}.json").read_bytes())
                for order in ("forward", "reverse")]
        if modules is None:
            modules = runs[0]["modules"]
        for reverse, run in enumerate(runs):
            risks.update(run["conditions"]["risks"])
            if run["reverse"] != bool(reverse) or run["modules"] != modules:
                raise ValueError(f"Unpaired {shape} renderer trials")
            if modules["Kern SIMD"]["sha256"] != digest or modules["15bc956"]["sha256"] != previous:
                raise ValueError("A renderer differs from the four-vector study")
        for engine in ("node", "chromium", "firefox", "webkit"):
            pair = [run["engines"][engine] for run in runs]
            dimensions = {(r["width"], r["height"], r["passes"]) for r in pair}
            (width, height, passes), = dimensions
            if (width, height) != size or passes != (600 if shape == "panorama" else 120):
                raise ValueError(f"Unexpected frame setup for {shape} on {engine}")
            times = {}
            for name in ("Kern SIMD", "15bc956", *rivals):
                blocks = [r["samples"][name] for r in pair]
                if any(len(block) != 11 for block in blocks):
                    raise ValueError(f"Incomplete {shape} sample for {engine} and {name}")
                times[name] = median(blocks[0] + blocks[1]) / passes
            best = min(times[name] for name in rivals)
            kern = times["Kern SIMD"]
            results.append(dict(width=width, height=height, engine=engine, passes=passes,
                                median_ms=times, best_peers=[n for n in rivals if times[n] == best],
                                result="lower" if kern < best else "higher" if kern > best else "tied"))
    return dict(revision="8ada99d423eac21a71216eaee20f3140bc60a7a2", sha256=digest,
                bytes=modules["Kern SIMD"]["bytes"], previous_bytes=modules["15bc956"]["bytes"],
                risks=sorted(risks), cases=results)


def lookups():
    """Pool only within one experiment. The two runs use different controls."""
    pinned = {
        "swizzle": ("2683a655f23ebd363e7b1a7a6c88d3c6c8f9c59fe3fbf66308f31104ee753715",
                    "500cc4fa5db2ec9b22399e917ed68048803466b45f601750febafde03dea5f29"),
        "q15": ("4b4cc6df095c26a029b9afda9a540a5122e6263225a01881ebb9b4e947a48d2a",
                "a423d1fecf0b20aa32752b8ceab799f757b1811d8b7edd03c7b3a438d17bc538"),
    }
    for study, hashes in pinned.items():
        for shape, digest in zip(("scene", "wide"), hashes, strict=True):
            path = Path(f"bench/web/history/{study}/{shape}.json")
            raw = path.read_bytes()
            if sha256(raw).hexdigest() != digest:
                raise ValueError(f"Review changed frame measurements in {path}")
            data = json.loads(raw)
            orders = list(data["engines"].values())
            cases = []
            for engine, first in orders[0].items():
                times = {}
                for name in data["sha256"]:
                    runs = [block[engine] for block in orders]
                    samples = [t / r["passes"] for r in runs for t in r["samples"][name]]
                    if len(samples) != 44:
                        raise ValueError(f"Incomplete {engine} trials in {path}")
                    times[name] = median(samples)
                cases.append(dict(engine=engine, width=first["width"], height=first["height"],
                                  median_ms=times))
            yield dict(study=study, shape=shape, source=str(path), sha256=data["sha256"],
                       risks=data["conditions"]["risks"], cases=cases)


def batches(content):
    result = {}
    for row in csv.DictReader(io.StringIO(content)):
        case = result.setdefault(row["baseline"], {"lower": 0, "inconclusive": 0, "higher": 0})
        lo, hi = float(row["simultaneous95_low"]), float(row["simultaneous95_high"])
        if not 0 < lo <= hi or row["scored"] != "False":
            raise ValueError("Expected an unscored time ratio interval")
        case["lower" if hi < 1 else "higher" if lo > 1 else "inconclusive"] += 1
    return result


def program_counts(name, cases):
    study = json.loads(Path(f"evaluation/micro/{name}.json").read_bytes())
    outcomes = {}
    for mode in ("process", "prepared"):
        for peer in two_fields.NAMES[1:]:
            counts = outcomes.setdefault(mode, {}).setdefault(
                "prior" if peer == "Prior" else "peers", dict(faster=0, open=0, slower=0))
            for case in cases:
                key = f"{mode}/{case}/{peer}"
                runs = study["measurements"][key]
                verdict = two_fields.verdict(runs)
                if len(runs) != 2 or verdict != study["verdicts"][key]:
                    raise ValueError(f"Incomplete or inconsistent comparison for {key}")
                counts[verdict] += 1
    return outcomes


def helper_counts(name):
    helpers = {key: dict(faster=0, open=0, slower=0) for key in ("prior", "libc")}
    with Path(f"evaluation/micro/{name}.csv").open() as stream:
        for row in csv.DictReader(stream):
            for peer, counts in helpers.items():
                counts[row[peer]] += 1
    return helpers


def byte_studies():
    previous = program_counts("two_fields", two_fields.WIDTHS)
    previous["helpers"] = helper_counts("byte_dispatch")
    cases = [f"{op}-{size}-{pos}" for op in ("byte_scan", "byte_compare")
             for size, pos in byte_prefix.CASES]
    prefix = program_counts("byte_prefix", cases)
    prefix["helpers"] = helper_counts("prefix_batches")
    single = program_counts("single_search", [f"byte_scan-{n}-{pos}" for n, pos in single_search.CASES])
    single["helpers"] = helper_counts("single_batches")
    return dict(adjacent=previous, prefix=prefix, single=single,
                repeated=program_counts("prefix_two_fields", two_fields.WIDTHS))


def geometry():
    tables, _ = source.read(Path("evaluation/geometry/results.kn"))
    trials = rows(tables, "trials")
    results = {"proposals": sum(row["visits"] for row in trials)}
    for task, metric, scale in ((0, "wing_drag", 10**9), (1, "body_area_m2", 10**6)):
        results[metric] = {}
        for method, name in ((1, "genetic"), (2, "random")):
            values = [r["external"] for r in trials if r["task"] == task and r["method"] == method]
            if len(values) != 5:
                raise ValueError("Expected five geometry trials per method")
            results[metric][name] = median(values) / scale
    return results


def rune_events():
    def counts(name):
        with Path(f"rune/{name}/reference.txt").open() as stream:
            return Counter(line.split()[0] for line in stream)

    visible, help_text = counts("intersect"), counts("help")
    if visible["scene"] != help_text["scene"] or not visible["scene"]:
        raise ValueError("Expected equally many visibility and tooltip scenes")
    return dict(scenes_per_suite=visible["scene"], reports=visible["e"], tooltip_frames=help_text["f"])


def arm_columns():
    with Path("evaluation/arm_skip/counts.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    counts = {r["case"]: [int(r["previous_instructions"]), int(r["current_instructions"])]
              for r in rows}
    if len(counts) != len(rows) or len(rows) != 25 or min(map(min, counts.values())) <= 0:
        raise ValueError("Expected 25 distinct Arm64 skip traces")
    return dict(fewer=sum(b < a for a, b in counts.values()),
                same=sum(b == a for a, b in counts.values()),
                more=sum(b > a for a, b in counts.values()),
                column=counts["column-257"], first=counts["near"])


def field_scans():
    totals = {}
    for label, study, archives in (
            ("first", sparse_fields.study, [sparse_fields.study.archive]),
            ("grouped", sparse_fields.full, [sparse_fields.full.archive, sparse_fields.REPEAT])):
        counts = {peer: dict(faster=0, unclear=0, slower=0) for peer in study.names[1:]}
        launches = 0
        for path in archives:
            data = json.loads(path.read_bytes())
            _, table = study.report(data)
            if table != path.with_suffix(".csv").read_text():
                raise ValueError(f"Changed field summary for {path}")
            launches += len(data["samples"]) * len(study.jobs) * len(study.names)
            for peer in counts:
                for job in study.jobs:
                    cell = data["intervals"]["cells"][f"{job}/{peer}/wall_ms"]
                    low, high = cell["simultaneous95"]
                    outcome = "faster" if high < 1 else "slower" if low > 1 else "unclear"
                    counts[peer][outcome] += 1
        totals[label] = dict(launches=launches, wall=counts)
    return totals


def json_decode():
    with Path("evaluation/json_columns/decode.csv").open() as stream:
        wall = [row for row in csv.DictReader(stream) if row["metric"] == "wall_ms"]
    blood = {(row["seed"], row["case"]): row for row in wall if row["peer"] == "blood"}
    prior = {(row["seed"], row["case"]): row for row in wall if row["peer"] == "previous"}
    if len(wall) != 116 or len(blood) != 58 or blood.keys() != prior.keys():
        raise ValueError("Expected both peers for all 29 commands in two sessions")
    return dict(pairs=30 * len(blood), faster_than_blood=sum(int(r["metal_lower"]) for r in blood.values()),
                faster_than_prior=sum(float(r["high"]) < 1 for r in prior.values()),
                slower_than_prior=sum(float(r["low"]) > 1 for r in prior.values()),
                comparisons=len(prior))


def rune():
    traces = list(corpus())
    layouts = keys = 0
    for stress in (False, True):
        for batch in nav_batches(stress, hard=True):
            layouts += len(batch)
            keys += sum(steps(sequence) for _, sequence in batch)
    tables, _ = source.read(Path("rune/rtl_nav/paragraphs.kn"))
    profiles = rows(tables, "paragraphs")
    if [r["profile"] for r in profiles] != [17, 18] or any(
            (r["layouts"], r["transitions"]) != (layouts, keys) for r in profiles):
        raise ValueError("The hard break replay counts differ from the input corpus")
    accents = dict(layouts=sum(1 for _ in inventory()), fields=0, transitions=0)
    for batch in accent_batches():
        accents["fields"] += len(batch)
        accents["transitions"] += sum(steps(sequence) for _, sequence in batch)
    with Path("docs/todo-text.csv").open() as captions:
        programs = {r["spelling"]: r for r in csv.DictReader(captions) if r["scope"] == "program"}
    for arch in ("x86_64", "aarch64"):
        if len({r[f"{arch}_sha256"] for r in programs.values()}) != 1:
            raise ValueError(f"Caption spellings produced different {arch} modules")
    return dict(traces=len(traces), events=sum(len(events) for _, _, events, _ in traces),
                paragraphs=profiles, accents_per_profile=accents, events_x86_64=rune_events(),
                contrast_per_target=dict(fills=len(contrast_rows), text=2*len(contrast_rows),
                                         multi=sum(1 for _ in contrast_cases())),
                layouts_per_profile=layouts, transitions_per_profile=keys,
                todo_o200k_base={name: int(r["o200k_base"]) for name, r in programs.items()})


def rolling_sums():
    path = Path("bench/web/history/window-triples/comparisons.csv")
    totals = dict(lead=0, tie=0, uncertain=0, loss=0)
    cases = set()
    for row in csv.DictReader(path.read_text().splitlines()):
        key = row["width"], row["engine"], row["input"]
        if key in cases:
            raise ValueError(f"Repeated rolling sum case {key}")
        cases.add(key)
        totals[row["all_nine"]] += 1
    if len(cases) != 256:
        raise ValueError("Incomplete rolling sum comparison")
    return totals


def map_insertion():
    # Exclude the fourteen non-map controls and the two duplicate builds.
    controls = {f"{name}-{size}" for size in (4096, 65536) for name in
                ("byte_compare", "byte_copy", "byte_scan", "checked_add_loop",
                 "integer_parse", "modular_add_loop", "stable_sort")}
    path = Path("evaluation/micro/history/map_writer/comparisons.csv")
    rows = list(csv.DictReader(path.read_text().splitlines()))
    cases = {row["case"] for row in rows} - controls
    if len(cases) != 49:
        raise ValueError("Expected 49 map inputs")
    results = {}
    for mode in ("prepared", "process"):
        results[mode] = {}
        for caller, prior in (("Slop", "Prior"), ("Batch", "Earlier")):
            peers = results[mode][caller] = {}
            for peer in (prior, "Clang", "GCC", "Rust"):
                counts = dict(faster=0, open=0, slower=0)
                remaining = cases.copy()
                for row in rows:
                    if (row["mode"], row["caller"], row["peer"]) == (mode, caller, peer) and row["case"] in cases:
                        remaining.remove(row["case"])
                        counts[row["time"]] += 1
                if remaining:
                    raise ValueError(f"Incomplete map inputs for {mode}/{caller}/{peer}")
                peers["previous" if peer == prior else peer] = counts
    return results


def kern_tables(data):
    """Keep native tables numeric so the compiler can check the summary itself."""
    def block(name, columns, values):
        encoded = table.encode(table.Table(tuple(columns.split()), tuple(values)))
        return "table " + name + " {\n  " + encoded.replace("\n", "\n  ") + "\n}\n"

    web, playback = data["renderer"], data["rune"]
    engines = ("node", "chromium", "firefox", "webkit")
    yield "# Local studies. Unscored. Run ./metal check docs/examples/recent.kn\n"
    yield "# Elapsed time vs Blood. First scan, then both sessions with group counts.\n"
    yield block("sparse", "faster unclear slower",
                [tuple(data["field_scans"][key]["wall"]["Blood"].values()) for key in ("first", "grouped")])
    arm = data["arm_columns"]
    yield "# Arm64 guest instruction counts. Column 257 and a first-byte hit.\n"
    yield block("skips", "fewer same more old_column new_column old_first new_first",
                [(arm["fewer"], arm["same"], arm["more"], *arm["column"], *arm["first"])])
    decode = data["json_decode"]
    yield "# JSON elapsed time. Paired runs vs Blood, then interval outcomes vs previous Metal.\n"
    yield block("decode", "pairs faster_blood faster_prior slower_prior comparisons",
                [(decode["pairs"], decode["faster_than_blood"], decode["faster_than_prior"],
                  decode["slower_than_prior"], decode["comparisons"])])
    events = playback["events_x86_64"]
    yield "# Rune visibility reports and tooltip frames on x86-64. Separate scene sets.\n"
    yield block("visibility", "scenes_per_suite reports frames",
                [(events["scenes_per_suite"], events["reports"], events["tooltip_frames"])])
    yield "# Rolling sums against the fastest of nine alternatives.\n"
    yield block("rolling", "lead tie uncertain loss", [tuple(data["rolling_sums"].values())])
    yield "# Prepared then process. Scalar then batch. Previous, Clang, GCC, Rust for each.\n"
    yield block("inserts", "faster unclear slower",
                (tuple(counts.values()) for callers in data["map_insertion"].values()
                 for peers in callers.values() for counts in peers.values()))
    yield "# Original, first round, fixed third round, recursive third round.\n"
    yield block("searches", "transfer confirmation proved",
                ((r["transfer"], r["confirmation"], sum(r.values())) for r in data["proofs"].values()))
    yield f'\n# Build {web["revision"][:7]}. Median ns per frame rounded after pooling both orders.\n'
    yield "# Engine 0 Node, 1 Chromium, 2 Firefox, 3 WebKit. Peer is the lowest competing median.\n"
    yield block("frames", "width height engine slop_ns peer_ns",
                ((r["width"], r["height"], engines.index(r["engine"]),
                  round(1e6 * r["median_ms"]["Kern SIMD"]), round(1e6 * r["median_ms"][r["best_peers"][0]]))
                 for r in web["cases"]))
    yield "\n# Rounded multiply experiment only. Times in ns. Same engine order as frames.\n"
    yield block("lookups", "width engine portable relaxed q15 as_q15",
                ((r["width"], engines.index(r["engine"]),
                  *(round(1e6 * r["median_ms"][key]) for key in ("Halfwords", "Relaxed", "Q15", "AS q15")))
                 for study in data["lookups"] if study["study"] == "q15" for r in study["cases"]))
    yield "\n# Find vs glibc, find vs previous Metal, compare vs glibc, compare vs previous Metal.\n"
    yield block("batches", "lower unclear higher",
                ((r["lower"], r["inconclusive"], r["higher"]) for key in ("scan", "compare")
                 for r in (data[key]["libc"], data[key]["Previous"])))
    yield "\n# Process and prepared work vs prior Metal then GCC, Clang and Rust together.\n"
    yield "# Last two rows isolate helpers vs prior Metal then bounds-checked libc.\n"
    for study in ("adjacent", "prefix", "repeated", "single"):
        if study == "prefix":
            yield "\n# Testing the first 128 bytes. Same row order as adjacent.\n"
        if study == "repeated":
            yield "\n# Rerun on two fields. Process and prepared work only.\n"
        if study == "single":
            yield "\n# One search per program. Same row order as adjacent.\n"
        yield block(study, "faster unclear slower",
                    ((r["faster"], r["open"], r["slower"]) for group in data[study].values()
                     for r in group.values()))
    yield "\n# One pass of playback and one text profile. Token counts use o200k_base.\n"
    yield block("rune", "traces events layouts keys decimal quoted",
                [(playback["traces"], playback["events"], playback["layouts_per_profile"],
                  playback["transitions_per_profile"], playback["todo_o200k_base"]["decimal"],
                  playback["todo_o200k_base"]["quoted"])])
    columns = "profile layouts lines carets hits selections traces transitions"
    yield "\n# Independent Rune replay per Linux target.\n"
    yield block("paragraphs", columns, (tuple(r[k] for k in columns.split()) for r in playback["paragraphs"]))
    accents = playback["accents_per_profile"]
    yield "\n# Latin accents per editor profile and Linux target. Layouts exclude the keyboard fields.\n"
    yield block("accents", "layouts fields transitions",
                [(accents["layouts"], accents["fields"], accents["transitions"])])
    contrast = playback["contrast_per_target"]
    yield "\n# Packed Rune colors per Linux target. Two text colors per single fill.\n"
    yield block("contrast", "fills text multi",
                [(contrast["fills"], contrast["text"], contrast["multi"])])
    geo = data["geometry"]
    yield "\n# Wing coefficient in billionths. Body area in square millimeters.\n"
    yield block("geometry", "proposals wing_genetic wing_random body_genetic body_random",
                [(geo["proposals"], *(round(scale * geo[key][method])
                  for key, scale in (("wing_drag", 1e9), ("body_area_m2", 1e6))
                  for method in ("genetic", "random")))])
    yield """
law skip_total() = skips_fewer[0]+skips_same[0]+skips_more[0]==25
law sparse_total() = sparse_faster[0]+sparse_unclear[0]+sparse_slower[0]==12 &&
  sparse_faster[1]+sparse_unclear[1]+sparse_slower[1]==24
law rolling_total() = rolling_lead[0]+rolling_tie[0]+rolling_uncertain[0]+rolling_loss[0]==256
law first_map_sample() = len(inserts)==16 && inserts_faster[0]+inserts_unclear[0]+inserts_slower[0]==49
law coverage() = len(frames)==16 && len(searches)==4 && len(batches)==4
law comparisons() = len(lookups)==8 && len(single)==6 && single_unclear[0]==27
law first_round() = searches_proved[1]>searches_proved[0] && searches_proved[1]>searches_proved[3]
law captions() = rune_quoted[0]<rune_decimal[0]
"""


def outputs(scan_csv, compare_csv):
    data = dict(scored=False, proofs=proofs(), renderer=renderer(), lookups=list(lookups()),
                geometry=geometry(), rune=rune(), json_decode=json_decode(), field_scans=field_scans(),
                arm_columns=arm_columns(),
                rolling_sums=rolling_sums(), map_insertion=map_insertion(),
                **byte_studies(),
                scan=batches(scan_csv), compare=batches(compare_csv))
    yield Path("docs/recent.json"), json.dumps(data, indent=2) + "\n"
    yield Path("docs/examples/recent.kn"), "".join(kern_tables(data))
    path = Path("docs/index.html")
    before, rest = path.read_text().split("    <!-- recent:begin -->\n")
    _, after = rest.split("    <!-- recent:end -->")
    yield path, before + "    <!-- recent:begin -->\n" + render(data) + "    <!-- recent:end -->" + after


def timing_rows(study):
    fields = []
    for key, name in (("process", "Program"), ("prepared", "Prepared"), ("helpers", "Helpers")):
        for peer, counts in study[key].items():
            control = {"prior": "prior Metal", "peers": "C and Rust", "libc": "libc"}[peer]
            fields.append(f'              <tr><th scope="row">{name} vs {control}</th>'
                          f'<td>{counts["faster"]:,}</td><td>{counts["open"]:,}</td>'
                          f'<td>{counts["slower"]:,}</td></tr>')
    return "\n".join(fields)


def render(data):
    web = data["renderer"]
    cases = web["cases"]
    chart = []
    for name, runs in data["proofs"].items():
        count = sum(runs.values())
        chart.append(f'            <li>{name}<span aria-hidden="true"><i style="width:{100*count/64}%"></i></span><b>{count}/64</b></li>')
    times = []
    engines = {"node": "Node", "chromium": "Chromium", "firefox": "Firefox", "webkit": "WebKit"}
    for case in cases[:4]:
        values = case["median_ms"]
        peers = case["best_peers"]
        peer = peers[0] if len(peers) == 1 else f"{len(peers)} tied"
        times.append(f'              <tr><th scope="row">{engines[case["engine"]]}</th>'
                     f'<td>{values["Kern SIMD"]:.4f}</td><td>{values[peers[0]]:.4f}</td><td>{peer}</td></tr>')
    comparisons = []
    for key, task in (("scan", "Find"), ("compare", "Compare")):
        for name, peer in (("libc", "glibc"), ("Previous", "Earlier Metal")):
            counts = data[key][name]
            comparisons.append(f'              <tr><th scope="row">{task} vs {peer}</th>'
                               f'<td>{counts["lower"]}</td><td>{counts["inconclusive"]}</td>'
                               f'<td>{counts["higher"]}</td></tr>')
    geo = data["geometry"]
    scene = next(s for s in data["lookups"] if (s["study"], s["shape"]) == ("q15", "scene"))
    lookups_ms = []
    for row in scene["cases"]:
        cells = "".join(f'<td>{row["median_ms"][key]:.5f}</td>'
                        for key in ("Halfwords", "Relaxed", "Q15", "AS q15"))
        lookups_ms.append(f'              <tr><th scope="row">{engines[row["engine"]]}</th>{cells}</tr>')

    def gain(metric):
        return f'{1 - geo[metric]["genetic"] / geo[metric]["random"]:.2%}'

    return Template(Path("tools/recent.html").read_text()).substitute(
        **data["rolling_sums"],
        **{f"arm_{name}_{side}": f"{value:,}" for name in ("column", "first")
           for side, value in zip(("old", "new"), data["arm_columns"][name], strict=True)},
        field_wins=data["field_scans"]["grouped"]["wall"]["Blood"]["faster"],
        field_prior=data["field_scans"]["grouped"]["wall"]["Previous"]["faster"],
        field_launches=f'{sum(v["launches"] for v in data["field_scans"].values()):,}',
        **{f"decode_{key}": f"{value:,}" for key, value in data["json_decode"].items()},
        **{key: f"{value:,}" for key, value in data["rune"]["events_x86_64"].items()},
        scalar_wins=data["map_insertion"]["prepared"]["Slop"]["previous"]["faster"],
        batch_wins=data["map_insertion"]["prepared"]["Batch"]["previous"]["faster"],
        chart="\n".join(chart), times="\n".join(times), comparisons="\n".join(comparisons),
        fields=timing_rows(data["adjacent"]), prefix=timing_rows(data["prefix"]),
        single=timing_rows(data["single"]), lookup_rows="\n".join(lookups_ms),
        rerun=data["repeated"]["prepared"]["peers"]["faster"],
        lower=sum(c["result"] == "lower" for c in cases), higher=sum(c["result"] == "higher" for c in cases),
        build=web["revision"][:7], tied=sum(c["result"] == "tied" for c in cases),
        byte_count=f'{web["bytes"]:,}', growth=web["bytes"] - web["previous_bytes"],
        traces=data["rune"]["traces"], events=f'{data["rune"]["events"]:,}',
        layouts=data["rune"]["layouts_per_profile"], keys=f'{data["rune"]["transitions_per_profile"]:,}',
        fills=data["rune"]["contrast_per_target"]["fills"],
        text_colors=data["rune"]["contrast_per_target"]["text"],
        multi_colors=f'{data["rune"]["contrast_per_target"]["multi"]:,}',
        accent_fields=data["rune"]["accents_per_profile"]["fields"],
        accent_keys=f'{data["rune"]["accents_per_profile"]["transitions"]:,}',
        decimal=f'{data["rune"]["todo_o200k_base"]["decimal"]:,}',
        quoted=f'{data["rune"]["todo_o200k_base"]["quoted"]:,}',
        proposals=f'{geo["proposals"]:,}', wing=gain("wing_drag"), body=gain("body_area_m2"))
