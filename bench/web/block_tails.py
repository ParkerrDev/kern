"""Compare selector width, jump tables and overlap at the last vector."""
from build import SRC
from counter_memory import identity
import block_probes as first

HERE = first.HERE/"tails"
NAMES = ("Prior","Fifteen","Narrow","Always","Last","Jump","JumpLast","Copy")


def sources():
    return {**first.sources(),"block_tails.py":identity((SRC/"block_tails.py").read_bytes())}


def table(last):
    # Jump to the first full vector to count, then fall through
    # toward offset zero. For Last, reserve the final byte.
    index = "local.get 9 i32.wrap_i64 "+("i32.const 1 i32.sub " if last else "")
    targets = " ".join(str(i) for i in range(15,-1,-1))
    code = ["block (result i32) "*16,"i32.const 0",index,"i32.const 4 i32.shr_u br_table",targets]
    for offset in range(224,-1,-16):
        code.extend(("end",first.mask(offset),"i32.add"))
    return " ".join(code)+" end"


def change(batch,name):
    if name in first.NAMES:
        return first.change(batch,name)
    limit,code = first.vectors("Fifteen")
    full = "block (result i32) "
    suffix = first.suffix()
    if name=="Narrow":
        code = code.replace("local.get 9 i64.const","local.get 9 i32.wrap_i64 i32.const")
        code = code.replace("i64.lt_u","i32.lt_u")
    elif name=="Jump":
        code = full+table(False)+" "+suffix
    elif name in ("Always","Last","JumpLast"):
        final = suffix.split("br_if 0",1)[1].replace("i32.add end","i32.add")
        if name=="Always":
            # Drop all 16 lanes of an overlapping final vector on multiples.
            final = final.replace("i32.const 0 local.get 9 i32.wrap_i64 i32.sub i32.const 15 i32.and",
                                  "i32.const 16 local.get 9 i32.wrap_i64 i32.const 15 i32.and i32.sub")
            code = full+first.chain(0,240,16)+" end "+final
        elif name=="Last":
            body = first.chain(0,240,0).replace("i64.lt_u","i64.le_u")
            code = full+"i32.const 0 "+body+" end "+final
        else:
            code = table(True)+" "+final
    else:
        raise ValueError(name)
    return first.replace(batch,limit,code)


def variants():
    controls = first.variants()[1]
    files,specs = first.build(HERE,NAMES,change)
    for name in controls.keys() & specs.keys():
        if specs[name]!=controls[name]:
            raise ValueError("Changed control")
    return files,specs


if __name__=="__main__":
    first.main(HERE,variants,sources)
