"""Whole-process launch and compile measurements for the x86-64 checksum loop."""
from itertools import permutations
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
from time import perf_counter_ns
from types import SimpleNamespace

from ..builds import scale
from ..contract import require
from ..observe import Capture, write_report
from . import bulk, canonical, digest, images, map_writer, scan_checks, slot_counts, summary

PRIOR = "768c390a44217ac62286c1e2b6fed0fc026e1ec2"
NAMES = ("Slop", "Prior", "Copy")
SEEDS = (62031013, 63393859)
WARM = 3
BLOCKS = 60
REPORT = Path(__file__).with_name("history")/"checksum.json"
ENV = {"LC_ALL": "C"}


def cases():
    for n in (0, 1000, 8191, 10000, 100000):
        src = scale.sources(n)["kn"] if n else b"fn main(x)=x\n"
        yield "chain"+str(n), src, ["--no-solver"], "-1", b"", b"-1\n"
    for label,src,key in (("scalar",images.SOURCES["Kern"].read_bytes(),"64"),
                          ("batch",bulk.source().encode(),"tag-last")):
        item,answer = map_writer.cases()["process",key]
        yield label, src, images.KERN, item.operation, item.packet, answer


def prepare(work, prior, candidate):
    work.mkdir(parents=True)
    tools = {}
    for name,compiler in zip(NAMES,(candidate,prior,candidate)):
        shutil.copy(compiler,work/name)
        tools[name] = summary((work/name).read_bytes())
        subprocess.run(["objcopy","--strip-debug",work/name,work/"normalized"],check=True,timeout=10)
        tools[name]["normalized"] = digest((work/"normalized").read_bytes())
    jobs,meta = {},{}
    for key,source,flags,arg,packet,answer in cases():
        folder = work/key
        folder.mkdir()
        (folder/"input.kn").write_bytes(source)
        build = ["build","input.kn",*flags,"-o","out"]
        programs = {}
        for name in NAMES:
            shutil.copy(work/name,folder/("build"+name))
            exe = folder/("run"+name)
            cmd = [work/name,*build[:-1],exe]
            subprocess.run(cmd,cwd=folder,env=ENV,check=True,timeout=30)
            subprocess.run([candidate,"audit",exe],check=True,capture_output=True,timeout=30)
            programs[name] = exe.read_bytes()
        a,b = programs["Slop"],programs["Prior"]
        require(a==programs["Copy"] and a!=b and len(a)==len(b),"invalid pair")
        changes = [i for i,(x,y) in enumerate(zip(a[:-4],b[:-4])) if x!=y]
        require(changes and changes[-1]-changes[0]<48,"differences outside verifier")
        meta[key] = dict(source=summary(source),flags=flags,arg=arg,input=summary(packet),
                         output=summary(answer),span=[changes[0],changes[-1]],
                         programs={k:summary(v) for k,v in programs.items()})
        jobs["build/"+key] = folder,build,None,programs
        jobs["run/"+key] = folder,[arg],(SimpleNamespace(packet=packet),answer),None
    return jobs,dict(tools=tools,cases=meta)


def plan(keys, seed):
    rng = random.Random(seed)
    keys = sorted(keys)
    orders = {}
    for k in keys:
        rows = list(permutations(NAMES))*(BLOCKS//6)
        rng.shuffle(rows)
        orders[k] = rows
    for block in range(-WARM,BLOCKS):
        rng.shuffle(keys)
        for k in keys:
            yield block,k,orders[k][block] if block>=0 else tuple(rng.sample(NAMES,3))


def launch(job, name, perf=None):
    folder,args,payload,programs = job
    cmd = ["./"+("run" if payload else "build")+name,*args]
    out = folder/"out"
    if programs:
        out.unlink(missing_ok=True)
    if perf:
        result = slot_counts.measured(folder,perf,cmd,payload)
    else:
        with os.fdopen(os.memfd_create("input"),"w+b") as src, os.fdopen(os.memfd_create("output"),"w+b") as dst:
            if payload:
                src.write(payload[0].packet)
                src.seek(0)
            start = perf_counter_ns()
            p = subprocess.run(cmd,stdin=src,stdout=dst,stderr=subprocess.PIPE,cwd=folder,
                               env=ENV,timeout=30,check=True)
            result = perf_counter_ns()-start
            dst.seek(0)
            require(not p.stderr and dst.read()==(payload[1] if payload else b""),"wrong reply")
    if programs:
        require(out.read_bytes()==programs[name],"different compiled bytes")
    return result


def verify_files(jobs,meta):
    for key,(folder,_,_,_) in jobs.items():
        mode,case = key.split("/")
        info = meta["cases"][case]
        require(summary((folder/"input.kn").read_bytes())==info["source"],"source changed")
        for n in NAMES:
            stamp = info["programs"][n] if mode=="run" else meta["tools"][n]
            require(digest((folder/(mode+n)).read_bytes())==stamp["sha256"],"changed image")


def collect(work, prior, candidate, cpu):
    jobs,meta = prepare(work,prior,candidate)
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"CPU unavailable")
    perf = Path(shutil.which("perf"))
    info = dict(cpu=cpu,inputs=digest(canonical(meta)),perf=digest(perf.read_bytes()),
                collector=digest(Path(__file__).read_bytes()))
    runs = []
    for seed in (*SEEDS,0):
        path = work/f"host-{seed}.json"
        rows = []
        verify_files(jobs,meta)
        try:
            with Capture(path,exclude=[cpu]) as capture:
                os.sched_setaffinity(0,{cpu})
                with capture.trial("checksum","time" if seed else "instructions",0):
                    if seed:
                        for block,key,order in plan(jobs,seed):
                            rows.append([block,key,[[n,launch(jobs[key],n)] for n in order]])
                    else:
                        for key in sorted(jobs):
                            for i in range(4):
                                order = NAMES if i%2==0 else NAMES[::-1]
                                rows.append([i,key,[[n,*launch(jobs[key],n,perf)] for n in order]])
                capture.metadata.update(info,seed=seed,samples=digest(canonical(rows)))
        finally:
            os.sched_setaffinity(0,saved)
        verify_files(jobs,meta)
        host = scan_checks.audit(path)
        require(host["window"]["completed"] and host["observer"]["target_cpus"]==[cpu] and
                len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
        run = dict(seed=seed,rows=rows,host=scan_checks.conditions(path))
        runs.append(run)
        write_report(work/f"run-{seed}.json",run)
        print(seed,len(rows),flush=True)
    write_report(work/"measurements.json",dict(metadata=info,inputs=meta,runs=runs))
