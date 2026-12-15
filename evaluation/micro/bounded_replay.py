"""Replay the paired bootstrap in bounded batches and check exact agreement."""
import json
import math
import statistics

from . import digest, private_replay, two_fields
from ..contract import require

BATCH = 4096
LOW = 60
HIGH = 61


def endpoints(values,rng,batch=BATCH):
    import numpy as np
    # The original estimator selects zero-based columns 59 and draws-61.
    # Keep ties with multiplicity. Appending draws cannot move a discarded
    # interior value into either tail.
    require(batch>=LOW+HIGH,"batch too small")
    count,width = values.shape
    draws = 40*width*LOW
    tails = None
    for offset in range(0,draws,batch):
        size = min(batch,draws-offset)
        weights = rng.multinomial(count,[1/count]*count,size=size)
        block = (weights@values/count).T.copy()
        if tails is not None:
            block = np.concatenate((tails,block),axis=1)
        block.partition([LOW-1,block.shape[1]-HIGH],axis=1)
        tails = np.concatenate((block[:,:LOW],block[:,-HIGH:]),axis=1)
    return np.exp(tails[:,[LOW-1,LOW]])


def estimate(samples,seed,batch=BATCH):
    import numpy as np
    keys = sorted(samples)
    logs = np.log(np.array([[x/y for x,y,_ in samples[k]] for k in keys]).T)
    blocks = two_fields.BLOCKS
    require(len(logs)==blocks and blocks%6==0,"wrong block count")
    rng = np.random.default_rng(seed+4)
    bounds = [endpoints(logs.reshape(blocks//g,g,len(keys)).mean(axis=1),rng,batch) for g in (1,6)]
    result = {}
    for j,k in enumerate(keys):
        group = samples[k]
        require(sum(before for _,_,before in group)==blocks//2,"imbalanced orders")
        order = [statistics.median(x/y for x,y,b in group if b==first) for first in (True,False)]
        result["/".join(k)] = dict(ratio=math.exp(logs[:,j].mean()),order=order,
            low=min(r[j,0] for r in bounds),high=max(r[j,1] for r in bounds),
            kern_ns=statistics.median(x for x,y,_ in group),peer_ns=statistics.median(y for x,y,_ in group))
    return result


def replay(stream,report,study):
    cases = study.programs()
    require(report["inputs"]["cases"]=={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()},
            "different program fixture")
    runs = []
    for seed,notes in zip(study.SEEDS,report["observations"],strict=True):
        raw = stream.readline(private_replay.PROGRAM_LIMIT)
        require(raw.endswith(b"\n") and notes["seed"]==seed and digest(raw[:-1])==notes["samples"],
                "changed timing sample")
        runs.append(estimate(two_fields.pairs(json.loads(raw),cases,seed),seed))
    cells = {k:[r[k] for r in runs] for k in runs[0]}
    require(cells==report["measurements"] and
            {k:two_fields.verdict(v) for k,v in cells.items()}==report["verdicts"],"different intervals or verdicts")
