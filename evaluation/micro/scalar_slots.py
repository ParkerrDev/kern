"""Compare x86-64 task global accesses on the same parser and CPU program inputs."""
import argparse
from collections import Counter
import gzip
from itertools import product
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

from . import ROOT, bounded_search, byte_prefix, canonical, digest, generate, images, mask_replay
from . import measure, oracle, private_replay, scan_checks, scan_loops, scan_records, scan_restart
from . import single_search, two_fields
from ..contract import require
from ..observe import Capture

PUBLISHED = ROOT/"history/scalar_slots"
GROUPS = ("loop","fixed2","fixed3","fixed4","operations")


def cases(group):
    if group=="loop":
        return scan_restart.programs(0) | scan_loops.programs("programs")
    if group=="operations":
        rows = {}
        for op,n in product(generate.OPS,(4096,65536)):
            v = generate.primary(op,761937,n)
            for mode in images.MODES:
                rows[mode,f"{op}-{n}"] = (v,oracle.answer(op,v.packet))
        return rows
    return scan_restart.programs(int(group[-1]))


def profile(root,prior):
    """Check unoptimized x86-64 and optimized AArch64 for byte identity."""
    controls = {}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for mode in images.MODES:
            src = root/mode/"Kern"/images.SOURCES["Kern"].name
            for arch,extra in (("x86_64",[]),("aarch64",["--opt"])):
                outputs = []
                for path in (prior,images.PROJECT):
                    out = Path(tmp)/"program"
                    subprocess.run([path/"slop-cross","build",src,"--io","--no-solver","--target",
                                    arch,*extra,"-o",out],check=True,timeout=30)
                    outputs.append(digest(out.read_bytes()))
                require(outputs[0]==outputs[1],"changed reference or Arm program")
                controls[mode+"/"+arch] = outputs[0]
    return controls


def executed(emulator,path,req,answer,log):
    # Keep the guest arguments and environment identical to the native timer.
    cmd = [emulator,"-0","program","-cpu","max","-one-insn-per-tb","-d","exec,nochain",
           "-D",log,path.name,req.operation]
    with os.fdopen(os.memfd_create("input"),"w+b") as source, os.fdopen(os.memfd_create("output"),"w+b") as sink:
        source.write(req.packet)
        source.seek(0)
        subprocess.run(cmd,cwd=path.parent,stdin=source,stdout=sink,env={"LC_ALL":"C"},timeout=20,check=True)
        sink.seek(0)
        require(sink.read()==answer,"unexpected emulated answer")
    addresses = re.findall(rb"^Trace \d+: \S+ \[[0-9a-f]+/([0-9a-f]+)/",log.read_bytes(),re.M)
    image = path.read_bytes()
    base = int(addresses[0],16)-int.from_bytes(image[24:32],"little")
    pcs = Counter(int(pc,16)-base for pc in addresses)
    require(min(pcs)>=0 and max(pcs)<len(image),"execution outside image")
    return pcs


def instructions(root,rows,group):
    emulator = shutil.which("qemu-x86_64-static") or shutil.which("qemu-x86_64")
    require(emulator,"missing x86 emulator")
    counts = {}
    # All five programs place the reply length at offset eight. Match only
    # executed instructions, since an immediate can contain the same bytes.
    old = bytes.fromhex("49 8d 97 08 00 00 00 48")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for (mode,key),(req,answer) in rows.items():
            if mode!="process" or (group=="operations" and key.endswith("-65536")):
                continue
            result = {}
            for name in ("Prior","Kern"):
                path = root/mode/name/"program"
                code = path.read_bytes()
                target = Path(tmp)/"program"
                shutil.copy(path,target)
                pcs = executed(emulator,target,req,answer,Path(tmp)/"trace")
                def count(op):
                    pattern = old+bytes([op,2]) if name=="Prior" else bytes([0x49,op,0x47,8])
                    return sum(n for pc,n in pcs.items() if code.startswith(pattern,pc))
                entry = int.from_bytes(code[24:32],"little")
                startup = sum(n for pc,n in pcs.items() if pc>=entry)
                def crc(pattern):
                    return sum(n for pc,n in pcs.items() if pc>=entry and code.startswith(pattern,pc))
                result[name] = dict(total=sum(pcs.values()),startup=startup,
                                    words=crc(b"\xf2\x48\x0f\x38\xf1\x06"),
                                    tail=crc(b"\xf2\x0f\x38\xf0\x06"),
                                    reads=count(0x8b),writes=count(0x89))
            a,b = result["Prior"],result["Kern"]
            require((a["reads"],a["writes"])==(b["reads"],b["writes"]),"changed access count")
            delta = (a["total"]-a["startup"])-(b["total"]-b["startup"])
            require(delta==a["reads"]+a["writes"],"unexplained instruction delta")
            counts[key] = result
    return dict(emulator=digest(Path(emulator).read_bytes()),counts=counts)


def describe(group,root,prior,build):
    rows = cases(group)
    if group=="operations":
        if build:
            root.mkdir(parents=True)
            byte_prefix.build(root,prior/"slop-cross")
        meta = byte_prefix.describe(root,rows,prior/"slop-cross")
        for key,entry in meta["programs"].items():
            entry["bytes"] = (root/key/"program").stat().st_size
    else:
        n = 0 if group=="loop" else int(group[-1])
        meta = (scan_records.inputs(root,prior,build) if not n else
                bounded_search.inputs(root,prior,n,build))
        earlier = json.loads((scan_restart.PUBLISHED/"programs.json").read_bytes())["reports"][str(n)]
        for mode,name in product(images.MODES,two_fields.NAMES[1:]):
            pinned = "Kern" if name=="Prior" else name
            require(meta["programs"][mode+"/"+name]==earlier["inputs"]["programs"][mode+"/"+pinned],
                    "different parser baseline")
    meta.update(cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in rows.items()},
                script=digest(Path(__file__).read_bytes()),unchanged=profile(root,prior),
                trace=instructions(root,rows,group))
    return meta


def jobs(group):
    i = GROUPS.index(group)
    yield group,(40255123+i,27948371+i),False
    yield group+"-copies",(65137111+i,32714701+i),True


def inputs(group,copies):
    return {k:v for k,v in cases(group).items() if not copies or k[0]=="prepared"}


def collect(root,rows,seeds,meta,cpu,copies):
    # The kernel places the executable path next to the arguments. A one-byte
    # shift can change the alignment loop in arg(). Use equal-length names
    # and reverse the assignment for the second schedule.
    names = two_fields.NAMES
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"timing CPU unavailable")
    try:
        if copies:
            two_fields.NAMES = tuple(single_search.COPIES)
        for index,seed in enumerate(seeds):
            target = root/str(seed)
            target.mkdir()
            paths = {}
            for mode in sorted({mode for mode,_ in rows}):
                for name in two_fields.NAMES:
                    key = mode+"/"+meta.get("copies",{}).get(name,name)
                    slot = slot_name(mode,name,index,copies)
                    path = target/slot
                    shutil.copy(root/mode/name/"program",path)
                    require(digest(path.read_bytes())==meta["programs"][key]["image"],"changed slot")
                    paths[mode,name] = path
            with Capture(target/"host.json",exclude=[cpu]) as capture:
                os.sched_setaffinity(0,{cpu})
                data = []
                with capture.trial("fields","paired",0):
                    for block,mode,key,order in two_fields.plan(seed,rows):
                        times = [[n,measure.trial(paths[mode,n],*rows[mode,key],mode=="prepared")]
                                 for n in order]
                        data.append([block,mode,key,times])
                raw = canonical(data)
                (target/"samples.gz").write_bytes(gzip.compress(raw,mtime=0))
                capture.metadata.update(inputs=meta,seed=seed,cpu=cpu,samples=digest(raw))
            os.sched_setaffinity(0,saved)
    finally:
        two_fields.NAMES = names
        os.sched_setaffinity(0,saved)


def slot_name(mode,name,index,copies):
    names = tuple(single_search.COPIES) if copies else two_fields.NAMES
    order = names[::-1] if index else names
    return f"{images.MODES.index(mode)}{order.index(name)}"


def run(work,prior,cpu):
    for group in GROUPS:
        main = work/group
        meta = describe(group,main,prior,cpu is not None)
        for label,seeds,copies in jobs(group):
            if copies:
                single_search.copies(main,work/label,meta,cpu is not None)
                meta = dict(meta,copies=single_search.COPIES)
            rows = inputs(group,copies)
            if cpu is not None:
                collect(work/label,rows,seeds,meta,cpu,copies)
            single_search.run(work/label,rows,seeds,meta,None,copies)


def export(work,folder):
    folder.mkdir(parents=True)
    reports = {}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group in GROUPS:
            for label,seeds,_ in jobs(group):
                path = work/label
                row = json.loads((path/"results.json").read_bytes())
                row["host"] = {}
                for seed in seeds:
                    run = path/str(seed)
                    row["host"][str(seed)] = scan_checks.conditions(run/"host.json")
                    raw = gzip.decompress((run/"samples.gz").read_bytes())
                    require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"bad archive")
                    stream.write(raw+b"\n")
                reports[label] = row
    data = dict(sha256=digest((folder/"samples.xz").read_bytes()),reports=reports)
    (folder/"programs.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    require(data["sha256"]==digest((folder/"samples.xz").read_bytes()),"different samples")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group in GROUPS:
            for label,seeds,copies in jobs(group):
                row = data["reports"][label]
                require(row["inputs"]["script"]==digest(Path(__file__).read_bytes()),"changed study")
                study = SimpleNamespace(programs=lambda:inputs(group,copies),SEEDS=seeds)
                names = two_fields.NAMES
                try:
                    if copies:
                        two_fields.NAMES = tuple(single_search.COPIES)
                        expect = dict(data["reports"][group]["inputs"],copies=single_search.COPIES)
                        require(row["inputs"]==expect,"changed control images")
                        outcomes = {k:single_search.decision(row["verdicts"],"prepared/"+k)
                                    for _,k in study.programs()}
                        require(row["outcomes"]==outcomes,"changed control result")
                    mask_replay.program_replay(stream,row,study)
                finally:
                    two_fields.NAMES = names
                print(label,"replayed")
        require(stream.read(1)==b"","extra timing data")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--collect",type=int,metavar="CPU")
    action.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--archive",type=Path,default=PUBLISHED)
    args = cli.parse_args()
    if args.collect is not None or args.export:
        require(args.work and args.prior,"specify prior checkout and work folder")
        run(args.work.resolve(),args.prior.resolve(),args.collect)
        if args.export:
            export(args.work,args.archive)
    if args.collect is None:
        replay(args.archive)
