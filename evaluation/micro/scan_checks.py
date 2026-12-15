"""Audit the record programs, trace feature checks and publish numeric host summaries."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import digest, images, scan_batch, scan_dispatch as study, scan_records as records
from ..contract import require
from ..observe.report import audit


def conditions(path):
    host = audit(path)
    cpu = host["metadata"]["cpu"]
    initial = host["initial"]
    # Only numeric aggregate data leaves the capture directory.
    groups = ("battery/","cpu/",f"cpu{cpu}/","disk/","gpu/","pressure/","ram/")
    metrics = {k:v for k,v in host["metrics"].items() if k.startswith(groups) or
               k in ("pids_seen","tasks_created","running","blocked","context_switches",
                     "sample_spacing_ms","io_missing","stat_missing")}
    return dict(cpu=cpu,policy=initial["cpu_policy"][f"cpu{cpu}"],ac=initial["ac"],
                profile=initial["profile"],gaps=host["gaps"],risks=host["risks"],
                changes=host["changes"],metrics=metrics,observations=host["samples"],
                samples=host["metadata"]["samples"],trace=host["trace_sha256"])


def executed(emulator,program,request,answer,log):
    result = subprocess.run([emulator,"-cpu","max","-one-insn-per-tb","-d","exec,nochain",
                             "-D",log,program,request.operation],input=request.packet,
                            capture_output=True,check=True,timeout=20)
    require(result.stdout==answer,"wrong emulated answer")
    addresses = re.findall(rb"^Trace \d+: \S+ \[[0-9a-f]+/([0-9a-f]+)/",log.read_bytes(),re.M)
    raw = program.read_bytes()
    entry = int.from_bytes(raw[24:32],"little")
    base = int(addresses[0],16)-entry
    offsets = [int(a,16)-base for a in addresses]
    require(all(0<=i<len(raw) for i in offsets),"unexpected execution outside task")
    return Counter(offsets)


def trace(path,compiler,emulator,expected,tmp):
    program = path/"program"
    image = program.read_bytes()
    require(digest(image)==expected,"wrong program")
    rebuilt = tmp/"rebuilt"
    subprocess.run([compiler/"slop-cross","build",path/"kernels.kn",*images.KERN,"-o",rebuilt],
                   check=True,timeout=20)
    require(rebuilt.read_bytes()==image,"rebuild differs")
    body = scan_batch.extract(tmp,compiler/"native/task/runtime.s","scan",image,private=True)
    start = image.index((tmp/"scan.bin").read_bytes())
    probes = {}
    for count,width,hit in records.CASES:
        request,reply = records.payload(width,[hit]*count)
        pcs = executed(emulator,program,request,reply,tmp/"trace")
        require(pcs[start]==count,"wrong number of searches")
        row = {}
        for name,opcode in (("cpuid",b"\x0f\xa2"),("xgetbv",b"\x0f\x01\xd0")):
            sites = [i for i in sorted(pcs) if image.startswith(opcode,i)]
            row[name] = [hex(i) for i in sites for _ in range(pcs[i])]
        probes[f"{count}-{width}-{hit}"] = row
    return dict(**body,offset=start,sites=probes)


def run(work,prior,destination):
    emulator = shutil.which("qemu-x86_64-static") or shutil.which("qemu-x86_64")
    report = json.loads((destination/"programs.json").read_bytes())
    output = {"emulator":digest(Path(emulator).read_bytes())}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for name,compiler in (("Kern",images.PROJECT),("Prior",prior)):
            pin = report["inputs"]["programs"]["process/"+name]["image"]
            output[name] = trace(work/"repeat/process"/name,compiler,emulator,pin,Path(tmp))
    host = {str(seed):conditions(work/"repeat"/str(seed)/"host.json") for seed in records.SEEDS}
    for slot,index,key in study.archive.records("dispatch"):
        host[key] = conditions(work/f"{slot}{index}"/"host.json")
    for name,data in (("trace",output),("host",host)):
        path = destination/(name+".json")
        if path.exists():
            require(data==json.loads(path.read_bytes()),"changed "+name)
        else:
            path.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",type=Path,required=True)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--archive",type=Path,default=study.PUBLISHED)
    args = cli.parse_args()
    run(args.work.resolve(),args.prior.resolve(),args.archive)
