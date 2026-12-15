"""Rebuild the window placement tables from the archived two-schedule reports."""
from collections import Counter
import json
from statistics import median

from . import padding_costs, padding_replay, padding_runs as study, padding_trace, two_fields
from ..contract import require


CLOCKS = {"wall_ns":"Launch through exit","prepared_ns":"Between markers"}
PEERS = [b for a,b in study.PAIRS if a=="Slop" and b!="OldSlop"]
LABELS = {"GCC":"GCC C","Clang":"Clang C","Rust":"Rust","Slop":"Slop"}


def label(name):
    base = name.removeprefix("Old")
    return ("Original " if base!=name else "")+LABELS[base]


def comparisons(reports,clock):
    cases = {}
    for name,report in reports.items():
        for key in report["inputs"]["packets"]:
            require(key not in cases,"duplicate input")
            rows = {(a,b):report["measurements"][clock][f"{key}/{a}/{b}"]
                    for a,b in study.PAIRS}
            cases[key] = (name,rows)
    return cases


def joint(rows):
    outcomes = {two_fields.verdict(rows["Slop",b]) for b in PEERS}
    if "slower" in outcomes:
        return "slower"
    return "faster" if outcomes=={"faster"} else "open"


def tally(values):
    counts = Counter(values)
    return " / ".join(str(counts[k]) for k in ("faster","open","slower"))


def summary(entries):
    lines = ["| Inputs | Against original Slop | Against all six | Median vs original Slop |",
             "| --- | ---: | ---: | ---: |"]
    def append(title,rows):
        prior = [r["Slop","OldSlop"] for r in rows]
        ratios = [p["ratio"] for pair in prior for p in pair]
        direct = tally(map(two_fields.verdict,prior))
        all_six = tally(map(joint,rows))
        lines.append(f"| {title} | {direct} | {all_six} | {median(ratios):.4f} |")
    for name in study.SEEDS:
        rows = [r for g,r in entries.values() if name==g]
        if rows:
            append(f"[{name}](history/window_padding/{name}.json)",rows)
    append("All 64 starts",[r for g,r in entries.values() if g.startswith("line")])
    append("All inputs",[r for _,r in entries.values()])
    lines.extend(["","| Numerator | Denominator | Faster / open / slower | Median ratio |",
                  "| --- | --- | ---: | ---: |"])
    for a,b in study.PAIRS:
        pairs = [r[a,b] for _,r in entries.values()]
        ratios = [p["ratio"] for pair in pairs for p in pair]
        counts = tally(map(two_fields.verdict,pairs))
        lines.append(f"| {label(a)} | {label(b)} | {counts} | {median(ratios):.4f} |")
    return lines


def interval(r):
    return f'{r["ratio"]:.4f} [{r["low"]:.4f}, {r["high"]:.4f}]'


def details(clocks,previous):
    lines = ["| Clock | Input | Numerator | Denominator | Schedule 1 | Schedule 2 | Decision |",
             "| --- | --- | --- | --- | ---: | ---: | --- |"]
    for clock,entries in clocks.items():
        for key in padding_trace.PREVIOUS if previous else sorted(entries):
            _,rows = entries[key]
            for (a,b),pair in rows.items():
                outcome = two_fields.verdict(pair)
                if previous:
                    if a!="Slop" or b not in ("OldSlop","Clang","OldClang"):
                        continue
                elif outcome!="slower":
                    continue
                lines.append(f"| {clock} | {key} | {label(a)} | {label(b)} | "
                             f"{interval(pair[0])} | {interval(pair[1])} | {outcome} |")
    return lines if len(lines)>2 else ["No slower comparisons cleared the rule."]


def placement(reports):
    stamps = next(iter(reports.values()))["build"]["programs"]
    traces = json.loads((study.DEST/"traces.json").read_bytes())
    lines = ["| Program | Executable bytes | Traced pairs | First 24 bytes cross a line |",
             "| --- | ---: | ---: | ---: |"]
    for program in study.PROGRAMS:
        visits = sum(row[program]["visits"] for row in traces.values())
        crosses = sum(row[program]["crosses"] for row in traces.values())
        lines.append(f'| {label(program)} | {stamps[program]["size"]:,} | {visits:,} | {crosses:,} |')
    return lines


def costs():
    saved = json.loads(padding_costs.DEST.read_bytes())["costs"]
    lines = ["| Program | User µs | System µs | Peak RSS KiB | Largest peak RSS KiB |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for program in study.PROGRAMS:
        u,s,r = (saved[program][key] for key in padding_costs.COUNTERS)
        lines.append(f'| {label(program)} | {u["median"]:,g} | {s["median"]:,g} | '
                     f'{r["median"]:,g} | {r["high"]:,} |')
    return lines


def hosts(reports):
    notes = [note for report in reports.values() for note in report["observations"]]
    lines = ["| Host warning or gap | Schedules |","| --- | ---: |"]
    for field in ("risks","gaps"):
        counts = Counter(item for note in notes for item in note[field])
        lines.extend(f"| `{key}` | {value} |" for key,value in sorted(counts.items()))
    return lines


def tables(reports):
    clocks = {title:comparisons(reports,key) for key,title in CLOCKS.items()}
    result = {title:summary(entries) for title,entries in clocks.items()}
    result["Earlier losses to Clang"] = details(clocks,True)
    result["All slower results"] = details(clocks,False)
    result["Operand positions and sizes"] = placement(reports)
    result["Process costs"] = costs()
    result["Host observations"] = hosts(reports)
    return {title:"\n".join(lines) for title,lines in result.items()}


if __name__=="__main__":
    for heading,table in tables(padding_replay.reports()).items():
        print("##",heading)
        print("\n"+table+"\n")
