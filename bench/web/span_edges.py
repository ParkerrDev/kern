"""Test the ordering of tiny fields and overlapping loads within their bounds."""
import json

from build import SRC
from counter_memory import identity
import scan_probes as p
import scan_tiny
import span_probes as spans
import span_stores as stores

HERE = spans.HERE / "edges"
NAMES = ("Prior","Small","Long","Split","Eight","Both","Edge","Copy")


def ends(width):
    # The range has at least width and fewer than twice width bytes.
    # Mask both loads even when the key is zero.
    opcode = {8:"v128.load64_zero",4:"v128.load32_zero"}[width]
    count = f"""local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
                i32.const {(1<<width)-1} i32.and"""
    return f"""local.get 9 i32.wrap_i64 i32.const {width} i32.ge_u if
        local.get 4 i32.wrap_i64 {opcode} offset=80 align=1 {count} i32.popcnt
        local.get 4 local.get 9 i64.add i32.wrap_i64 {opcode} offset={80-width} align=1 {count}
        i32.const {2*width} local.get 9 i32.wrap_i64 i32.sub i32.shr_u i32.popcnt
        i32.add i64.extend_i32_u local.set 5 else """


def shape(name):
    if name in ("Prior","Copy","Small"):
        return stores.shape(name)
    code = stores.shape("Small")
    if name in ("Long","Split","Edge"):
        guard, short = code.split("i64.lt_u if (result i64)",1)
        body, fallback = short.rsplit(" else ",1)
        code = guard+"i64.ge_u if (result i64) "+fallback.removesuffix(" end")+" else "+body+" end"
    if name == "Split":
        code = code.replace("local.get 10 i64.const 255 i64.gt_u i32.or",
                            "if unreachable end local.get 10 i64.const 255 i64.gt_u")
    if name in ("Eight","Both","Edge"):
        widths = (8,) if name=="Eight" else (8,4)
        small = scan_tiny.partials()
        start = small.index(f"local.get 9 i32.wrap_i64 i32.const {widths[-1]//2} i32.and")
        replacement = "".join(ends(w) for w in widths)+small[start:]+" end"*len(widths)
        code = code.replace(small,replacement)
    return code


def sources():
    return {**stores.sources(), "span_edges.py":identity((SRC / "span_edges.py").read_bytes())}


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    saved = p.HERE
    p.HERE = HERE
    try:
        batch, leaf = p.compile_slop(p.OLD,"parent")
        pattern = "local.get 9\n        local.get 10\n        call 1"
        if batch.count(pattern) != 1 or batch.count(stores.CHECK) != 1:
            raise ValueError("Unexpected count or store")
        files, specs = {}, {}
        for name in NAMES:
            check = stores.narrow(name if name in ("Prior","Copy") else "Fits")
            code = batch.replace(stores.CHECK,check).replace(pattern,shape(name))
            files[name], specs[name], _ = p.slop(name,code,leaf)
        if specs["Prior"] != specs["Copy"] or specs["Prior"] != json.loads(spans.ARCHIVE.read_text())["modules"]["Slop"]:
            raise ValueError("Changed control")
        if len({s["driver"]["sha256"] for s in specs.values()}) != len(NAMES)-1:
            raise ValueError("Duplicate experiment")
        return files, specs
    finally:
        p.HERE = saved


if __name__ == "__main__":
    spans.run(HERE,variants,spans.MODES,sources)
