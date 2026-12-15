"""Compare loop bounds and step sizes with the same packed reduction."""
from build import SRC
from counter_memory import identity
import reduce_probes as first

HERE = first.HERE/"steps"
NAMES = ("Prior","Product","Step64","Step32","Down","Range","Stop","Copy")
REDUCE = first.SUM+""" local.tee 13 i64x2.extract_lane 0 local.get 13 i64x2.extract_lane 1
    i64.add i64.const 0x0001000100010001 i64.mul i64.const 48 i64.shr_u
    i32.wrap_i64 local.get 8 i32.add local.set 8 """
ZERO = """v128.const i64x2 0 0 local.tee 9 local.tee 10 local.tee 11 local.set 12 """


def sources():
    return {**first.sources(),"reduce_steps.py":identity((SRC/"reduce_steps.py").read_bytes())}


def groups(step):
    per = max(step//4,16)
    code = []
    for offset in range(0,step,per):
        slot = 9+offset//per
        code.append(f"local.get {slot}")
        for i in range(offset,offset+per,16):
            code.append(f"local.get 5 v128.load offset={i} align=1 local.get 15 i8x16.eq i8x16.sub")
        code.append(f"local.set {slot}")
    return " ".join(code)+f" local.get 5 i32.const {step} i32.add local.set 5 "


def loop(name,step):
    # Round to complete steps and cap at 255 contributions per byte.
    limit = 4080//step*step
    count = (f"i32.const {limit} local.get 6 i32.const {-step} i32.and "
             f"local.get 6 i32.const {limit} i32.ge_u select local.set 7 ")
    end = f"local.get 6 i32.const {step} i32.ge_u br_if 0 end "
    sub = f"local.get 6 i32.const {step} i32.sub local.set 6 "
    if name in ("Step64","Step32","Down"):
        return ("loop "+ZERO+"local.get 5 local.set 14 "+count+"loop "+groups(step)+
                f"local.get 7 i32.const {step} i32.sub local.tee 7 br_if 0 end "
                "local.get 6 local.get 5 local.get 14 i32.sub i32.sub local.set 6 "
                +REDUCE+end)
    guard = "local.get 5 local.get 14 i32.lt_u "
    if name=="Range":
        again = f"local.get 6 i32.const {step} i32.ge_u "+guard+"i32.and br_if 0 "
    elif name=="Stop":
        again = f"local.get 6 i32.const {step} i32.lt_u br_if 1 "+guard+"br_if 0 "
    else:
        raise ValueError(name)
    return ("loop "+ZERO+f"local.get 5 i32.const {limit} i32.add local.set 14 "
            "block loop "+groups(step)+sub+again+"end end "+REDUCE+end)


def change(leaf,name):
    if name in first.NAMES:
        return first.change(leaf,name)
    head,_,_,_,tail = first.split(leaf)
    return head+loop(name,{"Step32":32,"Step64":64}.get(name,128))+tail


def variants():
    controls = first.variants()[1]
    files,specs = first.build(HERE,NAMES,change)
    for name in controls.keys() & specs.keys():
        if specs[name]!=controls[name]:
            raise ValueError("Changed control")
    return files,specs


if __name__=="__main__":
    first.main(HERE,variants,sources)
