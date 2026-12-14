"""Export only numeric trials, then replay the private-cache studies offline."""
import argparse
import gzip
import json
import lzma
from pathlib import Path
from struct import Struct

from . import ROOT, digest, private_cache as study, prefix_batches as batch, two_fields as programs
from ..contract import require
from ..observe.report import audit

PROFILES = ("fresh","once","repeat","pair")
PUBLISHED = ROOT/"history/private_cache"
DATA = "samples.xz"
MANIFEST = "receipts.json"
ROW = Struct("<III")
PROGRAM_LIMIT = 16 << 20


def schedule(profile,slot,index):
    return list(batch.schedule(slot,index,cache="fresh" if profile=="pair" else profile))


def records(profile):
    for slot in batch.SLOTS:
        for index in (1,2):
            yield slot,index,f"{profile}/{slot}{index}"


def receipt(directory,plan,raw):
    host = audit(directory/"host.json")
    meta = host["metadata"]
    packet = "".join(" ".join(map(str,(i,*row)))+"\n" for i,(_,_,row) in enumerate(plan)).encode()
    require(host["window"]["completed"] and len(host["trials"])==1 and
            host["trials"][0]["completed"] and host["observer"]["target_cpus"]==[meta["cpu"]],
            "incomplete capture")
    require(set(meta)=={"plan","probe","runner","cpu","samples","libc"} and
            meta["plan"]==digest(packet) and meta["samples"]==digest(raw) and
            meta["probe"]==digest((directory/"probe").read_bytes()) and
            meta["runner"]==digest(Path(batch.__file__).read_bytes()),"changed measurement")
    return dict(**meta,risks=host["risks"],changes=host["changes"],ac=host["initial"]["ac"],
                profile=host["initial"]["profile"],observations=host["samples"])


def pack_times(raw,plan):
    lines = iter(raw.splitlines())
    packed = bytearray()
    for i,(_,_,row) in enumerate(plan):
        times = []
        for target in row[7:]:
            key,who,ns = map(int,next(lines,b"").split())
            require((key,who)==(i,target) and ns>0,"different helper order")
            times.append(ns)
        packed.extend(ROW.pack(*times))
    require(next(lines,None) is None,"extra helper sample")
    return packed


def unpack_times(data,plan):
    require(len(data)==len(plan)*ROW.size,"wrong sample count")
    lines = []
    for i,(_,_,row) in enumerate(plan):
        for target,ns in zip(row[7:],ROW.unpack_from(data,i*ROW.size),strict=True):
            lines.append(f"{i} {target} {ns}\n")
    return "".join(lines).encode()


def export(folder,destination):
    destination.mkdir(parents=True,exist_ok=True)
    notes = {}
    with lzma.open(destination/DATA,"xb",preset=2) as out:
        for seed in study.SEEDS:
            path = folder/"private"/str(seed)
            raw = gzip.decompress((path/"samples.gz").read_bytes())
            require(digest(raw)==audit(path/"host.json")["metadata"]["samples"],"changed program trials")
            rows = json.loads(raw)
            programs.pairs(rows,study.programs(),seed)
            for _,_,_,results in rows:
                for _,item in results:
                    fields = {"output","exit","prepared_ns","wall_ns","user_us","system_us","maxrss_kib"}
                    require(set(item)==fields and all(item[f] is None or type(item[f]) is int
                            for f in fields-{"output"}),"unexpected program data")
            require(len(raw)<PROGRAM_LIMIT and b"\n" not in raw,"invalid program records")
            out.write(raw+b"\n")
        for name in PROFILES:
            for slot,index,key in records(name):
                plan = schedule(name,slot,index)
                raw = (folder/key/"samples").read_bytes()
                notes[key] = receipt(folder/key,plan,raw)
                data = pack_times(raw,plan)
                require(unpack_times(data,plan)==raw,"lossy sample export")
                out.write(data)
    manifest = dict(sha256=digest((destination/DATA).read_bytes()),helpers=notes)
    (destination/MANIFEST).write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")


def program_replay(source,report):
    cases = study.programs()
    runs = []
    for seed,notes in zip(study.SEEDS,report["observations"],strict=True):
        raw = source.readline(PROGRAM_LIMIT)
        require(raw.endswith(b"\n") and notes["seed"]==seed and digest(raw[:-1])==notes["samples"],
                "changed program evidence")
        runs.append(programs.estimate(programs.pairs(json.loads(raw),cases,seed),seed))
    cells = {k:[r[k] for r in runs] for k in runs[0]}
    require(cells==report["measurements"] and
            {k:programs.verdict(v) for k,v in cells.items()}==report["verdicts"],"changed program result")


def replay():
    manifest = json.loads((PUBLISHED/MANIFEST).read_bytes())
    path = PUBLISHED/DATA
    require(digest(path.read_bytes())==manifest["sha256"],"changed sample archive")
    with lzma.open(path,"rb") as source:
        program_replay(source,json.loads((ROOT/"private_cache.json").read_bytes()))
        print("program trials and intervals matched",flush=True)
        for name in PROFILES:
            results = {}
            for slot,index,key in records(name):
                plan = schedule(name,slot,index)
                raw = unpack_times(source.read(ROW.size*len(plan)),plan)
                require(digest(raw)==manifest["helpers"][key]["samples"],"changed helper evidence")
                for family,cells in batch.pairs(raw,plan,slot).items():
                    estimates = batch.copy_intervals.estimates(cells,list(cells))["cells"]
                    results.setdefault(family,{}).setdefault(slot,[None,None])[index-1] = estimates
            expected = (PUBLISHED/f"{name}.csv").read_bytes()
            require(batch.table(results,details=True)==expected,f"changed {name} result")
            print(name,"intervals, controls and verdicts matched",flush=True)
        require(source.read(1)==b"","trailing samples")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,type=Path,metavar=("CAPTURES","NEW_DESTINATION"))
    args = cli.parse_args()
    if args.export:
        export(*args.export)
    else:
        replay()


if __name__=="__main__":
    main()
