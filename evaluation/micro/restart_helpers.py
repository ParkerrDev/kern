"""Time the published search helpers at their original offsets in both slots."""
import argparse
from itertools import permutations, product
import json
import lzma
import os
from pathlib import Path
import random
import subprocess
import tempfile

from . import bounded_helpers, digest, images, lex_batch, prefix_batches as batch
from . import private_replay, scan_checks, scan_dispatch, scan_restart as study
from ..contract import require
from ..observe import Capture
from ..observe.report import audit


def cases(n):
    if n:
        rows = bounded_helpers.grid(n)
        for width in (256,311,4096,8192,study.base.LIMITS[n]+1,131072):
            for pos in (0,63,64,127,128,143,151,159,160,177,191,192,209,255):
                if f"s{n}/{width}/{pos}" not in rows:
                    rows[f"extra{n}/{width}/{pos}"] = width,pos,11,n
        return rows
    rows = {}
    for count,width in product((1,4,5,8,16,128),(256,4096,8192,131072)):
        for pos in sorted({0,127,128,151,191,192,239,min(2048,width),width}):
            if count*min(width,pos+1)<=1<<22:
                rows[f"loop{count}/{width}/{pos}"] = width,pos,11,count
    return rows


def jobs():
    items = list(product(study.COUNTS,batch.SLOTS,(1,2)))
    random.Random(19840291).shuffle(items)
    for n,slot,i in items:
        yield n,slot,i,f"{n}-{slot}-{i}"


def schedule(n,slot,i):
    rng = random.Random(60013177+932*n+53*i+batch.SEEDS[slot])
    rows = cases(n)
    orders = list(permutations(range(3)))
    draws = {k:rng.sample(orders,6)+rng.sample(orders*10,60) for k in rows}
    plan = []
    for block in range(-6,60):
        for k in rng.sample(list(rows),len(rows)):
            order = [batch.SLOTS[slot][t] for t in draws[k][block+6]]
            plan.append((block,k,(rng.randrange(64),rng.randrange(64),*rows[k],block%2,*order)))
    return plan


def probe(tmp,root,n,slot,i):
    inputs = json.loads((root/"results.json").read_bytes())["inputs"]
    require(inputs["runner"]==digest(Path(study.__file__).read_bytes()),"changed runner")
    libc = digest(Path("/usr/lib/libc.so.6").read_bytes())
    require(inputs["libc"]==libc,"changed library")
    assembly = [".intel_syntax noprefix",".text"]
    bodies = []
    for index,v in enumerate(batch.SLOTS[slot][:2]):
        name = "Prior" if slot!="identical" and v else "Kern"
        key = images.MODES[i-1]+"/"+name
        pin = inputs["trace"]["scans"][key]
        image = (root/key/"program").read_bytes()
        start = pin["offset"]
        blob = image[start:start+pin["size"]]
        require(digest(image)==pin["elf"]==inputs["programs"][key]["image"] and
                digest(blob)==pin["sha256"] and image.count(blob)==1,"wrong search code")
        label = f"v{index}_scan"
        (tmp/(label+".bin")).write_bytes(blob)
        assembly += [".p2align 13",f".fill {start%4096},1,0x90",
                     ".global "+label,label+":",f'.incbin "{label}.bin"']
        bodies.append((key,blob,start%4096))
    require((bodies[0][1]==bodies[1][1])==(slot=="identical"),"wrong identical control")
    wrappers = images.insert(batch.wrappers(),"{v0_compare,v1_compare,system_compare}",
                             "{system_compare,system_compare,system_compare}")
    (tmp/"common.h").write_text(wrappers)
    (tmp/"both.s").write_text("\n".join(assembly)+"\n")
    source = (batch.ROOT/"prefix_batches.c").read_bytes()
    (tmp/"probe.c").write_bytes(source)
    flags = [f for f in lex_batch.FLAGS if f not in ("-shared","-fPIC")]
    lex_batch.command(tmp,"gcc",*flags,"-fno-builtin-memchr","probe.c","both.s","-o","probe")
    code = (tmp/"probe").read_bytes()
    symbols = subprocess.check_output(["nm","-n","probe"],cwd=tmp,text=True,timeout=20)
    offsets = {p[2]:int(p[0],16) for row in symbols.splitlines() if len(p:=row.split())==3}
    scans = []
    for j,(key,blob,offset) in enumerate(bodies):
        at = offsets[f"v{j}_scan"]
        require(at%4096==offset and code[at:at+len(blob)]==blob,"moved scan")
        scans.append(dict(program=key,offset=at,sha256=digest(blob)))
    require(scans[1]["offset"]-scans[0]["offset"]==8192,"slot spacing changed")
    return code,dict(libc=libc,scans=scans,harness=digest(source),runner=digest(Path(__file__).read_bytes()))


def trial(work,cpu,n,slot,i,key):
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        code,meta = probe(Path(tmp),work/str(n),n,slot,i)
    path = work/key
    plan = schedule(n,slot,i)
    packet = scan_dispatch.packet(plan)
    meta.update(plan=digest(packet),binary=digest(code))
    if cpu is not None:
        saved = os.sched_getaffinity(0)
        require(cpu in saved,"CPU unavailable")
        path.mkdir()
        (path/"probe").write_bytes(code)
        (path/"probe").chmod(0o700)
        try:
            with Capture(path/"host.json",exclude=[cpu]) as observer:
                os.sched_setaffinity(0,{cpu})
                with observer.trial("search","paired",0):
                    raw = subprocess.check_output([path/"probe"],input=packet,timeout=120)
                (path/"samples").write_bytes(raw)
                observer.metadata.update(**meta,cpu=cpu,samples=digest(raw))
        finally:
            os.sched_setaffinity(0,saved)
    raw = (path/"samples").read_bytes()
    host = audit(path/"host.json")
    pins = host["metadata"]
    require((path/"probe").read_bytes()==code and pins==dict(**meta,cpu=pins["cpu"],
            samples=digest(raw)),"changed measurement")
    require(host["observer"]["target_cpus"]==[pins["cpu"]] and host["window"]["completed"]
            and len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete observation")
    batch.pairs(raw,plan,slot)
    return private_replay.pack_times(raw,plan),dict(**pins,host=scan_checks.conditions(path/"host.json"))


def export(work,folder):
    notes = {}
    with lzma.open(folder/"helpers.xz","xb",preset=2) as stream:
        for job in jobs():
            packed,notes[job[-1]] = trial(work,None,*job)
            stream.write(packed)
    data = dict(sha256=digest((folder/"helpers.xz").read_bytes()),helpers=notes)
    (folder/"helpers.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def replay(folder,write=False):
    data = json.loads((folder/"helpers.json").read_bytes())
    require(digest((folder/"helpers.xz").read_bytes())==data["sha256"],"changed measurements")
    groups = {}
    with lzma.open(folder/"helpers.xz","rb") as stream:
        for n,slot,i,key in jobs():
            plan = schedule(n,slot,i)
            pins = data["helpers"][key]
            raw = private_replay.unpack_times(stream.read(len(plan)*private_replay.ROW.size),plan)
            require(digest(scan_dispatch.packet(plan))==pins["plan"] and digest(raw)==pins["samples"],
                    "changed schedule or samples")
            for group,cells in batch.pairs(raw,plan,slot).items():
                result = batch.copy_intervals.estimates(cells,list(cells))["cells"]
                groups.setdefault(group,{}).setdefault(slot,[None,None])[i-1] = result
            print(key,"replayed",flush=True)
        require(stream.read(1)==b"","extra helper samples")
    table = batch.table(groups,details=True)
    if write:
        (folder/"helpers.csv").write_bytes(table)
    require(table==(folder/"helpers.csv").read_bytes(),"changed outcomes")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--collect",type=int,metavar="CPU")
    group.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=study.PUBLISHED)
    args = cli.parse_args()
    if args.collect is not None or args.export:
        require(args.work,"specify the original work directory")
    if args.collect is not None:
        for job in jobs():
            trial(args.work.resolve(),args.collect,*job)
    else:
        if args.export:
            export(args.work.resolve(),args.archive)
        replay(args.archive,args.export)
