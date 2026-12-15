"""Count user instructions for x86-64 Slop builds and complete program runs."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import shutil
import subprocess

from . import canonical, digest, images, scalar_slots as study, scan_checks, two_fields
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

OUTPUT = study.PUBLISHED/"instructions.json"
BUILDS = ("slop","slop-cross")
PAIRS = ("Prior","Kern")
ROUNDS = 4


def reading(lines):
    # Hybrid PMUs list both core types, even when pinned to just one.
    found = []
    for line in lines:
        if not line or line.startswith("#"):
            continue
        value,unit,event,active,percent,*_ = line.split(",")
        require(not unit and ("instructions/u" in event or event=="instructions:u"),"unexpected event")
        if value=="<not counted>" and active=="0":
            continue
        require(value.isdecimal() and int(value)>0 and int(active)>0 and percent=="100.00",
                "missing or multiplexed instruction count")
        found.append((event,int(value)))
    require(len(found)==1,"expected one active instruction counter")
    return found[0]


def jobs():
    for group in study.GROUPS:
        for mode in images.MODES:
            for compiler in BUILDS:
                yield group,mode,compiler,PAIRS,None
        for (mode,label),payload in study.cases(group).items():
            if mode=="process":
                yield group,mode,label,two_fields.NAMES,payload


def check(folder,tools,reports):
    for (group,path) in ((g,folder/g) for g in study.GROUPS):
        info = reports[group]["inputs"]
        for key,item in info["programs"].items():
            require(digest((path/key/"program").read_bytes())==item["image"],"changed program")
        for mode in images.MODES:
            src = path/mode/"Kern"/images.SOURCES["Kern"].name
            require(digest(src.read_bytes())==info["programs"][mode+"/Kern"]["source"],"changed source")
        require(digest(tools["Prior","slop-cross"].read_bytes())==info["prior"],"different baseline")
        require(digest(tools["Kern","slop-cross"].read_bytes())==info["tools"]["kern-cross"]["sha256"],
                "different compiler")


def measured(work,perf,command,payload):
    events = work/"events"
    events.unlink(missing_ok=True)
    cmd = [perf,"stat","-x,","--no-scale","-o",events,"-e","instructions:u","--",*command]
    with os.fdopen(os.memfd_create("input"),"w+b") as src, os.fdopen(os.memfd_create("output"),"w+b") as dst:
        if payload:
            src.write(payload[0].packet)
            src.seek(0)
        subprocess.run(cmd,stdin=src,stdout=dst,check=True,timeout=30,env={"LC_ALL":"C"},cwd=work)
        dst.seek(0)
        require(dst.read()==(payload[1] if payload else b""),"unexpected output")
    return reading(events.read_text().splitlines())


def counts(folder,tools,perf,work,reports):
    values = defaultdict(list)
    active = set()
    for group,mode,key,names,payload in jobs():
        base = folder/group/mode
        if not payload:
            shutil.copyfile(base/"Kern"/images.SOURCES["Kern"].name,work/"task.kn")
        for i in range(ROUNDS):
            for name in (names if i%2==0 else names[::-1]):
                if payload:
                    shutil.copy(base/name/"program",work/"program")
                    args = ["./program",payload[0].operation]
                else:
                    shutil.copy(tools[name,key],work/"compiler")
                    (work/"out").unlink(missing_ok=True)
                    args = ["./compiler","build","task.kn",*images.KERN,"-o","out"]
                event,count = measured(work,perf,args,payload)
                if not payload:
                    expected = reports[group]["inputs"]["programs"][mode+"/"+name]["image"]
                    require(digest((work/"out").read_bytes())==expected,"changed build output")
                values["/".join((group,mode,key,name))].append(count)
                active.add(event)
    require(len(active)==1,"counter changed")
    return active.pop(),dict(values)


def collect(folder,prior,cpu):
    perf = Path(shutil.which("perf"))
    tools = {(n,c):p/c for c in BUILDS for n,p in zip(PAIRS,(prior,images.PROJECT))}
    reports = {g:json.loads((folder/g/"results.json").read_bytes()) for g in study.GROUPS}
    check(folder,tools,reports)
    work = folder/"retired"
    work.mkdir()
    host = work/"host.json"
    require(cpu in os.sched_getaffinity(0),"CPU unavailable")
    with Capture(host,exclude=[cpu]) as capture:
        os.sched_setaffinity(0,{cpu})
        with capture.trial("user","instructions",0):
            event,values = counts(folder,tools,perf,work,reports)
        meta = dict(cpu=cpu,event=event,samples=digest(canonical(values)),
                    perf=digest(perf.read_bytes()),script=digest(Path(__file__).read_bytes()),
                    tools={"/".join(k):digest(t.read_bytes()) for k,t in tools.items()})
        capture.metadata.update(meta)
    check(folder,tools,reports)
    raw = audit(host)
    require(raw["metadata"]==meta and raw["window"]["completed"] and raw["trials"][0]["completed"]
            and raw["observer"]["target_cpus"]==[cpu],"incomplete capture")
    data = dict(inputs=meta,host=scan_checks.conditions(host),counts=values)
    (work/"counts.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def replay(path):
    data = json.loads(path.read_bytes())
    meta = data["inputs"]
    require(meta["script"]==digest(Path(__file__).read_bytes()),"study drift")
    values = data["counts"]
    keys = {"/".join((g,m,k,n)) for g,m,k,names,_ in jobs() for n in names}
    require(set(values)==keys,"missing observations")
    require(meta["samples"]==data["host"]["samples"]==digest(canonical(values)),"count drift")
    require(all(len(xs)==ROUNDS and all(type(v) is int and v>0 for v in xs)
                for xs in values.values()),"bad instruction count")
    print(len(keys)*ROUNDS,"user instruction counts checked")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect",type=int,metavar="CPU")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--prior",type=Path)
    args = cli.parse_args()
    path = OUTPUT
    if args.collect is not None:
        require(args.work and args.prior,"specify work folder and previous checkout")
        collect(args.work.resolve(),args.prior.resolve(),args.collect)
        path = args.work/"retired/counts.json"
    replay(path)
