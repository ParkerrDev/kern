"""Validate the archived trials and summarize costs without pooling launches."""
import argparse
from collections import defaultdict
import gzip
import json
import math
from pathlib import Path
import random
from statistics import fmean, median

from bench.recount import ENCODINGS
from evaluation.field.cases import GROUPS, inputs
from evaluation.field.report import flips, holm, require, serialize
from .cases import LANGS, TASKS, fresh, program
from .run import COLUMNS, COMMANDS, ENV, PHASES, TIMER, digest, sha, task_order, trials

HERE = Path(__file__).parent
METAL = "463b8b3cc72ae116668073de52f9d1fe7ba0942240199bac4f20349a4c2e8c8c"
SCALE = dict(Build=1e6, Startup=1e3, Single=1e3, Batch=256e3, Large=4096e3)
PRIMARY = (*PHASES, ENCODINGS[0])
PEERS = tuple(l for l in LANGS if l != "Metal")


def load(session):
    with gzip.open(HERE / f"run{session}.json.gz", "rt") as stream:
        return json.load(stream)


def recount():
    import tiktoken
    require(tiktoken.__version__ == "0.14.0", "expected tiktoken 0.14.0")
    encoders = {name: tiktoken.get_encoding(name) for name in ENCODINGS}
    result = {}
    for task, family in TASKS.items():
        for lang in LANGS:
            text = program(task, lang)
            row = dict(task=task, family=family, language=lang, source_sha256=sha(text.encode()))
            row.update({name: len(enc.encode(text)) for name, enc in encoders.items()})
            result[task, lang] = row
    return result


def replay(data, session, rows):
    require(data["session"] == session and data["columns"] == COLUMNS, "schema or session")
    require(data["versions"]["Metal"] == METAL and data["commands"] == COMMANDS, "compiler")
    require(data["phases"] == PHASES and data["env"] == ENV, "protocol")
    scripts = [HERE / name for name in ("cases.py", "design.md", "run.py")]
    require(data["scripts"] == {p.name: digest(p) for p in [*scripts, TIMER]}, "runner")
    require(data["sources"] == {t: {l: rows[t, l]["source_sha256"] for l in LANGS}
                                for t in TASKS}, "source drift")
    require(data["inputs"] == {t: sha(json.dumps(fresh(t)).encode()) for t in TASKS}, "input drift")
    host = data["host"]
    require(host["acceptance"] == "NOT_RUN" and host["samples"] > 0, "host report")
    require(len(bytes.fromhex(host["sha256"])) == 32, "host hash")
    records = iter(data["runs"])
    costs = defaultdict(dict)
    for task in task_order(session):
        strings = {s for s, _ in fresh(task)}
        require(len(strings) == 40 and strings.isdisjoint(inputs(task)), "fixture overlap")
        for phase, k, lang, _, expected in trials(session, task):
            r = next(records, None)
            require(r and len(r) == len(COLUMNS) and r[:4] == [task, phase, k, lang], "trial order")
            require(all(type(v) is int and v >= 0 for v in r[4:-1]) and r[4] > 0, "counters")
            if phase == "Build":
                artifact, size = r[-1]
                require(len(bytes.fromhex(artifact)) == 32 and size > 0, "build")
                if k == PHASES[phase]-1:
                    rows[task, lang][f"image_{session}"] = artifact
                    rows[task, lang][f"bytes_{session}"] = size
            else:
                require(r[-1] == expected, "wrong reply")
            if k >= 0:
                costs[task, lang, phase][k] = r[4]
    require(next(records, None) is None, "extra trial")
    for (task, lang), row in rows.items():
        for phase, scale in SCALE.items():
            values = costs[task, lang, phase]
            require(len(values) == PHASES[phase], "block count")
            row[f"{phase}_{session}"] = median(values.values())/scale
    return costs


def contrasts(rows, sessions):
    result = []
    for t in TASKS:
        for peer in PEERS:
            for key in (*PHASES, *ENCODINGS, "bytes"):
                ratios = []
                for i, costs in enumerate(sessions, 1):
                    if key in PHASES:
                        a, b = costs[t, "Metal", key], costs[t, peer, key]
                        ratios.append(median(a[k]/b[k] for k in a))
                    else:
                        col = f"bytes_{i}" if key == "bytes" else key
                        ratios.append(rows[t, "Metal"][col]/rows[t, peer][col])
                a, b = ratios
                outcome = ("tie" if 1 in ratios else "win" if max(a, b) < 1 else
                           "loss" if min(a, b) > 1 else "reversal")
                result.append(dict(task=t, family=TASKS[t], peer=peer, metric=key,
                                   session1=a, session2=b, ratio=math.sqrt(a*b), outcome=outcome))
    return result


def comparison(pairs):
    rng = random.Random("renewal-family")
    draws = [rng.choices(range(len(GROUPS)), k=len(GROUPS)) for _ in range(10000)]
    results = []
    for metric in PRIMARY:
        for peer in PEERS:
            subset = [r for r in pairs if r["metric"] == metric and r["peer"] == peer]
            require(len(subset) == len(TASKS), "missing task")
            logs = [fmean(math.log(r["ratio"]) for r in subset if r["family"] == group)
                    for group in GROUPS]
            omit = [math.exp(fmean(logs[:i]+logs[i+1:])) for i in range(len(logs))]
            boot = sorted(math.exp(fmean(map(logs.__getitem__, d))) for d in draws)
            result = dict(metric=metric, peer=peer, ratio=math.exp(fmean(logs)),
                          low=boot[249], high=boot[9749], omit_min=min(omit), omit_max=max(omit),
                          family_p=flips(logs))
            for status in ("win", "tie", "loss", "reversal"):
                result[status] = sum(r["outcome"] == status for r in subset)
            for s in ("session1", "session2"):
                result[s] = math.exp(fmean(math.log(r[s]) for r in subset))
            results.append(result)
    holm(results, "family_p")
    return results


def outputs():
    rows = recount()
    one, two = load(1), load(2)
    for key in ("versions", "cpu", "nice", "meter", "sources", "inputs"):
        require(one[key] == two[key], "session mismatch in "+key)
    sessions = [replay(data, i, rows) for i, data in enumerate((one, two), 1)]
    pairs = contrasts(rows, sessions)
    means = []
    for lang in LANGS:
        for metric in (*PHASES, "bytes", *ENCODINGS):
            cols = [metric] if metric in ENCODINGS else [metric+"_1", metric+"_2"]
            values = [fmean(rows[t, lang][c] for c in cols) for t in TASKS]
            means.append(dict(language=lang, metric=metric, mean=fmean(values), median=median(values),
                              session1=fmean(rows[t, lang][cols[0]] for t in TASKS),
                              session2=fmean(rows[t, lang][cols[-1]] for t in TASKS)))
    return {"programs": list(rows.values()), "pairs": pairs, "summary": comparison(pairs),
            "costs": means}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the four CSV reports")
    options = parser.parse_args()
    for name, data in outputs().items():
        path = HERE / (name+".csv")
        blob = serialize(data)
        if options.write:
            path.write_bytes(blob)
        else:
            require(path.read_bytes() == blob, "report drift in "+name)
        print(name, len(data))
