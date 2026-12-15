"""Collect or replay the x86-64 Slop search dispatch experiment."""
import argparse
import gzip
from itertools import permutations
import json
import lzma
import os
from pathlib import Path
import random
import subprocess
import tempfile

from . import ROOT, digest, images, mask_batches, mask_replay, prefix_batches as batch
from . import private_replay as archive, scan_records as records, single_search, two_fields
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

PUBLISHED = ROOT/"history/scan_dispatch"
CONTROLS = ((255,255),(256,127),(256,128),(311,311),(1319,479),(4096,128),
            (4096,4096),(8191,8191),(8192,128),(8192,2032),(8192,2040),
            (8192,2048),(8192,8192),(131073,1551),(131073,131073))


def grid():
    # Revisit every four-search condition from the earlier repeat study.
    rows = {k:r for k,r in batch.cache_grid("repeat").items() if k.startswith("s/")}
    for n,p in CONTROLS:
        for count in (1,2,3,4,5,8,16,64,2048):
            if count==4 and f"s/{n}/{p}" in rows:
                continue
            if count*min(p+1,n)<=1<<22:
                rows[f"s{count}/{n}/{p}"] = (n,p,11,count)
        for name,op in (("cmp",10),("cs",12),("sc",13),("ccsc",0),("null",8)):
            rows[f"{name}/{n}/{p}"] = (n,p,op,4)
    return rows


def schedule(slot,index):
    rng = random.Random(54017231+743*index+batch.SEEDS[slot])
    rows = grid()
    orders = list(permutations(range(3)))
    draws = {k:rng.sample(orders,6)+rng.sample(orders*10,60) for k in rows}
    plan = []
    for block in range(-6,60):
        for k in rng.sample(list(rows),len(rows)):
            order = [batch.SLOTS[slot][t] for t in draws[k][block+6]]
            plan.append((block,k,(rng.randrange(64),rng.randrange(64),*rows[k],block%2,*order)))
    return plan


def packet(plan):
    return "".join(" ".join(map(str,(i,*r)))+"\n" for i,(_,_,r) in enumerate(plan)).encode()


def helper(root,prior,slot,index,cpu):
    target = root/f"{slot}{index}"
    if cpu is not None:
        target.mkdir()
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        code = mask_batches.build(Path(tmp),root,"repeat",slot,images.MODES[index-1],prior,None)
        scans = [(Path(tmp)/f"v{i}_scan.bin").read_bytes() for i in range(2)]
        require((scans[0]==scans[1])==(slot=="identical"),"wrong control")
    plan = schedule(slot,index)
    data = packet(plan)
    pins = dict(plan=digest(data),probe=digest(code),scans=list(map(digest,scans)),
                runner=digest(Path(__file__).read_bytes()),libc=digest(Path("/usr/lib/libc.so.6").read_bytes()))
    path = target/"probe"
    if cpu is not None:
        path.write_bytes(code)
        path.chmod(0o700)
        saved = os.sched_getaffinity(0)
        try:
            with Capture(target/"host.json",exclude=[cpu]) as capture:
                os.sched_setaffinity(0,{cpu})
                with capture.trial("helpers","paired",0):
                    raw = subprocess.check_output([path],input=data,timeout=180)
                (target/"samples").write_bytes(raw)
                capture.metadata.update(**pins,cpu=cpu,samples=digest(raw))
        finally:
            os.sched_setaffinity(0,saved)
    raw = (target/"samples").read_bytes()
    host = audit(target/"host.json")
    meta = host["metadata"]
    require(path.read_bytes()==code and meta==dict(**pins,cpu=meta["cpu"],samples=digest(raw)),
            "changed probe, plan or data")
    require(host["observer"]["target_cpus"]==[meta["cpu"]] and host["window"]["completed"] and
            len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
    batch.pairs(raw,plan,slot)
    return dict(**meta,risks=host["risks"],changes=host["changes"],ac=host["initial"]["ac"],
                profile=host["initial"]["profile"],observations=host["samples"])


def collect(root,prior,cpu):
    require(cpu in os.sched_getaffinity(0),"timing CPU unavailable")
    root.mkdir(parents=True)
    folder = root/"repeat"
    meta = records.inputs(folder,prior,True)
    runs = list(archive.records("dispatch"))
    random.Random(28871993).shuffle(runs)
    for slot,index,key in runs:
        print(key,helper(root,prior,slot,index,cpu)["risks"],flush=True)
    single_search.run(folder,records.programs(),records.SEEDS,meta,cpu)


def export(root,prior,destination):
    folder = root/"repeat"
    meta = records.inputs(folder,prior,False)
    single_search.run(folder,records.programs(),records.SEEDS,meta,None)
    destination.mkdir(parents=True)
    helpers = {}
    with lzma.open(destination/archive.DATA,"xb",preset=2) as stream:
        for seed in records.SEEDS:
            raw = gzip.decompress((folder/str(seed)/"samples.gz").read_bytes())
            require(len(raw)<archive.PROGRAM_LIMIT and b"\n" not in raw,"bad program archive")
            for _,_,_,results in json.loads(raw):
                for _,item in results:
                    fields = {"output","exit","prepared_ns","wall_ns","user_us","system_us","maxrss_kib"}
                    require(set(item)==fields and all(item[k] is None or type(item[k]) is int
                            for k in fields-{"output"}),"unexpected program data")
            stream.write(raw+b"\n")
        for slot,index,key in archive.records("dispatch"):
            helpers[key] = helper(root,prior,slot,index,None)
            plan = schedule(slot,index)
            raw = (root/f"{slot}{index}"/"samples").read_bytes()
            packed = archive.pack_times(raw,plan)
            require(archive.unpack_times(packed,plan)==raw,"lossy timing export")
            stream.write(packed)
    (destination/"programs.json").write_bytes((folder/"results.json").read_bytes())
    manifest = dict(sha256=digest((destination/archive.DATA).read_bytes()),helpers=helpers)
    (destination/archive.MANIFEST).write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")


def replay(folder,write=False):
    manifest = json.loads((folder/archive.MANIFEST).read_bytes())
    path = folder/archive.DATA
    require(digest(path.read_bytes())==manifest["sha256"],"changed archive")
    report = json.loads((folder/"programs.json").read_bytes())
    with lzma.open(path,"rb") as stream:
        mask_replay.program_replay(stream,report,records)
        results = {}
        for slot,index,key in archive.records("dispatch"):
            plan = schedule(slot,index)
            pins = manifest["helpers"][key]
            raw = archive.unpack_times(stream.read(archive.ROW.size*len(plan)),plan)
            require(pins["plan"]==digest(packet(plan)) and pins["samples"]==digest(raw),
                    "changed helper schedule or timings")
            for group,cells in batch.pairs(raw,plan,slot).items():
                estimates = batch.copy_intervals.estimates(cells,list(cells))["cells"]
                results.setdefault(group,{}).setdefault(slot,[None,None])[index-1] = estimates
            print(key,"replayed",flush=True)
        require(stream.read(1)==b"","extra timing records")
    data = batch.table(results,details=True)
    csv = folder/"helpers.csv"
    if write:
        csv.write_bytes(data)
    require(data==csv.read_bytes(),"changed classifications")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--collect",type=int,metavar="CPU")
    group.add_argument("--export",action="store_true")
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=PUBLISHED)
    args = cli.parse_args()
    if args.collect is not None or args.export:
        require(args.prior and args.work,"specify prior checkout and work folder")
        if args.collect is not None:
            collect(args.work.resolve(),args.prior.resolve(),args.collect)
            return
        export(args.work.resolve(),args.prior.resolve(),args.archive)
    replay(args.archive,args.export)


if __name__=="__main__":
    main()
