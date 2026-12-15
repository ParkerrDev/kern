"""Replay the two Slop comparison loops with QEMU, outside the timing runs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from . import ROOT, digest, offset_records, switch_records
from ..contract import require

HISTORY = ROOT/"history/suffix_retry"
# File offsets in the two measured images. Count the instruction in
# every executed translation containing it, even if a block splits.
COMMON = dict(ordinary=0x2563,calls=0x25d9,group=0x276e)
SITES = {
    "Prior": dict(COMMON,head=0x27b0,inline=0x27ff,compact=0x283e,
                  wide=0x2877,full=0x28a1),
    "Kern": dict(COMMON,head=0x27c0,inline=0x280f,compact=0x284e,
                 wide=0x2887,full=0x28d7,single=0x27b6),
}


def counts(image,log,sites):
    entry, = struct.unpack_from("<Q",image,24)
    blocks = re.findall(r"^0x([0-9a-f]+): *\n((?:OBJD-T: [0-9a-f]+\n)+)",log,re.M)
    require(blocks,"no translated blocks")
    base = int(blocks[0][0],16)-entry
    sizes = {}
    for address,rows in blocks:
        start = int(address,16)-base
        code = bytes.fromhex(rows.replace("OBJD-T: ",""))
        require(0<=start and code==image[start:start+len(code)],"translation differs from image")
        require(sizes.setdefault(start,len(code))==len(code),"ambiguous translation length")
    visits = Counter(int(address,16)-base for address in
                     re.findall(r"^Trace \d+: .*?\[[0-9a-f]+/([0-9a-f]+)/",log,re.M))
    require(visits[entry] and sum(visits.values())==log.count("Trace "),"incomplete trace")
    require(visits.keys()<=sizes.keys(),"unverified translation")
    return {name:sum(n for start,n in visits.items() if start<=pc<start+sizes[start])
            for name,pc in sites.items()}


def check(row,n):
    require(row["calls"]==32+row["wide"],"missing sample or retry")
    require(row["ordinary"]+row["inline"]+32==n,"wrong output count")
    require(row["wide"]+row.get("single",0)+row["full"]<=row["head"],"retry without head")
    require(row.get("single",0)+row["full"]<=row["group"],"missing reverse pass")


def trace(directory,program,code,sites,vector,reply):
    # Supply both acknowledgements up front. This is an execution
    # check. Timing uses the normal two-way exchange in measure.py.
    qemu = shutil.which("qemu-x86_64-static")
    require(qemu,"need qemu-x86_64-static")
    cmd = ["/bin/sh","-c",'exec "$@" 3<go 4>markers',"trace",qemu,
           "-cpu","max","-d","exec,nochain,in_asm","-D","log",program,vector.operation]
    run = subprocess.run(cmd,cwd=directory,env={"LC_ALL":"C"},input=vector.packet,
                         capture_output=True,check=True,timeout=30)
    require(not run.stderr and run.stdout==reply,"wrong comparison")
    require((directory/"markers").read_bytes()==b"RD","bad timing markers")
    row = counts(code,(directory/"log").read_text(),sites)
    check(row,len(reply)-1)
    return row


def collect(folder):
    images = json.loads((HISTORY/"windows.json").read_bytes())["inputs"]["programs"]
    programs = {}
    for name in SITES:
        program = folder/name/"program"
        code = program.read_bytes()
        require(digest(code)==images["prepared/"+name]["image"],"unexpected executable")
        programs[name] = program,code
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        (directory/"go").write_bytes(b"GG")
        for study in (offset_records,switch_records):
            for (_,label),(vector,reply) in study.programs().items():
                require(label not in rows,"duplicate input")
                rows[label] = {k:trace(directory,*programs[k],sites,vector,reply)
                               for k,sites in SITES.items()}
    return rows


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("prepared",type=Path)
    cli.add_argument("--export",action="store_true")
    args = cli.parse_args()
    results = collect(args.prepared.resolve())
    if args.export:
        print(json.dumps(results,sort_keys=True,separators=(",",":")))
    else:
        require(results==json.loads((HISTORY/"trace.json").read_bytes()),"different execution counts")
        print(len(results),"inputs matched for both Slop programs")
