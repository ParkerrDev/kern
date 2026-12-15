"""Measure checked long count helpers without changing the compiled caller."""
import argparse
import json
import os

from build import OUT, SRC, run
from counter_memory import identity
from records import assemble, body
import scan_probes as p

BASE = "1744eafc70a24c56dfbb68e1e908987e155e9684"
HERE = OUT / "long-count"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/placement/compiled/builds.json"
NAMES = ("Prior","Trim","Rise","End","Bulk","Loop","Four","Copy")
MODES = {"middle":(127,128),"wide":(127,384),"block":(0,128),"triple":(0,384),
         "double":(127,256),"prefix":(127,512)}
ROUNDS = 7


def sources():
    return {**p.sources(), "long_probes.py":identity((SRC/"long_probes.py").read_bytes())}


def parts(leaf):
    # Keep all original slice and key checks. The only call comes
    # from the arm where the unsigned length is at least 128.
    head,rest = leaf.split("local.set 15\n    local.get 6\n    i32.const 128\n    i32.ge_u\n    if",1)
    full,rest = rest.split("\n      else\n        local.get 8\n        local.get 5\n        v128.load align=1",1)
    full = full[full.index("local.get 6"):]
    single,rest = rest.split("\n      end\n    end\n    local.get 6\n    i32.const 64",1)
    single = "local.get 8 local.get 5 v128.load align=1"+single
    tail,rest = rest.split("local.get 3\n    i64.const 16\n    i64.ge_u",1)
    tail = "local.get 6 i32.const 64"+tail
    last = rest[rest.index("local.get 6"):].split("      return",1)[0]
    return head+"local.set 15 ",full,single,tail+last


def mask(offset):
    return f"local.get 5 v128.load offset={offset} align=1 local.get 15 i8x16.eq i8x16.bitmask"


def suffix():
    # The original field has at least 128 bytes. A zero remainder
    # shifts all 16 mask bits away without changing the answer.
    return """local.get 5 local.get 6 i32.add i32.const 16 i32.sub
        v128.load align=1 local.get 15 i8x16.eq i8x16.bitmask
        i32.const 16 local.get 6 i32.const 15 i32.and i32.sub i32.shr_u i32.popcnt i32.add"""


def rise(always):
    code = ["block (result i32) local.get 8"]
    for i in range(0,112,16):
        code.append(f"local.get 6 i32.const {i+16} i32.lt_u br_if 0 {mask(i)} i32.popcnt i32.add")
    code.append("end")
    if always:
        code.append(suffix())
    else:
        code = ["block (result i32)",*code,
                "local.get 6 i32.const 15 i32.and i32.eqz br_if 0",suffix(),"end"]
    return " ".join(code)+" i64.extend_i32_u"


def loop(step):
    add = " ".join(mask(i)+" i32.popcnt i32.add" for i in range(0,step,16))
    return f"""block loop local.get 6 i32.const {step} i32.lt_u br_if 1
        local.get 8 {add} local.set 8
        local.get 5 i32.const {step} i32.add local.set 5
        local.get 6 i32.const {step} i32.sub local.set 6 br 0 end end """


def change(leaf,name):
    if name in ("Prior","Copy"):
        return leaf
    head,full,single,tail = parts(leaf)
    common = full+" else "+single+" end "
    if name=="Trim":
        return head+common+tail+")"
    if name in ("Rise","End"):
        return head+common+rise(name=="End")+")"
    if name=="Bulk":
        return head+full[full.index("local.get 6\n        i32.const 512"):]+ " "+rise(True)+")"
    if name in ("Loop","Four"):
        return head+(full+" end " if name=="Loop" else "")+loop(64)+loop(16)+"local.get 8 "+suffix()+" i64.extend_i32_u)"
    raise ValueError(name)


def canonical(folder,name,leaf):
    path = folder/(name+".leaf.wasm")
    assemble(path,'(module (memory 69) '+leaf+')')
    return body(run("wasm2wat",path),0)


def build(folder,names,transform):
    folder.mkdir(parents=True,exist_ok=True)
    saved,p.HERE = p.HERE,folder
    try:
        batch,leaf = p.compile_slop(OLD,"baseline")
        files,specs = {},{}
        for name in names:
            code = canonical(folder,name,transform(leaf,name))
            files[name],specs[name],result = p.slop(name,batch,code)
            if batch!=result:
                raise ValueError("Changed caller")
        expected = json.loads(ARCHIVE.read_text())["modules"]["Slop"]
        if specs["Prior"]!=specs["Copy"] or specs["Prior"]!=expected:
            raise ValueError("Changed baseline")
        if len(set(files.values()))!=len(names)-1:
            raise ValueError("Duplicate probe")
        return files,specs
    finally:
        p.HERE = saved


def variants():
    return build(HERE,NAMES,change)


def main(folder,create,fingerprint):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files,specs = create()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=fingerprint)


if __name__=="__main__":
    main(HERE,variants,sources)
