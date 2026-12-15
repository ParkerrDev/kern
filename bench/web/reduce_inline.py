"""Inline the long helper at its only use, keeping all its range checks."""
import json
import re

from build import SRC
from counter_memory import identity
import reduce_probes as first
import scan_probes as p

HERE = first.HERE/"inline"
NAMES = ("Prior","Inline","InJoin","InWords","InBoth","InProduct","InDirect","Copy")
WRAPPER = """(func (export "batch") (param i32 i32 i32 i32)
    local.get 0 i64.extend_i32_u local.get 1 i64.extend_i32_u
    local.get 2 i64.extend_i32_u local.get 3 i64.extend_i32_u call 0 drop)"""


def sources():
    return {**first.sources(),"reduce_inline.py":identity((SRC/"reduce_inline.py").read_bytes())}


def expand(batch,leaf):
    marker = "(local i64 i64 i64 i64 i64 i64 i64)"
    if batch.count(marker)!=1 or batch.count("call 1")!=1:
        raise ValueError("Unexpected caller")
    _,locals_,body = leaf.split("\n",2)
    if not body.endswith(")") or "return" in body:
        raise ValueError("Unexpected helper exit")
    body = re.sub(r"local\.(get|set|tee) (\d+)",lambda m:f"local.{m[1]} {11+int(m[2])}",body[:-1])
    # Fresh parameters and zero accumulators on every visit, including after a long row.
    params = "local.set 15 local.set 14 local.set 13 local.set 12 local.set 11 "
    clear = "i32.const 0 local.set 19 v128.const i64x2 0 0 local.set 24 "
    batch = batch.replace(marker,marker+" (local i64 i64 i64 i64 i64) "+locals_)
    return batch.replace("call 1",params+clear+body)


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    saved,p.HERE = p.HERE,HERE
    try:
        batch,leaf = p.compile_slop(first.OLD,"baseline")
        files,specs = {},{}
        for name in NAMES:
            if name in ("Prior","Copy"):
                files[name],specs[name],_ = p.slop(name,batch,leaf)
                continue
            kind = "Prior" if name=="Inline" else name[2:]
            code = first.canonical(HERE,name,first.change(leaf,kind))
            files[name],specs[name],_ = p.driver(name,[expand(batch,code)],WRAPPER,0)
        expected = json.loads(first.ARCHIVE.read_text())["modules"]["Slop"]
        if specs["Prior"]!=specs["Copy"] or specs["Prior"]!=expected:
            raise ValueError("Changed baseline")
        if len(set(files.values()))!=len(NAMES)-1:
            raise ValueError("Duplicate probe")
        return files,specs
    finally:
        p.HERE = saved


if __name__=="__main__":
    first.main(HERE,variants,sources)
