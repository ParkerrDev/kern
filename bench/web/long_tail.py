"""Compare exact group exits with a short loop over leftover vectors."""
from build import SRC
from counter_memory import identity
import long_pairs as pairs
from long_pairs import first

HERE = first.HERE/"tail"
NAMES = ("Prior","Compact","Guard","Short","Stop","Exact","Thin","Copy")


def sources():
    return {**pairs.sources(),"long_tail.py":identity((SRC/"long_tail.py").read_bytes())}


def change(leaf,name):
    if name in pairs.NAMES:
        return pairs.change(leaf,name)
    head,full,single,_ = first.parts(leaf)
    bulk = full[full.index("local.get 6\n        i32.const 512"):]
    if name in ("Short","Stop"):
        bulk = full+" else "+single+" end"
    elif name=="Exact":
        only = single.split("local.set 8",1)[0]
        bulk = "local.get 6 i32.const 128 i32.eq if "+only+" i64.extend_i32_u return end "+bulk
    elif name=="Thin":
        bulk += " local.get 6 i32.eqz if local.get 8 i64.extend_i32_u return end"
    elif name!="Guard":
        raise ValueError(name)
    last = "local.get 8 "+first.suffix()
    if name not in ("Short","Thin"):
        last = "block (result i32) local.get 8 local.get 6 i32.eqz br_if 0 "+first.suffix()+" end"
    return head+bulk+" "+first.loop(16)+last+" i64.extend_i32_u)"


def variants():
    _,controls = pairs.variants()
    files,specs = first.build(HERE,NAMES,change)
    for name in controls.keys() & specs.keys():
        if specs[name]!=controls[name]:
            raise ValueError("Changed control")
    return files,specs


if __name__=="__main__":
    first.main(HERE,variants,sources)
