"""Compare extracted SSE2 helpers at the positions in the measured programs."""
import argparse
import os
from pathlib import Path
import random
import subprocess
import tempfile

from . import byte_prefix, digest, four_fields, images, lex_batch, measure
from . import prefix_batches as batch, repeated_search, scan_batch
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

PROFILES = ("fresh","once","repeat","shared")


def schedule(profile,slot,index):
    require(profile in PROFILES,"unknown policy")
    cache = "fresh" if profile=="shared" else profile
    return [(b,k,r) for b,k,r in batch.schedule(slot,index,cache=cache)
            if k.split("/")[0] in ("c","s","ccsc")]


def programs(folder,prior,rejected):
    for mode in images.MODES:
        # The rejected body uses the same compiler inputs apart from its patch.
        four_fields.build(folder/"shared"/mode/"Kern",mode,"Prior",rejected/"slop-cross")
        for name,root in (("Kern",images.PROJECT),("Prior",prior)):
            path = folder/"repeat"/mode/name
            path.mkdir(parents=True)
            src = path/"repeat.kn"
            src.write_text(repeated_search.source(mode,4))
            compiler = root/"slop-cross"
            dest = path/"program"
            subprocess.run([compiler,"build",src,*images.KERN,"-o",dest],check=True,timeout=10)
            subprocess.run([compiler,"audit",dest],capture_output=True,check=True,timeout=10)
            for n,pos in repeated_search.CASES:
                measure.trial(dest,*byte_prefix.payload("byte_scan",n,pos),mode=="prepared")


def build(work,folder,profile,slot,mode,prior,rejected):
    assembly = [".intel_syntax noprefix",".text"]
    bodies = []
    for i,target in enumerate(batch.SLOTS[slot][:2]):
        old = target==1 and slot!="identical"
        root = prior if old else rejected if profile=="shared" else images.PROJECT
        source = (root/"native/task/runtime.s").read_text()
        bounded = profile!="repeat"
        if bounded:
            marker = ".macro tx_advance site"
            source = images.insert(source,marker,".equ TX_SHORT_TASK,1\n"+marker)
        template = work/"runtime.s"
        template.write_text(source)
        group = "repeat" if not bounded else "shared" if root==rejected else "fields"
        program = (folder/group/mode/("Prior" if old else "Kern")/"program").read_bytes()
        for name,module in (("compare",lex_batch),("scan",scan_batch)):
            label = f"v{i}_{name}"
            options = {"single":bounded} if name=="scan" else {}
            module.extract(work,template,label,program,private=True,**options)
            blob = (work/(label+".bin")).read_bytes()
            start = program.index(blob)
            if name=="compare":
                offset = start%4096
                require(offset>=10,"no room for comparison adapter")
                assembly += [".p2align 13",f".fill {offset-10},1,0x90",".global "+label,label+":",
                             "mov r10,[rsp+8]","mov r11,[rsp+16]"]
                end = start+len(blob)
            else:
                gap = start-end
                require(gap>=0,"out of order helpers")
                assembly += [f".fill {gap},1,0x90",".global "+label,label+":"]
            assembly.append(f'.incbin "{label}.bin"')
            bodies.append((label,blob,start%4096))
    (work/"common.h").write_text(batch.wrappers())
    (work/"helpers.s").write_text("\n".join(assembly)+"\n")
    (work/"probe.c").write_bytes((batch.ROOT/"prefix_batches.c").read_bytes())
    flags = [f for f in lex_batch.FLAGS if f not in ("-shared","-fPIC")]
    if profile in ("fresh","shared"):
        flags.append("-DFRESH_CACHE")
    lex_batch.command(work,"gcc",*flags,"-fno-builtin-memchr","probe.c","helpers.s","-o","probe")
    code = (work/"probe").read_bytes()
    lines = subprocess.check_output(["nm","-n","probe"],cwd=work,text=True,timeout=20)
    symbols = {s[2]:int(s[0],16) for row in lines.splitlines() if len(s:=row.split())==3}
    require(symbols["v1_compare"]==symbols["v0_compare"]+8192,"slot drift")
    for label,blob,offset in bodies:
        pos = symbols[label]+(10 if label.endswith("compare") else 0)
        require(pos%4096==offset and code[pos:pos+len(blob)]==blob,"helper drift")
    return code


def trial(folder,prior,rejected,profile,slot,index,cpu):
    path = folder/"masks"/profile/f"{slot}{index}"
    if cpu is not None:
        path.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=path) as temp:
        binary = build(Path(temp),folder,profile,slot,images.MODES[index-1],prior,rejected)
    plan = schedule(profile,slot,index)
    packet = "".join(" ".join(map(str,(i,*row)))+"\n" for i,(_,_,row) in enumerate(plan)).encode()
    spec = dict(plan=digest(packet),probe=digest(binary),runner=digest(Path(__file__).read_bytes()),
                timer=digest(Path(batch.__file__).read_bytes()),libc=digest(Path("/usr/lib/libc.so.6").read_bytes()))
    probe = path/"probe"
    if cpu is not None:
        probe.write_bytes(binary)
        probe.chmod(0o700)
        saved = os.sched_getaffinity(0)
        try:
            with Capture(path/"host.json",exclude=[cpu]) as capture:
                os.sched_setaffinity(0,{cpu})
                with capture.trial("helpers","paired",0):
                    data = subprocess.check_output([probe],input=packet,timeout=180)
                (path/"samples").write_bytes(data)
                capture.metadata.update(**spec,cpu=cpu,samples=digest(data))
        finally:
            os.sched_setaffinity(0,saved)
    data = (path/"samples").read_bytes()
    host = audit(path/"host.json")
    meta = host["metadata"]
    require(meta==dict(**spec,cpu=meta["cpu"],samples=digest(data)) and probe.read_bytes()==binary,
            "changed helper trial")
    require(host["observer"]["target_cpus"]==[meta["cpu"]] and host["window"]["completed"] and
            len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
    batch.pairs(data,plan,slot)
    return dict(**meta,risks=host["risks"],changes=host["changes"],ac=host["initial"]["ac"],
                profile=host["initial"]["profile"],observations=host["samples"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--rejected",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
        programs(args.folder,args.prior,args.rejected)
    tasks = [(p,s,i) for p in PROFILES for s in batch.SLOTS for i in (1,2)]
    random.Random(10304513).shuffle(tasks)
    for p,s,i in tasks:
        notes = trial(args.folder,args.prior,args.rejected,p,s,i,args.collect)
        print(p,s,i,notes["risks"],flush=True)


if __name__=="__main__":
    main()
