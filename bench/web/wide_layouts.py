"""Replace input loads in disassembled Slop maps, preserving their arithmetic."""
import re
from point_build import shuffle
from wide_sources import ALL

LAYOUTS = ("Deferred","Columns","Interleave","Blocks","Unpack")


def gather(n,w,start):
    lanes = 16//w
    ops = ["local.get 1"]*lanes+[f"v128.load{8*w}_zero 1 offset={start*w}"]
    for i in range(1,lanes):
        ops += [f"v128.load{8*w}_lane 1 offset={(i*n+start)*w} {i}"]
    return ops+[f"local.set {3+start}"]


def block(n,w,start,unpack):
    lanes = 16//w
    base = 3+start
    steps = []
    for i in range(lanes):
        steps += ["local.get 1",f"v128.load 1 offset={(start+n*i)*w} align={w}",f"local.set {base+i}"]
    def pair(a,b,low,high):
        for indices in (low,high):
            steps.extend([f"local.get {base+a}",f"local.get {base+b}",shuffle(w,indices)])
        steps.extend([f"local.set {base+b}",f"local.set {base+a}"])
    if lanes==2:
        pair(0,1,[0,2],[1,3])
    elif unpack:
        for j in (0,2):
            pair(j,j+1,[0,4,1,5],[2,6,3,7])
        # Keep all four results on the stack until the last input is read.
        for a in (0,1):
            for mask in ([0,1,4,5],[2,3,6,7]):
                steps += [f"local.get {base+a}",f"local.get {base+a+2}",shuffle(w,mask)]
        steps.extend(f"local.set {base+i}" for i in (3,2,1,0))
    else:
        for j in (0,2):
            pair(j,j+1,[0,1,4,5],[2,3,6,7])
        for a in (0,1):
            for mask in ([0,2,4,6],[1,3,5,7]):
                steps += [f"local.get {base+a}",f"local.get {base+a+2}",shuffle(w,mask)]
        steps.extend(f"local.set {base+i}" for i in (3,2,1,0))
    return steps


def rewrite(wat,layout,keys=ALL):
    chunks = wat.split("\n  (func (;")
    for key,n in keys.items():
        index = int(re.search(r'\(export "map\.'+key+r'" \(func (\d+)\)\)',wat)[1])
        lines = chunks[index+1].splitlines()
        w = int(key[-2:])//8
        lanes = 16//w
        start = next(i for i,v in enumerate(lines) if v.strip().startswith("loop "))+1
        end = lines.index("        local.get 2",start)
        stop = lines.index("        v128.store 1",end)
        expr = [line.strip() for line in lines[end:stop]]
        if (sum("local.set" in v for v in lines[start:end])!=n or expr[-1]!="v128.bitselect"
                or expr.count(f"f{8*w}x{lanes}.mul")!=n):
            raise ValueError("Changed source loop")
        loads = {}
        for i in range(n):
            if layout=="Deferred" or i>=n-n%lanes:
                loads[3+i] = gather(n,w,i)
            elif i%lanes==0:
                loads[3+i] = block(n,w,i,layout in ("Interleave","Unpack"))
        if layout in ("Columns","Interleave"):
            ops = [v for step in loads.values() for v in step]+expr
        else:
            ops = []
            for op in expr:
                if op.startswith("local.get "):
                    ops.extend(loads.pop(int(op.split()[1]),[]))
                ops.append(op)
            if loads:
                raise ValueError("Expected all fields")
        lines[start:stop] = ["        "+op for op in ops]
        chunks[index+1] = "\n".join(lines)
    return "\n  (func (;".join(chunks)
