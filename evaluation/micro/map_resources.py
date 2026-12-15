"""Measure Linux wait4 peak RSS and faults in fresh children of a small C process."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

from . import canonical, digest, map_pair_results as result, map_pairs as study, measure, scan_checks, slot_counts
from .map_path_results import lower
from ..contract import require
from ..observe import Capture
from ..observe.report import audit

METER = Path(__file__).resolve().parents[1]/"observe/meter.c"
SIZES = (0,1,4,16)
CONTROL = b"""#include <stddef.h>
#include <stdlib.h>
#define MIB (1024UL * 1024)
_Alignas(4096) static volatile unsigned char pages[16 * MIB];
int main(int argc, char **argv) {
    if (argc != 2) return 1;
    char *end;
    unsigned long n = strtoul(argv[1], &end, 10);
    if (*end || n > 16) return 2;
    for (size_t i = 0; i < n * MIB; i += 4096) pages[i] = 1;
    return 0;
}
"""


def reading(raw):
    # The native meter starts a child with fork and returns exactly one
    # record. No benchmark diagnostics are allowed before the record.
    before,marker,tail = raw.rpartition(b"\nKERN_TIME ")
    require(not before and marker and tail.count(b"\n")==1 and tail.endswith(b"\n"),"unexpected diagnostics")
    start,end,res,user,system,peak,minor,major,switches,status = map(int,tail.split())
    require(status==0 and start<end and res>0 and min(user,system,peak,minor,major,switches)>=0,"bad wait4 result")
    return [peak,minor,major]


def measured(folder,meter,command,case):
    with os.fdopen(os.memfd_create("input"),"w+b") as src, os.fdopen(os.memfd_create("output"),"w+b") as dst:
        if case:
            src.write(case[0].packet)
            src.seek(0)
        run = subprocess.run([meter,*command],cwd=folder,stdin=src,stdout=dst,stderr=subprocess.PIPE,
                             env={"LC_ALL":"C"},timeout=30,check=True)
        dst.seek(0)
        require(dst.read()==(case[1] if case else b""),"different reply")
    return "resources",reading(run.stderr)


def calibrate(folder,meter):
    rows = {str(n):[] for n in SIZES}
    for i in range(slot_counts.ROUNDS):
        for n in (SIZES if i%2==0 else SIZES[::-1]):
            rows[str(n)].append(measured(folder,meter,["./control",str(n)],None)[1])
    return rows


def parent_probe(folder,meter):
    # Execute the very same zero-touch control via the original timing
    # runner and the native fork. Keep the extra allocation in Python.
    result = []
    case = SimpleNamespace(operation="0",packet=b"",label="zero-touch")
    for mib in (0,128,0):
        padding = bytearray(mib*1024*1024)
        for i in range(0,len(padding),4096):
            padding[i] = 1
        pairs = []
        for _ in range(slot_counts.ROUNDS):
            direct = measure.trial(folder/"control",case,b"",False)["maxrss_kib"]
            native = measured(folder,meter,["./control","0"],None)[1][0]
            pairs.append([direct,native])
        result.append(dict(parent_mib=mib,peak_kib=pairs))
        del padding
    return result


def bounds(controls):
    # Treat low readings as unresolved. The measured disagreement with
    # page touches is a diagnostic threshold, not a statistical bound.
    floor = max(row[0] for c in controls for row in c["0"])
    error = max(abs(row[0]-n*1024) for c in controls for n in SIZES for row in c[str(n)])
    for c in controls:
        for n in SIZES:
            require(all(v[1]>=n*256 for v in c[str(n)]),"missing page touches")
        require(min(r[0] for r in c["16"])>max(r[0] for r in c["4"])>floor,"meter cannot resolve controls")
    return floor,error


def direction(values,key,peer,field,limits):
    a,b,check = ([r[field] for r in values[key+"/"+n]] for n in ("Slop",peer,"Check"))
    if lower(a,check)!="open":
        return "open"
    if field==0:
        floor,error = limits
        if min(*a,*b,*check)<=floor or max(min(a)-max(b),min(b)-max(a))<=2*error:
            return "open"
    return lower(a,b)


def validate(data,meta):
    info,values,controls = data["info"],data["values"],data["controls"]
    probe = data["parent"]
    require([r["parent_mib"] for r in probe]==[0,128,0] and
            all(len(r["peak_kib"])==slot_counts.ROUNDS and all(len(pair)==2 and all(type(v) is int and v>=0 for v in pair)
                for pair in r["peak_kib"]) for r in probe),"incomplete parent check")
    require(info["script"]==digest(Path(__file__).read_bytes()) and
            info["runner"]==digest(Path(result.__file__).read_bytes()) and
            info["meter"]==digest(METER.read_bytes()) and info["control"]==digest(CONTROL),"changed resource tools")
    require(info["inputs"]==digest(canonical(meta)) and info["page"]==4096,"different inputs")
    require(data["host"]["cpu"]==info["cpu"] and info["samples"]==data["host"]["samples"]==
            digest(canonical([probe,controls,values])),"changed resource capture")
    require(set(values)=={k+"/"+n for k,names,_ in result.jobs() for n in names},"missing process")
    require(len(controls)==2 and all(set(c)==set(map(str,SIZES)) for c in controls),"missing calibration")
    for group in [*controls,values]:
        require(all(len(rows)==slot_counts.ROUNDS and all(len(r)==3 and all(type(n) is int and n>=0 for n in r)
                                                         for r in rows) for rows in group.values()),"bad counter")
    return bounds(controls)


def collect(root,folder,cpu):
    meta = study.describe(root)
    result.check_inputs(meta)
    require(meta==json.loads((folder/"programs.json").read_bytes())["inputs"],"different timing work tree")
    host = root/"resources.json"
    require(not host.exists() and not (folder/"resources.json").exists(),"existing resource capture")
    saved = os.sched_getaffinity(0)
    page = os.sysconf("SC_PAGE_SIZE")
    require(page==4096 and cpu in saved,"requires 4 KiB pages and an available logical CPU")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        compiler = Path(shutil.which("gcc"))
        meter = work/"meter"
        (work/"control.c").write_bytes(CONTROL)
        flags = ["-std=c17","-O2","-Wall","-Wextra","-Werror"]
        for source,out in ((METER,meter),(work/"control.c",work/"control")):
            subprocess.run([compiler,*flags,source,"-o",out],timeout=30,check=True)
        try:
            with Capture(host,exclude=[cpu]) as record:
                os.sched_setaffinity(0,{cpu})
                with record.trial("memory","wait4",0):
                    probe = parent_probe(work,meter)
                    controls = [calibrate(work,meter)]
                    _,values = result.count(root,work,meta,meter,measured)
                    controls.append(calibrate(work,meter))
                info = dict(cpu=cpu,page=page,inputs=digest(canonical(meta)),flags=flags,
                            compiler=digest(compiler.read_bytes()),meter=digest(METER.read_bytes()),
                            control=digest(CONTROL),images=[digest(p.read_bytes()) for p in (meter,work/"control")],
                            script=digest(Path(__file__).read_bytes()),runner=digest(Path(result.__file__).read_bytes()),
                            samples=digest(canonical([probe,controls,values])))
                record.metadata.update(info)
        finally:
            os.sched_setaffinity(0,saved)
    raw = audit(host)
    require(raw["metadata"]==info and raw["observer"]["target_cpus"]==[cpu] and
            raw["window"]["completed"] and len(raw["trials"])==1 and raw["trials"][0]["completed"],
            "incomplete memory observation")
    data = dict(info=info,parent=probe,values=values,controls=controls,host=scan_checks.conditions(host))
    validate(data,meta)
    require(meta==study.describe(root),"changed programs")
    with (folder/"resources.json").open("x") as stream:
        stream.write(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive",type=Path,default=study.ARCHIVE)
    cli.add_argument("--work",type=Path)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.work,"provide the timing work tree")
        collect(args.work.resolve(),args.archive,args.collect)
    meta = json.loads((args.archive/"programs.json").read_bytes())["inputs"]
    data = json.loads((args.archive/"resources.json").read_bytes())
    print("Zero control and largest absolute error in KiB",validate(data,meta))
