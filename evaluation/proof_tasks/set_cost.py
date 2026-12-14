"""Compare finite-set proofs and check for changes in list checking time."""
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

from evaluation.builds.archive import recorded_input
from evaluation.builds.prior_compiler import build
from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import ROOT, canonical, digest, fixtures
from .addition import LAUNCHER, OK, valid_hash
from .sequences import EXAMPLE as LISTS
from .sets import EXAMPLE, BRIDGE, certificate, verify

REPORT = ROOT.parents[1]/"bench/proof-sets.json"
PLAN = dict(seed=741152,warmup=2,blocks=30,scored=False,status="NOT_RUN")
COMMANDS = {
    "Kern":["check","Sets.kn","--no-solver"],
    "Lean":["Sets.lean"],
    "Bend":["Sets.bend","--verdict"],
    "previous":["check","Lists.kn","--no-solver"],
    "current":["check","Lists.kn","--no-solver"],
}
CASES = {"sets / Lean":("Kern","Lean"), "sets / Bend":("Kern","Bend"),
         "lists / previous":("current","previous")}
CHANGES = {
    "Kern":(("== xs by","== nil(bool) by"), ("== member(xs,i) || member(ys,i)","== member(xs,i)")),
    "Lean":(("union xs xs = xs","union xs xs = []"),
            ("member i xs = true ∨ member i ys = true","member i xs = true")),
    "Bend":(("== xs : List<Bool>","== Nil{} : List<Bool>"),
            ("== (member(xs, i) || member(ys, i))","== member(xs, i)")),
}


def modules():
    model,reference,_ = fixtures()
    definitions = model[model.index("abbrev Bits"):model.index("def ins ")]
    proofs = reference[reference.index("theorem finite_set_union_idempotence"):reference.index("theorem insPerm")]
    lean = f"import Init\n\nnamespace ProofTasks\n\n{definitions}{proofs}end ProofTasks\n"
    bend = (ROOT/"Sets.bend").read_bytes()
    require(digest(bend)=="0eb8a91f2704088e7cac83fa4cdd8fb7920b57dc50f5f4792702a70deab46549",
            "review the Bend proof against the task statements")
    return dict(Kern=EXAMPLE.read_bytes(),Lean=lean.encode(),Bend=bend,
                previous=LISTS.read_bytes(),current=LISTS.read_bytes())


def changes(key,raw):
    for src,replacement in CHANGES.get(key,()):
        require(raw.count(src.encode())==1,"nonunique negative control")
        yield raw.replace(src.encode(),replacement.encode())


def schedule():
    rng = random.Random(PLAN["seed"])
    for i in range(-PLAN["warmup"],PLAN["blocks"]):
        yield i,rng.sample(list(COMMANDS),len(COMMANDS))


def inputs(*, fresh=False):
    files = ("set_cost.py","sets.py","SetBridge.lean.inc","naturals.py","sequences.py",
             "addition.py","__init__.py","../stats/timings.py","../distance/measure.c")

    def source(path):
        if not fresh and path == "set_cost.py":
            return (ROOT/"history/bits/set_cost.py").read_bytes()
        if not fresh and path == "../stats/timings.py":
            return recorded_input("evaluation/stats/timings.py")
        return (ROOT/path).read_bytes()

    return {p:digest(source(p)) for p in files}


def check_probe(key,index,bad,row):
    message = {"Kern":("E56 induction cons case failed","E55 induction base case failed")[index],
               "Lean":"error:","Bend":"SOME PROOFS FAIL"}[key]
    require(row["source"]==digest(bad) and type(row["status"]) is int and row["status"]==1
            and message in row["out"]+row["err"], f"unconfirmed rejection by {key}: {str(row)[:240]}")


def identities(data, *, fresh=False):
    require(canonical(data["plan"])==canonical(PLAN) and data["commands"]==COMMANDS,"changed plan")
    require(data["inputs"]==inputs(fresh=fresh) and valid_hash(data["launcher"]),"different harness")
    require(data["tokenizer"]=="o200k_base (tiktoken 0.14.0)","unexpected tokenizer")
    images = data["images"]
    require(images.keys()==COMMANDS.keys(),"incomplete checker roster")
    for key,src in modules().items():
        image = images[key]
        require(image["source"]==digest(src) and image["bytes"]==len(src)
                and valid_hash(image["binary"]),"changed file")
        positive(image["tokens"])
        for i,(bad,row) in enumerate(zip(changes(key,src),image["mutations"],strict=True)):
            check_probe(key,i,bad,row)
    for key,revision in (("previous","lex"),("current","bits"),("Kern","bits")):
        control = json.loads((ROOT.parent/f"evidence/{revision}.json").read_bytes())
        require(images[key]["binary"]==control[0]["compiler_sha256"],"wrong compiler revision")
    require(len({r["binary"] for r in images.values()})==4,"aliased checker")
    kernel = data["kernel"]
    audit = kernel["audit"]
    require(kernel["source_sha256"]==images["Kern"]["source"] and kernel["scored"] is False
            and kernel["bridge_sha256"]==digest(BRIDGE.read_bytes())
            and audit["lean_sha256"]==images["Lean"]["binary"] and audit["axioms"]==[]
            and audit["proof_sha256"]==digest(certificate(EXAMPLE.read_text()).encode())
            and audit["replayed"]==["Tasks","Reference"],"unconfirmed kernel replay")


def analyze(data, *, fresh=False):
    identities(data, fresh=fresh)
    cells = {name:[] for name in CASES}
    for (i,order),block in zip(schedule(),data["samples"],strict=True):
        trials = block["trials"]
        require(i==block["index"] and [t["name"] for t in trials]==order,"unexpected trial order")
        ms = {}
        for t in trials:
            name = t["name"]
            out,err = OK.get(name,OK["Kern"])
            require(type(t["status"]) is int and t["status"]==0 and t["out"]==out.decode()
                    and t["err"]==err.decode(),"missing verdict")
            ms[name] = positive(t["ns"])/1e6
            positive(t["cpu_ms"])
            positive(t["peak_kib"])
        if i>=0:
            for key,(a,b) in CASES.items():
                first = "candidate" if order.index(a)<order.index(b) else "baseline"
                cells[key].append(dict(block=str(i),first=first,candidate_ok=True,baseline_ok=True,
                                       candidate=ms[a],baseline=ms[b]))
    return ratios(cells,tuple(cells),core=False)


def trial(work,env,program,key):
    proc = subprocess.run([work/"measure",program,*COMMANDS[key]],cwd=work,env=env,
                          capture_output=True,timeout=30)
    out,err = OK.get(key,OK["Kern"])
    require(proc.returncode==0 and proc.stdout==out and proc.stderr.startswith(err),
            f"unconfirmed proof in {key}: {proc.stdout[:150]} {proc.stderr[:150]}")
    tail = proc.stderr[len(err):]
    require(re.fullmatch(rb"[0-9]+[.][0-9]{6} [0-9]+[.][0-9]{3} [0-9]+\n",tail),"invalid timing")
    wall,cpu,rss = tail.split()
    return dict(name=key,out=out.decode(),err=err.decode(),status=proc.returncode,
                ns=int(wall.replace(b".",b"")),cpu_ms=float(cpu),peak_kib=int(rss))


def collect(work):
    import tiktoken
    encoding = tiktoken.get_encoding("o200k_base")
    # Recreate the two exact checker releases measured by the original study.
    current = work/"current"
    build(current,bits=True)
    build(work/"previous",lex=True)
    programs = dict(Kern=current,previous=work/"previous",current=current,
                    Lean=Path(shutil.which("lean")).resolve(),Bend=Path(shutil.which("bend")).resolve())
    env = dict(os.environ,BEND_NO_TELEMETRY="1")
    for name in ("LEAN_PATH","LEAN_SRC_PATH"):
        env.pop(name,None)
    subprocess.run(["cc","-O2","-Wall","-Werror",LAUNCHER,"-o",work/"measure"],check=True,timeout=30)
    record = dict(plan=PLAN,commands=COMMANDS,inputs=inputs(fresh=True),kernel=verify(EXAMPLE.read_text()),
                  launcher=digest((work/"measure").read_bytes()),images={},samples=[],
                  tokenizer=f"o200k_base (tiktoken {tiktoken.__version__})",
                  cpu=next(s.split(": ",1)[1] for s in Path("/proc/cpuinfo").read_text().splitlines()
                           if s.startswith("model name")),system=platform.release(),affinity=sorted(os.sched_getaffinity(0)))
    files = {k:work/next(x for x in cmd if "." in x) for k,cmd in COMMANDS.items()}
    for key,src in modules().items():
        probes = []
        record["images"][key] = dict(binary=digest(programs[key].read_bytes()),source=digest(src),bytes=len(src),
                                     tokens=len(encoding.encode(src.decode())),mutations=probes)
        for i,bad in enumerate(changes(key,src)):
            files[key].write_bytes(bad)
            proc = subprocess.run([programs[key],*COMMANDS[key]],cwd=work,env=env,capture_output=True,timeout=30)
            row = dict(source=digest(bad),status=proc.returncode,out=proc.stdout.decode(),err=proc.stderr.decode())
            check_probe(key,i,bad,row)
            probes.append(row)
        files[key].write_bytes(src)
    identities(record,fresh=True)
    for i,order in schedule():
        trials = [trial(work,env,programs[key],key) for key in order]
        record["samples"].append(dict(index=i,trials=trials))
    for key,src in modules().items():
        require(record["images"][key]["binary"]==digest(programs[key].read_bytes())
                and files[key].read_bytes()==src,"checker or source changed")
    record["elapsed_ms"] = analyze(record,fresh=True)
    return record


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect",type=Path)
    args = cli.parse_args()
    if args.collect:
        with tempfile.TemporaryDirectory() as d:
            result = collect(Path(d))
        with args.collect.open("x") as f:
            print(json.dumps(result,indent=2,allow_nan=False),file=f)
    else:
        result = json.loads(REPORT.read_bytes())
        require(result["elapsed_ms"]==analyze(result),"stale estimates")
        require(result["kernel"]==verify(EXAMPLE.read_text()),"invalid proof replay")
    for label,cell in result["elapsed_ms"]["cells"].items():
        print(label,cell["ratio"],cell["simultaneous95"])
