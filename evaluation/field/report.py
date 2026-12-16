"""Recount sources, replay both schedules and compare matched program costs."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import itertools
import json
import math
from pathlib import Path
import random
from statistics import fmean, median

from bench.recount import ENCODINGS
from . import volume
from .cases import BATCH, CASES, GROUPS, LANGS, TASKS, fixtures
from .run import COLUMNS, ENV, FLAGS, HERE, PHASES, TIMER, digest, example, schedule, sha, source

UNITS = {"Build": 1e6, "Startup": 1000, "Single": 1000, "Batch": 1000*BATCH}
PRIMARY = [*UNITS, ENCODINGS[0]]
DRAWS = 20000
SITE = Path("docs")
METAL_SHA256 = "14c161519cd7b8abc4fba10b8fb8adac5896511beb1d58aa245aafddb0daf5d3"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def solver(lang, text):
    # Diagnostic only. Include global storage and file-local helpers, exclude imports and main.
    first, last = {"Metal": ("  buf ", "  proc main("),
                   "C": ("static long solve(", "int main("),
                   "Go": ("func solve(", "func main("),
                   "Kova": ("fn solve(", "fn main("),
                   "Pomarlang": ("fn solve(", "#alloc fn main("),
                   "Zed": ("local ", "main(m:")}[lang]
    return text[text.index(first):text.index(last)].rstrip()+"\n"


def source_counts():
    import tiktoken
    require(tiktoken.__version__ == "0.14.0", "expected tiktoken 0.14.0")
    codecs = {k:tiktoken.get_encoding(k) for k in ENCODINGS}
    result = {}
    for task, group in TASKS.items():
        for lang in LANGS:
            path = source(task,lang)
            raw = path.read_bytes()
            text = raw.decode()
            bare = "".join(line.lstrip(" \t") for line in text.splitlines(keepends=True))
            row = dict(family=group, task=task, language=lang, source=str(path), sha256=sha(raw))
            for name,codec in codecs.items():
                row[name] = len(codec.encode(text))
                row["unindented_"+name] = len(codec.encode(bare))
                row["solver_"+name] = len(codec.encode(solver(lang,text)))
            result[task,lang] = row
    return result


def replay(sample, session, rows):
    require(sample["session"] == session and sample["columns"] == COLUMNS, "session or schema")
    require(sample["flags"] == FLAGS and sample["blocks"] == PHASES and sample["env"] == ENV, "changed protocol")
    require(sample["batch"] == BATCH and sample["sources"] ==
            {r["source"]: r["sha256"] for r in rows.values()}, "changed submissions")
    require(sample["scripts"] == {str(p):digest(p) for p in (HERE/"cases.py", HERE/"run.py", TIMER,
                                                              HERE/"design.md")}, "changed runner")
    require(sample["inputs"] == {t:sha(json.dumps(fixtures(t)).encode()) for t in TASKS}, "changed inputs")
    require(all(len(set(fixtures(t))) == CASES for t in TASKS), "duplicate cases")
    host = sample["host"]
    require(len(host["sha256"]) == 64 and host["samples"] > 0, "missing host report")
    trials = iter(sample["records"])
    costs = defaultdict(list)
    for phase in PHASES:
        for task, block, order in schedule(session,phase):
            _, answer = example(task,phase,block,session)
            for lang in order:
                r = next(trials,None)
                require(r and len(r)==len(COLUMNS) and r[:4]==[task,phase,block,lang], "trial order or count")
                require(r[4]>0 and all(type(v) is int and v>=0 for v in r[4:-1]), "invalid measurement")
                if phase == "Build":
                    fingerprint,size = r[-1]
                    require(len(bytes.fromhex(fingerprint))==32 and size>0, "invalid image")
                else:
                    require(r[-1]==answer, "trial disagrees with reference")
                if block>=0:
                    costs[task,lang,phase].append(r[4])
    require(next(trials,None) is None, "extra trials")
    for (task,lang),row in rows.items():
        for phase,scale in UNITS.items():
            values = costs[task,lang,phase]
            require(len(values)==PHASES[phase], "trial imbalance")
            row[f"{phase}_{session}"] = median(values)/scale


def signs(values):
    """Two-sided exact sign test across tasks, dropping ties."""
    w,l = sum(x<0 for x in values),sum(x>0 for x in values)
    n = w+l
    return min(1.0, 2*sum(math.comb(n,i) for i in range(min(w,l)+1))/2**n)


def flips(groups):
    """Flip the entire family at once to allow correlated programs within it."""
    threshold = abs(math.fsum(groups))-1e-13
    return sum(abs(math.fsum(x*y for x,y in zip(groups,pattern))) >= threshold
               for pattern in itertools.product((-1,1),repeat=len(groups))) / 2**len(groups)


def holm(tests,key):
    top = 0
    for i,row in enumerate(sorted(tests,key=lambda r:r[key])):
        top = min(1.0,max(top,(len(tests)-i)*row[key]))
        row[key+"_holm"] = top


def draws():
    rng = random.Random(894457)
    strata = [[i for i,g in enumerate(TASKS.values()) if g==group] for group in GROUPS]
    return [bytes(i for group in strata for i in rng.choices(group,k=len(group))) for _ in range(DRAWS)]


def contrasts(rows):
    resamples = draws()
    tests = []
    for metric in PRIMARY:
        for peer in LANGS:
            if peer=="Metal":
                continue
            def ratio(task,key):
                return rows[task,"Metal"][key] / rows[task,peer][key]
            logs = [math.log(ratio(t,metric)) for t in TASKS]
            grouped = [fmean(v for v,g in zip(logs,TASKS.values()) if g==group) for group in GROUPS]
            omit = [math.exp(fmean(grouped[:i]+grouped[i+1:])) for i in range(len(grouped))]
            boots = sorted(sum(map(logs.__getitem__,sample))/len(logs) for sample in resamples)
            wins, ties = sum(v<0 for v in logs), logs.count(0)
            row = dict(metric=metric,peer=peer,ratio=math.exp(fmean(logs)),low=math.exp(boots[DRAWS//40]),
                       high=math.exp(boots[-1-DRAWS//40]),wins=wins,ties=ties,losses=len(logs)-wins-ties,
                       omit_min=min(omit),omit_max=max(omit),task_p=signs(logs),family_p=flips(grouped))
            for session in (1,2):
                key=f"{metric}_{session}" if metric in UNITS else metric
                row[f"ratio_{session}"]=math.exp(fmean(math.log(ratio(t,key)) for t in TASKS))
            tests.append(row)
    for key in ("task_p","family_p"):
        holm(tests,key)
    return tests


def summaries(rows):
    for group in ["All",*GROUPS]:
        tasks=[t for t,g in TASKS.items() if g==group or group=="All"]
        for lang in LANGS:
            for metric in [*UNITS,"Large",*ENCODINGS]:
                values = sorted(rows[t,lang][metric] for t in tasks)
                yield dict(family=group, language=lang, metric=metric, programs=len(values),
                           mean=fmean(values), median=median(values), p90=values[math.ceil(.9*len(values))-1])


def serialize(rows):
    file=io.StringIO()
    writer=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:format(v,".12g") if type(v) is float else v for k,v in row.items()})
    return file.getvalue().encode()


def main(check):
    rows=source_counts()
    sessions=[]
    for session in (1,2):
        with gzip.open(HERE/f"run{session}.json.gz","rt") as file:
            sample=json.load(file)
        replay(sample,session,rows)
        require(sample["versions"]["Metal"] == METAL_SHA256, "unrecognized measured compiler")
        with gzip.open(HERE/f"volume{session}.json.gz","rt") as file:
            long_runs=volume.replay(json.load(file),sample)
        for key,row in rows.items():
            row[f"Large_{session}"]=long_runs[key]
        sessions.append({k:v for k,v in sample.items() if k not in ("records","session","host","date")})
    require(sessions[0]==sessions[1],"sessions differ in setup")
    for r in rows.values():
        for phase in [*PHASES,"Large"]:
            r[phase]=fmean([r[phase+"_1"],r[phase+"_2"]])
    for filename,data in [("program-costs",list(rows.values())),("program-means",list(summaries(rows))),
                          ("program-pairs",contrasts(rows))]:
        path=SITE/(filename+".csv")
        actual=serialize(data)
        if check:
            require(path.read_bytes()==actual, f"refresh {path}")
        else:
            path.write_bytes(actual)
        print(filename,len(data))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
