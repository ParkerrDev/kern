"""Compare byte-weight kernels without changing the published compiler."""
import argparse
import json
import platform

from build import OUT, SRC, run
import byte_build as b
from counter_memory import identity
import pair_runs as r
from scan_build import compilers
import shuffle_segments as s

BASE = "098ef52150c5edb3ebaea90f3a92ce05223faeff"
HERE = OUT/"byte-weights"
COMPILED = HERE/"probes"
PREVIOUS = SRC/"history/byte-shuffles"
KEYS = {"intensity":3}
TYPES = ("Masks","Masks all","Align","Overlap","Stream","Widen","Multiply",
         "Even odd","Or widen","Or multiply","Gather widen")
COPIES = {"Copy":"Slop","C copy":"C SIMD"}
NAMES = ("Slop",*TYPES,"C SIMD",*COPIES,"Reset")
PASSES = 128


def sources():
    return {**s.sources(),"weight_probes.py":identity((SRC/"weight_probes.py").read_bytes())}


def order(lanes):
    return "i8x16.shuffle "+" ".join(map(str,lanes))


def mask(lanes):
    return "v128.const i8x16 "+" ".join(map(str,lanes))


def dots(name):
    # Interleave each pair with zero bytes, then multiply by signed
    # halfwords. The 4-row version retains the original bias lane.
    init = [mask([0,128,1,128,3,128,4,128,6,128,7,128,9,128,10,128]),"local.set 7"]
    four = name.startswith("Masks")
    indices = [2,128,12 if four else 128,128]
    init += [mask([v+i if j==0 else v for i in range(0,12,3)
                   for j,v in enumerate(indices)]),"local.set 8"]
    if four:
        init += ["i32.const 1","i32x4.splat","local.set 4"]
        if name=="Masks all":
            init += [mask([0,4,8,12]+[0]*12),"local.set 9"]
    else:
        init += ["i32.const 128","i32x4.splat","local.set 9"]
    for i,n in enumerate((9830477,8388637 if four else 29)):
        init += [f"i32.const {n}","i32x4.splat",f"local.set {10+i}"]
    body = ["local.get 2"]
    if name=="Align":
        for i in range(3):
            body += ["local.get 1",f"v128.load offset={16*i} align=1",f"local.set {3+i}"]
    for i in range(1 if four else 4):
        start = 12*i
        if name=="Align":
            slot,offset = 3+start//16,start%16
            body.append(f"local.get {slot}")
            if offset:
                body += [f"local.get {min(slot+1,5)}",order(range(offset,offset+16))]
        elif four or (i==3 and name=="Stream"):
            body += ["local.get 1","local.get 1","local.get 4" if four else "local.get 9",
                     f"v128.load64_lane offset={start} align=1 0",
                     f"v128.load32_lane offset={start+8} align=1 2"]
        else:
            body += ["local.get 1",f"v128.load offset={min(start,32)} align=1"]
            if i==3:
                body += ["local.tee 6","local.get 6",order(range(4,20))]
        body += ["local.tee 6","local.get 7","i8x16.swizzle","local.get 10","i32x4.dot_i16x8_s",
                 "local.get 6","local.get 8","i8x16.swizzle","local.get 11","i32x4.dot_i16x8_s","i32x4.add"]
        if not four:
            body += ["local.get 9","i32x4.add"]
            if i%2:
                body += ["i16x8.narrow_i32x4_u","i32.const 8","i16x8.shr_u"]
    if four:
        body += ["i32.const 8","i32x4.shr_u"]
        body += (["local.get 9","i8x16.swizzle"] if name=="Masks all"
                 else ["local.tee 3","local.get 3",order([0,4,8,12]+[0]*12)])
        body += ["v128.store32_lane align=1 0"]
    else:
        body += ["i8x16.narrow_i16x8_u","v128.store align=1"]
    return init,body,4 if four else 16


def halves(name):
    layout = ("Or swizzle" if name.startswith("Or") else
              "Gather pre" if name.startswith("Gather") else "Segments swizzle")
    init,columns,_ = s.layout(layout,13)
    body = ["local.get 2"]
    for i in range(3):
        body += ["local.get 1",f"v128.load offset={16*i} align=1",f"local.set {3+i}"]
    body += columns+["local.set 5","local.set 4","local.set 3"]
    for i,n in enumerate((77,150,29,128)):
        kind = "i8x16" if i<3 and name.endswith("ultiply") else "i16x8"
        init += [f"i32.const {n}",kind+".splat",f"local.set {7+i}"]
    if name=="Even odd":
        init += ["i32.const 255","i16x8.splat","local.set 11"]
    for index,part in enumerate(("low","high")):
        for i in range(3):
            body += [f"local.get {3+i}"]
            if name.endswith("ultiply"):
                body += [f"local.get {7+i}",f"i16x8.extmul_{part}_i8x16_u"]
            else:
                if name=="Even odd":
                    body += ["i32.const 8","i16x8.shr_u"] if index else ["local.get 11","v128.and"]
                else:
                    body += [f"i16x8.extend_{part}_i8x16_u"]
                body += [f"local.get {7+i}","i16x8.mul"]
            if i==1:
                body.append("i16x8.add")
        body += ["local.get 10","i16x8.add","i16x8.add"]
        if index and name=="Even odd":
            body += ["local.get 11","v128.andnot","v128.or"]
        else:
            body += ["i32.const 8","i16x8.shr_u"]
    if name!="Even odd":
        body.append("i8x16.narrow_i16x8_u")
    return init,body+["v128.store align=1"],16


def rewrite(wat,name):
    init,body,lanes = dots(name) if name in TYPES[:5] else halves(name)
    start,end = wat.split("  (func (;19;)")
    prefix,rest = end.split("    i32.const 1\n    i32x4.splat\n    local.set 4\n",1)
    if prefix.count("v128")<20 or rest.count("i32x4.dot_i16x8_s")!=2:
        raise ValueError("Changed source map")
    _,suffix = rest.split("        v128.store32_lane align=1 0\n",1)
    step,tail = suffix.split("        br 0 (;@2;)",1)
    step = step.replace("i32.const 12\n",f"i32.const {lanes*3}\n").replace("i32.const 4\n",f"i32.const {lanes}\n")
    return (start+"  (func (;19;)"+prefix+"".join("    "+v+"\n" for v in init)+
            "    block\n      loop\n"+"".join("        "+v+"\n" for v in
             ["local.get 0",f"i32.const {lanes}","i32.lt_u","br_if 1",*body])+step+"        br 0"+tail)


def original(folder):
    flags = ["--target","wasm32","--batch","--no-solver","--simd"]
    for key in b.KEYS:
        flags.extend(["--export",key+":u8"])
    path = folder/"Slop.wasm"
    run(HERE/BASE[:7],"build",b.fb.SLOP,*flags,"-o",path)
    return path


def build():
    COMPILED.mkdir(parents=True,exist_ok=True)
    old = json.loads((PREVIOUS/"compiled-builds.json").read_text())["modules"]
    b.fb.HERE,b.fb.SRC,b.fb.ARITY = COMPILED,b.SOURCE,b.KEYS
    b.fb.build_peers()
    wat = run("wasm2wat",original(COMPILED))
    for name in TYPES:
        path = COMPILED/(name+".wat")
        path.write_text(rewrite(wat,name))
        run("wat2wasm",path,"-o",path.with_suffix(".wasm"))
    modules,files,code = {},{},{}
    for name in NAMES:
        origin = COPIES.get(name,"Slop" if name=="Reset" else name)
        path = COMPILED/(name+".wasm")
        if name!=origin:
            path.write_bytes(files[origin]["wasm"])
        exports = {"intensity":"intensity" if origin=="C SIMD" else "map.intensity"}
        files[name] = dict(wasm=path.read_bytes(),exports=exports,base=131072 if origin=="C SIMD" else 0)
        m = b.fb.inspect(name,exports,code)
        if origin not in TYPES:
            before = old[origin]
            if m!={**before,"maps":{k:before["maps"][k] for k in KEYS}}:
                raise ValueError("Changed control")
        modules[name] = m
        print(name,m["bytes"],m["maps"]["intensity"]["instructions"])
    meta = dict(baseline=BASE,versions=compilers(),machine=platform.machine(),sources=sources(),modules=modules)
    (COMPILED/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (COMPILED/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


def launch(folder,cpu,files,passes,fingerprint):
    folder.mkdir()
    r.harness = lambda: (b.SOURCE/"driver.js").read_text()
    r.PASSES = passes
    r.study(folder,cpu,KEYS,files,fingerprint)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",help="new session below build/web-bench/byte-weights")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = build()
    if args.trial:
        launch(HERE/args.trial,args.cpu,files,PASSES,sources())
