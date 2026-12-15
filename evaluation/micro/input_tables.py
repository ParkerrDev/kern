"""Derive every timing and memory table for the page-aligned input report."""
from collections import Counter
from statistics import median

from . import copy_tiles, generate, input_costs as costs, input_pages as plan
from . import lookahead_replay, marker_memory, two_fields, word_summary as word
from ..contract import require

NAMES = {"records":"Earlier decisions","operations":"Eight operations"}


def rates(studies,by_size=False):
    lines = ["| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    def row(title,report,keys):
        rows = word.records(report)
        values = [r["ratio"] for key in keys for r in report["measurements"][f"prepared/{key}/Prior"]]
        lines.append(word.tally(title,[rows[key] for key in keys])+f" {median(values):.4f} |")
    if by_size:
        for n in plan.SIZES:
            row(f"{n:,} bytes",studies["operations"],[f"{op}-{n}" for op in generate.OPS])
    for name,title in NAMES.items():
        row(title,studies[name],list(word.records(studies[name])))
    return "\n".join(lines)


def gains(outer):
    report = outer["operations"]
    lines = ["| Operation | Bytes per operand | Schedule 1 | Schedule 2 |","| --- | ---: | ---: | ---: |"]
    for key,verdict in sorted(report["verdicts"].items()):
        _,case,peer = key.split("/")
        if peer=="Prior" and verdict=="faster":
            op,size = case.split("-")
            values = [interval(v) for v in report["measurements"][key]]
            lines.append(" | ".join(["| "+op,f"{int(size):,}",*values])+" |")
    return "\n".join(lines)


def interval(row):
    return f"{row['ratio']:.4f} [{row['low']:.4f}, {row['high']:.4f}]"


def builds(reports):
    lines = ["| Compilers | Schedule 1 | Schedule 2 | Decision |","| --- | ---: | ---: | --- |"]
    for key in ("Seek/Prior","Full/Prior","Seek/Full"):
        values = [report["build/"+key] for report in reports]
        result = two_fields.verdict(values)
        lines.append(" | ".join(["| "+key,*map(interval,values),"unresolved" if result=="open" else result])+" |")
    return "\n".join(lines)


def memory(runs,names=NAMES,count=56):
    sizes = ["| Program | Ready RSS | Done RSS | Ready PSS | Done PSS | Ready private | Done private |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    counts = ["| Marker | Reference | RSS | PSS | Private |","| --- | --- | ---: | ---: | ---: |"]
    med = [{(name,k):v for name in names for k,v in marker_memory.medians(run,name,stage).items()}
           for stage in range(2) for run in runs]
    require(all(len(m)==count and m.keys()==med[0].keys() for m in med),"missing memory case")
    for p,label in ({"Kern":"Slop"}|word.PEERS).items():
        values = [median(m[k][p][i] for m in med[start:start+2] for k in m)
                  for i in range(3) for start in (0,2)]
        sizes.append("| "+" | ".join([label,*[f"{v:,g}" for v in values]])+" |")
    for start,marker in ((0,"Ready"),(2,"Done")):
        for p,label in word.PEERS.items():
            cells = []
            for i in range(3):
                groups = Counter()
                for k in med[0]:
                    a,b = [m[k]["Kern"][i]-m[k][p][i] for m in med[start:start+2]]
                    groups["lower" if max(a,b)<0 else "higher" if min(a,b)>0 else
                           "same" if a==b==0 else "mixed"] += 1
                cells.append(" / ".join(str(groups[k]) for k in ("lower","same","higher","mixed")))
            counts.append("| "+" | ".join([marker,label,*cells])+" |")
    return "\n".join(sizes),"\n".join(counts)


def tables():
    inner,outer = lookahead_replay.load(costs.DEST,plan)
    data,compilers = costs.load()
    return (rates(outer,True),gains(outer),rates(inner),copy_tiles.exceptions(inner,outer,NAMES),
            builds(compilers),*memory(data["runs"]))


if __name__=="__main__":
    print(*tables(),sep="\n\n")
