"""Report the effects of the two prefetch policies on matched layouts."""
import json
from statistics import median

from . import copy_tiles, hint_trace, stride_lines, word_summary as word
from ..contract import require

ROOT = hint_trace.ROOT
NAMES = (*copy_tiles.NAMES,"stride")


def endpoints(traces):
    lines = ["| Build | Compact records | Future records | Prefix spans two lines | Hints issued | Records without hints |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name,title in (("Prior","Prior Slop"),("Kern","Slop")):
        rows = [r[name] for r in traces["rows"].values()]
        values = [sum(r[k] for r in rows) for k in
                  ("records","future","split_prefixes","instructions","skipped")]
        lines.append("| "+title+" | "+" | ".join(f"{v:,}" for v in values)+" |")
    return "\n".join(lines)


def locations(inner,outer):
    lines = ["| Clock and positions | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for clock,studies in (("Markers",inner),("Process",outer)):
        def add(title,suite,keys):
            rows = word.records(studies[suite])
            ratios = [v["ratio"] for key in keys for v in
                      studies[suite]["measurements"][f"prepared/{key}/Prior"]]
            result = word.tally(clock+", "+title,[rows[k] for k in keys])
            lines.append(result+f" {median(ratios):.4f} |")

        layout = list(word.records(studies["sweep"]))
        for label,low,high,count in [("one line",0,40,41),("third word may cross",41,48,8),
                                     ("first load crosses",49,63,15)]:
            keys = [k for k in layout if low<=(int(k.split("-")[-1])+16)%64<=high]
            require(len(keys)==count,"unexpected line placement")
            add(label,"sweep",keys)
        for residue in stride_lines.RESIDUES:
            keys = [f"{width}-stride-{residue}" for width in stride_lines.WIDTHS]
            add(f"stride mod 64 = {residue}","stride",keys)
    return "\n".join(lines)


def follow_up(inner,outer):
    previous = word.records(word.read(copy_tiles.ROOT,"sweep"))
    changes = sorted(k for k,row in previous.items() if row["Prior"]=="slower")
    lines = ["| Earlier regression | Clock | Schedule 1 | Schedule 2 | Verdict vs prior Slop |",
             "| --- | --- | ---: | ---: | --- |"]
    for key in changes:
        for clock,report in (("Markers",inner["sweep"]),("Process",outer["sweep"])):
            pair = report["measurements"][f"prepared/{key}/Prior"]
            values = [f"{r['ratio']:.4f} [{r['low']:.4f}, {r['high']:.4f}]" for r in pair]
            verdict = word.records(report)[key]["Prior"]
            lines.append("| "+" | ".join([key,clock,*values,verdict])+" |")
    return "\n".join(lines)


def tables(studies):
    inner = copy_tiles.paired(studies,ROOT,NAMES)
    traces = json.loads((ROOT/"traces.json").read_bytes())
    return endpoints(traces),locations(inner,studies),follow_up(inner,studies)


if __name__=="__main__":
    print(*tables(copy_tiles.load(ROOT)),sep="\n\n")
