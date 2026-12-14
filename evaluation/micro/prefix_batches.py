"""Repeat the x86-64 paired helper experiment on a byte_prefix build."""
import argparse
import csv
import io
from itertools import permutations
import os
from pathlib import Path
import random
import subprocess
import tempfile

from . import ROOT, digest, images, lex_batch, scan_batch, copy_intervals, copy_positions
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

SLOTS = {"original":(0,1,2),"swapped":(1,0,2),"identical":(0,1,2)}
SEEDS = {"original":0,"swapped":83017,"identical":146791}


def grid(window=False):
    rows = {}
    def case(label,n,p,mode,reps=1):
        key = f"{label}/{n}/{p}"
        require(0<=p<=n and key not in rows,"invalid condition")
        if mode in (4,7):
            reps = min(128,max(3,1048576//n))
        rows[key] = (n,p,mode,reps)

    for n in (256,395,651,1359,2421,4096,5711,8191,8192,8193,17861,131072):
        for p in (87,n//2,n-1,n):
            for mode,name in ((10,"cmp"),(11,"find")):
                for reps in (1,2,3,4,5,8,16,128,2048):
                    if reps<2048 or n<=8193:
                        case(name+str(reps),n,p,mode,reps)
            for mode,name in ((12,"cs"),(13,"sc")):
                for reps in (1,2,3,8):
                    case(name+str(reps),n,p,mode,reps)
            for mode,name in enumerate(("ccsc","scsc","cctc",None,"hot","qcsc","ccdc","cold","null")):
                if name:
                    case(name,n,p,mode)
    for n in (259,2045,8190,8241,33131):
        for p in (0,25,63,64,79,80,95,96,111,112,127,128,159,193):
            for mode,name in ((10,"edgecmp"),(11,"edgefind")):
                for reps in (1,4,2048):
                    case(name+str(reps),n,p,mode,reps)
            case("edgehot",n,p,4)
            case("edgecold",n,p,7)
    if window:
        # The 30 aligned groups stop at offsets 2033 through 2048.
        # Include both sides, all alignment-dependent transitions,
        # the earlier cutoffs and batches beyond the pending count.
        for n in (8191,8192,8249,23785,131072):
            for p in (127,128,257,763,1261,1921,*range(2032,2049),2081,n-1,n):
                for reps in (1,2,3,4,16,128,2048):
                    if reps<2048 or p<4096:
                        case("window"+str(reps),n,p,11,reps)
                case("windowcs",n,p,12)
                case("windowsc",n,p,13)
                case("windownull",n,p,8)
    return rows


def single_grid():
    # Only tasks that cannot repeat a search can use the higher cutoff.
    # One search may still share the feature byte with many comparisons.
    rows = {}
    for n in (8191,8192,8193,14253,23785,32768,65536,93053,131071,131072,131073,196609,524288):
        for p in sorted({125,2033,2047,2048,2081,2971,4080,4096,n//2,n-1,n}):
            for mode,label in ((11,"scan"),(8,"null"),(12,"cs"),(13,"sc"),(0,"ccsc")):
                rows[f"{label}/{n}/{p}"] = (n,p,mode,1)
    return rows


CACHE_SEEDS = {"fresh":21617831, "once":45826063, "repeat":79054771}


def cache_grid(profile):
    require(profile in CACHE_SEEDS,"unknown cache profile")
    rows = {}
    # The independent and single-call runs share the same conditions.
    # Only the repeated program may search twice without resetting state.
    for n in (255,256,311,504,957,2027,4096,8191,8192,20133,65536,131072,131073,285179):
        for p in sorted({62,127,128,min(n,217),min(n,779),n//2,n-1,n}):
            for mode,label in ((11,"s"),(10,"c"),(12,"cs"),(13,"sc"),(0,"ccsc"),(8,"null")):
                reps = 1
                if profile=="fresh":
                    reps = min(64,max(4,524288//max(1,p)))
                    if n>=131072 or label=="ccsc":
                        reps = min(12,reps)
                elif profile=="repeat":
                    reps = 4
                rows[f"{label}/{n}/{p}"] = (n,p,mode,reps)
    return rows


def schedule(slot,index,window=False,single=False,cache=None):
    seed = 169408123 if window else 762297083
    if single:
        seed = 34156711
    if cache:
        seed = CACHE_SEEDS[cache]
    rng = random.Random(seed+871*index+SEEDS[slot])
    rows = cache_grid(cache) if cache else single_grid() if single else grid(window)
    orders = list(permutations(range(3)))
    blocks = {k:rng.sample(orders,6)+rng.sample(orders*10,60) for k in rows}
    for block in range(-6,60):
        for key in rng.sample(list(rows),len(rows)):
            order = [SLOTS[slot][j] for j in blocks[key][block+6]]
            yield block,key,(rng.randrange(64),rng.randrange(64),*rows[key],block%2,*order)


def wrappers():
    headers = []
    for name in ("lex","scan"):
        text = (ROOT/(name+"_batch.c")).read_text().split("Word batch(")[0]
        headers.append(text.replace("current_","v0_").replace("previous_","v1_"))
    return "\n".join(headers)+"""
static Compare const targets[]={v0_compare,v1_compare,system_compare};
static Scan const scans[]={v0_scan,v1_scan,system_scan};
"""


def build(folder,study,prior,slot,mode,single=False,cache=None):
    assembly = [".intel_syntax noprefix",".text"]
    expected = {}
    for i in range(2):
        old = slot!="identical" and SLOTS[slot][i]==1
        root = prior if old else images.PROJECT
        image = (study/mode/("Prior" if old else "Kern")/"program").read_bytes()
        for name,module in (("compare",lex_batch),("scan",scan_batch)):
            label = f"v{i}_{name}"
            options = {"private":True} if not old and (single or cache) else {}
            if name=="scan" and (cache in ("fresh","once") or (single and not old)):
                options["single"] = True
            module.extract(folder,root/"native/task/runtime.s",label,image,**options)
            blob = (folder/(label+".bin")).read_bytes()
            expected[label] = (blob,image.index(blob)%4096)
            if name=="compare":
                start = image.index(blob)
                offset = start%4096
                require(offset>=10,"no room for register adapter")
                assembly += [".p2align 13",f".fill {offset-10},1,0x90",".global "+label,label+":",
                             "mov r10,[rsp+8]","mov r11,[rsp+16]"]
                end = start+len(blob)
            else:
                pad = image.index(blob)-end
                require(pad>=0 and offset+image.index(blob)-start+len(blob)<8192,"helper slot overflow")
                assembly += [f".fill {pad},1,0x90",".global "+label,label+":"]
            assembly.append(f'.incbin "{label}.bin"')
    (folder/"common.h").write_text(wrappers())
    (folder/"helpers.s").write_text("\n".join(assembly)+"\n")
    (folder/"probe.c").write_bytes((ROOT/"prefix_batches.c").read_bytes())
    flags = [f for f in lex_batch.FLAGS if f not in ("-shared","-fPIC")]
    if cache=="fresh":
        flags.append("-DFRESH_CACHE")
    lex_batch.command(folder,"gcc",*flags,"-fno-builtin-memchr","probe.c","helpers.s","-o","probe")
    code = (folder/"probe").read_bytes()
    lines = subprocess.check_output(["nm","-n","probe"],cwd=folder,text=True,timeout=20)
    symbols = {s[2]:int(s[0],16) for row in lines.splitlines() if len(s:=row.split())==3}
    require(symbols["v1_compare"]==symbols["v0_compare"]+8192,"slot drift")
    for label,(blob,offset) in expected.items():
        pos = symbols[label]+(10 if label.endswith("compare") else 0)
        require(pos%4096==offset and code[pos:pos+len(blob)]==blob,"changed helper or position")
    return code


def pairs(samples,plan,slot):
    rows = iter(samples.splitlines())
    result = {}
    for i,(block,key,row) in enumerate(plan):
        times = {}
        for target in row[7:]:
            index,actual,elapsed = map(int,next(rows,b"").split())
            require((index,actual)==(i,target) and elapsed>0,"invalid observation")
            times[SLOTS[slot][target]] = elapsed/row[5]
        if block<0:
            continue
        group = result.setdefault(key.split("/")[0],{})
        for peer,name in ((1,"Previous"),(2,"libc")):
            first = "candidate" if list(times).index(0)<list(times).index(peer) else "baseline"
            group.setdefault(key+"/"+name,[]).append(dict(block=str(block),first=first,
                candidate=times[0],baseline=times[peer],candidate_ok=True,baseline_ok=True))
    require(next(rows,None) is None,"unexpected observation")
    return result


def run(args,slot,index):
    folder = args.folder/f"{slot}{index}"
    if args.collect is not None:
        folder.mkdir()
    mode = images.MODES[index-1]
    with tempfile.TemporaryDirectory(dir=args.folder) as tmp:
        binary = build(Path(tmp),args.study,args.prior,slot,mode,args.single,args.cache)
    plan = list(schedule(slot,index,args.window,args.single,args.cache))
    packet = "".join(" ".join(map(str,(i,*row)))+"\n" for i,(_,_,row) in enumerate(plan)).encode()
    spec = dict(plan=digest(packet),probe=digest(binary),runner=digest(Path(__file__).read_bytes()),
                libc=digest(Path("/usr/lib/libc.so.6").read_bytes()))
    if args.collect is not None:
        path = folder/"probe"
        path.write_bytes(binary)
        path.chmod(0o700)
        saved = os.sched_getaffinity(0)
        try:
            with Capture(folder/"host.json",exclude=[args.collect]) as capture:
                os.sched_setaffinity(0,{args.collect})
                with capture.trial("helpers","paired",0):
                    data = subprocess.check_output([path],input=packet,timeout=240)
                (folder/"samples").write_bytes(data)
                capture.metadata.update(**spec,cpu=args.collect,samples=digest(data))
        finally:
            os.sched_setaffinity(0,saved)
    data = (folder/"samples").read_bytes()
    host = audit(folder/"host.json")
    cpu = host["metadata"]["cpu"]
    require(host["metadata"]==dict(**spec,cpu=cpu,samples=digest(data)),"input drift")
    require(host["observer"]["target_cpus"]==[cpu] and host["window"]["completed"] and
            len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
    print(slot,mode,host["risks"],host["changes"],flush=True)
    return pairs(data,plan,slot)


def table(groups,details=False):
    output = io.StringIO()
    writer = csv.writer(output,lineterminator="\n")
    columns = ["batch","bytes","first"]+[v+s for v in ("prior","libc")
               for s in ("","_a1","_a2","_b1","_b2")]
    if details:
        columns += [v+s for v in ("prior","libc","identical") for s in ("_low","_high")]
    writer.writerow(columns)
    for name,runs in sorted(groups.items()):
        summary = copy_positions.classify(runs)
        for key in sorted(summary,key=lambda k:list(map(int,k.split("/")[1:3]))):
            if not key.endswith("/Previous"):
                continue
            prefix = key.rsplit("/",1)[0]
            row = prefix.split("/")
            for peer in ("Previous","libc"):
                entry = prefix+"/"+peer
                row.append(summary[entry]["outcome"])
                row.extend(round(r[entry]["ratio"],6) for s in ("original","swapped") for r in runs[s])
            if details:
                for peer,slots in (("Previous",("original","swapped")),("libc",("original","swapped")),
                                   ("Previous",("identical",))):
                    bounds = [r[prefix+"/"+peer]["simultaneous95"] for s in slots for r in runs[s]]
                    row.extend((min(lo for lo,_ in bounds),max(hi for _,hi in bounds)))
            writer.writerow(row)
    return output.getvalue().encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study",type=Path,help="byte_prefix program folder")
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True,help="prior Slop source tree")
    cli.add_argument("--collect",type=int,metavar="CPU")
    extra = cli.add_mutually_exclusive_group()
    extra.add_argument("--cache",choices=CACHE_SEEDS,help="private dispatch byte study")
    extra.add_argument("--single",action="store_true",help="one search per task, including mixed calls")
    extra.add_argument("--window",action="store_true",help="also measure the long-search transition")
    args = cli.parse_args()
    if args.collect is not None:
        # The hot control deliberately starts with a completed AVX2 decision.
        flags = [line.split() for line in Path("/proc/cpuinfo").read_text().splitlines()
                 if line.startswith("flags")]
        require(flags and all("avx2" in f for f in flags),"hot control requires AVX2")
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
        args.folder.mkdir(parents=True)
    tasks = [(i,slot) for slot in SLOTS for i in (1,2)]
    seed = 340861 if args.window else 971815
    order = CACHE_SEEDS[args.cache]+7 if args.cache else 825211 if args.single else seed
    random.Random(order).shuffle(tasks)
    results = {}
    for i,slot in tasks:
        rows = run(args,slot,i)
        if args.collect is not None:
            continue
        for name,cells in rows.items():
            result = copy_intervals.estimates(cells,list(cells))["cells"]
            results.setdefault(name,{}).setdefault(slot,[None,None])[i-1] = result
    if results:
        data = table(results,details=bool(args.cache))
        path = args.folder/"results.csv"
        if path.exists():
            require(data==path.read_bytes(),"changed results")
        else:
            path.write_bytes(data)


if __name__=="__main__":
    main()
