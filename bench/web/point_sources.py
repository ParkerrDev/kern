"""Generate three- and four-coordinate peers from the SDK's two-coordinate study."""
import re
from build import SRC, run
from scan_build import compilers

KEYS = dict(xyz32=3,xyzw32=4,xyz64=3,xyzw64=4)
EXTS = ("c","rs","zig","ts")
PEERS = ("C","C++","C SIMD","Rust","Zig","AssemblyScript")


def transpose(n,lanes):
    # Use two-source permutations, each preserving a whole floating-point lane.
    if lanes==2:
        for col in range(n):
            yield "xyzw"[col],col//2,(col+n)//2,[col%2,2+(col+n)%2]
    elif n==3:
        yield "u",1,2,[2,3,5,6]
        yield "v",0,1,[1,2,4,5]
        yield "x",0,"u",[0,3,4,6]
        yield "y","v","u",[0,2,5,7]
        yield "z","v",2,[1,3,4,7]
    else:
        for j in range(2):
            yield "lo"+str(j),2*j,2*j+1,[0,1,4,5]
            yield "hi"+str(j),2*j,2*j+1,[2,3,6,7]
        for col in range(4):
            a = "hi" if col>1 else "lo"
            yield "xyzw"[col],a+"0",a+"1",[i+col%2 for i in (0,2,4,6)]


def split(ext,n,w,lanes):
    rows = []
    vec = f"f{w}x{lanes}"
    def name(k):
        return "p"+str(k) if type(k)==int else k
    for i in range(n):
        address = f"{n}*i+{i*lanes}"
        rows.append({"c":f"const v128_t p{i} = wasm_v128_load(items+{address});",
                     "zig":f"const p{i}: V = items[{address}..][0..{lanes}].*;",
                     "ts":f"const p{i} = v128.load(src, {i*16})"}[ext])
    for out,l,r,indices in transpose(n,lanes):
        args = ", ".join(map(str,[(~(i-lanes) if ext=="zig" and i>=lanes else i) for i in indices]))
        pair = name(l)+", "+name(r)
        rows.append({"c":f"const v128_t {out} = wasm_i{w}x{lanes}_shuffle({pair}, {args});",
                     "zig":f"const {out} = @shuffle(f{w}, {pair}, @as(@Vector({lanes}, i32), .{{ {args} }}));",
                     "ts":f"const {out} = {vec}.shuffle({pair}, {args})"}[ext])
    if ext!="zig":
        op = ("wasm_"+vec+"_") if ext=="c" else vec+"."
        terms = [f"{op}mul({x}, {x})" for x in "xyzw"[:n]]
        value = terms[0]
        for term in terms[1:]:
            value = f"{op}add({value}, {term})"
        rows.append(("const v128_t " if ext=="c" else "const ")+f"value = {op}sqrt({value})"+(";" if ext=="c" else ""))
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
    fields = "xyzw"[:n]
    if ext=="rs":
        text = text.replace('pub extern "C" fn','pub fn').replace('count > items.len()', 'count > 2097152 || count > items.len()')
        text = text.replace("; 4_194_304","").replace(" / 2",f" / {n}").replace("<2>",f"<{n}>")
        text = text.replace("[x, y]","["+", ".join(fields)+"]").replace("x * x + y * y","x*x + y*y")
    else:
        if vector:
            start,stop = {"c":("const v128_t a","const v128_t nan"),
                          "ts":("const a =","v128.store(at"),
                          "zig":("const a: V","const bits: U")}[ext]
            text = text[:text.index(start)]+split(ext,n,w,lanes)+"\n        "+text[text.index(stop):]
        else:
            text = re.sub(r"// SIMD.*?// Tail\n *","",text,flags=re.S)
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
    versions = compilers()
    for ext,vector in (("c",False),("c",True),("zig",True),("ts",True),("rs",False)):
        path = folder/(("explicit" if vector else "points")+"."+ext)
        header = {"c":"#include <wasm_simd128.h>\n" if vector else "",
                  "rs":"#![forbid(unsafe_code)]\n"}.get(ext,"")
        path.write_text(header+"\n".join(generate(ext,k,n,vector) for k,n in KEYS.items()))
    for name,compiler,lang in (("C","clang","c"),("C++","clang++","c++"),("C SIMD","clang","c")):
        file = folder/("explicit.c" if name=="C SIMD" else "points.c")
        for mode,ext in (("-S","s"),("-c","o")):
            run(compiler,"-x",lang,"--target=wasm32","-ffreestanding","-msimd128","-ffp-contract=off",
                "-O3",mode,file,"-o",folder/(name+"."+ext))
    run("zig","build-obj",folder/"explicit.zig","-target","wasm32-freestanding","-mcpu=baseline+simd128",
        "-O","ReleaseFast","-fllvm",f"-femit-bin={folder}/Zig.o",f"-femit-asm={folder}/Zig.s")
    run("asc",folder/"explicit.ts","--optimize","--enable","simd","--runtime","stub",
        "--noAssert","-o",folder/"AssemblyScript.wasm")
    run("rustc","--edition=2024","--crate-type=lib","--emit=obj,asm","--target=wasm32-unknown-unknown",
        "-Copt-level=3","-Ctarget-feature=+simd128","-Ccodegen-units=1","-Cpanic=abort",
        "-Clink-dead-code","-Csymbol-mangling-version=v0","-Funsafe_code","-Dwarnings",
        "--crate-name=points",folder/"points.rs","--out-dir",folder)
    symbols = run("llvm-nm","--defined-only","--extern-only",folder/"points.o")
    rust = {}
    for key in KEYS:
        rust[key], = re.findall(r" T (_RNvC\w+_6points"+str(len(key))+key+r"(?:B\w+)?)$",symbols,re.M)
    for name in PEERS[:-1]:
        obj = folder/("points.o" if name=="Rust" else name+".o")
        exports = rust.values() if name=="Rust" else KEYS
        run("wasm-ld","--no-entry","--strip-all",*("--export="+k for k in exports),obj,"-o",folder/(name+".wasm"))
    return versions,rust
