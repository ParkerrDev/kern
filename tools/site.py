"""Reproduce the proof examples and summarize committed benchmark files."""
from hashlib import sha256
import csv
import io
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import clamp_study, matched, recount
from forms import icon
from tools.ports import desktop
from tools import form_reports, recent
from evaluation.blood import frontier, sharing, search_limits, widths, workers
from evaluation.cli.site import summarize as cli_results
from evaluation.cli.scorecard import summarize as blood_results
from evaluation.cli.disk import followups as blood_followups
from evaluation.cli.joint import export as joint_comparisons
from evaluation.cli.utilities import DESIGN as utilities_study
from evaluation.cli.lookup import DESIGN as lookup_study
from evaluation.cli.typed import DESIGN as typed_study
from evaluation.cli.recheck import DESIGN as current_study
from evaluation.cli.thresholds import study as threshold_study
from evaluation.cli.field_pairs import study as field_pair_study
from evaluation.cli.words import export as word_comparisons
from evaluation.cli.fields import export as field_comparisons
from evaluation.cli.queries import export as query_comparisons
from evaluation.cli.updates import export as update_comparisons
from evaluation.cli.compound import export as compound_comparisons
from evaluation.cli.groups import export as group_comparisons
from evaluation.cli.objects import export as object_comparisons
from evaluation.cli.awk import export as awk_comparisons
from evaluation.cli import settled
from evaluation.cli.ranked import export as ranked_comparisons
from evaluation.cli.branches import export as branch_comparisons
from evaluation.cli.subtrees import export as subtree_comparisons
from evaluation.cli.space import export as space_comparisons
from evaluation.cli.scale import export as scale_comparisons
from evaluation.cli.regex import export as regex_comparisons
from evaluation.cli.codec import export as codec_comparisons
from evaluation.cli.zstandard import export as zstandard_comparisons
from evaluation.cli.choices import export as choice_comparisons
from evaluation.cli.recursive import export as recursive_comparisons
from evaluation.cli.annotations import export as annotations_comparisons
from evaluation.cli.glyphs import export as glyphs_comparisons
from evaluation.cli.packed import export as packed_comparisons
from evaluation.cli.lexicon import export as lexicon_comparisons
from evaluation.cli.catalog import export as catalog_comparisons
from evaluation.cli.survey import export as survey_comparisons
from evaluation.cli.indexed import export as indexed_comparisons
from evaluation.cli.wide import export as wide_comparisons
from evaluation.cli.multiple import export as multi_comparisons
from evaluation.cli.triples import export as triple_comparisons
from evaluation.cli.streams import export as stream_comparisons
from evaluation.cli.phrases import export as phrases_comparisons
from evaluation.cli.folding import export as folding_comparisons
from evaluation.cli.guards import export as guards_comparisons
from evaluation.cli.lookaround import export as lookaround_comparisons
from evaluation.cli.backrefs import export as backref_comparisons
from evaluation.cli.runs import export as run_comparisons
from evaluation.cli.listing import comparisons as listing_comparisons, tail_comparisons
from evaluation.cli.scans import export as search_comparisons
from evaluation.proof_tasks import addition, list_cost, set_cost
from evaluation.stats.timings import rank
from evaluation.builds import chains, chain_process, chain_verify, dependencies, incremental, order, registers, scale, scale_verify, selection, session, startup
from evaluation.micro import compare, decimals, footprint, lex_batch, map_workloads, ordering, scan_batch


def witness(model, name):
    value = re.search(rf"\(define-fun v_{name} \(\) Int\s+(\d+)\)", model)
    if not value:
        raise ValueError(f"expected positive {name} or zero in the clamp counterexample")
    return int(value[1])


def recorded_words():
    base = Path("examples/toggle.kn").read_text()
    records = []
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        source = Path(tmp) / "toggle.kn"
        exe = Path(tmp) / "toggle"
        subprocess.run(["./metallang", "build", "examples/toggle.kn", "--order", "--no-solver",
                        "-o", exe], timeout=5, check=True)
        for mask in (0, 1, 5, -(1 << 63)):
            source.write_text(base.replace("main(x,1)", f"main(x,{mask})"))
            result = subprocess.run(["./metallang", "--json", "check", source], capture_output=True,
                                    timeout=5, check=False)
            event = json.loads(result.stderr)
            if result.returncode != int(mask == 0) or result.stdout:
                raise ValueError(f"unexpected toggle result for {mask}")
            if mask == 0:
                if event["code"] != "E35" or event["line"] != 3 or witness(event["model"], "x") != 0:
                    raise ValueError("missing counterexample to a zero mask")
            elif not event["success"]:
                raise ValueError("expected a proof for a nonzero mask")
            value = subprocess.check_output([exe, "42", str(mask)], timeout=5).decode().strip()
            if value != str(42 ^ mask):
                raise ValueError("toggle disagrees with XOR")
            records.append(dict(mask=str(mask), value=value, code=event.get("code")))
    return records


def recorded_checks():
    base = Path("bench/compact/clamp.kn").read_text().strip()
    rules = {
        "range": (Path("examples/ceiling.laws.kn"), [None, None, "E35"]),
        "loose": (Path("bench/compact/clamp.loose.kn"), ["E69", "E69", "E34"]),
        "exact": (Path("examples/specs/clamp.kn"), ["E34", None, "E34"]),
    }
    checks = []
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        source = Path(tmp) / "clamp.kn"
        exe = Path(tmp) / "clamp"
        for index, cap in enumerate((99, 100, 101)):
            program = base.replace("100", str(cap))
            source.write_text(program + "\n")
            subprocess.run(["./metallang", "build", source, "--no-solver", "-o", exe], check=True)
            for rule, (path, errors) in rules.items():
                flags = ["--strict", "--laws"] if rule == "range" else ["--spec"]
                result = subprocess.run(["./metallang", "--json", "check", source, *flags, path],
                                        capture_output=True, text=True, timeout=10)
                row = json.loads(result.stderr)
                error = errors[index]
                if result.returncode != int(bool(error)) or row.get("code") != error:
                    raise ValueError(result)
                if not error and row.get("success") is not True:
                    raise ValueError(result)
                x = witness(row["model"], "x") if error else 101
                output = int(subprocess.check_output([exe, str(x)], timeout=5))
                expected = min(x, 100)
                candidate = witness(row["model"], "out") if error in ("E34", "E69") else None
                if output != min(x, cap):
                    raise ValueError(program)
                if error == "E69" and (candidate == output or max(candidate, output) > expected):
                    raise ValueError("ambiguous rule needs two distinct legal answers")
                if error == "E34" and (candidate != output or output == expected):
                    raise ValueError("example needs an actual wrong answer")
                if error == "E35" and output <= 100:
                    raise ValueError("example needs an out-of-range answer")
                checks.append(dict(cap=cap, rule=rule, source=program, path=str(path), error=error,
                                   law=path.read_text().strip(), x=x, output=output,
                                   alternative=candidate if error == "E69" else None))
    return checks


def proof_checks(study):
    paired = study in (list_cost, set_cost)
    report = json.loads(study.REPORT.read_bytes())
    if study.analyze(report) != report["elapsed_ms" if paired else "wall_ms"]:
        raise ValueError("Stale proof timing estimates")
    samples = report["samples" if paired else "blocks"]
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["checker", "wall_ms", "cpu_ms", "peak_kib", "source_tokens", "source_bytes"])
    results = []
    for name in addition.TOOLS:
        trials = [t for b in samples if b["index"] >= 0 for t in b["trials"] if t["name"] == name]
        ns, cpu, peak = (rank(sorted(t[field] for t in trials), 50) for field in ("ns","cpu_ms","peak_kib"))
        image = report["images"][name]
        writer.writerow([name, ns / 1e6, cpu, peak, image["tokens"], image["bytes"]])
        results.append([name, ns / 1e6, image["tokens"], cpu, peak])
    checks = []
    if study is set_cost:
        filename = "union.kn"
        terms = ("xs", "cons(true,xs)", "nil(bool)")
        line = 5
        template = """seq {
  zip union(xs:[bool],ys:[bool]) =
    ys | cons(head,xs)
    | cons(head || peer,prev)
  law same(xs:[bool]) =
    union(xs,xs) == @ by xs
}"""
    elif study is list_cost:
        filename = "map.kn"
        terms = ("len(xs)", "1", "0")
        line = 4
        template = """seq {
  rec map(xs:[A],f:A>B) =
    nil(B) | cons(f(head),prev)
  law size(xs:[A],f:A>B) =
    len(map(xs,f)) == @ by xs
}"""
    else:
        filename = "zero.kn"
        terms = ("x", "succ(x)", "0")
        line = 3
        template = """nat {
  rec plus(x,y) = y | succ(prev)
  law right_zero(x) =
    plus(x,0) == @ by x
}"""
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        source = Path(tmp) / filename
        for rhs, expected in zip(terms, (None, "E55", "E56"), strict=True):
            code = template.replace("@", rhs)
            source.write_text(code+"\n")
            run = subprocess.run(["./metallang", "check", source, "--json", "--no-solver"],
                                 timeout=10, capture_output=True)
            status = json.loads(run.stderr)
            if (run.returncode != int(bool(expected)) or run.stdout or status.get("code") != expected
                    or (expected and status["line"] != line) or (not expected and not status["success"])):
                raise ValueError("Unexpected induction verdict")
            checks.append(dict(rhs=rhs, code=code, error=expected))
    return dict(results=results, checks=checks), table.getvalue()


def metrics(perf):
    pilot = json.loads(Path("bench/tokens.json").read_text())
    peers = json.loads(Path("bench/peer-tokens.json").read_text())
    if any(pilot[key] != peers[key] for key in ("encoding", "tiktoken", "briefs")):
        raise ValueError("Different briefs or tokenizers in the two source runs")
    if pilot["scores"].keys() & peers["scores"].keys():
        raise ValueError("Repeated program in token comparison")
    scores = pilot["scores"] | peers["scores"]
    rows = {}
    for name, score in scores.items():
        for task in score["tasks"].values():
            for path, digest in task["files"].items():
                if sha256(Path(path).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Repeat the source pilot after editing {path}")
        if set(score["tasks"]) != set(pilot["briefs"]) or not all(t["passed"] for t in score["tasks"].values()):
            raise ValueError(f"Incomplete source comparison for {name}")
        row = {k: score[k] for k in ("program", "task", "result")}
        row.update({task: data["source"] for task, data in score["tasks"].items()})
        rows[name] = row
        if name in peers["scores"]:
            continue
        case = perf[name]
        row["bytes"] = case["elf_bytes"]
        for key, field in [("build", "build_ms"), ("process", "run_us"),
                           ("rss", "rss_at_output_kib")]:
            values = case[field]
            row[key] = median(values) if values and None not in values else None
    return rows


def worker_limits():
    medians = {}
    for study in (search_limits, widths):
        report = study.report(study.RAW)
        if report != json.loads(study.INTERVALS.read_bytes()):
            raise ValueError("Worker limit observations and intervals disagree")
        medians.update(report["medians"])
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["case", "worker_limit", "wall_ms", "cpu_ms"])
    result = {}
    for key, measurements in medians.items():
        rows = result[key] = {}
        for width in widths.WIDTHS:
            pair = measurements[str(width)]
            rows[f"-j{width}"] = dict(wall=pair["wall_ms"], cpu=pair["cpu_ms"])
            writer.writerow([key, width, pair["wall_ms"], pair["cpu_ms"]])
    return result, table.getvalue()


def paired_times(cases):
    def estimates(path, name, source, peers):
        cells = json.loads(path.read_bytes())["cells"]
        rows = {}
        for label, peer in peers:
            entry = cells[f"{name} / {source} / {peer}"]
            rows[label] = [entry["ratio"], *entry["simultaneous95"]]
        return rows

    results = {}
    for name in cases:
        path = widths.INTERVALS if name in ("files", "paths", "jpg", "links") else search_limits.INTERVALS
        results[name] = {
            "tools": estimates(workers.LANES_INTERVALS, name, "kern",
                               [("Kern -j1", "kern -j1"), ("Blood", "blood"), ("Rust", "rust")]),
            "limits": estimates(path, name, "16", [("-j1","1"), ("-j8","8"), ("-j12","12")]),
        }
    return results


def traversal_times():
    record = json.loads(sharing.REPORT.read_bytes())
    estimates = sharing.analyze(record)
    if record["estimates"] != estimates:
        raise ValueError("inconsistent traversal results")
    measures = {}
    for metric in ("wall", "cpu"):
        rows = []
        for tree in frontier.TREES:
            cell = estimates["cells"][f"{tree} / {metric}_ms"]
            rows.append([tree.title(), cell["baseline"]["median"], cell["candidate"]["median"],
                         cell["ratio"], *cell["simultaneous95"]])
        measures["walk-" + metric] = rows
    return measures


def paired_values(cell):
    return [cell["baseline"]["median"]/1000, cell["candidate"]["median"]/1000,
            cell["ratio"], *cell["simultaneous95"]]


def batch_times(study, sizes):
    record, results = study.replay()
    scanning = study is scan_batch
    charts = {}
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["input_bytes","match" if scanning else "first_difference","baseline","baseline_median_ns","kern_median_ns",
                     "geometric_ratio","simultaneous95_low","simultaneous95_high",
                     "calls_per_batch","paired_blocks","scored"])
    for peer in study.PROGRAMS[1:]:
        for n,label in zip(study.LENGTHS,sizes,strict=True):
            for pos in study.POSITIONS:
                case = f"{n}/{pos}"
                cell = results["cells"][f"{case}/{peer}"]
                values = [cell["baseline"]["median"],cell["candidate"]["median"],
                          cell["ratio"],*cell["simultaneous95"]]
                key = "scan-"+peer if scanning else f"compare-{peer}/{pos}"
                charts.setdefault(key,[]).append([f"{label} · {pos}" if scanning else label, *values])
                writer.writerow([n,pos,peer,*values,record["plan"]["cases"][case]["calls"],
                                 record["plan"]["blocks"],results["scored"]])
    return charts, output.getvalue()


def distribution_times(study, unit, labels):
    record, results = study.replay()
    plan = record["plan"]
    charts = {}
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["mode","distribution",unit,"input_bytes","baseline",
                     "baseline_median_us","kern_median_us","geometric_ratio",
                     "simultaneous95_low","simultaneous95_high","paired_blocks","scored"])
    for mode in study.MODES:
        for peer in study.PROGRAMS[1:]:
            rows = charts[f"cpu-{mode}/{peer}"] = []
            for name in study.CASES:
                cell = results["cells"][f"{mode}/{name}/{peer}"]
                values = paired_values(cell)
                rows.append([labels[name], *values])
                size = plan["fixtures"][name]["input_bytes"]
                writer.writerow([mode,name,plan[unit],size,peer,*values,cell["candidate"]["n"],
                                 results["scored"]])
    return charts, output.getvalue()


def cpu_times():
    _, results = compare.read()
    labels = dict(byte_scan="Scan", byte_copy="Copy", byte_compare="Compare",
                  integer_parse="Parse", checked_add_loop="Checked sum",
                  modular_add_loop="Modular sum", stable_sort="Stable sort", hash_map_lookup="Map lookup")
    charts = {}
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["mode","case","operation","input_bytes","baseline","baseline_median_us",
                     "kern_median_us","geometric_ratio","simultaneous95_low","simultaneous95_high",
                     "paired_blocks","scored"])
    for mode in compare.images.MODES:
        for peer in compare.PEERS:
            for case in compare.CASES:
                if case["id"] not in compare.CORE:
                    continue
                params = case["parameters"]
                op, size = params["operation"], params["size_bytes"]
                cell = results["cells"][f"{mode}/{case['id']}/{peer}"]
                values = paired_values(cell)
                charts.setdefault(f"cpu-{mode}/{peer}/{size}", []).append([labels[op], *values])
                writer.writerow([mode, case["id"], op, size, peer, *values, cell["candidate"]["n"],
                                 results["scored"]])
    return charts, output.getvalue()


def scale_times(path, verifier):
    raw = json.loads(path.read_bytes())
    cells = verifier.analyze(raw)["cells"]
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["case", "baseline", "blocks", "baseline_median_ms", "kern_median_ms",
                     "baseline_over_kern", "family95_lower", "family95_upper", "output",
                     "baseline_bytes", "kern_bytes", "scored"])
    plots = {profile: [] for profile in scale.PROFILES}
    sizes = {}
    for key, cell in cells.items():
        case, peer = key.rsplit("/", 1)
        prior, current = [round(cell[k]["median"]/1e6, 3) for k in ("baseline", "candidate")]
        lower, upper = cell["simultaneous95"]
        values = [round(1/x, 3) for x in (cell["ratio"], upper, lower)]
        binaries = raw["images"][case]
        kind = "KTM" if case.startswith("lfetch/") else "ELF"
        sizes[case] = {k: item["image"]["bytes"] for k, item in binaries.items()}
        writer.writerow([case, peer, cell["candidate"]["n"], prior, current, *values,
                         kind, sizes[case][peer], sizes[case]["Kern"], False])
        if case.startswith("BS-BUILD-"):
            rows = plots.setdefault(case, [["Kern", current]])
            rows.append(["Prior Kern" if peer == "Previous" else peer, prior])
        else:
            app, profile = case.split("/")
            plots[profile].append([app, prior, current])
    for case in raw["projects"].keys() & plots.keys():
        plots[case].sort(key=lambda row: row[1])
    return plots, sizes, table.getvalue()


def process_times():
    raw = json.loads(chain_process.REPORT.read_bytes())
    builds = json.loads(chains.REPORT.read_bytes())
    cells = chain_process.analyze(raw, builds)["cells"]
    return process_rows(cells)


def process_rows(cells):
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["case", "baseline", "metric", "blocks", "baseline_median", "kern_median",
                     "kern_over_baseline", "family95_lower", "family95_upper", "scored"])
    plots = {k: {} for k in ("ms", "kib", "build_ms")}
    for key, cell in cells.items():
        case, peer, unit = key.split("/")
        field = {"wall_ns": "ms", "maxrss_kib": "kib", "build_ns": "build_ms"}[unit]
        def convert(name):
            x = cell[name]["median"]
            return x if field == "kib" else round(x/1e6, 3)
        prior, current = convert("baseline"), convert("candidate")
        ratios = [round(x, 4) for x in (cell["ratio"], *cell["simultaneous95"])]
        writer.writerow([case, peer, field, cell["candidate"]["n"], prior, current, *ratios, False])
        rows = plots[field].setdefault(case, [["Kern", current]])
        rows.append(["Prior Kern" if peer == "Previous" else peer, prior])
    for cases in plots.values():
        for rows in cases.values():
            rows.sort(key=lambda row: row[1])
    return plots, table.getvalue()


def order_times():
    cells = order.analyze(json.loads(order.REPORT.read_bytes()))["cells"]
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["program","output","baseline","blocks","baseline_median_ms","order_median_ms",
                     "baseline_over_order","family95_lower","family95_upper","scored"])
    plots = {}
    for state in order.STATES:
        rows = []
        for case in order.CASES:
            for peer in order.engines(case)[1:]:
                cell = cells[f"{case}/{state}/{peer}"]
                first,second = [round(cell[k]["median"]/1e6,3) for k in ("baseline","candidate")]
                interval = cell["simultaneous95"]
                values = [round(1/x,3) for x in (cell["ratio"],interval[1],interval[0])]
                writer.writerow([case,state,peer,cell["candidate"]["n"],first,second,*values,False])
                if peer=="z3":
                    rows.append(["Full clamp" if case=="contracts" else case.title(),first,second])
                else:
                    rust = first
        plots[state] = dict(rows=rows,rust=rust)
    return plots,table.getvalue()


def proof_times():
    report = json.loads(Path("evaluation/builds/session-pairs.json").read_bytes())
    session.validate(report)
    results = {}
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["program", "phase", "standalone_median_ms", "session_median_ms",
                     "paired_trials", "session_reused", "scored"])
    for phase in ("pair", "check", "build"):
        items = []
        for name in ("lfetch", "clamp", "sum", "lfind", "lgrep", "lls"):
            trials = [r for r in report["observations"] if r["name"] == name]
            times = [round(median(r[mode][phase+"_ns"] for r in trials)/1e6, 3)
                     for mode in ("standalone", "session")]
            items.append([name, *times])
            writer.writerow([name, phase, *times, len(trials), phase != "check" and bool(session.QUERIES[name]), False])
        results[phase] = items
    return results, output.getvalue()


def form_sizes():
    raw = Path("docs/form-tokens.csv").read_bytes()
    if sha256(raw).hexdigest() != "9acc17572585000d2b73ab9fe0c16b6ac3ba0b3761d971e311aca5e953dd7a6b":
        raise ValueError("Repeat the form round trips and review the updated token counts")
    data = {}
    icons = {}
    for row in csv.DictReader(io.StringIO(raw.decode())):
        cases = data.setdefault(row["kind"], {})
        scores = cases.setdefault(row["case"], {})
        scores[row["format"]] = [int(row[key]) for key in recount.ENCODINGS]
        if row["kind"] == "icon":
            name = row["case"]
            if name not in icons:
                drawing = icon.from_svg(Path(f"forms/icons/{name}.svg").read_text())
                body = icon.encode(drawing)
                icons[name] = {"body": body, "svg": icon.svg(icon.parse(body))}
            item = icons[name]
            version = {"Kern": item["body"], "Kern named": "icon a{" + item["body"] + "}",
                       "SVG": item["svg"]}[row["format"]]
            if sha256(version.encode()).hexdigest() != row["sha256"]:
                raise ValueError(f"stale icon measurement for {name}")
    form_reports.optimized(data["icon"], recount.ENCODINGS)
    return {"encodings": recount.ENCODINGS, "cases": data, "icons": icons,
            "integerQueries": form_reports.integer_queries(recount.ENCODINGS),
            **form_reports.storage()}


def main():
    utilities, table = workers.site(workers.LANES, workers.LANES_INTERVALS,
                                   ordered=True, revision="lanes")
    limits, sweep = worker_limits()
    _, process_table = process_times()
    trial = json.loads(startup.REPORT.read_bytes())
    cells = startup.analyze(trial, json.loads(chains.REPORT.read_bytes()))["cells"]
    _, startup_table = process_rows(cells)
    selected = selection.REPORT.read_bytes()
    if sha256(selected).hexdigest() != "824c7d344cc17b05cf3c4b27e497ee6381fce748d26b79397761fc2a7405f472":
        raise ValueError("Changed paired selection measurements")
    trial = json.loads(selected)
    _, selection_table = process_rows(selection.analyze(trial)["cells"])
    packed = registers.REPORT.read_bytes()
    if sha256(packed).hexdigest() != "6715cfd652925d15dd7c21c92dc63ac9a8dec2d22133120edea78a79423913d0":
        raise ValueError("Changed register measurements")
    trial = json.loads(packed)
    process_plots, register_table = process_rows(registers.analyze(trial)["cells"])
    launch_sizes = {key: {name: image["bytes"] for name, image in row.items()}
                    for key, row in trial["images"].items()}
    _, _, scale_table = scale_times(scale.REPORT, scale_verify)
    scale_plots, scale_sizes, chain_table = scale_times(chains.REPORT, chain_verify)
    orders, order_table = order_times()
    edits, edits_csv = incremental.export()
    rechecks, rechecks_csv = dependencies.export()
    dispatch, dispatch_csv = dependencies.export(dependencies.DISPATCH)
    sessions, timings = proof_times()
    cpu, cpu_table = cpu_times()
    fields, field_table = distribution_times(decimals, "fields", {
        "short":"Short", "counter":"Counter", "mixed":"Mixed widths",
        "wide":"Full range", "limits":"Near limits"})
    queries, map_table = distribution_times(map_workloads, "records", {
        "hits":"All hits", "misses":"All misses", "mixed":"Mixed",
        "updates":"Replacements", "clusters":"Collisions"})
    sorting, sort_table = distribution_times(ordering, "records", {
        "wide":"Shuffled", "sparse":"Two bytes vary", "two":"Two keys",
        "equal":"All equal", "ascending":"Ascending", "descending":"Descending",
        "reverse_ties":"Reverse with ties"})
    scans, scan_table = batch_times(scan_batch, ["64 B","4 KiB","64 KiB","1 MiB"])
    comparisons, compare_table = batch_times(lex_batch, [
        "8 B","16 B","31 B","64 B","256 B","4,093 B","4 KiB","64 KiB","1 MiB"])
    induction, comparison = proof_checks(addition)
    sequences, lists = proof_checks(list_cost)
    sets, set_table = proof_checks(set_cost)
    recorded = matched.REPORT.read_bytes()
    if sha256(recorded).hexdigest() != "aa3ab2e28f8e66c5facf1e500bca11a1ede9633993e7ee284b56f4976be74fff":
        raise ValueError("Changed three-program measurements")
    programs = json.loads(recorded)
    costs = matched.build_intervals(programs)["cells"]
    strict = {key: [round(v, 2) for v in (cell["ratio"], *cell["simultaneous95"])]
              for key, cell in costs.items()}
    clamp = clamp_study.load()
    result = {"launchSizes": launch_sizes, "process": process_plots, "scale": scale_plots, "scaleSizes": scale_sizes, "orders": orders, "induction": induction, "sets": sets, "sequences": sequences, "sessions": sessions, "incremental": edits, "dependencies": rechecks, "dispatch": dispatch,
              "checks": recorded_checks(), "wordChecks": recorded_words(), "metrics": metrics(clamp["results"]), "matched": matched.summarize(programs),
              "strictBuilds": strict, "utilities": utilities,
              "cpuPrograms": footprint.chart(), "patternPrograms": footprint.chart("lex"),
              "cpu": cpu, "decimal": fields, "queries": queries, "sorting": sorting,
              "scans": scans, "comparisons": comparisons,
              "limits": limits, "walks": traversal_times(), "pairedTimes": paired_times(utilities)}
    result["clampStudy"] = {k: v for k, v in clamp.items() if k != "results"}
    result["tokenizers"] = recount.charts(result["metrics"])
    result["desktop"] = desktop()
    result["forms"] = form_sizes()
    result["cli"], cli_table = cli_results(utilities)
    result["blood"], blood_table = blood_results()
    result["bloodFollowups"], followups = blood_followups()
    result["bloodListing"] = listing_comparisons()
    result["bloodTail"], tail_sheet = tail_comparisons()
    result["bloodJoint"], joint_sheet = joint_comparisons()
    result["bloodPrevious"], utilities_sheet = joint_comparisons(utilities_study)
    result["bloodLookup"], lookup_sheet = joint_comparisons(lookup_study)
    result["bloodTyped"], typed_sheet = joint_comparisons(typed_study)
    result["bloodUtilities"], current_sheet = joint_comparisons(current_study)
    result["bloodRevision"] = current_study.revision[:8]
    result["bloodHost"] = json.loads(current_study.archive.read_bytes())["conditions"]
    result["bloodThresholds"], threshold_sheet = threshold_study.export()
    result["bloodFieldPairs"], pair_sheet = field_pair_study.export()
    result["bloodWords"], word_sheet = word_comparisons()
    result["bloodFields"], field_sheet = field_comparisons()
    result["bloodQueries"], query_sheet = query_comparisons()
    result["bloodUpdates"], update_sheet = update_comparisons()
    result["bloodCompound"], compound_sheet = compound_comparisons()
    result["bloodGroups"], group_sheet = group_comparisons()
    result["bloodObjects"], object_sheet = object_comparisons()
    result["bloodAwk"], awk_sheet = awk_comparisons()
    result["bloodSettled"], settled_sheet = settled.export()
    result["bloodSettled"]["transfers"] = json.loads(settled.ARCHIVE.read_bytes())["transfers"]
    result["bloodRanked"], ranked_sheet = ranked_comparisons()
    result["bloodBranches"], branch_sheet = branch_comparisons()
    result["bloodSubtrees"], subtree_sheet = subtree_comparisons()
    result["bloodSpace"], space_sheet = space_comparisons()
    result["bloodScale"], scale_sheet = scale_comparisons()
    result["bloodRegex"], regex_sheet = regex_comparisons()
    result["bloodCodec"], codec_sheet = codec_comparisons()
    result["bloodZstandard"], zstandard_sheet = zstandard_comparisons()
    result["bloodChoices"], choice_sheet = choice_comparisons()
    result["bloodRecursive"], recursive_sheet = recursive_comparisons()
    result["bloodAnnotations"], annotations_sheet = annotations_comparisons()
    result["bloodGlyphs"], glyphs_sheet = glyphs_comparisons()
    result["bloodPacked"], packed_sheet = packed_comparisons()
    result["bloodLexicon"], lexicon_sheet = lexicon_comparisons()
    result["bloodCatalog"], catalog_sheet = catalog_comparisons()
    result["bloodSurvey"], survey_sheet = survey_comparisons()
    result["bloodIndexed"], indexed_sheet = indexed_comparisons()
    result["bloodWide"], wide_sheet = wide_comparisons()
    result["bloodMultiple"], multiple_sheet = multi_comparisons()
    result["bloodTriples"], triples_sheet = triple_comparisons()
    result["bloodStreams"], streams_sheet = stream_comparisons()
    result["bloodPhrases"], phrases_sheet = phrases_comparisons()
    result["bloodFolding"], folding_sheet = folding_comparisons()
    result["bloodGuards"], guards_sheet = guards_comparisons()
    result["bloodLookaround"], lookaround_sheet = lookaround_comparisons()
    result["bloodBackrefs"], backref_sheet = backref_comparisons()
    result["bloodRuns"], run_sheet = run_comparisons()
    result["bloodSearch"], search_sheet = search_comparisons()
    result["compact"] = {}
    for task, row in json.loads(Path("docs/compact.json").read_bytes())["programs"].items():
        for record in row.values():
            if sha256(Path(record["path"]).read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError(f"Repeat the compact program comparison for {task}")
        pair = (row["expanded"], row["compact"])
        result["compact"][task] = {
            "source": [r["tokens"] for r in pair],
            "laws": [r["tokens"] + row["laws"]["tokens"] for r in pair],
            **{target: [r[target]["bytes"] for r in pair] for target in ("x86_64", "aarch64")},
        }
    content = "const kernData = " + json.dumps(result, indent=2) + ";\n"
    for path, output in (*recent.outputs(scan_table, compare_table),
                         (Path("docs/blood.csv"), blood_table),
                         (Path("docs/blood-tail.csv"), tail_sheet),
                         (Path("docs/blood-joint.csv"), joint_sheet),
                         (Path("docs/blood-utilities.csv"), utilities_sheet),
                         (Path("docs/blood-lookup.csv"), lookup_sheet),
                         (Path("docs/blood-typed.csv"), typed_sheet),
                         (Path("docs/blood-recheck.csv"), current_sheet),
                         (Path("docs/blood-thresholds.csv"), threshold_sheet),
                         (Path("docs/blood-field-pairs.csv"), pair_sheet),
                         (Path("docs/blood-words.csv"), word_sheet),
                         (Path("docs/blood-fields.csv"), field_sheet),
                         (Path("docs/blood-queries.csv"), query_sheet),
                         (Path("docs/blood-updates.csv"), update_sheet),
                         (Path("docs/blood-compound.csv"), compound_sheet),
                         (Path("docs/blood-groups.csv"), group_sheet),
                         (Path("docs/blood-objects.csv"), object_sheet),
                         (Path("docs/blood-awk.csv"), awk_sheet),
                         (Path("docs/blood-settled.csv"), settled_sheet),
                         (Path("docs/blood-ranked.csv"), ranked_sheet),
                         (Path("docs/blood-branches.csv"), branch_sheet),
                         (Path("docs/blood-subtrees.csv"), subtree_sheet),
                         (Path("docs/blood-space.csv"), space_sheet),
                         (Path("docs/blood-scale.csv"), scale_sheet),
                         (Path("docs/blood-regex.csv"), regex_sheet),
                         (Path("docs/blood-codec.csv"), codec_sheet),
                         (Path("docs/blood-zstandard.csv"), zstandard_sheet),
                         (Path("docs/blood-choices.csv"), choice_sheet),
                         (Path("docs/blood-recursive.csv"), recursive_sheet),
                         (Path("docs/blood-annotations.csv"), annotations_sheet),
                         (Path("docs/blood-glyphs.csv"), glyphs_sheet),
                         (Path("docs/blood-packed.csv"), packed_sheet),
                         (Path("docs/blood-lexicon.csv"), lexicon_sheet),
                         (Path("docs/blood-catalog.csv"), catalog_sheet),
                         (Path("docs/blood-survey.csv"), survey_sheet),
                         (Path("docs/blood-indexed.csv"), indexed_sheet),
                         (Path("docs/blood-wide.csv"), wide_sheet),
                         (Path("docs/blood-multiple.csv"), multiple_sheet),
                         (Path("docs/blood-triples.csv"), triples_sheet),
                         (Path("docs/blood-streams.csv"), streams_sheet),
                         (Path("docs/blood-phrases.csv"), phrases_sheet),
                         (Path("docs/blood-folding.csv"), folding_sheet),
                         (Path("docs/blood-guards.csv"), guards_sheet),
                         (Path("docs/blood-lookaround.csv"), lookaround_sheet),
                         (Path("docs/blood-backrefs.csv"), backref_sheet),
                         (Path("docs/blood-runs.csv"), run_sheet),
                         (Path("docs/blood-search.csv"), search_sheet),
                         (Path("docs/blood-followups.csv"), followups),
                         (Path("docs/data.js"), content), (Path("docs/cli.csv"), cli_table), (Path("docs/cpu-results.csv"), cpu_table), (Path("docs/utility-results.csv"), table),
                         (Path("docs/pattern-programs.csv"), Path("bench/micro-lex-programs.csv").read_text()),
                         (Path("docs/map-queries.csv"), map_table),
                         (Path("docs/sort-keys.csv"), sort_table),
                         (Path("docs/decimal-widths.csv"), field_table),
                         (Path("docs/scan-batches.csv"), scan_table),
                         (Path("docs/compare-batches.csv"), compare_table),
                         (Path("docs/proof-sets.csv"), set_table),
                         (Path("docs/proof-addition.csv"), comparison), (Path("docs/proof-sequences.csv"), lists),
                         (Path("docs/scale-builds.csv"), scale_table),
                         (Path("docs/chain-builds.csv"), chain_table),
                         (Path("docs/chain-process.csv"), process_table),
                         (Path("docs/chain-startup.csv"), startup_table),
                         (Path("docs/chain-select.csv"), selection_table),
                         (Path("docs/chain-registers.csv"), register_table),
                         (Path("docs/order-builds.csv"), order_table),
                         (Path("docs/incremental.csv"), edits_csv),
                         (Path("docs/dependencies.csv"), rechecks_csv),
                         (Path("docs/dispatch.csv"), dispatch_csv),
                         (Path("docs/session-results.csv"), timings), (Path("docs/worker-limits.csv"), sweep)):
        if "--check" in sys.argv:
            if path.read_text() != output:
                raise SystemExit(f"Stale {path}. Run make site.")
        else:
            path.write_text(output)


if __name__ == "__main__":
    main()
