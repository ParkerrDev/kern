"""Derive the two clock comparisons and the guard coverage from the same cases."""
from collections import Counter
import json
from statistics import median

from . import copy_tiles, input_tables, lookahead_replay as replay, split_costs, split_hints as plan
from . import two_fields, word_summary as word
from ..contract import require

GROUPS = {
    "early":"Packed and alternating", "near":"Around 1,024", "far":"Around 2,048",
    "stride":"Earlier strides", "sweep":"All 64 starts",
    "short":"New short records", "long":"New long records",
}
FRESH = {"short","long"}


def coverage():
    traces = json.loads((plan.DEST/"traces.json").read_bytes())
    require(len(traces)==280,"wrong trace set")
    return {key for key,v in traces.items() if v["Kern"]["probes"]}


def rates(reports,probed):
    lines = ["| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    entries = {}
    def append(label,keys):
        rows = [entries[k][0] for k in keys]
        values = [r["ratio"] for k in keys for r in entries[k][1]]
        lines.append(word.tally(label,rows)+f" {median(values):.4f} |")
    for name,title in GROUPS.items():
        report = reports[name]
        keys = []
        for key,row in word.records(report).items():
            full = name+"/"+key
            entries[full] = row,report["measurements"][f"prepared/{key}/Prior"]
            keys.append(full)
        append(title,keys)
    require(len(entries)==280 and probed<=entries.keys(),"unknown trace")
    for fresh,label in ((False,"Earlier"),(True,"New")):
        keys = {key for key in entries if (key.split("/")[0] in FRESH)==fresh}
        append(label+", probe on",keys&probed)
        append(label+", probe off",keys-probed)
    append("All inputs",entries)
    return "\n".join(lines)


def previous_losses(inner):
    lines = ["| Earlier loss | Reference | Schedule 1 | Schedule 2 | Result |",
             "| --- | --- | ---: | ---: | --- |"]
    for name in GROUPS:
        if name in FRESH:
            continue
        earlier = word.read(replay.DEST,name)
        report = inner[name]
        require(earlier["inputs"]["cases"]==report["inputs"]["cases"],"different repeat")
        for key,prior in sorted(word.records(earlier).items()):
            for peer in ("GCC","Clang","Rust"):
                if prior[peer]!="slower":
                    continue
                for p in ("Prior",peer):
                    ref = f"prepared/{key}/{p}"
                    decisions = report["measurements"][ref]
                    values = [f"{r['ratio']:.4f} [{r['low']:.4f}, {r['high']:.4f}]" for r in decisions]
                    lines.append("| "+" | ".join([key,word.PEERS[p],*values,two_fields.verdict(decisions)])+" |")
    return "\n".join(lines)


def controls(inner,probed):
    lines = ["| Differences in third word | Starts | Probe cases | Prior Slop | Median vs prior |",
             "| --- | --- | ---: | ---: | ---: |"]
    for late,part in enumerate(("None","One third","Two thirds","All")):
        for starts in ((24,33),(25,32)):
            keys = [(k,key) for k in FRESH for key in word.records(inner[k])
                    if f"-late{late}-" in key and int(key.split("-")[-1]) in starts]
            require(len(keys)==8,"incomplete controls")
            active = sum(k+"/"+key in probed for k,key in keys)
            rows = [inner[k]["measurements"]["prepared/"+key+"/Prior"] for k,key in keys]
            counts = Counter(map(two_fields.verdict,rows))
            value = median(r["ratio"] for pair in rows for r in pair)
            cell = " / ".join(str(counts[v]) for v in word.DIRECTIONS)
            lines.append(f"| {part} | {starts[0]} and {starts[1]} | {active} | {cell} | {value:.4f} |")
    return "\n".join(lines)


def tables():
    inner,outer = replay.load(plan.DEST,plan)
    selected = coverage()
    data,times = split_costs.load()
    verdict = two_fields.verdict(times)
    interval = " | ".join(map(input_tables.interval,times))
    builds = ("| Compiler times | Schedule 1 | Schedule 2 | Result |\n"
              "| --- | ---: | ---: | --- |\n"
              f"| Slop / prior Slop | {interval} | {verdict} |")
    return (previous_losses(inner),rates(inner,selected),controls(inner,selected),
            rates(outer,selected),copy_tiles.exceptions(inner,outer,GROUPS),builds,
            *input_tables.memory(data["runs"],GROUPS,280))


if __name__=="__main__":
    print(*tables(),sep="\n\n")
