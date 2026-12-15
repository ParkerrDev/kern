"""Check the selected x86-64 load and cursor for every compact record."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from . import digest, line_sweep, offset_records, switch_records
from .oracle import HEADER
from .pair_replay import SELECTED_WORD
from ..contract import require


# Offsets in the pinned executables. The first 32 results precede the
# compact loop. All remaining records in these cases differ by byte 23.
SITES = {"Prior": (0x287e,"0fb6040f"),"Kern": (0x287b,"488b040f")}


def inputs():
    for w in offset_records.WIDTHS:
        for start in offset_records.STARTS:
            yield offset_records.packet(w,"packed",start)
    for w in switch_records.WIDTHS:
        yield switch_records.packet(w,"pair")
    yield from line_sweep.programs().values()


def expected(vector,reply):
    _,start,width,n,m,code = HEADER.unpack_from(vector.packet)
    data = vector.packet[HEADER.size:]
    step = (code+1)*16
    require(n==m and len(data)==2*n and width>=128 and len(reply)>=290,"wrong record batch")
    for j,pos in enumerate(range(start,n-width+1,step)):
        left,right = data[pos:pos+24],data[n+pos:n+pos+24]
        require(left!=right and reply[j+1]==1+(left>right)-(left<right),"wrong prefix answer")
        if j>=32:
            first = next(i for i in range(24) if left[i]!=right[i])
            yield pos,step,n-width,first


def addresses(log,pc,opcode):
    # QEMU emits a register block just before the filtered instruction.
    encoded = re.findall(r"^0x([0-9a-f]+): *\nOBJD-T: ([0-9a-f]+)$",log,re.M)
    require(encoded and all(int(p,16)==pc and b==opcode for p,b in encoded),"wrong translation")
    chunks = log.split("\nRAX=")
    require(len(chunks)-1==log.count("RIP=")>0,"missing register block")
    for chunk in chunks[1:]:
        values = re.findall(r"\b(RBX|RCX|RDI|RSI|R10|R11|R12|R13|R14|R15|RIP)=([0-9a-f]+)",chunk)
        row = {name:int(value,16) for name,value in values}
        require(len(row)==len(values)==11 and row["RIP"]==pc,"wrong load site")
        yield row


def inspect(name,vector,reply,registers=None):
    counts = Counter()
    picks = bytearray()
    rows = list(expected(vector,reply))
    require(len(rows)==len(reply)-33,"wrong number of comparisons")
    if registers is None:
        registers = [None]*len(rows)
    for index,((pos,step,last,first),r) in enumerate(zip(rows,registers,strict=True),32):
        prior = name=="Prior"
        lane = first if prior else first//8*8
        if r is not None:
            require(r["R15"]%4096==0 and r["RBX"]==pos and r["R12"]==index and
                    r["R13"]==step and r["R14"]==last,"wrong cursor")
            require(r["RDI"]==r["R15"]+16+pos and r["RSI"]==r["RDI"]+(1<<20),"wrong operands")
            require(r["RCX"]==lane,"wrong selected address")
            if not prior:
                require(r["R11"]==16*step and r["R10"]==last-r["R11"],"wrong hint bound")
            lane = r["RCX"]
        picks.append(lane)
        # Both operands have the same residue. Count once per record.
        # The old loop always read 24 bytes and revisited one byte.
        width = 24 if prior else max(16,lane+8)
        counts["crossings"] += int((pos+16)%64+width>64)
        counts["group"+str(lane//8)] += 1
    return dict(counts,records=len(picks),selections=digest(picks))


# Count from the mode's first instruction to the common epilogue.
# The release decrements the counter on every non-final record and
# reloads it every 32. Both loops suppress out-of-range hints.
BOUNDS = {"Prior":(0x2724,0x2908),"Kern":(0x283c,0x28b4)}


def instructions(name,n):
    require(n>=257,"inactive loop")
    if name=="Prior":
        resets = (n-1)//32
        return 34*n+2*(n-8)+2*(n-1)+3*resets+3
    return 25*n+2*(n-16)+6


def verify_trace(image,base,name,log,n):
    lo,hi = BOUNDS[name]
    blocks = re.findall(r"^0x([0-9a-f]+): *\nOBJD-T: ([0-9a-f]+)$",log,re.M)
    require(len(blocks)==log.count("OBJD-T:")>0,"unexpected translation format")
    sites = set()
    for address,encoded in blocks:
        start = int(address,16)-base
        code = bytes.fromhex(encoded)
        end = start+len(code)
        require(lo<=start<end<=hi and code==image[start:end],"translation differs from loop")
        sites.add(start)
    trace = re.findall(r"^Trace \d+: .*?\[[0-9a-f]+/([0-9a-f]+)/",log,re.M)
    visits = Counter(int(pc,16)-base for pc in trace)
    require(visits.keys()<=sites and visits[SITES[name][0]]==n,"wrong visits")
    require(len(trace)==log.count("Trace ")==instructions(name,n),"wrong instruction count")
    return len(trace)


def run(work,program,vector,reply,flags):
    qemu = shutil.which("qemu-x86_64-static")
    require(qemu,"need qemu-x86_64-static")
    cmd = ["/bin/sh","-c",'exec "$@" 3<go 4>markers',"trace",qemu,
           "-cpu","max","-D","log",*flags,program,vector.operation]
    result = subprocess.run(cmd,cwd=work,env={"LC_ALL":"C"},input=vector.packet,
                            capture_output=True,check=True,timeout=30)
    require(not result.stderr and result.stdout==reply,"wrong comparison")
    require((work/"markers").read_bytes()==b"RD","missing markers")
    return (work/"log").read_text()


def record(work,program,name,vector,reply,pc):
    offset,opcode = SITES[name]
    if pc is None:
        image = program.read_bytes()
        require(image[offset:offset+4].hex()==opcode,"unexpected load")
        log = run(work,program,vector,reply,["-d","in_asm"])
        entry, = struct.unpack_from("<Q",image,24)
        pc = int(re.search(r"^0x([0-9a-f]+):",log,re.M)[1],16)-entry+offset
    flags = ["-one-insn-per-tb","-d","cpu,nochain,in_asm","-dfilter",f"{pc:#x}+1"]
    log = run(work,program,vector,reply,flags)
    row = inspect(name,vector,reply,addresses(log,pc,opcode))
    base = pc-offset
    lo,hi = BOUNDS[name]
    flags = ["-one-insn-per-tb","-d","exec,nochain,in_asm","-dfilter",f"{base+lo:#x}+{hi-lo}"]
    code = run(work,program,vector,reply,flags)
    row["instructions"] = verify_trace(program.read_bytes(),base,name,code,row["records"])
    return pc,row


def collect(folder):
    images = json.loads((SELECTED_WORD/"windows.json").read_bytes())["inputs"]["programs"]
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"go").write_bytes(b"GG")
        for name in SITES:
            program = folder/name/"program"
            require(digest(program.read_bytes())==images["prepared/"+name]["image"],"changed image")
            pc = None
            for vector,reply in inputs():
                pc,stats = record(work,program,name,vector,reply,pc)
                rows.setdefault(vector.label,{})[name] = stats
    return rows


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("prepared",type=Path)
    cli.add_argument("--export",action="store_true")
    args = cli.parse_args()
    result = collect(args.prepared.resolve())
    if args.export:
        print(json.dumps(result,sort_keys=True,indent=2))
    else:
        require(result==json.loads((SELECTED_WORD/"loads.json").read_bytes()),"different load traces")
        print(len(result),"cases matched both Slop programs")
