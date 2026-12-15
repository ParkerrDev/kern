"""Store WebKit's optimized loop with relative addresses and named pointers."""
from hashlib import sha256
import re

NAMES = ("Prior","Slop","C","Zig","C select","C groups")


def listing(path,meta):
    text = path.read_text().split("Generated OMGforOSREntry")[0]
    fn = meta["maps"]["batch"]["index"]
    if text.count("Generated OMG ")!=1 or f"Generated OMG functionIndexSpace:({fn})" not in text:
        raise ValueError("Wrong optimizing function")
    records = re.findall(r"\[err\] asm +(0x[0-9a-f]+): (.*)",text)
    if not records or records[0][1]!="push %rbp":
        raise ValueError("Incomplete optimized function")
    base = int(records[0][0],16)
    end = int(records[-1][0],16)
    lines,previous,pointers = [],-1,{}
    for addr,asm in records:
        relative = int(addr,16)-base
        if relative<=previous:
            raise ValueError("Discontinuous function")
        previous = relative
        target = re.fullmatch(r"(j\w+|call) (0x[0-9a-f]+)",asm)
        pointer = re.fullmatch(r"mov \$(0x[0-9a-f]{10,}), (%\w+)",asm)
        if target:
            pc = int(target[2],16)
            where = f"+{pc-base:x}" if base<=pc<=end else "external"
            asm = target[1]+" "+where
        elif pointer:
            idx = pointers.setdefault(pointer[1],len(pointers))
            asm = f"mov $pointer{idx}, {pointer[2]}"
        if re.search(r"0x[0-9a-f]{10,}",asm):
            raise ValueError("Unknown absolute operand "+asm)
        lines.append(f"{relative:x} {asm}")
    data = dict(sha256=meta["sha256"],index=fn,lines=lines,digest=digest(lines))
    check(data,meta)
    return data


def digest(lines):
    return sha256(("\n".join(lines)+"\n").encode()).hexdigest()


def check(data,meta):
    lines = data["lines"]
    if (data["digest"]!=digest(lines) or data["sha256"]!=meta["sha256"]
            or data["index"]!=meta["maps"]["batch"]["index"] or len(lines)<40
            or lines[0]!="0 push %rbp" or not any(line.endswith(" ret") for line in lines)):
        raise ValueError("Different WebKit code or module")


def capture(folder,modules):
    return {name:listing(folder/(name+".webkit.asm"),modules[name]) for name in NAMES}
