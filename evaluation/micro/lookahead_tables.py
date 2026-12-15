"""Recreate the lookahead study counts, ratios and every loss."""
from statistics import median

from . import copy_tiles, lookahead, lookahead_replay, word_summary as word
from ..contract import require

LABELS = dict(stride="Earlier stride cases",early="Packed and alternating",sweep="All 64 starts",
              near="Around 1,024",far="Around 2,048")
TARGET = "981-stride-0"


def rates(studies):
    lines = ["| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for name,title in LABELS.items():
        report = studies[name]
        rows = list(word.records(report).values())
        values = [r["ratio"] for k,pair in report["measurements"].items()
                  if k.endswith("/Prior") for r in pair]
        require(len(values)==2*len(rows),"wrong number of estimates")
        lines.append(word.tally(title,rows)+f" {median(values):.4f} |")
    return "\n".join(lines)


def distances(studies):
    lines = ["| Stride | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for name,center in (("near",1024),("far",2048)):
        report = studies[name]
        cases = word.records(report)
        for offset in lookahead.DELTAS:
            step = center+offset
            keys = [k for k in cases if k.split("-")[2]==str(step)]
            require(len(keys)==12,"missing positions")
            ratios = [r["ratio"] for k in keys for r in report["measurements"][f"prepared/{k}/Prior"]]
            lines.append(word.tally(f"{step:,}",[cases[k] for k in keys])+f" {median(ratios):.4f} |")
    return "\n".join(lines)


def original(inner,outer):
    lines = ["| Clock | Peer | Schedule 1 | Schedule 2 | Result |",
             "| --- | --- | ---: | ---: | --- |"]
    for label,reports in (("Markers",inner),("Process",outer)):
        report = reports["stride"]
        for peer,title in word.PEERS.items():
            key = f"prepared/{TARGET}/{peer}"
            vs = report["measurements"][key]
            values = [f"{r['ratio']:.4f} [{r['low']:.4f}, {r['high']:.4f}]" for r in vs]
            lines.append("| "+" | ".join([label,title,*values,report["verdicts"][key]])+" |")
    return "\n".join(lines)


def tables(root=lookahead_replay.DEST):
    inner,outer = lookahead_replay.load(root)
    require(copy_tiles.paired(outer,root,tuple(LABELS))==inner,"mismatched clock pairs")
    return (original(inner,outer),rates(inner),distances(inner),rates(outer),
            copy_tiles.exceptions(inner,outer,tuple(LABELS)))


if __name__=="__main__":
    print(*tables(),sep="\n\n")
