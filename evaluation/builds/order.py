"""Unscored process builds of complete signed programs, with output checks."""
import argparse
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import tempfile
import time

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import HERE, ROOT
from .archive import recorded_input
from .prior_compiler import build as build_prior

REPORT = ROOT/"bench/order-builds.json"
PLAN = dict(seed=677213, warmup=2, blocks=30, scored=False, status="NOT_RUN",
            cache="Toolchains and dependencies prepared. OS caches retained. Fresh processes.")
CASES = {"contracts": ("examples/clamp.kn", "examples/laws.kn"),
         **{name: (f"bench/{name}.kn", f"bench/{name}.laws.kn") for name in ("clamp","median","between")}}
RUST = "bench/rust/src/main.rs"
STATES = ["empty", "existing"]
MIN, MAX = -(1 << 63), (1 << 63)-1


def digest(data):
    return sha256(data).hexdigest()


def engines(case):
    # Only the existing Rust clamp accepts the same signed i64 domain.
    return ["order","z3","rust"] if case == "contracts" else ["order","z3"]


def samples(case):
    if case in ("contracts","clamp"):
        return [([x], min(max(x,0),100)) for x in (MIN,-1,0,1,42,99,100,101,MAX)]
    args = [(MIN,0,MAX),(MAX,0,MIN),(1,1,1),(3,3,2),(-1,0,0),(3,-7,6),(0,MAX,0)]
    return [([a,b,c], sorted((a,b,c))[1] if case == "median" else int(a <= b <= c))
            for a,b,c in args]


def schedule():
    rng = random.Random(PLAN["seed"])
    cells = [(c,s) for c in CASES for s in STATES]
    pool = {}
    for case,state in cells:
        orders = list(permutations(engines(case)))
        pool[case,state] = orders*(PLAN["blocks"]//len(orders))
        rng.shuffle(pool[case,state])
    for block in range(-PLAN["warmup"],PLAN["blocks"]):
        rng.shuffle(cells)
        for case,state in cells:
            order = pool[case,state][block] if block>=0 else tuple(engines(case))
            yield case,state,block,list(order)


def command(case,engine):
    if engine=="rust":
        return ["rustc","--edition=2024","-O","-Cstrip=symbols","--extern","anyhow=$rlib",RUST]
    src,laws = CASES[case]
    extra = ["--order","--no-solver"] if engine=="order" else []
    return ["kern","build",src,"--strict","--laws",laws,*extra]


def inputs(*, fresh=False):
    paths = [RUST,"bench/rust/Cargo.lock","bench/rust/Cargo.toml","evaluation/builds/order.py",
             "evaluation/stats/timings.py",*(f for pair in CASES.values() for f in pair)]

    def source(path):
        if fresh:
            return (ROOT/path).read_bytes()
        if path == "evaluation/builds/order.py":
            return (HERE/"history/order-pilot.py").read_bytes()
        return recorded_input(path)

    return {p:digest(source(p)) for p in paths}


def validate(row,case):
    positive(row["wall_ns"])
    positive(row["bytes"])
    require(row["exits"]==[0]*len(samples(case)), "failed execution")
    require(row["answers"]==[str(x)+"\n" for _,x in samples(case)], "wrong output")
    require(len(row["image"])==64 and bytes.fromhex(row["image"]).hex()==row["image"],"image digest")


def analyze(report, *, fresh=False):
    require(report["plan"]==PLAN and report["inputs"]==inputs(fresh=fresh),"order pilot plan or source changed")
    tools = report["tools"]
    require(set(tools)=={"kern","z3","rustc","rlib"},"tool inventory changed")
    for value in tools.values():
        require(len(value)==64 and bytes.fromhex(value).hex()==value,"tool digest")
    control = json.loads((HERE.parent/"evidence/order.json").read_bytes())
    require(tools["kern"]==control[0]["compiler_sha256"],"unrecognized compiler")
    member, = [line.split() for line in (ROOT/"packaging/manifest").read_text().splitlines()
               if line.startswith("member ")]
    require(tools["z3"]==member[2],"unrecognized proof backend")
    require(report["machine"]=="x86_64" and report["system"]=="Linux","unexpected host")
    fixed = {}
    cells = {f"{c}/{s}/{other}":[] for c in CASES for s in STATES for other in engines(c)[1:]}
    for group,(case,state,block,order) in zip(report["trials"],schedule(),strict=True):
        require([group[k] for k in ("case","state","block","order")]==[case,state,block,order],
                "missing build or changed block order")
        runs = group["runs"]
        require(list(runs)==order,"trial order changed")
        for engine,row in runs.items():
            require(row["command"]==command(case,engine) and row["existing"] is (state=="existing"),
                    "wrong build inputs")
            validate(row,case)
            key = (case,"rust" if engine=="rust" else "kern")
            image = row["image"],row["bytes"]
            require(fixed.setdefault(key,image)==image,"program changed across builds or proof engines")
        if block<0:
            continue
        for other in engines(case)[1:]:
            cells[f"{case}/{state}/{other}"].append(dict(block=str(block),
                first="candidate" if order.index("order")<order.index(other) else "baseline",
                candidate=runs["order"]["wall_ns"],baseline=runs[other]["wall_ns"],
                candidate_ok=True,baseline_ok=True))
    return ratios(cells,list(cells),False)


def trial(work,tools,case,state,engine):
    cmd = command(case,engine)
    exe = work/f"{case}-{state}-{engine}"
    actual = [tools[cmd[0]],*[arg.replace("$rlib",str(tools["rlib"])) for arg in cmd[1:]],"-o",exe]
    if state=="empty":
        exe.unlink(missing_ok=True)
    elif not exe.exists():
        subprocess.run(actual,check=True,capture_output=True,timeout=30)
    exists = exe.exists()
    previous = exe.stat().st_ino if exists else None
    start = time.perf_counter_ns()
    p = subprocess.run(actual,capture_output=True,check=True,timeout=30)
    wall = time.perf_counter_ns()-start
    require(not p.stdout and not p.stderr,"unexpected compiler output")
    image = exe.read_bytes()
    if engine!="rust":
        require(exe.stat().st_ino!=previous,"Kern did not replace the artifact")
        subprocess.run([tools["kern"],"audit",exe],capture_output=True,check=True,timeout=10)
    answers, exits = [], []
    for args,_ in samples(case):
        p = subprocess.run([exe,*map(str,args)],capture_output=True,check=True,timeout=10)
        require(not p.stderr,"unexpected application diagnostic")
        answers.append(p.stdout.decode())
        exits.append(p.returncode)
    row = dict(command=cmd,existing=exists,wall_ns=wall,image=digest(image),bytes=len(image),
               answers=answers,exits=exits)
    validate(row,case)
    return row


def collect():
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp)
        build_prior(work/"kern", order=True)
        (work/".venv").symlink_to(ROOT/".venv", target_is_directory=True)
        return measure(work)


def measure(work):
    rustc = Path(subprocess.check_output(["rustup","which","rustc"],text=True).strip())
    rlib, = (ROOT/"bench/rust/target/release/deps").glob("libanyhow-*.rlib")
    tools = dict(kern=work/"kern", z3=ROOT/".venv/bin/z3", rustc=rustc, rlib=rlib)
    def pins():
        return {k:digest(p.read_bytes()) for k,p in tools.items()}
    report = dict(plan=PLAN,tools=pins(),inputs=inputs(fresh=True),machine=platform.machine(),system=platform.system(),
                  kernel=platform.release(),affinity=sorted(os.sched_getaffinity(0)),
                  cpu=next(s.split(": ",1)[1] for s in Path("/proc/cpuinfo").read_text().splitlines()
                           if s.startswith("model name")),
                  rustc=subprocess.check_output([rustc,"-Vv"],text=True),
                  z3=subprocess.check_output([tools["z3"],"-version"],text=True),trials=[])
    for case,state,block,order in schedule():
        runs = {e:trial(work,tools,case,state,e) for e in order}
        report["trials"].append(dict(case=case,state=state,block=block,order=order,runs=runs))
    require(report["tools"]==pins(),"tool changed during study")
    analyze(report, fresh=True)
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",type=Path,help="write new raw observations to this path")
    args = parser.parse_args()
    if args.collect:
        data = collect()
        with args.collect.open("x") as stream:
            stream.write(json.dumps(data,separators=(",",":"))+"\n")
    else:
        print(json.dumps(analyze(json.loads(REPORT.read_bytes())),indent=2))
