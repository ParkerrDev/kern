"""Exploratory 4,096-input runs using the original binaries. No change to primary tests."""
import argparse
from collections import defaultdict
import gzip
import json
import os
from pathlib import Path
import random
from statistics import median

from evaluation.observe import Capture
from .cases import CASES, LANGS, TASKS, fixtures
from .run import COLUMNS, ENV, HERE, PHASES, digest, measure, schedule

SIZE = 4096
BLOCKS = 12


def jobs(session):
    for task, block, order in schedule(session+2, "Batch"):
        if block >= BLOCKS:
            continue
        rng = random.Random(f"large/{session}/{task}/{block}")
        rows = fixtures(task)
        selected = rows * (SIZE // CASES) + rng.sample(rows, SIZE % CASES)
        rng.shuffle(selected)
        yield task, block, order, [s for s,_ in selected], sum(y for _,y in selected)


def metadata(sample):
    images = {t+"/"+l:reply[0] for t,p,b,l,*_,reply in sample["records"]
              if p=="Build" and b==PHASES["Build"]-1}
    if set(images) != {t+"/"+l for t in TASKS for l in LANGS}:
        raise ValueError("missing executable")
    return dict(session=sample["session"], images=images, meter=sample["meter"],
                size=SIZE, blocks=BLOCKS, columns=COLUMNS, cpu=sample["cpu"], nice=sample["nice"],
                env=ENV, script=digest(HERE/"volume.py"), scripts=sample["scripts"])


def run(folder):
    with gzip.open(folder/"results.json.gz","rt") as stream:
        info=metadata(json.load(stream))
    for name, fingerprint in info["images"].items():
        if digest(folder/name/"program") != fingerprint:
            raise ValueError(name)
    meter=folder/"meter"
    if digest(meter) != info["meter"] or os.nice(0) != info["nice"]:
        raise ValueError("timer or priority changed")
    os.environ.update(ENV)
    host=folder/"volume-host.json"
    records=[]
    with Capture(host,exclude=[info["cpu"]]) as observer:
        observer.metadata.update(session=info["session"], cpu=info["cpu"], size=SIZE)
        os.sched_setaffinity(0,{info["cpu"]})
        for task,block,order,args,expected in jobs(info["session"]):
            for lang in order:
                with observer.trial("Large",task+"/"+lang,block):
                    values,raw=measure(meter,[folder/task/lang/"program",*args])
                    if raw != f"{expected}\n".encode():
                        raise ValueError((task,block,lang,expected,raw[:80]))
                records.append([task,"Large",block,lang,*values,expected])
            if block==BLOCKS-1:
                print(info["session"],task,len(records),flush=True)
    info["host"]={k:observer.report[k] for k in ("samples","risks","gaps","review")}
    info["host"]["sha256"]=digest(host)
    info["records"]=records
    with (folder/"volume.json.gz").open("xb") as stream:
        stream.write(gzip.compress(json.dumps(info,separators=(",",":")).encode(),mtime=0))


def replay(info,sample):
    if metadata(sample) != {k:v for k,v in info.items() if k not in ("host","records")}:
        raise ValueError("changed batch protocol or executable")
    if info["host"]["samples"]<=0 or len(info["host"]["sha256"])!=64:
        raise ValueError("missing batch host report")
    costs=defaultdict(list)
    trials=iter(info["records"])
    for task,block,order,_,expected in jobs(info["session"]):
        for lang in order:
            row=next(trials,None)
            if (not row or len(row)!=len(COLUMNS) or row[:4]!=[task,"Large",block,lang] or
                    row[-1]!=expected or row[4]<=0 or any(type(n) is not int or n<0 for n in row[4:-1])):
                raise ValueError("invalid large batch trial")
            if block>=0:
                costs[task,lang].append(row[4])
    if next(trials,None) is not None or any(len(v)!=BLOCKS for v in costs.values()):
        raise ValueError("extra or missing batch trial")
    return {key:median(v)/(SIZE*1000) for key,v in costs.items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    run(parser.parse_args().folder.resolve())
