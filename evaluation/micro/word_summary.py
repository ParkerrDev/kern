"""Rebuild the result tables for the selected-word comparison study."""
from collections import Counter
import json
from statistics import geometric_mean

from . import pair_replay, two_fields
from ..contract import require

ROOT = pair_replay.SELECTED_WORD
PEERS = dict(Prior="Prior Slop",GCC="GCC C",Clang="Clang C",Rust="Rust")
STUDIES = dict(windows="Windows",records="Batches",edges="Uneven lengths",groups="Earlier distributions",
               ranges="Wider records",switches="Changing positions",offsets="Matched offsets")
DIRECTIONS = ("faster","open","slower")


def read(folder,name):
    return json.loads((folder/(name+".json")).read_bytes())


def records(report,mode="prepared"):
    result = {}
    for key,rows in report["measurements"].items():
        kind,case,peer = key.split("/")
        if kind==mode:
            require(peer in PEERS and len(rows)==2,"unexpected comparison")
            cell = two_fields.verdict(rows)
            require(cell==report["verdicts"][key],"verdict differs from intervals")
            result.setdefault(case,{})[peer] = cell
    require(result and all(set(row)==set(PEERS) for row in result.values()),"missing peer")
    return result


def joint(row):
    values = [row[key] for key in ("GCC","Clang","Rust")]
    if "slower" in values:
        return "slower"
    return "open" if "open" in values else "faster"


def tally(title,rows):
    def cell(values):
        counts = Counter(values)
        return " / ".join(str(counts[d]) for d in DIRECTIONS)
    cells = [cell(row[peer] for row in rows) for peer in PEERS]
    return "| "+" | ".join([title,*cells,cell(map(joint,rows))])+" |"


def comparison():
    lines = ["| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    earlier = pair_replay.SUFFIX_RETRY
    first = []
    repeated = []
    again = {"switches":"repeat","groups":"regroup"}
    reruns = []
    transitions = Counter()
    for name,title in STUDIES.items():
        orig = records(read(earlier,name))
        new = records(read(ROOT,name))
        require(orig.keys()==new.keys(),"case set changed")
        lines.append(tally(title,list(new.values())))
        first.extend(new.values())
        transitions.update((joint(orig[k]),joint(v)) for k,v in new.items())
        if name in again:
            replay = records(read(ROOT,again[name]))
            require(replay.keys()==new.keys(),"repeat changed cases")
            reruns.append(tally(title+", repeat",list(replay.values())))
            repeated.extend(replay.values())
        else:
            repeated.extend(new.values())
    require(len(first)==len(repeated)==304,"wrong count")
    lines.append(tally("**Original 304**",first))
    lines.extend(reruns)
    lines.append(tally("304 using both repeats",repeated))
    for mode in ("process","prepared"):
        lines.append(tally("Fields, "+mode,list(records(read(ROOT,"fields"),mode).values())))
    lines.extend(["","| Earlier joint result | Now faster | Now open | Now slower |","| --- | ---: | ---: | ---: |"])
    for d in DIRECTIONS:
        lines.append("| "+d.capitalize()+" | "+" | ".join(str(transitions[d,k]) for k in DIRECTIONS)+" |")
    return "\n".join(lines)


def sweep():
    report = read(ROOT,"sweep")
    cases = records(report)
    require(set(cases)=={f"557-sweep-{i}" for i in range(64)},"missing offset")
    lines = ["| Reference | Faster | Open | Slower | Schedule 1 | Schedule 2 |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for peer,label in PEERS.items():
        counts = Counter(row[peer] for row in cases.values())
        values = [report["measurements"]["prepared/"+key+"/"+peer] for key in cases]
        means = [geometric_mean(v[i]["ratio"] for v in values) for i in (0,1)]
        cells = [str(counts[d]) for d in DIRECTIONS]+[f"{m:.4f}" for m in means]
        lines.append("| "+" | ".join([label,*cells])+" |")
    counts = Counter(map(joint,cases.values()))
    lines.append("| Joint | "+" | ".join(str(counts[d]) for d in DIRECTIONS)+" | | |")
    return "\n".join(lines)


def exceptions():
    lines = ["| Study | Input | Reference | Schedule 1 | Schedule 2 |",
             "| --- | --- | --- | --- | --- |"]
    for name in (*STUDIES,"repeat","regroup","sweep","fields"):
        report = read(ROOT,name)
        for key,cell in sorted(report["verdicts"].items()):
            mode,case,peer = key.split("/")
            if cell!="slower" and not (peer=="Prior" and cell=="faster"):
                continue
            title = name if name!="fields" else "fields "+mode
            values = [f"{v['ratio']:.4f} [{v['low']:.4f}, {v['high']:.4f}]"
                      for v in report["measurements"][key]]
            lines.append("| "+" | ".join([title,case,PEERS[peer],*values])+" |")
    return "\n".join(lines)


if __name__=="__main__":
    print(comparison(),sweep(),exceptions(),sep="\n\n")
