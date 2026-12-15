"""Generate checked Euclidean lengths at every Slop arity from five to 32."""
import re
from build import SRC,run
import point_sources as p

ALL = {f"len{n}f{w}":n for w in (32,64) for n in range(5,33)}
KEYS = {key:n for key,n in ALL.items() if n in (5,8,16,32)}


def library(folder,keys,compiler,name,simd=True):
    lines,flags = ["task {"],["--target","wasm32","--io","--batch"]
    if simd:
        flags.append("--simd")
    for key,n in keys.items():
        kind = "f"+key[-2:]
        fields = [f"x{i}" for i in range(n)]
        args = ", ".join(x+":"+kind for x in fields)
        formula = " + ".join(x+"*"+x for x in fields)
        lines.extend([f"    proc {key}({args}):{kind} {{","        return sqrt("+formula+");","    }"])
        flags.extend(["--export",key+":"+kind])
    lines.extend(["    proc main() { return 0; }","}"])
    path = folder/"wide.kn"
    path.write_text("\n".join(lines)+"\n")
    run(compiler,"build",path,*flags,"-o",folder/(name+".wasm"))


def vectors(ext,n,w,fields):
    # Read consecutive blocks across the rows. A final partial block
    # gathers one scalar from each row without padding the source.
    lanes = 128//w
    vec = f"f{w}x{lanes}"
    rows = []
    def emit(name,c,zig,ts):
        rows.append({"c":f"const v128_t {name} = {c};",
                     "zig":f"const {name}: V = {zig};",
                     "ts":f"const {name} = {ts}"}[ext])
    for start in range(0,n-n%lanes,lanes):
        names = {}
        for i in range(lanes):
            off = i*n+start
            name = names[i] = f"p{start}_{i}"
            emit(name,f"wasm_v128_load(items+{n}*i+{off})",
                 f"items[{n}*i+{off}..][0..{lanes}].*",f"v128.load(src, {off*w//8})")
        for out,l,r,indices in p.transpose(lanes,lanes):
            args = f"{names[l]}, {names[r]}, "
            mask = ", ".join(map(str,indices))
            zmask = ", ".join(str(i if i<lanes else ~(i-lanes)) for i in indices)
            name = fields[start+"xyzw".index(out)] if out in "xyzw" else out+str(start)
            names[out] = name
            emit(name,f"wasm_i{w}x{lanes}_shuffle({args}{mask})",
                 f"@shuffle(f{w}, {args}@as(@Vector({lanes}, i32), .{{ {zmask} }}))",
                 f"{vec}.shuffle({args}{mask})")
    for col in range(n-n%lanes,n):
        offsets = [i*n+col for i in range(lanes)]
        values = ", ".join(f"items[{n}*i+{j}]" for j in offsets)
        ts = f"{vec}.splat(load<f{w}>(src, {col*w//8}))"
        for i,off in enumerate(offsets[1:],1):
            ts = f"{vec}.replace_lane({ts}, {i}, load<f{w}>(src, {off*w//8}))"
        emit(fields[col],f"wasm_{vec}_make({values})",".{ "+values+" }",ts)
    if ext!="zig":
        op = ("wasm_"+vec+"_") if ext=="c" else vec+"."
        for i,x in enumerate(fields):
            product = f"{op}mul({x}, {x})"
            term = f"{op}add(sum{i-1}, {product})" if i else product
            emit(f"sum{i}",term,"",term)
        value = f"{op}sqrt(sum{n-1})"
        emit("value",value,"",value)
    return "\n        ".join(rows)


def generate(ext,key,n,vector):
    text = (SRC/f"vectors.{ext}.in").read_text().replace("batch@width@",key)
    w = int(key[-2:])
    lanes = 128//w
    sign = 1<<(w-1)
    mantissa = 23 if w==32 else 52
    infinity = sign-(1<<mantissa)
    tokens = dict(width=w,real="float" if w==32 else "double",suffix="f" if w==32 else "",
                  mask=hex(sign-1),inf=hex(infinity),nan=hex(infinity+(1<<(mantissa-1))),
                  lanes=lanes,vec=f"f{w}x{lanes}")
    fields = [f"x{i}" for i in range(n)]
    if ext=="rs":
        text = text.replace('pub extern "C" fn','pub fn').replace('count > items.len()', 'count > 2097152 || count > items.len()')
        text = text.replace("; 4_194_304","").replace(" / 2",f" / {n}").replace("<2>",f"<{n}>")
        text = text.replace("[x, y]","["+", ".join(fields)+"]").replace("x * x + y * y","x*x + y*y")
    else:
        if vector:
            start,stop = {"c":("const v128_t a","const v128_t nan"),
                          "ts":("const a =","v128.store(at"),
                          "zig":("const a: V","const bits: U")}[ext]
            text = text[:text.index(start)]+vectors(ext,n,w,fields)+"\n        "+text[text.index(stop):]
        else:
            text = p.re.sub(r"// SIMD.*?// Tail\n *","",text,flags=p.re.S)
        if ext=="c":
            row = ", ".join(f"{x} = items[{n}*i+{j}]" for j,x in enumerate(fields))
            text = text.replace("x = items[2*i], y = items[2*i+1]",row)
        elif ext=="ts":
            i,j = text.index("const x = load"),text.index("const value = sqrt")
            row = "\n    ".join(f"const {x} = load<f{w}>(src, {k*w//8})" for k,x in enumerate(fields))
            text = text[:i]+row+"\n    "+text[j:]
            text = text.replace("src += 32",f"src += {16*n}").replace("src += 2 *",f"src += {n} *")
        else:
            i,j = text.index("const x = items"),text.index("const value = @sqrt")
            row = "\n        ".join(f"const {x} = items[{n}*i+{k}];" for k,x in enumerate(fields))
            text = text[:i]+row+"\n        "+text[j:]
            text = text.replace("[4194304]","[]").replace("items: *[]","items: [*]").replace("items.len / 2","2097152")
    text = text.replace("x*x + y*y"," + ".join(x+"*"+x for x in fields))
    for token,value in tokens.items():
        text = text.replace("@"+token+"@",str(value))
    return text


def peers(folder):
    # Use exactly the point study toolchain, linker and optimization flags.
    keys,source = p.KEYS,p.generate
    try:
        p.KEYS,p.generate = KEYS,generate
        return p.peers(folder)
    finally:
        p.KEYS,p.generate = keys,source
