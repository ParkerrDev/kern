"""Use disjoint portions of two in-bounds loads in a single comparison."""
from build import SRC
from counter_memory import identity
import scan_probes as p
import scan_tiny
import span_probes as spans
import span_stores as stores
import span_edges as edges

HERE = spans.HERE / "packed"
NAMES = ("Prior","Split","Pair","Quad","All","Short","Last","Copy")
MODES = {key:spans.MODES[key] for key in ("aligned","mixed","middle","tiny","wide")}


def pair(width):
    # Place the first word ABOVE the last word. Shift right past the
    # duplicate bytes of the latter, retaining exactly n comparison bits.
    load = {8:"v128.load64_zero",4:"v128.load32_zero",2:"v128.load16_splat"}[width]
    mask = f"i32.const {(1<<(2*width))-1} i32.and" if width < 8 else ""
    return f"""local.get 9 i32.wrap_i64 i32.const {width} i32.ge_u if
        local.get 4 i32.wrap_i64
        local.get 4 local.get 9 i64.add i32.wrap_i64 {load} offset={80-width} align=1
        v128.load{8*width}_lane offset=80 align=1 1
        local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask {mask}
        i32.const {2*width} local.get 9 i32.wrap_i64 i32.sub i32.shr_u
        i32.popcnt i64.extend_i32_u local.set 5 else """


def shape(name):
    if name in ("Prior","Copy","Split"):
        return edges.shape(name)
    code = edges.shape("Small" if name=="Short" else "Long" if name=="Last" else "Split")
    small = scan_tiny.partials()
    widths = {"Pair":(8,), "Quad":(8,4)}.get(name,(8,4,2))
    start = small.index(f"local.get 9 i32.wrap_i64 i32.const {widths[-1]//2} i32.and")
    replacement = "".join(pair(w) for w in widths)+small[start:]+" end"*len(widths)
    return code.replace(small,replacement)


def sources():
    return {**edges.sources(), "span_packed.py":identity((SRC / "span_packed.py").read_bytes())}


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
            code = batch if name in ("Prior","Copy") else batch.replace(stores.CHECK,"")
            files[name], specs[name], _ = p.slop(name,code.replace(pattern,shape(name)),leaf)
        if len({s["driver"]["sha256"] for s in specs.values()}) != len(NAMES)-1:
            raise ValueError("Duplicate experiment")
        return files, specs
    finally:
        p.HERE = saved


if __name__ == "__main__":
    spans.run(HERE,variants,MODES,sources)
