"""Verify comparison operands on the eight pinned images under x86-64 QEMU."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

from . import digest, padding_runs as study, split_trace, word_reads
from .oracle import HEADER
from ..contract import require


# Slop enters the compact loop after its 32 samples. For the other
# implementations trace the memcmp call itself, including the first record.
SITES = {
    "Slop":(0x2906,"4c39d3"),"OldSlop":(0x28a6,"4c39d3"),
    "GCC":(0x1407,"e894fcffff"),"OldGCC":(0x13e8,"e8b3fcffff"),
    "Clang":(0x15a5,"e8f6faffff"),"OldClang":(0x154b,"e850fbffff"),
    "Rust":(0x19fcf,"ff15cb510400"),"OldRust":(0x19f4f,"ff151b510400"),
}


def locate(work,program,name,case,reply):
    offset,opcode = SITES[name]
    image = program.read_bytes()
    require(digest(image)==study.variants.PINS[name],"different executable")
    # The executable Rust segment has a virtual address one page above
    # its file offset. Join QEMU's chunks before locating the instruction.
    pos = offset-4096 if name.endswith("Rust") else offset
    code = bytes.fromhex(opcode+("771a" if name.endswith("Slop") else ""))
    require(image.startswith(code,pos),"different instruction")
    log = word_reads.run(work,program,case,reply,["-d","in_asm"])
    sites = set()
    for pc,chunks in re.findall(r"^0x([0-9a-f]+): *\n((?:OBJD-T: [0-9a-f]+\n)+)",log,re.M):
        block = bytes.fromhex(chunks.replace("OBJD-T: ",""))
        addr = int(pc,16)
        index = (offset-addr)%4096
        if block.startswith(code,index):
            sites.add(addr+index)
    require(len(sites)==1,"ambiguous call or loop entry")
    return sites.pop()


def registers(work,program,name,case,reply,pc):
    flags = ["-one-insn-per-tb","-d","cpu,nochain,in_asm","-dfilter",f"{pc:#x}+1"]
    # The address filter can miss a fresh process entirely. Repeat only
    # an empty diagnostic log. Never replace a partial trace or a bad reply.
    for _ in range(4):
        log = word_reads.run(work,program,case,reply,flags)
        if log:
            return split_trace.registers(log,pc,SITES[name][1])
        print("Empty address trace",name,case.label,file=sys.stderr)
    raise ValueError("no translated instruction")


# These original residues describe only the pinned images on this QEMU run.
ORIGINAL = {"OldSlop":16,"OldGCC":16,"OldClang":0,"OldRust":16}
PREVIOUS = tuple(f"{width}-late{depth}-{start}" for width,depth in
                 ((153,3),(283,2),(283,3)) for start in (25,32))


def inputs():
    for group in ("small","medium"):
        for key,pair in study.cases(group).items():
            if key in PREVIOUS:
                yield key,pair
    for i in range(4):
        yield from study.line(i).items()


def inspect(name,case,reply,observed=None):
    _,start,width,n,m,code = HEADER.unpack_from(case.packet)
    step = 16*(code+1)
    skip = 32 if name.endswith("Slop") else 0
    visits = range(start+skip*step,n-width+1,step)
    require(n==m and len(visits)==len(reply)-1-skip>0,"wrong comparison count")
    if observed is None:
        observed = [None]*len(visits)
    first = ORIGINAL[name]+start if name in ORIGINAL else start%16
    residues = bytearray()
    origins = None
    for i,(pos,row) in enumerate(zip(visits,observed,strict=True),skip):
        residue = (first+i*step)%64
        if row is not None:
            left,right = row["RDI"],row["RSI"]
            require(left%64==right%64==residue and abs(left-right)>=n,"unexpected placement")
            if origins is None:
                origins = left-pos,right-pos
            require(origins==(left-pos,right-pos),"wrong progression")
            if skip:
                pad = 0 if name=="OldSlop" else 48-(start&48)
                require(row["RBX"]==pos+pad and row["R13"]==step and row["R12"]==i,
                        "unexpected compact cursor")
            else:
                require(row["RDX"]==width,"unexpected comparison width")
        residues.append(residue)
    return dict(visits=len(residues),first=residues[0],residues=digest(residues),
                crosses=sum(r+24>64 for r in residues))


def collect(programs=None):
    rows,pcs = {},{}
    if programs:
        study.variants.check(programs)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"go").write_bytes(b"GG")
        for key,(case,reply) in inputs():
            rows[key] = {}
            for name in SITES:
                observed = None
                if programs:
                    path = programs/name/"program"
                    if name not in pcs:
                        pcs[name] = locate(work,path,name,case,reply)
                    observed = registers(work,path,name,case,reply,pcs[name])
                try:
                    rows[key][name] = inspect(name,case,reply,observed)
                except ValueError as error:
                    raise ValueError(f"{key}/{name}: {error}") from error
    return rows


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("programs",type=Path)
    cli.add_argument("--export",action="store_true")
    args = cli.parse_args()
    rows = collect(args.programs.resolve())
    if args.export:
        print(json.dumps(rows,sort_keys=True,indent=2))
    else:
        require(rows==json.loads((study.DEST/"traces.json").read_bytes()),"different traces")
        print(len(rows),"cases matched on all eight images")
