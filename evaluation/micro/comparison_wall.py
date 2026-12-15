"""Recompute spawn-to-exit intervals from the archived byte comparison trials."""
import argparse
from collections import Counter
import json
import lzma
from pathlib import Path
from statistics import median

from . import ROOT, argument_replay, canonical, digest, pair_replay, two_fields, word_summary
from .private_replay import PROGRAM_LIMIT
from ..contract import require

SOURCE = pair_replay.SELECTED_WORD
DEST = ROOT/"history/comparison_wall.json.xz"
EXTRAS = pair_replay.extra_studies(SOURCE)
STUDIES = argument_replay.STUDIES | EXTRAS


def wall_pairs(rows,cases,seed):
    # Validate the original field, launch permutations and every answer
    # before extracting another duration from those same observations.
    two_fields.pairs(rows,cases,seed)
    samples = {}
    fractions = {}
    for block,mode,key,times in rows:
        wall = {}
        for name,item in times:
            total,inside = item["wall_ns"],item["prepared_ns"]
            require(type(total) is int and total>0,"invalid process duration")
            if mode=="prepared":
                require(type(inside) is int and 0<inside<=total,"invalid marker duration")
                if block>=0:
                    fractions.setdefault((mode,key,name),[]).append(inside/total)
            else:
                require(mode=="process" and inside is None,"unexpected marker duration")
            wall[name] = total
        if block>=0:
            order = list(wall)
            for peer in two_fields.NAMES[1:]:
                samples.setdefault((mode,key,peer),[]).append(
                    (wall["Kern"],wall[peer],order.index("Kern")<order.index(peer)))
    return samples,{"/".join(k):median(v) for k,v in fractions.items()}


def schedule(archive,cases,seed,note):
    raw = archive.readline(PROGRAM_LIMIT)
    require(raw.endswith(b"\n") and note["seed"]==seed and digest(raw[:-1])==note["samples"],
            "changed raw schedule")
    samples,shares = wall_pairs(json.loads(raw),cases,seed)
    return two_fields.estimate(samples,seed),shares


def read_study(archive,name,study,source):
    raw = (source/(name+".json")).read_bytes()
    report = json.loads(raw)
    cases = study.programs()
    require(report["inputs"]["cases"]=={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()},
            "different study inputs")
    results = [schedule(archive,cases,seed,note) for seed,note in
               zip(study.SEEDS,report["observations"],strict=True)]
    cells = {k:[r[k] for r,_ in results] for k in results[0][0]}
    for k,values in cells.items():
        if k.startswith("process/"):
            require(values==report["measurements"][k],"process control drift")
    return dict(report_sha256=digest(raw),measurements=cells,marker_shares=[s for _,s in results],
                verdicts={k:two_fields.verdict(v) for k,v in cells.items()})


def compute(source=SOURCE,revision=SOURCE):
    extras = pair_replay.extra_studies(revision)
    generators = argument_replay.STUDIES | extras
    receipt = json.loads((source/"receipts.json").read_bytes())
    require(receipt["sha256"]==argument_replay.hashes(source),"changed shared archive")
    require(set(receipt)=={"bytes","sha256",*extras},"different study set")
    studies = {}
    for file,names in [("samples",list(argument_replay.STUDIES)),*((k,[k]) for k in extras)]:
        if file in extras:
            require(receipt[file]==pair_replay.files(source,file),"changed "+file+" archive")
        with lzma.open(source/(file+".xz"),"rb") as archive:
            for name in names:
                studies[name] = read_study(archive,name,generators[name],source)
                print(name,"process intervals checked",flush=True)
            require(not archive.read(1),"trailing samples")
    return studies


def paired(report,name,source=SOURCE):
    original = (source/(name+".json")).read_bytes()
    require(report["report_sha256"]==digest(original),"changed source report")
    return json.loads(original)


def totals(studies):
    require(set(studies)==set(STUDIES),"different studies")
    lines = ["| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    primary = []
    for name,title in word_summary.STUDIES.items():
        rows = list(word_summary.records(studies[name]).values())
        lines.append(word_summary.tally(title,rows))
        primary.extend(rows)
    require(len(primary)==304,"wrong primary case count")
    lines.append(word_summary.tally("**Original 304**",primary))
    for name,title in (("regroup","Earlier distributions, repeat"),("repeat","Changing positions, repeat"),
                       ("sweep","All 64 offsets"),("fields","Fields with markers")):
        lines.append(word_summary.tally(title,list(word_summary.records(studies[name]).values())))
    lines.append(word_summary.tally("Fields without markers",list(word_summary.records(studies["fields"],"process").values())))
    return "\n".join(lines)


def transitions(studies,names):
    counts = Counter()
    for name in names:
        before = word_summary.records(paired(studies[name],name))
        after = word_summary.records(studies[name])
        require(before.keys()==after.keys(),"different cases")
        counts.update((word_summary.joint(v),word_summary.joint(after[k])) for k,v in before.items())
    return counts


def comparison(studies):
    lines = ["| Inputs | Faster on both | Only between markers | Only for the process | Neither |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for title,keys in (("Original 304",word_summary.STUDIES),("All 64 offsets",["sweep"]),
                       ("Repeated groups",["regroup"]),("Repeated positions",["repeat"])):
        grid = transitions(studies,keys)
        both = grid["faster","faster"]
        inner = sum(n for (a,b),n in grid.items() if a=="faster")-both
        outer = sum(n for (a,b),n in grid.items() if b=="faster")-both
        neither = sum(grid.values())-both-inner-outer
        lines.append(f"| {title} | {both} | {inner} | {outer} | {neither} |")
    return "\n".join(lines)


def shares(studies):
    lines = ["| Inputs | Slop | Prior Slop | GCC C | Clang C | Rust |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    groups = dict(word_summary.STUDIES,regroup="Groups, repeat",repeat="Positions, repeat",
                  sweep="All 64 offsets",fields="Fields with markers")
    for name,title in groups.items():
        report = studies[name]
        cases = word_summary.records(report)
        keys = {f"prepared/{key}/{peer}" for key in cases for peer in two_fields.NAMES}
        rows = report["marker_shares"]
        require(len(rows)==2 and all(row.keys()==keys for row in rows),"missing marker shares")
        require(all(0<v<=1 for row in rows for v in row.values()),"invalid marker share")
        cells = []
        for peer in two_fields.NAMES:
            values = [row[f"prepared/{case}/{peer}"] for row in rows for case in cases]
            cells.append(f"{100*median(values):.2f}%")
        lines.append("| "+" | ".join([title,*cells])+" |")
    return "\n".join(lines)


def ratios(studies):
    lines = ["| Reference | Smallest | Median | Largest | Highest upper limit |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for peer,label in word_summary.PEERS.items():
        rows = [row for name in word_summary.STUDIES
                for key,pair in studies[name]["measurements"].items()
                if key.endswith("/"+peer) for row in pair]
        require(len(rows)==608,"wrong number of estimates")
        v = [r["ratio"] for r in rows]
        high = max(r["high"] for r in rows)
        lines.append(f"| {label} | {min(v):.4f} | {median(v):.4f} | {max(v):.4f} | {high:.4f} |")
    return "\n".join(lines)


def contrasts(studies):
    lines = ["| Input | Reference | Interval timed | Schedule 1 | Schedule 2 |",
             "| --- | --- | --- | ---: | ---: |"]
    for name,case,peer in (("offsets","211-packed-29","Clang"),("offsets","211-packed-29","Prior"),
                           ("sweep","557-sweep-50","Rust")):
        report = studies[name]
        for kind,results in (("Between markers",paired(report,name)),("Process",report)):
            rows = results["measurements"][f"prepared/{case}/{peer}"]
            values = [f"{r['ratio']:.4f} [{r['low']:.4f}, {r['high']:.4f}]" for r in rows]
            lines.append("| "+" | ".join([case,word_summary.PEERS[peer],kind,*values])+" |")
    return "\n".join(lines)


def tables(studies):
    return totals(studies),comparison(studies),shares(studies),ratios(studies),contrasts(studies)


def load():
    return json.loads(lzma.decompress(DEST.read_bytes()))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--replay",action="store_true")
    mode.add_argument("--export",type=Path)
    args = cli.parse_args()
    if args.export or args.replay:
        data = compute()
        if args.export:
            with lzma.open(args.export,"xb",preset=2) as output:
                output.write(canonical(data))
        else:
            require(data==load(),"different process results")
    else:
        data = load()
    print(*tables(data),sep="\n\n")
