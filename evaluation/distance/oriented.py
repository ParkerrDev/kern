"""Compare cost-based pair orientation with both fixed-order and original programs."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import subprocess

from evaluation.stats import positive, require
from evaluation.stats.timings import rank, ratios
from .builds import rebuild
from .focus import SCANS
from .inputs import OUT, SRC, digest, expected, fetch
from .paired import FIXTURES, ROUNDS, WARMUP, schedule

REPORT = Path("bench/distance-oriented.json")
DEST = OUT/"oriented"
PLAN = dict(scored=False, seed=781529, warmup=WARMUP, rounds=ROUNDS)
TOOLS = {"kern":("Kern",SRC/"oriented.kn"), "cWord":("C",SRC/"oriented.c"),
         "rustWord":("Rust",Path("bench/rust/src/bin/oriented.rs"))}
MODES = ("", "Fixed", "Prior")
KEYS = tuple(t+s for s in MODES for t in TOOLS)
PAIRS = [(k,k+s) for k in TOOLS for s in MODES[1:]] + [("kern","cWord"),("kern","rustWord")]
SOLVER = "da6ff4e0768c4deb4fff02b9feb77d7f0a300fcef85dccb96dff896330e874fa"


# Derived separately from the two source files pinned in inputs.py.
LENGTHS = {"input.txt":"746ea94948a295718e35904ce455ab5ef5991aa99fbffb1df1c733d4cd1ed4ad",
           "levenshtein-words.txt":"fb316c14c47f7d61885449c83206ad898d25e3f5a55102cba3d8abc865adfab4"}


def fixed(tool, code):
    """Retain packed result storage, row handling and output. Drop direction selection."""
    def edit(old, new):
        nonlocal code
        require(code.count(old)==1, f"ambiguous fixed-order edit for {tool}")
        code = code.replace(old,new)

    def span(first, end, replacement):
        lo = code.index(first)
        hi = code.index(end, lo)
        edit(code[lo:hi], replacement)

    if tool == "kern":
        span("# One stripe", "# Column j", "")
        span("  words lengths", "  buf scores", "")
        span("      var j=0;\n      while j<count", "        j=j+1;", """      var j=i+1;
      while j<count {
        let width=arg(j+1,text);
        scores[pair_slot(i,j)].value=distance(m,width);
""")
        span("    var i=0;\n    while i<count {\n      let m=arg(i+1,pattern);\n      lengths",
             "    compare(count);", "    var i=0;\n")
        edit("    var pos=0;\n    i=0;", "    var pos=0;")
    elif tool == "cWord":
        edit(", blocks[WORDS]", "")
        edit("        blocks[i] = (lengths[i] + 63) / 64;\n", "")
        span("            size_t a = blocks", "                int score =", "            if (i < j) {\n")
    else:
        span("            let a = pattern", "                let index =", "            if i < j {\n")
    return code


def sources(controls):
    for suffix in MODES:
        for key,(label,path) in TOOLS.items():
            if suffix == "Prior":
                path = Path(next(iter(controls[key]["source"])))
            raw = path.read_bytes()
            if suffix == "Fixed":
                raw = fixed(key,raw.decode()).encode()
                path = DEST/("fixed"+path.suffix)
            title = label + (" "+suffix.lower() if suffix else "")
            yield key+suffix,key,title,path,raw


def work(lengths):
    rows = [(m,n) for i,m in enumerate(lengths) for n in lengths[i+1:]]
    costs = [((m+63)//64*n, (n+63)//64*m) for m,n in rows]
    return dict(pairs=len(rows), reversed=sum(b<a for a,b in costs), ties=sum(a==b for a,b in costs),
                original=sum(a for a,b in costs), chosen=sum(min(a,b) for a,b in costs))


def metadata():
    archive = json.loads(SCANS.read_bytes())
    return dict(plan=PLAN, control=digest(SCANS.read_bytes()), fixtures=archive["fixtures"],
                launcher=archive["launcher"], solver=SOLVER,
                harness={f:digest((SRC/f).read_bytes()) for f in
                         ("oriented.py","inputs.py","builds.py","paired.py","run.py","measure.c")})


def recipe(ref, path, dest):
    old = next(iter(ref["source"]))
    return [str(path) if word == old else str(dest) if word == ref["path"] else word
            for word in ref["command"]]


def specs():
    import tiktoken
    from .focus import SCAN, specs as current
    encoding = tiktoken.get_encoding("o200k_base")
    refs = current(SCAN)
    require(digest(Path(".venv/bin/z3").read_bytes()) == SOLVER, "unexpected solver")
    result = {}
    for key,tool,name,path,raw in sources(refs):
        require(path.read_bytes()==raw, "source changed")
        dest = DEST/key
        ref = refs[tool]
        result[key] = dict(name=name,path=str(dest),source={str(path):digest(raw)},
                           tokens=len(encoding.encode(raw.decode())), compiler=ref["compiler"],
                           command=recipe(ref,path,dest))
    return result


def build_order():
    rng = random.Random(PLAN["seed"]+1)
    for i in range(-WARMUP,ROUNDS):
        yield i,rng.sample(KEYS,len(KEYS))


def check_images(record):
    refs = json.loads(SCANS.read_bytes())["images"]
    images = record["images"]
    require(len(images["kern"]["compiler"])==64 and len(bytes.fromhex(images["kern"]["compiler"]))==32,
            "compiler digest")
    require(tuple(images)==KEYS, "program set changed")
    require(len({row["binary"] for row in images.values()})==len(KEYS),"duplicate executable")
    for key,tool,name,path,raw in sources(refs):
        row = images[key]
        ref = refs[tool]
        require(row["name"]==name and row["path"]==str(DEST/key), "label or destination")
        require(row["source"]=={str(path):digest(raw)}, "source changed")
        require(row["command"]==recipe(ref,path,DEST/key), "compiler flags changed")
        compiler = images["kern"]["compiler"] if tool=="kern" else ref["compiler"]
        require(row["compiler"]==compiler, "different compiler")
        require(len(row["binary"])==64 and len(bytes.fromhex(row["binary"]))==32, "binary digest")
        positive(row["tokens"])
        positive(row["bytes"])
        if key.endswith("Prior"):
            require(all(row[k]==ref[k] for k in ("source","binary","tokens","bytes")), "prior image changed")


def validate(record):
    require(record["plan"]["scored"] is False and
            all(record[k]==v for k,v in metadata().items()), "measurement plan changed")
    require(type(record["cpu"]) is int and record["cpu"] in record["build_affinity"],"affinity")
    check_images(record)
    answers = {f:record["fixtures"][f]["output"] for f in FIXTURES}
    for (i,order),block in zip(build_order(),record["builds"],strict=True):
        require(block["block"]==i and list(block["trials"])==order, "build order")
        for key,row in block["trials"].items():
            image = record["images"][key]
            require((row["binary"],row["bytes"])==(image["binary"],image["bytes"]), "unstable build")
            require(row["output"]==answers, "wrong rebuilt output")
            for k in ("ms","cpu","rss"):
                positive(row[k])
    for (i,f,order),block in zip(schedule(KEYS,PLAN["seed"]),record["blocks"],strict=True):
        require((block["block"],block["file"],list(block["trials"]))==(i,f,order), "runtime order")
        for row in block["trials"].values():
            require(row["output"]==answers[f], "wrong runtime output")
            for k in ("ms","cpu","rss"):
                positive(row[k])
    require(set(record["lengths"])==set(record["work"])==set(FIXTURES),"workload changed")
    for f in FIXTURES:
        meta = record["fixtures"][f]
        lengths = record["lengths"][f]
        require(digest(json.dumps(lengths).encode())==LENGTHS[f],"different word lengths")
        require(len(lengths)==meta["words"] and all(type(n) is int and 0<=n<=1024 for n in lengths),
                "invalid lengths")
        require(record["work"][f]==work(lengths) and work(lengths)["pairs"]==meta["pairs"],"work changed")


def estimates(record, build=False, metric="ms"):
    cells = {}
    for f in (("",) if build else FIXTURES):
        blocks = [b for b in record["builds" if build else "blocks"]
                  if b["block"]>=0 and (build or b["file"]==f)]
        for a,b in PAIRS:
            rows = []
            for block in blocks:
                trials = block["trials"]
                first = "candidate" if list(trials).index(a)<list(trials).index(b) else "baseline"
                rows.append(dict(block=str(block["block"]),first=first,candidate_ok=True,baseline_ok=True,
                                 candidate=trials[a][metric],baseline=trials[b][metric]))
            cells[" / ".join(filter(None,(f,a,b)))] = rows
    return ratios(cells,tuple(cells),core=False)


def analyze(record):
    validate(record)
    return dict(wall_ms=estimates(record),cpu_ms=estimates(record,metric="cpu"),
                warm_ms=estimates(record,build=True))


def summarize(record):
    require(record["estimates"]==analyze(record), "stale comparison")
    result = dict(cases={}, model=record["model"], rounds=ROUNDS)
    for key,image in record["images"].items():
        item = {k:image[k] for k in ("name","tokens","bytes")}
        for output,field in (("build","ms"),("buildCpu","cpu"),("buildRss","rss")):
            item[output] = rank(sorted(b["trials"][key][field] for b in record["builds"] if b["block"]>=0),50)
        for size,f in zip(("large","small"),FIXTURES,strict=True):
            runs = [b["trials"][key] for b in record["blocks"] if b["block"]>=0 and b["file"]==f]
            item[size] = {k:rank(sorted(x[k] for x in runs),50) for k in ("ms","cpu","rss")}
            meta = record["fixtures"][f]
            note = f'{meta["pairs"]:,} pairs  /  {ROUNDS} blocks  /  {record["model"].split()[-1]}'
            result[size] = dict(**meta,note=note)
        result["cases"][key] = item
    return result


def collect(cpu):
    from .run import run_case
    DEST.mkdir(parents=True, exist_ok=True)
    refs = json.loads(SCANS.read_bytes())["images"]
    for key,_,_,path,raw in sources(refs):
        if key.endswith("Fixed"):
            path.write_bytes(raw)
    subprocess.run(["cc","-O2","-Wall","-Werror",SRC/"measure.c","-o",OUT/"measure"],check=True)
    record = metadata()
    require(digest((OUT/"measure").read_bytes())==record["launcher"],"launcher changed")
    data = {}
    for f in FIXTURES:
        words = fetch(f).split()
        answer = expected(words)
        require(digest(answer)==record["fixtures"][f]["output"],"oracle changed")
        data[f] = words,answer
    lengths = {f:list(map(len,words)) for f,(words,_) in data.items()}
    images = specs()
    model = next(l.split(": ")[1] for l in Path("/proc/cpuinfo").read_text().splitlines()
                 if l.startswith("model name"))
    record.update(images=images,builds=[],blocks=[],lengths=lengths,work={f:work(v) for f,v in lengths.items()},
                  system=platform.release(),model=model,cpu=cpu,build_affinity=sorted(os.sched_getaffinity(0)))
    require(cpu in record["build_affinity"],"CPU unavailable")
    for i,order in build_order():
        trials = {k:rebuild(images[k],data) for k in order}
        record["builds"].append(dict(block=i,trials=trials))
        print("build",i,flush=True)
    require(specs()==images,"changed source")
    for image in images.values():
        raw = Path(image["path"]).read_bytes()
        image.update(binary=digest(raw),bytes=len(raw))
    check_images(record)
    os.sched_setaffinity(0,{cpu})
    for i,f,order in schedule(KEYS,PLAN["seed"]):
        words,answer = data[f]
        trials = {k:dict(**run_case([images[k]["path"]],words,answer),output=digest(answer)) for k in order}
        record["blocks"].append(dict(block=i,file=f,trials=trials))
        print("run",i,f,flush=True)
    require(all(digest(Path(image["path"]).read_bytes())==image["binary"] for image in images.values()),
            "changed executable")
    require(all(record[k]==v for k,v in metadata().items()),"changed harness")
    require(all(images[k]==row | {"binary":images[k]["binary"],"bytes":images[k]["bytes"]}
                for k,row in specs().items()), "changed inputs")
    record["estimates"] = analyze(record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu",type=int,default=4)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    if args.out:
        require(not args.out.exists(), "choose a new output")
        result = collect(args.cpu)
        with args.out.open("x") as stream:
            print(json.dumps(result,indent=2,allow_nan=False),file=stream)
    else:
        result = json.loads(REPORT.read_bytes())
        summarize(result)
    for name,cell in result["estimates"]["wall_ms"]["cells"].items():
        print(name,cell["ratio"],cell["simultaneous95"])
