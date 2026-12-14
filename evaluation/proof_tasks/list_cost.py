"""Unscored fresh-process timings for list proofs and a paired compiler regression control."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import subprocess
import tempfile

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import ROOT, digest, fixtures
from .addition import LAUNCHER, OK, TOOLS, valid_hash
from .naturals import EXAMPLE as ADDITION
from .sequences import EXAMPLE, verify

REPORT = ROOT.parents[1]/"bench/proof-sequences.json"
PLAN = dict(seed=513781, warmup=2, blocks=30, scored=False, status="NOT_RUN")
COMMANDS = {
    "Kern":["check", "Sequences.kn", "--no-solver"],
    "Lean":["Sequences.lean"],
    "Bend":["Sequences.bend", "--verdict"],
    "previous":["check", "Addition.kn", "--no-solver"],
    "current":["check", "Addition.kn", "--no-solver"],
}
CASES = {"lists / Lean":("Kern","Lean"), "lists / Bend":("Kern","Bend"),
         "addition / previous":("current","previous")}
CHANGES = {
    "Kern":(("== xs by xs using","== nil(A) by xs using"),
            ("== len(xs)","== 0"),
            ("== join(xs,join(ys,zs))","== join(ys,zs)")),
    "Lean":(("rev (rev xs) = xs","rev (rev xs) = []"),
            ("= xs.length","= 0"),
            ("= join xs (join ys zs)","= join ys zs")),
    "Bend":(("rev(~A, rev(~A, xs)) == xs : List<A>}\n\ndef reverse_twice",
             "rev(~A, rev(~A, xs)) == Nil{} : List<A>}\n\ndef reverse_twice"),
            ("== List.length(&1, A, xs)","== 0n"),
            ("== join(~A, xs, join(~A, ys, zs))","== join(~A, ys, zs)")),
}


def modules():
    model, reference, _ = fixtures()
    lean = ("import Init\n\nnamespace ProofTasks\n\ndef join " +
            model.split("def join ")[1].split("abbrev Bits")[0] + "theorem revLast" +
            reference.split("theorem revLast")[1].split("theorem finite_set_union_idempotence")[0] +
            "end ProofTasks\n")
    bend = (ROOT/"Sequences.bend").read_bytes()
    require(digest(bend)=="5840946c073831cce978edbfba5259dafd6f1dfa0ab2563dbe4f6caebb2086f8",
            "review Bend list definitions and claims")
    return {"Kern":EXAMPLE.read_bytes(), "Lean":lean.encode(), "Bend":bend,
            "previous":ADDITION.read_bytes(), "current":ADDITION.read_bytes()}


def changes(name, raw):
    for left, right in CHANGES.get(name, ()):
        require(raw.count(left.encode()) == 1,"nonunique negative control")
        yield raw.replace(left.encode(),right.encode())


def schedule():
    rng = random.Random(PLAN["seed"])
    for i in range(-PLAN["warmup"], PLAN["blocks"]):
        yield i, rng.sample(list(COMMANDS),len(COMMANDS))


def inputs():
    return {p:digest((ROOT/p).read_bytes()) for p in
            ("list_cost.py","addition.py","naturals.py","sequences.py","SequenceBridge.lean.inc")}


def check_probe(name, bad, row):
    error = {"Kern":"E56 induction cons case failed", "Bend":"SOME PROOFS FAIL", "Lean":"error:"}[name]
    require(row["source"]==digest(bad) and row["status"]==1 and error in row["out"]+row["err"],
            f"unconfirmed rejection by {name}: {str(row)[:230]}")


def analyze(record):
    require(record["plan"]==PLAN and record["plan"]["scored"] is False, "changed plan")
    require(record["harness"]==inputs() and record["commands"]==COMMANDS, "changed harness")
    launcher = record["launcher"]
    require(launcher["source"]==digest(LAUNCHER.read_bytes()) and valid_hash(launcher["binary"]),
            "changed launcher")
    images = record["images"]
    require(images.keys()==COMMANDS.keys(), "different participants")
    require(images["current"]["binary"]==images["Kern"]["binary"] and
            len({v["binary"] for v in images.values()})==4, "aliased compiler")
    for name, raw in modules().items():
        img = images[name]
        require(img["source"]==digest(raw) and img["bytes"]==len(raw) and valid_hash(img["binary"]),
                "unrecognized image")
        positive(img["tokens"])
        for bad, row in zip(changes(name,raw), img["mutations"],strict=True):
            check_probe(name,bad,row)
    require(record["kernel"]["source_sha256"]==images["Kern"]["source"] and
            record["kernel"]["audit"]["lean_sha256"]==images["Lean"]["binary"], "replay mismatch")
    cells = {name:[] for name in CASES}
    for (i, order), block in zip(schedule(),record["samples"],strict=True):
        rows = block["trials"]
        require(block["index"]==i and [r["name"] for r in rows]==order, "unexpected trial order")
        times = {}
        for row in rows:
            name = row["name"]
            out, err = OK.get(name, OK["Kern"])
            require(type(row["status"]) is int and row["status"]==0 and
                    (out.decode(),err.decode())==(row["out"],row["err"]),"missing verdict")
            times[name] = positive(row["ns"])/1e6
            positive(row["cpu_ms"])
            positive(row["peak_kib"])
        if i >= 0:
            for key,(left,right) in CASES.items():
                first = "candidate" if order.index(left)<order.index(right) else "baseline"
                cells[key].append(dict(block=str(i),first=first,candidate_ok=True,baseline_ok=True,
                                       candidate=times[left],baseline=times[right]))
    return ratios(cells,tuple(cells),core=False)


def trial(work, env, program, name):
    cmd = [work/"measure",program,*COMMANDS[name]]
    proc = subprocess.run(cmd,cwd=work,env=env,timeout=30,capture_output=True)
    out, err = OK.get(name, OK["Kern"])
    require(proc.returncode==0 and proc.stdout==out and proc.stderr.startswith(err),
            f"missing verdict from {name}: {proc.stdout[:180]} {proc.stderr[:180]}")
    tail = proc.stderr[len(err):]
    require(re.fullmatch(rb"[0-9]+[.][0-9]{6} [0-9]+[.][0-9]{3} [0-9]+\n",tail), "missing timing")
    wall, cpu, rss = tail.split()
    return dict(name=name,status=proc.returncode,out=proc.stdout.decode(),err=err.decode(),
                ns=int(wall.replace(b".",b"")),cpu_ms=float(cpu),peak_kib=int(rss))


def collect(previous):
    import tiktoken
    encoding = tiktoken.get_encoding("o200k_base")
    current = ROOT.parents[1]/"kern"
    programs = dict(Kern=current,current=current,previous=previous.resolve(),
                    Lean=Path(shutil.which("lean")).resolve(),Bend=Path(shutil.which("bend")).resolve())
    env = dict(os.environ,BEND_NO_TELEMETRY="1")
    for key in ("LEAN_PATH","LEAN_SRC_PATH"):
        env.pop(key,None)
    record = dict(plan=PLAN,commands=COMMANDS,harness=inputs(),images={},samples=[],
                  kernel=verify(EXAMPLE.read_text()), tokenizer=f"o200k_base (tiktoken {tiktoken.__version__})",
                  cpu=next(l.split(": ",1)[1] for l in Path("/proc/cpuinfo").read_text().splitlines()
                           if l.startswith("model name")),
                  system=platform.release(),affinity=sorted(os.sched_getaffinity(0)))
    source = modules()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        subprocess.run(["cc","-O2","-Wall","-Werror",LAUNCHER,"-o",work/"measure"],timeout=30,check=True)
        record["launcher"] = dict(source=digest(LAUNCHER.read_bytes()),binary=digest((work/"measure").read_bytes()))
        files = {k:work/next(p for p in args if "." in p) for k,args in COMMANDS.items()}
        for key,raw in source.items():
            probes = []
            record["images"][key] = dict(source=digest(raw),bytes=len(raw),binary=digest(programs[key].read_bytes()),
                                          tokens=len(encoding.encode(raw.decode())),mutations=probes)
            for bad in changes(key,raw):
                files[key].write_bytes(bad)
                p = subprocess.run([programs[key],*COMMANDS[key]],cwd=work,env=env,timeout=30,capture_output=True)
                row = dict(source=digest(bad),status=p.returncode,out=p.stdout.decode(),err=p.stderr.decode())
                check_probe(key,bad,row)
                probes.append(row)
            files[key].write_bytes(raw)
        for i,order in schedule():
            trials = [trial(work,env,programs[key],key) for key in order]
            record["samples"].append(dict(index=i,trials=trials))
        for key,raw in source.items():
            require(record["images"][key]["binary"]==digest(programs[key].read_bytes())
                    and files[key].read_bytes()==raw,"checker or source changed")
    record["elapsed_ms"] = analyze(record)
    return record


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", type=Path)
    cli.add_argument("--previous", type=Path)
    args = cli.parse_args()
    if bool(args.collect)!=bool(args.previous):
        cli.error("supply both an unused output path and the previous compiler to collect timings")
    if args.collect:
        result = collect(args.previous)
        with args.collect.open("x") as f:
            print(json.dumps(result,indent=2,allow_nan=False),file=f)
    else:
        result = json.loads(REPORT.read_bytes())
        require(result["elapsed_ms"]==analyze(result), "stale estimates")
        require(result["kernel"]==verify(EXAMPLE.read_text()), "invalid replay")
    for label,cell in result["elapsed_ms"]["cells"].items():
        print(label,cell["ratio"],cell["simultaneous95"])
