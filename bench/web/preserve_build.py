"""Compare repeated calls on separate output across all six wide float peers."""
import argparse
import json
import platform

from build import SRC,run
from counter_memory import identity
import point_sources as point
import refill_runs as cost
from refill_runs import replace
import wide_build as wide
import wide_sources

FOLDER = cost.ROOT/"compiled"
COPIES = {"Copy":"Slop","AS copy":"AssemblyScript","C copy":"C SIMD","Full copy":"Full","Prefix copy":"Prefix"}
NAMES = ("Slop",*wide.PEERS,"Full","Prefix",*COPIES)
TAGS = ("separate","repeat")


def generate(ext,key,n,vector):
    # Start with the same scalar loops, permutations and tails. Move only
    # the destination, extending the slice check in Rust to include it.
    code = wide_sources.generate(ext,key,n,vector)
    if ext=="rs":
        code = replace(code,f"count > items.len() / {n}",f"count > items.len() / {n+1}")
        code = replace(code,"    for i in 0..count {",f"""    let Some(start) = count.checked_mul({n}) else {{ return -1 }};
    let Some((items, outputs)) = items.split_at_mut_checked(start) else {{ return -1 }};
    for i in 0..count {{""")
        return replace(code,"items.get_mut(i)","outputs.get_mut(i)")
    if ext=="ts":
        return replace(code,"  let src = at",f"  let src = at\n  at += count * {n*int(key[-2:])//8}")
    if ext=="zig":
        code = replace(code,"    var i: usize",f"    const out = items + count * {n};\n    var i: usize")
        code = replace(code,"items[i..]","out[i..]")
        return replace(code,"items[i] =","out[i] =")
    kind = "float" if key.endswith("32") else "double"
    code = replace(code,"    unsigned i = 0;",f"    {kind} *out = items + count * {n};\n    unsigned i = 0;")
    if vector:
        code = replace(code,"wasm_v128_store(items + i,","wasm_v128_store(out + i,")
    return replace(code,"__builtin_memcpy(items+i,","__builtin_memcpy(out+i,")


def driver():
    code = replace(wide.driver(),"256*rows","264*rows")
    code = replace(code,"    const calls = {}, samples = {}", """    const bytes = rows * Type.BYTES_PER_ELEMENT
    const normal = new Uint8Array(source.length+bytes).fill(0xa5)
    normal.set(answer)
    const preserved = new Uint8Array(normal.length).fill(0xa5)
    preserved.set(source)
    preserved.set(answer.subarray(0,bytes),source.length-16)
    const calls = {}, samples = {}""")
    code = replace(code,"api.memory.buffer,base,source.length","api.memory.buffer,base,normal.length")
    code = replace(code,"fn(base,size,rows)","fn(base,size+rows,rows)")
    code = replace(code,"const wanted = name==='Reset'?source:answer","""dst.fill(0xa5)
      dst.set(source)
      const refill = name.startsWith('Full') ? source :
        name.startsWith('Prefix') ? source.subarray(0,bytes) : null
      const wanted = refill ? normal : preserved""")
    code = replace(code,"          dst.set(source)","          if (refill) dst.set(refill)")
    return replace(code,"checkedBytes:source.length","checkedBytes:normal.length")


def sources():
    path = SRC/"preserve_build.py"
    return {**cost.repeat.sources(),str(path):identity(path.read_bytes()),
            "timed":identity(driver().encode()),"refill_runs.py":identity((SRC/"refill_runs.py").read_bytes())}


def build():
    FOLDER.mkdir(parents=True,exist_ok=True)
    old = cost.load_files()
    path = FOLDER/"wide.kn"
    path.write_bytes((wide.HERE/"compiled/wide.kn").read_bytes())
    prior = json.loads((cost.ARCHIVE/"compiled-builds.json").read_text())
    if identity(path.read_bytes())!=prior["generated"][path.name]:
        raise ValueError("Rebuild the original wide input")
    flags = [arg for k in wide.KEYS for arg in ("--export",k+":f"+k[-2:])]
    run("./slop","build",path,"--target","wasm32","--io","--batch","--preserve-input",
        "--simd",*flags,"-o",FOLDER/"Slop.wasm")
    keys,source = point.KEYS,point.generate
    try:
        point.KEYS,point.generate = wide.KEYS,generate
        versions,rust = point.peers(FOLDER)
    finally:
        point.KEYS,point.generate = keys,source
    modules,code,files = {},{},{}
    for name in NAMES:
        origin = COPIES.get(name,name)
        path = FOLDER/(name+".wasm")
        if origin in ("Full","Prefix"):
            path.write_bytes(old["Slop"]["wasm"])
            exports = old["Slop"]["exports"]
        else:
            if origin!=name:
                path.write_bytes(files[origin]["wasm"])
            exports = rust if origin=="Rust" else {k:k if origin in wide.PEERS else "map-out."+k for k in wide.KEYS}
        peer = origin in wide.PEERS
        files[name] = dict(wasm=path.read_bytes(),exports=exports,base=131072 if peer else 0)
        modules[name] = wide.inspect(path,exports,code,int(not peer))
        print(name,modules[name]["bytes"],modules[name]["sha256"][:12])
    generated = {p.name:identity(p.read_bytes()) for p in sorted(FOLDER.iterdir())
                 if p.suffix in (".kn",".c",".ts",".rs",".zig")}
    meta = dict(machine=platform.machine(),versions=versions,sources=sources(),generated=generated,modules=modules)
    (FOLDER/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (FOLDER/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


def check(files):
    script = FOLDER/"check.js"
    script.write_text(driver())
    programs = {k:dict(v,wasm=wide.r.encoded(v["wasm"])) for k,v in files.items()}
    rows = cost.ROWS
    payload = dict(files=programs,rows=rows,passes=2,arity=wide.KEYS,orders=wide.r.orders(list(files),0),reverse=False)
    result = wide.r.measure("node",payload,script.resolve())
    original = json.loads((cost.ARCHIVE/"first.json").read_bytes())["engines"]["forward"]["node"]["results"]
    for key,n in wide.KEYS.items():
        total = ((n+1)*rows*(int(key[-2:])//8)+16)*len(files)*(len(files)+2)
        item = result["results"][key]
        if item["checkedBytes"]!=total or item["hash"]!=original[key]["hash"]:
            raise ValueError("Incorrect result for "+key)
    print("All eight direct maps, inputs, tails and guards matched")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--trial",choices=TAGS)
    args = cli.parse_args()
    files = build()
    check(files)
    if args.trial:
        if args.cpu is None:
            cli.error("choose an available CPU")
        folder = cost.ROOT/args.trial
        folder.mkdir()
        wide.r.harness = driver
        wide.r.ROWS,wide.r.PASSES = cost.ROWS,cost.repeat.PASSES
        wide.r.study(folder,args.cpu,cost.repeat.KEYS,files,sources())


if __name__=="__main__":
    main()
