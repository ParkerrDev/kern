"""Recompute both timing boundaries for comparison experiments."""
import argparse
import json
import lzma
from pathlib import Path
from statistics import median

from . import canonical, comparison_wall as wall, pair_replay, two_fields, word_summary as word
from ..contract import require

ROOT = pair_replay.COPY_TILES
DEST = ROOT/"wall.json.xz"
NAMES = (*word.STUDIES,"sweep","fields")
EXTRA = (("sweep","prepared","All 64 offsets"),("fields","prepared","Fields with markers"))


def paired(studies,root=ROOT,names=NAMES):
    require(studies.keys()==set(names),"wrong comparison studies")
    inner = {}
    for name,report in studies.items():
        original = wall.paired(report,name,root)
        inner[name] = original
        require(report["measurements"].keys()==original["measurements"].keys()==report["verdicts"].keys(),
                "different copy cases")
        for key,rows in report["measurements"].items():
            require(len(rows)==2 and two_fields.verdict(rows)==report["verdicts"][key],"different verdict")
            prior = original["measurements"][key]
            if key.startswith("process/"):
                require(rows==prior,"different process control")
            for total,inside in zip(rows,prior,strict=True):
                require(all(total[t]>=inside[t]>0 for t in ("kern_ns","peer_ns")),"bad clock boundary")
    return inner


def rates(studies,process,extra=EXTRA):
    lines = ["| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]

    def add(title,names,mode="prepared"):
        rows = [v for name in names for v in word.records(studies[name],mode).values()]
        ratios = [v["ratio"] for name in names for k,pair in studies[name]["measurements"].items()
                  if k.startswith(mode+"/") and k.endswith("/Prior") for v in pair]
        require(len(ratios)==2*len(rows),"wrong number of estimates")
        lines.append(word.tally(title,rows)+f" {median(ratios):.4f} |")

    for name,title in word.STUDIES.items():
        add(title,[name])
    add("**Original 304**",word.STUDIES)
    for name,mode,title in extra:
        add(title,[name],mode)
    if process:
        add("Fields without markers",["fields"],"process")
    return "\n".join(lines)


def exceptions(inner,outer,names=NAMES):
    lines = ["| Clock | Study | Input | Reference | Schedule 1 | Schedule 2 |",
             "| --- | --- | --- | --- | ---: | ---: |"]
    for clock,data in (("Process",outer),("Markers",inner)):
        for name in names:
            for key,result in sorted(data[name]["verdicts"].items()):
                mode,case,peer = key.split("/")
                if result!="slower" or (clock=="Markers" and mode=="process"):
                    continue
                times = data[name]["measurements"][key]
                values = [f"{r['ratio']:.4f} [{r['low']:.4f}, {r['high']:.4f}]" for r in times]
                label = "fields "+mode if name=="fields" else name
                lines.append("| "+" | ".join([clock,label,case,word.PEERS[peer],*values])+" |")
    return "\n".join(lines)


def tables(studies,root=ROOT,revision=ROOT):
    names,extra = NAMES,EXTRA
    if revision==pair_replay.PREFIX_HINTS:
        names += ("stride",)
        extra += (("stride","prepared","Changing alignment"),)
    inner = paired(studies,root,names)
    return (rates(studies,True,extra),wall.ratios(studies),rates(inner,False,extra),
            exceptions(inner,studies,names))


def load(root=ROOT):
    return json.loads(lzma.decompress((root/DEST.name).read_bytes()))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--replay",action="store_true")
    mode.add_argument("--export",type=Path,help="folder from pair_replay --export")
    cli.add_argument("--prefix-hints",action="store_true",help="use the 24-stride comparison study")
    args = cli.parse_args()
    root = pair_replay.PREFIX_HINTS if args.prefix_hints else ROOT
    if args.export:
        results = wall.compute(args.export,root)
        with lzma.open(args.export/DEST.name,"xb",preset=2) as output:
            output.write(canonical(results))
    else:
        results = load(root)
        if args.replay:
            require(results==wall.compute(root,root),"different process intervals")
    print(*tables(results,args.export or root,root),sep="\n\n")
