"""Time the emitted four-field helpers and a rejected pending-count policy."""
import argparse
from itertools import permutations
import os
from pathlib import Path
import random
import subprocess
import tempfile

from . import digest, images, prefix_batches as batch
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

SEEDS = {"fresh":7149337, "once":1919929, "hold":4131103}
NOP = bytes.fromhex("0f 1f 44 00 00")


def grid(profile):
    require(profile in SEEDS,"unknown experiment")
    rows = {}
    for n in (256,511,4096,8191,8192,8193,16247,32768,65536,94237,131071,131072,131073,285179):
        for p in sorted({66,127,128,215,min(n,929),n//2,n-1,n}):
            for label,op in (("ccsc",0),("cs",12),("sc",13)):
                repeat = 1 if profile=="once" else min(12,max(4,524288//max(1,p)))
                rows[f"{label}/{n}/{p}"] = (n,p,op,repeat)
            if profile=="once":
                for count in (2,3,4):
                    rows[f"{'c'*count}/{n}/{p}"] = (n,p,10,count)
    return rows


def schedule(profile,slot,index):
    rng = random.Random(SEEDS[profile]+871*index+batch.SEEDS[slot])
    cases = grid(profile)
    orders = list(permutations(range(3)))
    blocks = {k:rng.sample(orders,6)+rng.sample(orders*10,60) for k in cases}
    for block in range(-6,60):
        for key in rng.sample(list(cases),len(cases)):
            order = [batch.SLOTS[slot][j] for j in blocks[key][block+6]]
            yield block,key,(rng.randrange(64),rng.randrange(64),*cases[key],block%2,*order)


def build(tmp,fields,mode,slot,profile):
    # First link two verified copies of the prior private templates. Substitute
    # each complete candidate body at the same offset within its 8 KiB slot.
    prior = fields/mode/"Prior/program"
    old = prior.read_bytes()
    new = (fields/mode/"Kern/program").read_bytes()
    base = tmp/mode/"Kern"
    base.mkdir(parents=True)
    (base/"program").symlink_to(prior.resolve())
    cache = "once" if profile=="once" else "fresh"
    code = bytearray(batch.build(tmp,tmp,None,"identical",mode,cache=cache))
    expected = old[:-4]
    for name,modrm,hold in (("compare","0b","41 c6 03 03 90"),("scan","11","41 c6 01 03 90")):
        before = (tmp/f"v0_{name}.bin").read_bytes()
        store = bytes.fromhex("66 90 41 88 "+modrm)
        # The first comparison store delays detection. The other publishes AVX.
        after = before.replace(store,NOP,1)
        require(after!=before and old.count(before)==new.count(after)==1,"unexpected template")
        expected = expected.replace(before,after)
        candidate = before.replace(store,bytes.fromhex(hold),1) if profile=="hold" else after
        start = code.index(before)
        require(code.count(before)==2 and start%4096==old.index(before)%4096,"misplaced probe")
        for j,target in enumerate(batch.SLOTS[slot][:2]):
            pos = start+8192*j
            require(code[pos:pos+len(before)]==before,"missing control body")
            if target==0 or slot=="identical":
                code[pos:pos+len(before)] = candidate
    require(expected==new[:-4],"unexpected change outside the two deferrals")
    return bytes(code)


def trial(path,fields,profile,slot,index,cpu):
    plan = list(schedule(profile,slot,index))
    if cpu is not None:
        path.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=path) as temp:
        binary = build(Path(temp),fields,images.MODES[index-1],slot,profile)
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
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
    tasks = [(p,s,i) for p in SEEDS for s in batch.SLOTS for i in (1,2)]
    random.Random(5517127).shuffle(tasks)
    for profile,slot,index in tasks:
        path = args.folder/profile/f"{slot}{index}"
        notes = trial(path,args.folder/"fields",profile,slot,index,args.collect)
        print(path,notes["risks"],flush=True)


if __name__=="__main__":
    main()
