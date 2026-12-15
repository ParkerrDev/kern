"""Compare exact-vector tests with a later alignment threshold."""
from build import SRC
from counter_memory import identity
import exit_probes as first
import exit_bands as bands
import exit_align as align

HERE = first.HERE/"groups"
NAMES = ("Prior","Twice","Early","Outside","Inside","LowBits","Wrap","Copy")


def sources():
    return {**bands.sources(),**align.sources(),"exit_groups.py":identity((SRC/"exit_groups.py").read_bytes())}


def change(batch,name):
    if name in ("Prior","Copy"):
        return batch
    batch = align.change(batch,"Twice")
    if name=="Twice":
        return batch
    if name=="Early":
        return first.change(batch,"One")
    if name=="Outside":
        return bands.change(batch,"Band4")
    code = bands.band(4)
    if name in ("LowBits","Wrap"):
        # Here n >= 16. Keeping just bits 4 and 5 free now selects 16,32,48.
        code = code.replace("i64.const 16 i64.sub ","")
        code = code[:code.index("local.get 9 i64.const 48")]+"end i64.extend_i32_u else "
        if name=="Wrap":
            tests,end = code.split("end i64.extend_i32_u")
            tests = tests.replace("local.get 9 i64.","local.get 9 i32.wrap_i64 i32.").replace("i64.","i32.")
            code = tests+"end i64.extend_i32_u"+end
    head,rest = batch.split(first.short.START)
    return head+code+first.short.START+rest.replace(first.short.STOP,"end "+first.short.STOP)


def variants():
    return first.build(HERE,NAMES,change)


if __name__=="__main__":
    first.main(HERE,variants,sources)
