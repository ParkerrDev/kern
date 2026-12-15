"""Check every changed field and trace the first read on a file-backed request."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from . import digest, input_pages as plan
from .input_costs import DEST
from ..contract import require

# Offsets of the input, operation, map, fence, flag, dispatch byte and total size.
FIELDS = (0x600010,0x800048,0x800088,0x900098,0x9000a0,0x9000a8,0x9000a9)


def changes(before,after):
    require(len(before)==len(after)==14346,"different executable size")
    data = bytearray(before)
    counts = Counter()
    offsets = []
    # Account for the body and storage size separately from the final CRC.
    for i in range(len(data)-4):
        if data[i]==after[i]:
            continue
        word = int.from_bytes(data[i:i+4],"little")
        require(word in FIELDS,"unexpected changed field")
        counts[word] += 1
        offsets.append([i,word])
        data[i:i+4] = (word+4080).to_bytes(4,"little")
    require(data[:-4]==after[:-4] and counts.keys()==set(FIELDS),"unaccounted code changes")
    return offsets


def trace(work,program,case,reply):
    (work/"go").write_bytes(b"GG")
    cmd = ["/bin/sh","-c",'exec "$@" 3<go 4>markers',"trace","qemu-x86_64-static",
           "-cpu","max","-D","log","-d","strace",program,case.operation]
    with os.fdopen(os.memfd_create("input"),"w+b") as f:
        f.write(case.packet)
        f.seek(0)
        result = subprocess.run(cmd,cwd=work,stdin=f,capture_output=True,check=True,timeout=30)
    require(not result.stderr and result.stdout==reply,"wrong traced reply")
    require((work/"markers").read_bytes()==b"RD","wrong traced markers")
    log = (work/"log").read_text()
    calls = re.findall(r" read\(0,0x([0-9a-f]+),(\d+)\) = (\d+)",log)
    require(len(calls)==log.count(" read(0,") and sum(int(c[2]) for c in calls)==len(case.packet),
            "incomplete input reads")
    return [[int(address,16)%4096,int(n),int(read)] for address,n,read in calls]


def inspect(prepared):
    paths = {k:prepared/k/"program" for k in plan.IMAGES}
    require({k:digest(p.read_bytes()) for k,p in paths.items()}==plan.IMAGES,"different programs")
    changeset = changes(paths["Prior"].read_bytes(),paths["Kern"].read_bytes())
    case,reply = plan.records()["prepared","211-packed-29"]
    with tempfile.TemporaryDirectory() as d:
        calls = {k:trace(Path(d),p,case,reply) for k,p in paths.items()}
    return dict(changes=changeset,reads=calls,request=digest(case.packet),reply=digest(reply))


if __name__=="__main__":
    data = inspect(Path(sys.argv[1]).resolve())
    path = DEST/"layout.json"
    if path.is_file():
        require(data==json.loads(path.read_bytes()),"different read offsets or image changes")
    else:
        path.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(len(data["changes"]),"changed fields",data["reads"])
