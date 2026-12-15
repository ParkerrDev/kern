"""Repeat WebKit in both orders and keep a public record of power policy changes."""
import argparse
from contextlib import contextmanager
import json
import os
import sys
from pathlib import Path

from build import SRC
from counter_memory import identity
import exit_runs as runs
import scan_report as r

HERE = runs.probes.HERE/"review"
ENGINES = ("webkit",)
TAGS = ("compiled","repeat","review")


def sources():
    return {**runs.sources(),"exit_review.py":identity((SRC/"exit_review.py").read_bytes())}


@contextmanager
def limited():
    saved = r.p.ENGINES
    try:
        r.p.ENGINES = ENGINES
        yield
    finally:
        r.p.ENGINES = saved


def order(sample):
    return [(side,engine) for side in r.p.SIDES for engine in sample["engines"][side]]


def summarize(tag):
    # Audit the local observations before exporting only the sampling
    # boundaries and power changes. No process records are published.
    sys.path.insert(0,str(Path.cwd()))
    from evaluation.observe.report import audit
    folder = runs.probes.HERE/tag
    host = audit(folder/"host.json")
    sample = r.read(folder/"runs.json")
    if any(host[key]!=value for key,value in sample["conditions"].items()):
        raise ValueError("Changed observation summary")
    trials = []
    for i,((side,engine),row) in enumerate(zip(order(sample),host["trials"],strict=True)):
        if not row["completed"] or row["block"]!=i or row["case"]!="row scans":
            raise ValueError("Incomplete host trial")
        trials.append(dict(side=side,engine=engine,intervals=row["intervals"]))
    changes = [dict(row) for row in host["changes"]]
    for row in changes:
        if row["field"]=="profile":
            row["value"] = host["intervals"][row["sample"]-1]["profile"]
    return dict(samples=host["samples"],initial=host["initial"]["profile"],
                changes=changes,trials=trials,trace_sha256=host["trace_sha256"])


def validate_windows(records,samples):
    if list(records)!=list(TAGS):
        raise ValueError("Missing host timeline")
    for tag,info in records.items():
        data = samples[tag]
        count = info["samples"]
        if count!=data["conditions"]["samples"] or len(bytes.fromhex(info["trace_sha256"]))!=32:
            raise ValueError("Changed trace reference")
        end = 0
        for (side,engine),row in zip(order(data),info["trials"],strict=True):
            a,b = row["intervals"]
            if (side,engine)!=(row["side"],row["engine"]) or not end<=a<=b<count:
                raise ValueError("Invalid schedule window")
            end = b
        previous = 0
        profile = info["initial"]
        fields = set()
        for change in info["changes"]:
            point = change["sample"]
            if not max(1,previous)<=point<count:
                raise ValueError("Invalid change sample")
            previous = point
            if change["field"]=="profile":
                if profile==change["value"]:
                    raise ValueError("Duplicate profile")
                profile = change["value"]
            fields.add(change["field"]+"_changed")
        flags = {s for s in data["conditions"]["risks"] if s.endswith("_changed")}
        if fields!=flags:
            raise ValueError("Missing host change")


def validate(root,samples,build,versions):
    data = samples["review"] = r.read(root/"review/runs.json")
    with limited():
        r.check_run(data,versions,runs.NAMES,runs.MODES,sources,runs.ROUNDS,False)
    if data["modules"]!=build["modules"]:
        raise ValueError("Changed review drivers")
    for side,engine in order(data):
        trial = data["engines"][side][engine]
        if any(samples[tag]["engines"][side][engine]==trial for tag in TAGS[:-1]):
            raise ValueError("Reused review timings")
    records = r.read(root/"review/windows.json")
    validate_windows(records,samples)
    return records


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        HERE.mkdir(parents=True,exist_ok=True)
        files,specs = runs.study().replay()
        with limited():
            r.p.study(args.cpu,HERE,files,specs,rounds=runs.ROUNDS,modes=runs.MODES,fingerprint=sources)
    windows = {tag:summarize(tag) for tag in TAGS}
    (HERE/"windows.json").write_text(json.dumps(windows,indent=2)+"\n")
    print({tag:info["changes"] for tag,info in windows.items()})
