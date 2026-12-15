"""Rerun the leading checked tails together with two simpler suffix exits."""
from build import SRC
from counter_memory import identity
import long_tail as tail
from long_tail import first,pairs

HERE = first.HERE/"exits"
NAMES = ("Prior","Rise","Compact","Guard","Thin","Direct","Return","Copy")


def sources():
    return {**tail.sources(),"long_exits.py":identity((SRC/"long_exits.py").read_bytes())}


def change(leaf,name):
    if name in tail.NAMES:
        return tail.change(leaf,name)
    if name in pairs.NAMES:
        return pairs.change(leaf,name)
    if name not in ("Direct","Return"):
        raise ValueError(name)
    # The loop exits with fewer than 16 bytes. No need to mask again.
    result = tail.change(leaf,"Guard").replace("local.get 6 i32.const 15 i32.and i32.sub i32.shr_u",
                                               "local.get 6 i32.sub i32.shr_u")
    if name=="Return":
        result = result.replace("block (result i32) local.get 8 local.get 6 i32.eqz br_if 0",
                                "local.get 6 i32.eqz if local.get 8 i64.extend_i32_u return end local.get 8")
        result = result.replace("i32.add end i64.extend_i32_u)","i32.add i64.extend_i32_u)")
    return result


def variants():
    controls = {**pairs.variants()[1],**tail.variants()[1]}
    files,specs = first.build(HERE,NAMES,change)
    for name in controls.keys() & specs.keys():
        if specs[name]!=controls[name]:
            raise ValueError("Changed control")
    return files,specs


if __name__=="__main__":
    first.main(HERE,variants,sources)
