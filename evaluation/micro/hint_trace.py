"""Check the guarded hints against x86-64 register and instruction traces."""
import argparse
from itertools import product
import json
import random
from pathlib import Path
import re
import struct
import tempfile

from . import digest, generate, measure, pair_replay, stride_lines, word_reads
from ..contract import require

ROOT = pair_replay.PREFIX_HINTS
GUARD = 0x2887
LEADS = {"Prior":16,"Kern":24}
CODE = {
    "Prior": ("4c39d3","770a","420f180c1f","420f180c1e","0f1007"),
    "Kern": ("4c39d3","7716","420f18041f","420f18041e","420f18441f17","420f18441e17","0f1007"),
}


def overlaps():
    # The windows on either side can overlap. Construct the entire input
    # before deriving any reply because edits may affect earlier windows.
    rng = random.Random(14973)
    for width,step,count,lanes in product((127,128,129,382,513,768,769,931,1024,1025),
                                          (16,32,80,112),(288,289,330,415),(16,24,64)):
        start = rng.randrange(128)
        size = start+width+step*(count-1)+rng.randrange(step)
        left = rng.randbytes(size)
        right = bytearray(left)
        for i in range(count):
            if 32<=i<=64 or (i>120 and rng.randrange(7)==2):
                continue
            lane = rng.randrange(min(step,lanes) if i<150 else width)
            pos = start+step*i+lane
            right[pos] ^= 255
            if lane+1<width:
                right[pos+1] = 0 if left[pos+1]<right[pos] else 255
        key = f"overlap-{width}-{step}-{count}-{lanes}"
        case = generate.vector(key,"byte_compare",left,bytes(right),offset=start,n=width,needle=step//16-1)
        reply = bytearray([0])
        for pos in range(start,len(left)-width+1,step):
            first = next((j for j in range(pos,pos+width) if left[j]!=right[j]),None)
            reply.append(1 if first is None else 2 if left[first]>right[first] else 0)
        require(len(reply)==count+1,"wrong overlap size")
        yield case,bytes(reply)


def check_overlaps(prepared):
    programs = json.loads((prepared.parent/"results.json").read_bytes())["inputs"]["programs"]
    paths = [prepared/name/"program" for name in ("Kern","Prior","Clang","GCC","Rust")]
    for path in paths:
        require(digest(path.read_bytes())==programs["prepared/"+path.parent.name]["image"],"changed program")
    rows = count = 0
    for case,reply in overlaps():
        for path in paths:
            measure.trial(path,case,reply,True)
        count += 1
        rows += len(reply)-1
    print(count,"overlapping cases",len(paths),"programs",rows,"answers apiece")


def inputs():
    yield from word_reads.inputs()
    yield from stride_lines.programs().values()


def inspect(name,vector,reply,registers=None):
    rows = list(word_reads.expected(vector,reply))
    require(len(rows)==len(reply)-33,"wrong number of records")
    visits = []
    hints = 0
    split = 0
    lead = LEADS[name]
    if registers is None:
        registers = [None]*len(rows)
    for index,((pos,step,last,_),reg) in enumerate(zip(rows,registers,strict=True),32):
        if reg is not None:
            left = reg["R15"]+16+pos
            require(reg["R15"]%4096==0 and reg["RBX"]==pos and reg["R12"]==index
                    and reg["RDI"]==left and reg["RSI"]==left+(1<<20),"wrong operand or cursor")
            require(reg["R13"]==step and reg["R14"]==last and reg["R11"]==lead*step
                    and reg["R10"]==last-reg["R11"],"wrong hint bound")
        dest = pos+lead*step
        if dest<=last:
            hints += 1
            split += (16+dest)%64+24>64
            visits.extend(range(len(CODE[name])))
        else:
            visits.extend((0,1,len(CODE[name])-1))
    require(hints+lead==len(rows),"wrong final guard")
    stats = dict(records=len(rows),future=hints,split_prefixes=split,
                 instructions=hints*(len(CODE[name])-3),skipped=len(rows)-hints)
    return stats,visits


def executed(name,pc,log):
    expected = {}
    for i,opcode in enumerate(CODE[name]):
        expected[pc] = i,opcode
        pc += len(opcode)//2
    translated = re.findall(r"^0x([0-9a-f]+): *\nOBJD-T: ([0-9a-f]+)$",log,re.M)
    require(len(translated)==log.count("OBJD-T:") and
            {(int(p,16),op) for p,op in translated}=={(p,op) for p,(_,op) in expected.items()},
            "wrong hint translation")
    trace = re.findall(r"^Trace \d+: .*?\[[0-9a-f]+/([0-9a-f]+)/",log,re.M)
    require(len(trace)==log.count("Trace ")>0,"invalid instruction log")
    return [expected[int(p,16)][0] for p in trace]


def trace(work,program,name,pc,vector,reply):
    def run(mode,size):
        return word_reads.run(work,program,vector,reply,[
            "-one-insn-per-tb","-d",mode+",nochain,in_asm","-dfilter",f"{pc:#x}+{size}"])
    regs = word_reads.addresses(run("cpu",1),pc,CODE[name][0])
    stats,expected = inspect(name,vector,reply,regs)
    size = sum(len(op)//2 for op in CODE[name][:-1])+1
    actual = executed(name,pc,run("exec",size))
    require(actual==expected,"wrong hint instruction order")
    return stats


def collect(prepared):
    images = json.loads((prepared.parent/"results.json").read_bytes())["inputs"]["programs"]
    checks = {name:images["prepared/"+name]["image"] for name in CODE}
    stats = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"go").write_bytes(b"GG")
        for name in CODE:
            program = prepared/name/"program"
            image = program.read_bytes()
            require(digest(image)==checks[name],"changed executable")
            require(image[GUARD:].startswith(bytes.fromhex("".join(CODE[name]))),"wrong loop")
            entry, = struct.unpack_from("<Q",image,24)
            pc = None
            for vector,reply in inputs():
                if pc is None:
                    log = word_reads.run(work,program,vector,reply,["-d","in_asm"])
                    pc = int(re.search(r"^0x([0-9a-f]+):",log,re.M)[1],16)-entry+GUARD
                stats.setdefault(vector.label,{})[name] = trace(work,program,name,pc,vector,reply)
    return dict(images=checks,rows=stats)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("prepared",type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--export",action="store_true")
    mode.add_argument("--overlap",action="store_true",help="check all five programs on overlapping windows")
    args = cli.parse_args()
    if args.overlap:
        check_overlaps(args.prepared.resolve())
        raise SystemExit(0)
    result = collect(args.prepared.resolve())
    if args.export:
        print(json.dumps(result,sort_keys=True,indent=2))
    else:
        require(result==json.loads((ROOT/"traces.json").read_bytes()),"changed hint traces")
        print(len(result["rows"]),"input pairs matched both hint traces")
