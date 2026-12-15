"""Compare narrowing checks and branch layouts in the complete Slop batch."""
import json

from build import SRC
from counter_memory import identity
import span_probes as spans
import scan_probes as p
import scan_tiny

HERE = spans.HERE / "stores"
NAMES = ("Prior","Limit","Shift","Wrap","Fits","Small","Reverse","Copy")
CHECK = """local.get 5
        i64.const 32
        i64.shl
        i64.const 32
        i64.shr_u
        local.get 5
        i64.ne
        if  ;; label = @3
          unreachable
        end"""


def sources():
    return {**spans.sources(), "span_stores.py":identity((SRC / "span_stores.py").read_bytes())}


def shape(name):
    code = scan_tiny.generate("Small")
    if name == "Small":
        # A tiny field need not test any of the three vector groups.
        start = code.index("block (result i64)") + len("block (result i64)")
        stop = code.index("local.get 9 i32.wrap_i64 i32.const 16 i32.lt_u if",start)
        groups = code[start:stop].replace("br_if 1","br_if 2")
        tiny, tail = code[stop:].split(" else local.get 9 i64.const 15",1)
        return code[:start]+" "+tiny+" else "+groups+"local.get 9 i64.const 15"+tail
    if name == "Reverse":
        guard, short = code.split("i64.lt_u if (result i64)",1)
        body, fallback = short.rsplit(" else ",1)
        return guard+"i64.ge_u if (result i64) "+fallback.removesuffix(" end")+" else "+body+" end"
    return code


def narrow(name):
    if name in ("Prior","Copy"):
        return CHECK
    if name in ("Fits","Small","Reverse"):
        # countbyte cannot exceed the declared capacity of 327,600 bytes.
        return ""
    test = {"Limit":"i64.const 4294967295 i64.gt_u",
            "Shift":"i64.const 32 i64.shr_u i64.eqz i32.eqz",
            "Wrap":"i32.wrap_i64 i64.extend_i32_u local.get 5 i64.ne"}[name]
    return f"local.get 5 {test} if unreachable end"


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    saved = p.HERE
    p.HERE = HERE
    try:
        batch, leaf = p.compile_slop(p.OLD,"parent")
        pattern = "local.get 9\n        local.get 10\n        call 1"
        if batch.count(pattern) != 1 or batch.count(CHECK) != 1:
            raise ValueError("Unexpected count or store")
        files, specs = {}, {}
        for name in NAMES:
            code = batch.replace(CHECK,narrow(name)).replace(pattern,shape(name))
            files[name], specs[name], _ = p.slop(name,code,leaf)
        if specs["Prior"] != specs["Copy"] or specs["Prior"] != json.loads(spans.ARCHIVE.read_text())["modules"]["Slop"]:
            raise ValueError("Changed control")
        return files, specs
    finally:
        p.HERE = saved


if __name__ == "__main__":
    spans.run(HERE,variants,spans.MODES,sources)
