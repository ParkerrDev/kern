"""Collect user instructions and wait4 memory in separate passes over checked tasks."""
from collections import defaultdict
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import canonical, digest, images, map_resources as memory, map_stride as study, scan_checks, slot_counts
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

FLAGS = ["-std=c17","-O2","-Wall","-Wextra","-Werror"]


def jobs():
    for (mode,label),case in study.cases().items():
        if mode=="process":
            yield "run/"+label,"process",study.NAMES,case
    for mode in images.MODES:
        yield "build/"+mode,mode,study.BUILDS,None


def stage(source,dest,stamp):
    shutil.copy(source,dest)
    require(digest(dest.read_bytes())==stamp,"different measurement input")


def measure(root,meta,work,meter,reader):
    events = set()
    values = defaultdict(list)
    for key,mode,names,case in jobs():
        for i in range(slot_counts.ROUNDS):
            for name in (names if i%2==0 else names[::-1]):
                task = root/mode/name
                info = meta["programs"][mode+"/"+name]
                if case:
                    stage(task/"program",work/"program",info["image"])
                    cmd = ["./program",case[0].operation]
                else:
                    tool = study.tool(name)
                    stage(root/tool/"slop-cross",work/"compiler",meta["compilers"][tool]["image"])
                    stage(task/"kernels.kn",work/"task.kn",info["source"])
                    (work/"out").unlink(missing_ok=True)
                    cmd = ["./compiler","build","task.kn",*images.KERN,"-o","out"]
                event,value = reader(work,meter,cmd,case)
                events.add(event)
                values[key+"/"+name].append(value)
                if not case:
                    require(digest((work/"out").read_bytes())==info["image"],"different build output")
    require(len(events)==1,"inconsistent events")
    return events.pop(),dict(values)


def collect(root,meta,kind,cpu):
    host = root/(kind+".json")
    saved = os.sched_getaffinity(0)
    require(cpu in saved and not host.exists(),"CPU unavailable or existing capture")
    info = dict(cpu=cpu,inputs=digest(canonical(meta)),script=digest(Path(__file__).read_bytes()))
    controls = []
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        if kind=="memory":
            compiler = Path(shutil.which("gcc"))
            require(os.sysconf("SC_PAGE_SIZE")==4096,"need 4 KiB pages")
            meter = work/"meter"
            (work/"touch.c").write_bytes(memory.CONTROL)
            for src,out in ((memory.METER,meter),(work/"touch.c",work/"control")):
                subprocess.run([compiler,*FLAGS,src,"-o",out],timeout=30,check=True)
            info.update(page=4096,flags=FLAGS,compiler=digest(compiler.read_bytes()),
                        control=digest(memory.CONTROL),meter=digest(memory.METER.read_bytes()),
                        images=[digest(p.read_bytes()) for p in (meter,work/"control")])
            reader = memory.measured
        else:
            require(kind=="instructions","unknown meter")
            meter = Path(shutil.which("perf"))
            info.update(perf=digest(meter.read_bytes()))
            reader = slot_counts.measured
        try:
            with Capture(host,exclude=[cpu]) as record:
                os.sched_setaffinity(0,{cpu})
                with record.trial("stride",kind,0):
                    if kind=="memory":
                        controls.append(memory.calibrate(work,meter))
                    event,values = measure(root,meta,work,meter,reader)
                    if kind=="memory":
                        controls.append(memory.calibrate(work,meter))
                info.update(event=event,samples=digest(canonical([controls,values])))
                record.metadata.update(info)
        finally:
            os.sched_setaffinity(0,saved)
    raw = audit(host)
    require(raw["metadata"]==info and raw["observer"]["target_cpus"]==[cpu] and
            raw["window"]["completed"] and len(raw["trials"])==1 and raw["trials"][0]["completed"],
            "incomplete counter capture")
    return dict(info=info,controls=controls,values=values,host=scan_checks.conditions(host))


def validate(data,meta,kind):
    info,values,controls = data["info"],data["values"],data["controls"]
    require(info["script"]==digest(Path(__file__).read_bytes()) and info["inputs"]==digest(canonical(meta)),
            "changed counter inputs")
    require(info["cpu"]==data["host"]["cpu"] and
            info["samples"]==data["host"]["samples"]==digest(canonical([controls,values])),"changed counter readings")
    require(values.keys()=={k+"/"+n for k,_,names,_ in jobs() for n in names},"different process inventory")
    if kind=="instructions":
        require(not controls and ("instructions/u" in info["event"] or info["event"]=="instructions:u") and
                all(len(group)==slot_counts.ROUNDS and all(type(n) is int and n>0 for n in group)
                    for group in values.values()),"invalid instruction readings")
        return
    require(kind=="memory" and info["event"]=="resources" and info["page"]==4096 and info["flags"]==FLAGS and
            info["control"]==digest(memory.CONTROL) and info["meter"]==digest(memory.METER.read_bytes()),
            "different memory controls")
    require(len(controls)==2 and all(set(c)==set(map(str,memory.SIZES)) for c in controls),"missing calibration")
    for group in [*controls,values]:
        require(all(len(rows)==slot_counts.ROUNDS and all(len(r)==3 and all(type(n) is int and n>=0 for n in r)
                                                         for r in rows) for rows in group.values()),"bad wait4 record")
    return memory.bounds(controls)
