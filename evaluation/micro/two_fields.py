"""Local x86-64 program timings for two adjacent byte comparisons."""
import argparse
import gzip
from itertools import permutations, product
import json
import math
import os
from pathlib import Path
import random
import shutil
import statistics
from struct import pack
import subprocess

from . import canonical, digest, images, measure
from .generate import vector
from ..contract import require
from ..observe import Capture, write_report
from ..observe.report import audit

NAMES = ("Kern", "Prior", "GCC", "Clang", "Rust")
WIDTHS = (4096, 8191, 8192, 12289, 24983, 131072, 475111)
SEEDS = (61358091, 55244317)
BLOCKS, WARM = 240, 5
HERE = Path(__file__)


def source(name, mode):
    text = images.source_text(images.SOURCES["Kern" if name=="Prior" else name],mode)
    if name in ("Kern","Prior"):
        return images.insert(text, "if comparing { return signed(cmpbytes(left,start,right,start,n)); }",
            """if comparing {
      let width=n/2;
      let back=start+width;
      let first=cmpbytes(left,start,right,start,width);
      let last=cmpbytes(left,back,right,back,n-width);
      return signed(first*3+last);
    }""")
    if name=="Rust":
        return images.insert(text,
            """let order = active.cmp(right.get(req.region.clone()).ok_or(RANGE)?);
            out.extend_from_slice(&(order as i64).to_le_bytes());""",
            """let other = right.get(req.region.clone()).ok_or(RANGE)?;
            let width = active.len() / 2;
            let (a, b) = active.split_at_checked(width).ok_or(RANGE)?;
            let (c, d) = other.split_at_checked(width).ok_or(RANGE)?;
            let order = (a.cmp(c) as i64)
                .checked_mul(3)
                .and_then(|v| v.checked_add(b.cmp(d) as i64))
                .ok_or(RANGE)?;
            out.extend_from_slice(&order.to_le_bytes());""")
    return images.insert(text,
        """int order = memcmp(s, right + offset, n);
        emit((uint64_t)((order > 0) - (order < 0)), 8);""",
        """size_t width = n/2;
        int first = memcmp(s, right + offset, width);
        int last = memcmp(s + width, right + offset + width, n - width);
        int order = 3*((first > 0) - (first < 0)) + ((last > 0) - (last < 0));
        emit((uint64_t)order, 8);""")


def payload(width, first=0, last=1, offset=13, extra=0):
    data = random.Random(width*7919+121).randbytes(2*width+offset+extra)
    a,b = bytearray(data),bytearray(data)
    mid = offset+width
    for pos,order in ((mid-1,first),(len(a)-1,last)):
        if order:
            a[pos],b[pos] = (255,0) if order>0 else (0,255)
    def sign(x,y):
        return int(x>y)-int(x<y)
    x,y = sign(a[offset:mid],b[offset:mid]),sign(a[mid:],b[mid:])
    require((x,y)==(first,last),"invalid comparison fixture")
    v = vector(str(width),"byte_compare",bytes(a),bytes(b),offset=offset)
    return v,b"\0"+pack("<q",3*x+y)


def compile_one(folder, mode, name, prior):
    folder.mkdir(parents=True)
    output = folder/"program"
    text = source(name,mode)
    if name=="Rust":
        for path in images.rust_files():
            (folder/path).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(images.RUST/path,folder/path)
        (folder/"src/bin").mkdir(parents=True)
        (folder/"src/bin/micro.rs").write_text(text)
        subprocess.run(["cargo",*images.CARGO],cwd=folder,check=True,timeout=120)
        shutil.copyfile(folder/"target/release/micro",output)
        output.chmod(0o700)
    elif name in ("GCC","Clang"):
        code = output.with_suffix(".c")
        code.write_text(text)
        subprocess.run([name.lower(),*images.C,code,"-o",output],check=True,timeout=60)
    else:
        compiler = prior if name=="Prior" else images.PROJECT/"kern-cross"
        code = output.with_suffix(".kn")
        code.write_text(text)
        subprocess.run([compiler,"build",code,*images.KERN,"-o",output],check=True,timeout=30)
        subprocess.run([compiler,"audit",output],capture_output=True,check=True,timeout=30)
    for x,y in product((-1,0,1),repeat=2):
        measure.trial(output,*payload(8192,x,y,17,(x+y)%2),mode=="prepared")
    for left,right in ((b"1",b"12"),(b"12",b"1")):
        bad = vector("bad slice","byte_compare",left,right,n=2)
        measure.trial(output,bad,b"\1",False)


def plan(seed, cases):
    rng = random.Random(seed)
    orders = list(permutations(NAMES))
    require(BLOCKS % len(orders)==0,"orders must be balanced")
    rows = {k:rng.sample(orders,WARM)+rng.sample(orders*(BLOCKS//len(orders)),BLOCKS) for k in cases}
    for block in range(-WARM,BLOCKS):
        for mode,width in rng.sample(list(cases),len(cases)):
            yield block,mode,width,rows[mode,width][block+WARM]


def describe(root, cases, prior):
    def hashes(path):
        return digest(path.read_bytes())
    programs = {f"{m}/{n}":dict(image=hashes(root/m/n/"program"),source=digest(source(n,m).encode()))
                for m,n in product(images.MODES,NAMES)}
    inputs = {str(w):[digest(v.packet),digest(reply)] for (m,w),(v,reply) in cases.items()}
    libraries = {Path(line.split()[-1]) for line in Path("/proc/self/maps").read_text().splitlines()
                 if line.endswith("/libc.so.6")}
    require(len(libraries)==1,"expected one host libc")
    return dict(programs=programs,inputs=inputs,runner=hashes(HERE),timer=hashes(Path(measure.__file__)),
                libc=hashes(libraries.pop()),builders=hashes(Path(images.__file__)),
                prior=hashes(prior),compiler=hashes(images.PROJECT/"kern-cross"),
                tools=images.tool_info(),cargo={p:hashes(images.RUST/p) for p in images.rust_files()})


def collect(root, cases, cpu, seed, meta):
    target = root/str(seed)
    target.mkdir()
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"timing CPU unavailable")
    try:
        with Capture(target/"host.json",exclude=[cpu]) as capture:
            os.sched_setaffinity(0,{cpu})
            rows = []
            with capture.trial("fields","paired",0):
                for block,mode,width,order in plan(seed,cases):
                    times = [[name,measure.trial(root/mode/name/"program",*cases[mode,width],
                              mode=="prepared")] for name in order]
                    rows.append([block,mode,width,times])
            raw = canonical(rows)
            (target/"samples.gz").write_bytes(gzip.compress(raw,mtime=0))
            capture.metadata.update(inputs=meta,seed=seed,cpu=cpu,samples=digest(raw))
    finally:
        os.sched_setaffinity(0,saved)


def pairs(rows, cases, seed):
    out = {}
    for row,expected in zip(rows,plan(seed,cases),strict=True):
        block,mode,width,order = expected
        require(row[:3]==[block,mode,width] and tuple(n for n,_ in row[3])==order,"wrong order")
        times = {}
        for name,item in row[3]:
            require(item["exit"]==0 and item["output"]==digest(cases[mode,width][1]),"wrong answer")
            t = item["prepared_ns" if mode=="prepared" else "wall_ns"]
            require(type(t) is int and t>0,"invalid duration")
            times[name] = t
        if block>=0:
            for peer in NAMES[1:]:
                out.setdefault((mode,width,peer),[]).append(
                    (times["Kern"],times[peer],order.index("Kern")<order.index(peer)))
    return out


def estimate(samples, seed):
    import numpy as np
    keys = sorted(samples)
    logs = np.log(np.array([[x/y for x,y,_ in samples[k]] for k in keys]).T)
    rng = np.random.default_rng(seed+4)
    bounds = []
    for group in (1,6):
        count = BLOCKS//group
        values = logs.reshape(count,group,len(keys)).mean(axis=1)
        # Two-sided 95% simultaneous intervals across every case and peer.
        draws = 40*len(keys)*60
        weights = rng.multinomial(count,[1/count]*count,size=draws)
        ratios = (weights@values/count).T.copy()
        ratios.partition([59,draws-61],axis=1)
        bounds.append(np.exp(ratios[:,[59,-61]]))
    result = {}
    for j,k in enumerate(keys):
        group = samples[k]
        require(sum(before for _,_,before in group)==BLOCKS//2,"imbalanced orders")
        order = [statistics.median(x/y for x,y,b in group if b==first) for first in (True,False)]
        result["/".join(map(str,k))] = dict(ratio=math.exp(logs[:,j].mean()),order=order,
            low=min(r[j,0] for r in bounds),high=max(r[j,1] for r in bounds),
            kern_ns=statistics.median(x for x,y,_ in group),peer_ns=statistics.median(y for x,y,_ in group))
    return result


def replay(root, cases, seed, meta):
    target = root/str(seed)
    host = audit(target/"host.json")
    raw = gzip.decompress((target/"samples.gz").read_bytes())
    cpu = host["metadata"]["cpu"]
    require(host["metadata"]==dict(inputs=meta,seed=seed,cpu=cpu,samples=digest(raw)),"input drift")
    require(host["observer"]["target_cpus"]==[cpu] and host["window"]["completed"] and
            len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
    notes = dict(seed=seed,cpu=cpu,risks=host["risks"],changes=host["changes"],
                 ac=host["initial"]["ac"],profile=host["initial"]["profile"],samples=digest(raw))
    return notes,estimate(pairs(json.loads(raw),cases,seed),seed)


def verdict(rows):
    if all(max(r["high"],*r["order"])<1 for r in rows):
        return "faster"
    if all(min(r["low"],*r["order"])>1 for r in rows):
        return "slower"
    return "open"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU",help="build and measure on this logical CPU")
    args = cli.parse_args()
    root = args.folder
    cases = {(m,w):payload(w) for m,w in product(images.MODES,WIDTHS)}
    if args.collect is not None:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
        require(args.prior.is_file() and (images.PROJECT/"kern-cross").is_file(),"build both compilers first")
        root.mkdir(parents=True)
        for mode,name in product(images.MODES,NAMES):
            compile_one(root/mode/name,mode,name,args.prior.resolve())
    meta = describe(root,cases,args.prior)
    if args.collect is not None:
        for seed in SEEDS:
            collect(root,cases,args.collect,seed,meta)
    runs = [replay(root,cases,seed,meta) for seed in SEEDS]
    cells = {k:[r[k] for _,r in runs] for k in runs[0][1]}
    report = dict(inputs=meta,observations=[h for h,_ in runs],measurements=cells,
                  verdicts={k:verdict(v) for k,v in cells.items()})
    path = root/"results.json"
    if path.exists():
        require(json.loads(path.read_bytes())==report,"changed results")
    else:
        write_report(path,report)
    for key,rows in cells.items():
        print(key,verdict(rows),*(round(r["ratio"],4) for r in rows))


if __name__=="__main__":
    main()
