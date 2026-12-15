"""Measure the cost of dispatching to 15 inline vector counts."""
from build import SRC
from counter_memory import identity
import block_probes as first

HERE = first.HERE/"order"
NAMES = ("Prior","Fifteen","High","Low","First","Full","Outside","Copy")


def sources():
    return {**first.sources(),"block_order.py":identity((SRC/"block_order.py").read_bytes())}


def branch(test,yes,no):
    return f"{test} if (result i64) {yes} else {no} end "


def change(batch,name):
    if name in first.NAMES:
        return first.change(batch,name)
    head,rest = batch.split("local.get 9\n        i64.const 16\n        i64.sub",1)
    rest = rest[rest.index("local.get 9\n            i32.wrap_i64"):]
    tiny,rest = rest.split("else\n            i64.const 80",1)
    call = "i64.const 80"+rest.split("call 1",1)[0]+"call 1"
    tail = rest[rest.index(first.STOP)+3:]
    _,full = first.vectors("Fifteen")
    high = "local.get 9 i64.const 256 i64.ge_u"
    low = "local.get 9 i64.const 16 i64.lt_u"
    wide = "local.get 9 i64.const 16 i64.sub i64.const 240 i64.lt_u"
    if name=="High":
        code = branch(high,call,branch(low,tiny,full))
    elif name=="Low":
        code = branch(low,tiny,branch(high,call,full))
    elif name=="First":
        code = branch(wide,full,branch(low,tiny,call))
    elif name=="Full":
        code = branch(high.replace("ge_u","lt_u"),branch(low.replace("lt_u","ge_u"),full,tiny),call)
    elif name=="Outside":
        code = branch(wide.replace("lt_u","ge_u"),branch(high,call,tiny),full)
    else:
        raise ValueError(name)
    return head+code+tail


def variants():
    controls = first.variants()[1]
    files,specs = first.build(HERE,NAMES,change)
    for name in controls.keys() & specs.keys():
        if specs[name]!=controls[name]:
            raise ValueError("Changed control")
    return files,specs


if __name__=="__main__":
    first.main(HERE,variants,sources)
