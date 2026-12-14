"""Build the local studies on the homepage from the same records as the reports."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median
from string import Template

from forms import source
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
    rivals = (*peers, *("Span " + name for name in peers))
    binary = Path("docs/web/ripples-simd.wasm").read_bytes()
    results, risks = [], set()
    sizes = {"scene": (960, 400), "odd": (1535, 250), "wide": (2400, 160), "panorama": (48000, 8)}
    modules = None
    for shape, size in sizes.items():
        runs = [json.loads(Path(f"bench/web/quotients-{shape}-{order}.json").read_bytes())
                for order in ("forward", "reverse")]
        if modules is None:
            modules = runs[0]["modules"]
        for reverse, run in enumerate(runs):
            risks.update(run["conditions"]["risks"])
            if run["reverse"] != bool(reverse) or run["modules"] != modules:
                raise ValueError(f"Unpaired {shape} renderer trials")
            if run["modules"]["Kern SIMD"]["sha256"] != sha256(binary).hexdigest():
                raise ValueError("The timed renderer differs from the published Wasm")
        for engine in ("node", "chromium", "firefox", "webkit"):
            pair = [run["engines"][engine] for run in runs]
            dimensions = {(r["width"], r["height"], r["passes"]) for r in pair}
            (width, height, passes), = dimensions
            if (width, height) != size or passes != (600 if shape == "panorama" else 120):
                raise ValueError(f"Unexpected frame setup for {shape} on {engine}")
            times = {}
            for name in ("Kern SIMD", "70e2a38", *rivals):
                blocks = [r["samples"][name] for r in pair]
                if any(len(block) != 11 for block in blocks):
                    raise ValueError(f"Incomplete {shape} sample for {engine} and {name}")
                times[name] = median(blocks[0] + blocks[1]) / passes
            best = min(times[name] for name in rivals)
            kern = times["Kern SIMD"]
            results.append(dict(width=width, height=height, engine=engine, passes=passes,
                                median_ms=times, best_peers=[n for n in rivals if times[n] == best],
                                result="lower" if kern < best else "higher" if kern > best else "tied"))
    return dict(bytes=len(binary), previous_bytes=modules["70e2a38"]["bytes"],
                risks=sorted(risks), cases=results)


def batches(content):
    result = {}
    for row in csv.DictReader(io.StringIO(content)):
        case = result.setdefault(row["baseline"], {"lower": 0, "inconclusive": 0, "higher": 0})
        lo, hi = float(row["simultaneous95_low"]), float(row["simultaneous95_high"])
        if not 0 < lo <= hi or row["scored"] != "False":
            raise ValueError("Expected an unscored time ratio interval")
        case["lower" if hi < 1 else "higher" if lo > 1 else "inconclusive"] += 1
    return result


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


def rune():
    traces = list(corpus())
    layouts = keys = 0
    for stress in (False, True):
        for batch in nav_batches(stress, hard=True):
            layouts += len(batch)
            keys += sum(steps(sequence) for _, sequence in batch)
    with Path("docs/todo-text.csv").open() as captions:
        programs = {r["spelling"]: r for r in csv.DictReader(captions) if r["scope"] == "program"}
    for arch in ("x86_64", "aarch64"):
        if len({r[f"{arch}_sha256"] for r in programs.values()}) != 1:
            raise ValueError(f"Caption spellings produced different {arch} modules")
    return dict(traces=len(traces), events=sum(len(events) for _, _, events, _ in traces),
                layouts_per_profile=layouts, transitions_per_profile=keys,
                todo_o200k_base={name: int(r["o200k_base"]) for name, r in programs.items()})


def outputs(scan_csv, compare_csv):
    data = dict(scored=False, proofs=proofs(), renderer=renderer(), geometry=geometry(), rune=rune(),
                scan=batches(scan_csv), compare=batches(compare_csv))
    yield Path("docs/recent.json"), json.dumps(data, indent=2) + "\n"
    path = Path("docs/index.html")
    before, rest = path.read_text().split("    <!-- recent:begin -->\n")
    _, after = rest.split("    <!-- recent:end -->")
    yield path, before + "    <!-- recent:begin -->\n" + render(data) + "    <!-- recent:end -->" + after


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
        peer = case["best_peers"][0]
        times.append(f'              <tr><th scope="row">{engines[case["engine"]]}</th>'
                     f'<td>{values["Kern SIMD"]:.4f}</td><td>{values[peer]:.4f}</td><td>{peer}</td></tr>')
    comparisons = []
    for key, task in (("scan", "Find"), ("compare", "Compare")):
        for name, peer in (("libc", "glibc"), ("Previous", "Earlier Kern")):
            counts = data[key][name]
            comparisons.append(f'              <tr><th scope="row">{task} vs {peer}</th>'
                               f'<td>{counts["lower"]}</td><td>{counts["inconclusive"]}</td>'
                               f'<td>{counts["higher"]}</td></tr>')
    geo = data["geometry"]

    def gain(metric):
        return f'{1 - geo[metric]["genetic"] / geo[metric]["random"]:.2%}'

    return Template(Path("tools/recent.html").read_text()).substitute(
        chart="\n".join(chart), times="\n".join(times), comparisons="\n".join(comparisons),
        lower=sum(c["result"] == "lower" for c in cases), higher=sum(c["result"] == "higher" for c in cases),
        byte_count=f'{web["bytes"]:,}', added=web["bytes"] - web["previous_bytes"],
        traces=data["rune"]["traces"], events=f'{data["rune"]["events"]:,}',
        layouts=data["rune"]["layouts_per_profile"], keys=f'{data["rune"]["transitions_per_profile"]:,}',
        decimal=f'{data["rune"]["todo_o200k_base"]["decimal"]:,}',
        quoted=f'{data["rune"]["todo_o200k_base"]["quoted"]:,}',
        proposals=f'{geo["proposals"]:,}', wing=gain("wing_drag"), body=gain("body_area_m2"))
