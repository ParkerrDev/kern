"""Route the smallest complete vector counts before the general dispatch."""
from build import SRC
from counter_memory import identity
import exit_probes as first

HERE = first.HERE/"bands"
NAMES = ("Prior","Single","Separate","Reverse","Band2","Band4","Band8","Copy")


def sources():
    return {**first.sources(),"exit_bands.py":identity((SRC/"exit_bands.py").read_bytes())}


def fixed(n):
    code = first.short.mask(0)
    for i in range(1,n):
        code += " "+first.short.mask(i*16)+" i32.add"
    return f"local.get 9 i64.const {16*n} i64.eq if (result i64) {code} i64.extend_i32_u else "


def band(groups):
    # The only free bits of n-16 are bits 4 through log2(groups)+3.
    # For this source the start and key masks prove the loads fit.
    mask = ~((groups-1)*16)
    code = [f"local.get 9 i64.const 16 i64.sub i64.const {mask} i64.and i64.eqz if (result i64)",
            "block (result i32)",first.short.mask(0)]
    for i in range(1,groups):
        code.extend((f"local.get 9 i64.const {16*i} i64.eq br_if 0",first.short.mask(i*16),"i32.add"))
    return " ".join([*code,"end i64.extend_i32_u else "])


def change(batch,name):
    if name in ("Prior","Copy"):
        return batch
    orders = {"Single":[1],"Separate":[1,2],"Reverse":[2,1]}
    if name in orders:
        dispatch = "".join(fixed(i) for i in orders[name])
        ends = "end "*len(orders[name])
    else:
        dispatch = band(int(name.removeprefix("Band")))
        ends = "end "
    marker = "local.get 9\n        i64.const 16\n        i64.sub"
    if batch.count(marker)!=1 or batch.count(first.short.STOP)!=1:
        raise ValueError("Unexpected count operands")
    return batch.replace(marker,dispatch+marker).replace(first.short.STOP,"end "+ends+first.short.STOP[3:])


def variants():
    return first.build(HERE,NAMES,change)


if __name__=="__main__":
    first.main(HERE,variants,sources)
