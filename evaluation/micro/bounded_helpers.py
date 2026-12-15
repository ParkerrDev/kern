"""Time the fixed-field search code in both slots with an identical-code control."""
import argparse
from itertools import permutations, product
import json
import lzma
import os
from pathlib import Path
import random
import subprocess
import tempfile

from . import bounded_search as study, bounded_trace, digest, images, lex_batch
from . import prefix_batches as batch, private_replay as archive, scan_checks, scan_dispatch
from ..contract import require
from ..observe import Capture
from ..observe.report import audit


def grid(count):
    end = study.LIMITS[count]
    widths = (4096,8191,8192,11213,20241,end-1,end,end+1,131072)
    return {f"s{count}/{n}/{p}":(n,p,11,count) for n in widths
            for p in sorted({128,2032,2048,n//2,n-1,n})}


def schedule(count,slot,index):
    rng = random.Random(482341+777*count+31*index+batch.SEEDS[slot])
    rows = grid(count)
    orders = list(permutations(range(3)))
    draws = {k:rng.sample(orders,6)+rng.sample(orders*10,60) for k in rows}
    plan = []
    for block in range(-6,60):
        for k in rng.sample(list(rows),len(rows)):
            order = [batch.SLOTS[slot][i] for i in draws[k][block+6]]
            plan.append((block,k,(rng.randrange(64),rng.randrange(64),*rows[k],block%2,*order)))
    return plan


def build(tmp,work,prior,count,slot,mode):
    asm = [".intel_syntax noprefix",".text"]
    bodies = []
    for i,target in enumerate(batch.SLOTS[slot][:2]):
        old = target==1 and slot!="identical"
        name = "Prior" if old else "Kern"
        program = (work/str(count)/mode/name/"program").read_bytes()
        info,blob = bounded_trace.extract(tmp,program,prior if old else images.PROJECT,count,old)
        label = f"v{i}_scan"
        (tmp/(label+".bin")).write_bytes(blob)
        asm += [".p2align 13",f".fill {info['offset']%4096},1,0x90",
                ".global "+label,label+":",f'.incbin "{label}.bin"']
        bodies.append((label,info,blob))
    require((bodies[0][2]==bodies[1][2])==(slot=="identical"),"unexpected helper pair")
    # Every row is a pure search. The comparison operation is unused.
    wrappers = batch.wrappers().replace("{v0_compare,v1_compare,system_compare}",
                                        "{system_compare,system_compare,system_compare}")
    (tmp/"common.h").write_text(wrappers)
    (tmp/"helpers.s").write_text("\n".join(asm)+"\n")
    (tmp/"probe.c").write_bytes((batch.ROOT/"prefix_batches.c").read_bytes())
    flags = [f for f in lex_batch.FLAGS if f not in ("-shared","-fPIC")]
    lex_batch.command(tmp,"gcc",*flags,"-fno-builtin-memchr","probe.c","helpers.s","-o","probe")
    code = (tmp/"probe").read_bytes()
    lines = subprocess.check_output(["nm","-n","probe"],cwd=tmp,text=True,timeout=20)
    symbols = {s[2]:int(s[0],16) for row in lines.splitlines() if len(s:=row.split())==3}
    require(symbols["v1_scan"]-symbols["v0_scan"]==8192,"slot drift")
    for label,info,blob in bodies:
        p = symbols[label]
        require(p%4096==info["offset"]%4096 and code[p:p+len(blob)]==blob,"wrong position")
    return code,[info for _,info,_ in bodies]


def runs():
    jobs = list(product(study.LIMITS,batch.SLOTS,(1,2)))
    random.Random(743327).shuffle(jobs)
    for n,slot,i in jobs:
        yield n,slot,i,f"{n}-{slot}-{i}"


def trial(work,prior,cpu,n,slot,i,key):
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        code,scans = build(Path(tmp),work,prior,n,slot,images.MODES[i-1])
    root = work/key
    plan = schedule(n,slot,i)
    packet = scan_dispatch.packet(plan)
    notes = dict(plan=digest(packet),binary=digest(code),scans=scans,
                 libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                 runner=digest(Path(__file__).read_bytes()))
    if cpu is not None:
        root.mkdir()
        (root/"probe").write_bytes(code)
        (root/"probe").chmod(0o700)
        saved = os.sched_getaffinity(0)
        try:
            require(cpu in saved,"CPU unavailable")
            with Capture(root/"host.json",exclude=[cpu]) as capture:
                os.sched_setaffinity(0,{cpu})
                with capture.trial("search","paired",0):
                    raw = subprocess.check_output([root/"probe"],input=packet,timeout=90)
                (root/"samples").write_bytes(raw)
                capture.metadata.update(**notes,cpu=cpu,samples=digest(raw))
        finally:
            os.sched_setaffinity(0,saved)
    raw = (root/"samples").read_bytes()
    host = audit(root/"host.json")
    meta = host["metadata"]
    require(meta==dict(**notes,cpu=meta["cpu"],samples=digest(raw)) and
            (root/"probe").read_bytes()==code,"different inputs")
    require(host["window"]["completed"] and host["observer"]["target_cpus"]==[meta["cpu"]] and
            len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
    batch.pairs(raw,plan,slot)
    packed = archive.pack_times(raw,plan)
    require(archive.unpack_times(packed,plan)==raw,"lossy timings")
    return packed,dict(**meta,host=scan_checks.conditions(root/"host.json"))


def export(work,prior,folder):
    helpers = {}
    with lzma.open(folder/"helpers.xz","xb",preset=2) as stream:
        for n,slot,i,key in runs():
            data,helpers[key] = trial(work,prior,None,n,slot,i,key)
            stream.write(data)
    manifest = dict(sha256=digest((folder/"helpers.xz").read_bytes()),helpers=helpers)
    (folder/"helpers.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")


def replay(folder,write):
    results = {}
    manifest = json.loads((folder/"helpers.json").read_bytes())
    require(manifest["sha256"]==digest((folder/"helpers.xz").read_bytes()),"changed archive")
    with lzma.open(folder/"helpers.xz","rb") as stream:
        for n,slot,i,key in runs():
            plan = schedule(n,slot,i)
            notes = manifest["helpers"][key]
            raw = archive.unpack_times(stream.read(len(plan)*archive.ROW.size),plan)
            require(notes["plan"]==digest(scan_dispatch.packet(plan)) and
                    notes["samples"]==digest(raw),"changed plan or samples")
            for group,cells in batch.pairs(raw,plan,slot).items():
                estimates = batch.copy_intervals.estimates(cells,list(cells))["cells"]
                results.setdefault(group,{}).setdefault(slot,[None,None])[i-1] = estimates
            print(key,"replayed",flush=True)
        require(stream.read(1)==b"","extra helper samples")
    table = batch.table(results,details=True)
    if write:
        (folder/"helpers.csv").write_bytes(table)
    require(table==(folder/"helpers.csv").read_bytes(),"changed outcomes")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--collect",type=int,metavar="CPU")
    action.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--archive",type=Path,default=study.PUBLISHED)
    args = cli.parse_args()
    if args.collect is not None or args.export:
        require(args.work and args.prior,"specify prior checkout and work folder")
    if args.collect is not None:
        for job in runs():
            _,notes = trial(args.work.resolve(),args.prior.resolve(),args.collect,*job)
            print(job[-1],notes["host"]["risks"],flush=True)
    else:
        if args.export:
            export(args.work.resolve(),args.prior.resolve(),args.archive)
        replay(args.archive,args.export)
