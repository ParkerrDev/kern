"""Check which inputs execute the changed instruction on both pinned images."""
import argparse
import json
from pathlib import Path
import re
import struct
import tempfile

from . import argument_replay, digest, hint_trace, lookahead, pair_replay, word_reads
from .lookahead_replay import DEST
from ..contract import require

LEADS = {"Prior":24,"Kern":16}
MULTIPLY = 0x286d
GUARD = hint_trace.GUARD
OPS = hint_trace.CODE["Kern"]  # Both versions use the same four hints.


def cases():
    old = argument_replay.STUDIES | pair_replay.extra_studies(pair_replay.PREFIX_HINTS)
    for name,study in old.items():
        if name=="fields":
            continue
        report = json.loads((pair_replay.PREFIX_HINTS/(name+".json")).read_bytes())
        for (_,key),(case,reply) in study.programs().items():
            require([digest(case.packet),digest(reply)]==report["inputs"]["cases"][key],"changed old input")
            yield name+"/"+key,case,reply
    for name in ("near","far"):
        for (_,key),(case,reply) in lookahead.STUDIES[name].programs().items():
            yield name+"/"+key,case,reply


def compact(case,reply,lead,registers=None):
    rows = list(word_reads.expected(case,reply))
    require(len(rows)==len(reply)-33 and len(rows)>=257,"wrong comparison count")
    if registers is None:
        registers = [None]*len(rows)
    visits = []
    count = 0
    for index,((pos,step,last,_),reg) in enumerate(zip(rows,registers,strict=True),32):
        gap = lead*step
        if reg is not None:
            left = reg["R15"]+16+pos
            require(reg["R15"]%4096==0 and reg["RDI"]==left and reg["RSI"]==left+(1<<20)
                    and reg["R12"]==index and reg["RBX"]==pos,"different operands")
            require(reg["R13"]==step and reg["R14"]==last and reg["R11"]==gap
                    and reg["R10"]==last-gap,"different lookahead")
        if pos+gap<=last:
            count += 1
            visits.extend(range(len(OPS)))
        else:
            visits.extend((0,1,len(OPS)-1))
    require(count==len(rows)-lead,"wrong number of full hint groups")
    return dict(records=len(rows),hint_groups=count),visits


def trace(work,program,pc,case,reply,lead):
    def run(mode,size):
        return word_reads.run(work,program,case,reply,[
            "-one-insn-per-tb","-d",mode+",nochain,in_asm","-dfilter",f"{pc:#x}+{size}"])
    registers = run("cpu",1)
    if not registers.strip():
        return None
    stats,visits = compact(case,reply,lead,word_reads.addresses(registers,pc,OPS[0]))
    log = run("exec",sum(len(op)//2 for op in OPS[:-1])+1)
    require(hint_trace.executed("Kern",pc,log)==visits,"unexpected instructions at the guard")
    return stats


def images(prepared):
    data = {k:(prepared/k/"program").read_bytes() for k in LEADS}
    for k,image in data.items():
        require(digest(image)==lookahead.IMAGES[k],"different executable")
        require(image[MULTIPLY:MULTIPLY+4]==bytes.fromhex("4d6bdd")+bytes([LEADS[k]]),"different multiply")
        require(image[GUARD:].startswith(bytes.fromhex("".join(OPS))),"different loop")
    changes = [i for i,(a,b) in enumerate(zip(data["Prior"][:-4],data["Kern"][:-4],strict=True)) if a!=b]
    require(changes==[MULTIPLY+3],"difference outside the immediate and checksum")
    return data


def collect(prepared):
    data = images(prepared)
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"go").write_bytes(b"GG")
        pcs = {}
        for label,case,reply in cases():
            results = {}
            for k,lead in LEADS.items():
                program = prepared/k/"program"
                if k not in pcs:
                    log = word_reads.run(work,program,case,reply,["-d","in_asm"])
                    entry, = struct.unpack_from("<Q",data[k],24)
                    pcs[k] = int(re.search(r"^0x([0-9a-f]+):",log,re.M)[1],16)-entry+GUARD
                results[k] = trace(work,program,pcs[k],case,reply,lead)
            require((results["Prior"] is None)==(results["Kern"] is None),"different entry")
            rows[label] = results if results["Kern"] else None
    reached = {key.split("/")[1] for key,v in rows.items() if v}
    expected = {key for study in lookahead.STUDIES.values() for _,key in study.programs()}
    require(len(rows)==496 and sum(bool(v) for v in rows.values())==len(expected)==216
            and reached==expected,"timing set differs from compact loop coverage")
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
        require(rows==json.loads((DEST/"traces.json").read_bytes()),"different traces")
        print(len(rows),"cases traced, 216 enter both compact loops")
