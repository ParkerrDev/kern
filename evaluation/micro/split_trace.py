"""Verify the second hint address against the input bytes on both Slop builds."""
import argparse
import json
from pathlib import Path
import re
import struct
import tempfile

from . import digest, split_hints as plan, word_reads
from .oracle import HEADER
from ..contract import require


# The sites are the first instruction in each pair of second hints.
SITES = {"Prior":(0x2896,"420f18441f17"),"Kern":(0x28bd,"0f180407")}
GUARDS = {
    "Prior":"4c39d37716420f18041f420f18041e420f18441f17420f18441e17",
    "Kern":("31d2f6c101741889f831f04409e8a83f750d8d47d7243f3c077704496bd505"
            "4c39d3771a420f18041f420f18041e498d431785d2755a0f1804070f180406"),
}
PROBE = "0f1014170f101c16660f74d3660fd7c26683f8ff488d42170f42c2eb89"


def registers(log,pc,opcode):
    base = word_reads.addresses(log,pc,opcode)
    extra = re.findall(r"\bRAX=([0-9a-f]+) .*?\bRDX=([0-9a-f]+)",log)
    for row,(a,d) in zip(base,extra,strict=True):
        yield dict(row,RAX=int(a,16),RDX=int(d,16))


def predicts_probe(case):
    _,start,_,n,_,code = HEADER.unpack_from(case.packet)
    step = (code+1)*16
    offset = (start+16)%64
    data = memoryview(case.packet)[HEADER.size:]
    return (step%64==0 and offset+16<=64<offset+24 and
            any(data[i:i+16]!=data[n+i:n+i+16] for i in range(start,start+32*step,step)))


def inspect(case,reply,name,observed=None):
    rows = list(word_reads.expected(case,reply))
    require(len(rows)==len(reply)-33 and len(rows)>=257,"wrong loop length")
    enabled = name=="Kern" and predicts_probe(case)
    visits = rows[:-16]
    if observed is None:
        observed = [None]*len(visits)
    choices = bytearray()
    for i,((pos,step,last,_),r) in enumerate(zip(visits,observed,strict=True)):
        probe = 5*step if enabled else 0
        first = 16*step
        lane = 0 if enabled and rows[i+5][3]<16 else 23
        second = (probe or first)+lane
        require(pos+first<=last and pos+second<=last+23,"out of range hint")
        if r is not None:
            left = r["R15"]+16+pos
            require(r["R15"]%4096==0 and r["RDI"]==left and r["RSI"]==left+(1<<20)
                    and r["R12"]==i+32 and r["RBX"]==pos,"wrong operands")
            require(r["R13"]==step and r["R14"]==last and r["R11"]==first
                    and r["R10"]==last-first,"wrong lead")
            if name=="Kern":
                require(r["RDX"]==probe and r["RAX"]==second,"wrong second hint")
            else:
                require(r["R11"]+23==second,"wrong prior hint")
        choices.append(lane)
    return dict(visits=len(choices),probes=len(choices) if enabled else 0,
                redirected=choices.count(0),lanes=digest(choices))


def record(work,program,name,case,reply,pcs):
    offset,opcode = SITES[name]
    if name not in pcs:
        image = program.read_bytes()
        require(digest(image)==plan.IMAGES[name],"different executable")
        require(image.startswith(bytes.fromhex(GUARDS[name]),0x2887),"changed guard")
        if name=="Kern":
            require(image.startswith(bytes.fromhex(PROBE),0x2917),"changed probe")
        log = word_reads.run(work,program,case,reply,["-d","in_asm"])
        entry, = struct.unpack_from("<Q",image,24)
        pcs[name] = int(re.search(r"^0x([0-9a-f]+):",log,re.M)[1],16)-entry+offset
    pc = pcs[name]
    flags = ["-one-insn-per-tb","-d","cpu,nochain,in_asm","-dfilter",f"{pc:#x}+1"]
    log = word_reads.run(work,program,case,reply,flags)
    return inspect(case,reply,name,registers(log,pc,opcode))


def collect(prepared=None):
    rows = {}
    pcs = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"go").write_bytes(b"GG")
        for group,study in plan.STUDIES.items():
            for (_,key),(case,reply) in study.programs().items():
                row = {}
                for name in SITES:
                    if prepared is None:
                        row[name] = inspect(case,reply,name)
                    else:
                        row[name] = record(work,prepared/name/"program",name,case,reply,pcs)
                rows[group+"/"+key] = row
    return rows


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("prepared",type=Path)
    cli.add_argument("--export",action="store_true")
    args = cli.parse_args()
    rows = collect(args.prepared.resolve())
    if args.export:
        print(json.dumps(rows,sort_keys=True,indent=2))
    else:
        require(rows==json.loads((plan.DEST/"traces.json").read_bytes()),"different traces")
        print(len(rows),"cases matched both images")
