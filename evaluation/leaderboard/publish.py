"""Build the static leaderboard without live network requests or new measurements."""
import argparse
import collections
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluation.quorum import run as quorum
from evaluation.matched.report import publish as publish_matched

BASE = Path("evaluation/leaderboard")
SITE = Path("docs")
SOURCE = "https://github.com/ParkerrDev/metal-lang/blob/master/"
PLB = "https://github.com/attractivechaos/plb2/blob/1181b3b83fea52ee85a66548845f8bf92e33fb67/README.md#table"
REVISION = "2e0ef238f6e917f1f2b92259716647fc9d82693b"
DEC15 = "3ad8a621e75e7c51b71da88f8f84afaedfde9497"
TASKS = ["Startup", "Recurrence", "Euclid", "Prime sieve", "Byte stream"]


def rows(file):
    with (SITE/file).open() as f:
        return list(csv.DictReader(f))


def check_sample(data, rounds=15, *, classic=False, zed=False, controls=False, binary_gcd=False, strided=False, periodic=False, batched=False):
    if data["tasks"] != TASKS or data["rounds"] != rounds or data["warmup"] != 2:
        raise ValueError("unexpected experiment design")
    names = data["entries"]
    field = {"C", "C++", "Kern", "Rust", "Go", "Java", "Swift", "JavaScript", "Python", "Lua", "Ruby"}
    if not classic:
        field.update(("Pomarlang", "Kova"))
    if zed:
        field.add("Zed")
    if controls:
        field.update(("Tuned C gcc", "Tuned C clang"))
        if binary_gcd:
            field.update(f"Tuned C binary{width} {cc}" for width in (32, 64) for cc in ("gcc", "clang"))
            if strided:
                field.update(("Tuned C strided gcc", "Tuned C strided clang"))
                if periodic:
                    field.update(f"Tuned C periodic{n} {cc}" for n in (8, 16) for cc in ("gcc", "clang"))
                    if batched:
                        field.update(("Tuned C batched gcc", "Tuned C batched clang"))
    if set(names) != field:
        raise ValueError("unexpected field")
    if not all(isinstance(v["tokens"], int) and v["tokens"]>0 for v in names.values()):
        raise ValueError("invalid source length")
    for path, expected in [(v["source"], v["sha256"]) for v in names.values()] + [
            ("evaluation/distance/measure.c", data["timer_sha256"])]:
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"changed measured source {path}")
    expected = {(block, task, name) for block in range(-2, rounds) for task in range(5) for name in names}
    for block, task, name, wall, cpu, rss in data["runs"]:
        if not all(math.isfinite(v) and v > 0 for v in [wall, cpu, rss]):
            raise ValueError("invalid measurement")
        expected.remove((block, task, name))
    if expected:
        raise ValueError("incomplete blocks")


def check_quorum(data, core):
    expected = [list(pair) for pair in quorum.jobs()]
    if ([r[:2] for r in data["runs"]] != expected or data["seed"] != quorum.SEED or
            data["warmup"] != quorum.WARMUP or data["rounds"] != quorum.ROUNDS or
            data["raft"] != quorum.REVISION or data["raft_sha256"] != quorum.RAFT_SHA256 or
            data["metal_sha256"] != core["kern_sha256"] or data["cpu"] != core["cpu"] or
            data["artifacts"]["timer"] != core["meter_sha256"] or
            data["programs"] != {"Metal": ["metal"], "Pomarlang": ["pomar"], "Kova": ["decisions"],
                                 "Kova Raft": ["decisions", "raft"]} or not data["host_observation"]["sha256"]):
        raise ValueError("unexpected quorum experiment")
    if data["sources"] != {str(p): quorum.sha(p.read_bytes()) for p in [*quorum.SOURCES, quorum.TIMER]}:
        raise ValueError("changed quorum sources")
    if any(len(r) != 5 or not all(math.isfinite(v) and v > 0 for v in r[2:]) for r in data["runs"]):
        raise ValueError("invalid quorum measurement")


def program_study():
    def table(name, keys, expected):
        result = []
        for row in rows(name):
            for k in keys:
                row[k] = float(row[k])
                if not math.isfinite(row[k]) or row[k] < 0:
                    raise ValueError(f"invalid {name} value for {k}")
            result.append(row)
        if len(result) != expected:
            raise ValueError(f"incomplete {name}")
        return result

    costs = table("program-costs.csv", ["Build", "Startup", "Single", "Batch", "Large",
                  "o200k_base", "cl100k_base", "p50k_base"], 288)
    for row in costs:
        if hashlib.sha256(Path(row["source"]).read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("source changed for "+row["source"])
    return dict(costs=costs,
                means=table("program-means.csv", ["mean", "median", "p90"], 432),
                pairs=table("program-pairs.csv", ["ratio", "low", "high"], 25),
                conditions="Both main sessions recorded CPU and I/O pressure and increases in CPU throttle counters.")


def catalog(data, directory, *, core_only=False):
    raw = SOURCE + str(directory/"results.json")
    results = []

    def add(area, task, metric, unit, field, file, note):
        numbers = [[name, float(value)] for name, value in field.items() if value not in (None, "")]
        if len(numbers) < 2 or not all(math.isfinite(x) and x > 0 for _, x in numbers):
            raise ValueError((area, task, metric, numbers))
        results.append(dict(area=area, task=task, metric=metric, unit=unit, rows=numbers, file=file, note=note))

    def columns(area, file, key, cols, note):
        for col, metric, unit in cols:
            groups = collections.defaultdict(dict)
            for row in rows(file):
                task, name = key(row)
                if name in groups[task]:
                    raise ValueError((file, task, name))
                groups[task][name] = row[col]
            for task, field in groups.items():
                add(area, task, metric, unit, field, file, note)

    wall = ("wall_ms", "Wall time", "ms")
    cpu = ("cpu_ms", "CPU time", "ms")
    peak = ("peak_kib", "Peak RSS", "KiB")
    size = ("executable_bytes", "Binary size", "B")
    tokens = ("source_tokens", "Source length", "tokens")
    for i, task in enumerate(TASKS):
        for index, (_, metric, unit) in enumerate([wall, cpu, peak], start=3):
            field = {name:median(r[index] for r in data["runs"] if r[0]>=0 and r[1]==i and r[2]==name)
                     for name in data["entries"]}
            add("Core suite", task, metric, unit, field, raw,
                "15 shuffled blocks on one Linux CPU. Each sample includes process launch, input and output.")
    add("Core suite", "Complete driver", "Source length", "tokens",
        {k:v["tokens"] for k,v in data["entries"].items()}, raw,
        "o200k_base counts the entire five-task source file, including error handling. Libraries are excluded.")

    if core_only:
        return results

    columns("Driver tokens", "driver-tokens.csv", lambda r: (r["encoding"], r["implementation"]),
            [tokens, ("unindented_tokens", "Without indentation", "tokens")],
            "One file per entry covers all five jobs. Compact Metal passed the same 45 inputs with a "
            "larger buffer. Only the timed version counts toward the index. The formatting check strips "
            "leading spaces and tabs per line. Neither measure includes agent retries or tool calls.")

    costs = {key: (metric, unit) for key, metric, unit in (wall, cpu, peak)}
    for task, file in (("First run", "results.json"), ("Repeat", "repeat.json")):
        path = quorum.HERE / file
        report = json.loads(path.read_text())
        check_quorum(report, data)
        for index, (_, metric, unit) in enumerate((wall, cpu, peak), start=2):
            field = {name: median(row[index] for row in report["runs"] if row[0] >= 0 and row[1] == name)
                     for name in quorum.NAMES}
            add("Raft quorum", task, metric, unit, field, SOURCE + str(path),
                "65,536 decisions with seven voters. Kova Raft calls the library. The other three select "
                "the fourth largest index directly. All outputs matched. Medians of 15 launches including "
                "I/O. No disk replication or network. Host pressure and throttling recorded.")
    for row in rows("blood-utilities.csv"):
        task = row["workload"].replace("_", " ").capitalize()
        add("Metal and Blood", task, *costs[row["metric"]],
            {"Kern": row["sloplang_median"], "Blood": row["blood_median"]}, "blood-utilities.csv",
            f"{row['rounds']} paired runs per utility. The CSV includes simultaneous 95% intervals for the ratios.")

    with (BASE/"plb2.csv").open() as f:
        external = list(csv.DictReader(f))
    for key, task in [("queens","15 queens"), ("matrix","Matrix multiplication"), ("sudoku","Sudoku"),
                      ("overlap","Interval overlap")]:
        field = {f"{r['language']} · {r['runtime']} {r['version']}".replace("·  ","· "):r[key]
                 for r in external}
        if len(field) != 34:
            raise ValueError("incomplete PLB2 import")
        add("Apple M1", task, "Elapsed", "s", field, PLB,
            f"External PLB2 snapshot, Apple M1. {sum(bool(v) for v in field.values())} of 34 entries reported. "
            "Some slow cases ran once. Different versions and hardware exclude these times from the index.")

    matched = json.loads(Path("bench/matched.json").read_text())
    for task, images in matched["images"].items():
        for index, metric, unit, factor in [(3,"Build time","ms",1e6),(4,"Launch","µs",1e3),(5,"Output RSS","KiB",1)]:
            observations = collections.defaultdict(list)
            for row in matched["runs"]:
                if row[0]>=0 and row[1]==task and row[index] is not None:
                    observations[row[2]].append(row[index]/factor)
            add("Small programs", task.title(), metric, unit, {k:median(v) for k,v in observations.items()},
                SOURCE+"bench/matched.json", "Three tiny CLI programs. 31 blocks with prepared dependencies, "
                "7 output-time RSS readings. Strict includes Kern law checks. Scripts have no build time.")
        add("Small programs", task.title(), "Binary size", "B",
            {k:v["bytes"] for k,v in images.items() if "bytes" in v and matched["commands"][k][0] not in ["lua","ruby","python3"]},
            SOURCE+"bench/matched.json", "Executable only. Shared libraries and installed runtimes are excluded.")
    columns("Source tokens", "tokenizers.csv",
            lambda r:(r["task"].title()+" · "+r["encoding"], r["implementation"]), [tokens],
            "Three public toy tasks. Each encoding counts the same source. Strict includes external laws. "
            "Retries, prompts and agent cost are outside this count.")
    columns("Edit distance", "levenshtein-field.csv",
            lambda r:(r["pairs"]+" word pairs", r["implementation"]), [wall,cpu,peak],
            "Three rounds. All answers matched. Algorithms and buffering differ across these 22 implementations.")
    for file, variant in [("levenshtein-words.csv","Word operations"), ("levenshtein-oriented.csv","Pair direction")]:
        builds = collections.defaultdict(dict)
        for row in rows(file):
            for key, metric, unit in [("warm_build_ms","Warm build","ms"),("warm_build_cpu_ms","Build CPU","ms"),
                                      ("warm_build_peak_kib","Build RSS","KiB"),size,tokens]:
                field = builds[metric,unit]
                if field.setdefault(row["implementation"],row[key]) != row[key]:
                    raise ValueError("one build must serve both inputs")
        for (metric,unit),field in builds.items():
            add("Edit distance builds",variant,metric,unit,field,file,
                "Separate build study. One entry per variant across both input sizes. "
                "Cached dependencies and bundling differ. Bytes cover the file only.")
    for problem in ["addition","sequences","sets"]:
        columns("Proofs", f"proof-{problem}.csv", lambda r:(problem.title(), r["checker"]),
                [wall,cpu,peak,tokens,("source_bytes","Source bytes","B")],
                "30 blocks per checker for this proposition. Different foundations and proof libraries. "
                "A short checking time cannot establish soundness.")
    columns("CLI tools","cli.csv",lambda r:(r["workload"].capitalize()+" · "+r["rounds"]+" rounds",r["implementation"]),
            [("median_ms","Wall time","ms"),("median_cpu_ms","CPU time","ms")],
            "Whole tools with different thread counts and features. Some Kern parsers assume fixed schemas. "
            "No language-wide inference.")
    columns("CLI scheduling","utility-results.csv",
            lambda r:(r["case"].capitalize()+(" · single job" if r["tool"].endswith(" -j1") else " · defaults"),
                      r["tool"].removesuffix(" -j1")), [wall,cpu,("sampled_tree_pss_kib","Tree PSS","KiB"),
                      ("sampled_tree_rss_kib","Tree RSS","KiB")],
            "Search and file discovery. Tree memory is sampled, so brief peaks can be missed. "
            "Default scheduling and one-job settings are separate.")
    for file, key, cost, note in [
            ("cli.csv","implementation",("peak_rss_median_kib","Peak RSS","KiB"),
             "Seven rounds. The tools may use different numbers of workers. Process RSS excludes shared-tree accounting."),
            ("utility-results.csv","tool",size,
             "Standalone file sizes. Shared dependencies and external commands are excluded.")]:
        for task in dict.fromkeys(r.get("workload",r.get("case")) for r in rows(file)):
            field = {r[key]:r[cost[0]] for r in rows(file) if r.get("workload",r.get("case"))==task
                     and r[cost[0]] and not r[key].endswith(" -j1")}
            if field:
                group = "CLI tools" if key=="implementation" else "CLI scheduling"
                add(group,task.capitalize()+(" · 7 rounds" if key=="implementation" else " · defaults"),
                    *cost[1:],field,file,note)
    for file, area in [("cpu-results","Operations"),("decimal-widths","Parsing"),
                       ("map-queries","Map lookups"),("sort-keys","Sorting")]:
        grouped = collections.defaultdict(dict)
        for row in rows(file+".csv"):
            if row["baseline"] == "Previous":
                continue
            task = row.get("operation",row.get("distribution")).replace("_"," ").capitalize()
            case = f"{task} · {int(row['input_bytes']):,} B"
            field = grouped[case,row["mode"]]
            field[row["baseline"]] = row["baseline_median_us"]
            if field.setdefault("Kern",row["kern_median_us"]) != row["kern_median_us"]:
                raise ValueError("mismatched shared baseline")
        for (task,mode), field in grouped.items():
            add(area,task,"Whole process" if mode=="process" else "Prepared","µs",field,file+".csv",
                "30 paired blocks. Prepared and whole-process timings have different boundaries. "
                "Source CSV includes simultaneous intervals for paired ratios, distinct from these medians.")
    grouped = collections.defaultdict(dict)
    for row in rows("chain-registers.csv"):
        if row["baseline"] == "Previous":
            continue
        field = grouped[row["case"], row["metric"]]
        field[row["baseline"]] = row["baseline_median"]
        field["Kern"] = row["kern_median"]
    for (case, metric), field in grouped.items():
        if len(field)<2:
            continue
        count = {"0066":"1,000", "0070":"10,000", "0074":"100,000"}[case[-4:]]
        add("Scale",count+" functions","Launch" if metric=="ms" else "Peak RSS",
            "ms" if metric=="ms" else "KiB",field,"chain-registers.csv",
            "30 paired launches of generated lookup chains. Timed-out configurations have no launch result. "
            "Compiler flags identify separate entries.")
    return results


def read_pair(directory, *, historical=False, classic=False, zed=False):
    data, repeat = (json.loads((directory/file).read_text()) for file in ("results.json", "repeat.json"))
    for report in (data, repeat):
        check_sample(report, classic=classic, zed=zed)
        if not historical:
            if not report.get("host_observation", {}).get("sha256"):
                raise ValueError("missing host observation")
            if report["entries"]["Kern"]["version"] != "sha256:" + report["kern_sha256"]:
                raise ValueError("compiler digest mismatch")
    varying = {"entries", "runs", "date", "host_observation"}
    if historical:
        varying.add("kern_sha256")
    if any(repeat[k] != v for k, v in data.items() if k not in varying):
        raise ValueError("different repeat conditions or inputs")
    for name, entry in data["entries"].items():
        changed = {k for k,v in entry.items() if repeat["entries"][name][k]!=v}
        if changed - {"bytes", "artifact_sha256", *({"version"} if name=="Kern" else set())}:
            raise ValueError(f"changed repeat setup for {name}")
    if [r[:3] for r in repeat["runs"]] != [r[:3] for r in data["runs"]]:
        raise ValueError("different repeat order")
    return data, repeat


def main(check):
    data, repeat = read_pair(BASE, zed=True)
    suites = catalog(data, BASE)
    editions = {}
    for name, folder in [("thirteen", "thirteen"), ("original", "standard"), ("dec15", "2026-12-15"),
                         ("dec15-original", "2026-12-15/standard"), ("archive", "2026-12-13")]:
        directory = BASE / folder
        sample, again = read_pair(directory, historical=name == "archive", classic=name not in ("original", "thirteen"))
        if name in ("original", "thirteen"):
            for key in ["inputs", "seed", "cpu", "kern_sha256", "meter_sha256", "date"]:
                if data[key] != sample[key]:
                    raise ValueError(f"different source comparison conditions for {key}")
        revision = DEC15 if name.startswith("dec15") else REVISION if name != "archive" else sample["entries"]["Kern"]["version"]
        editions[name] = dict(sample=sample, repeat=again, folder=folder, revision=revision,
                              core=catalog(sample, directory, core_only=True))
    payload = dict(sample=data, repeat=repeat, catalog=suites, editions=editions, revision=REVISION,
                   field=program_study())
    out = "const languageData = " + json.dumps(payload, separators=(",",":"), allow_nan=False) + ";\n"
    path = SITE/"leaderboard-data.js"
    if check:
        if path.read_text() != out:
            raise SystemExit("Refresh with python3 evaluation/leaderboard/publish.py")
    else:
        path.write_text(out)
    publish_matched(check)
    print(f"{len(suites)} comparisons, {sum(len(s['rows']) for s in suites)} values")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
