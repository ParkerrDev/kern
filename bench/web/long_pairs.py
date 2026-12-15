"""Compare the tail and the order of the two byte additions per accumulator."""
from build import SRC
from counter_memory import identity
import long_probes as first

HERE = first.HERE/"pairs"
NAMES = ("Prior","Rise","Bulk","Full","Pairs","PairsEnd","Compact","Copy")


def sources():
    return {**first.sources(),"long_pairs.py":identity((SRC/"long_pairs.py").read_bytes())}


def change(leaf,name):
    if name in first.NAMES:
        return first.change(leaf,name)
    head,full,_,_ = first.parts(leaf)
    bulk = full[full.index("local.get 6\n        i32.const 512"):]
    if name in ("Pairs","PairsEnd"):
        # Subtract the sum of the comparison masks from each accumulator.
        if bulk.count("i8x16.sub")!=8:
            raise ValueError("Unexpected byte counters")
        halves = bulk.split("i8x16.sub")
        bulk = halves[0]+"".join(halves[i]+"i8x16.add i8x16.sub"+halves[i+1] for i in range(1,9,2))
    elif name=="Compact":
        return head+bulk+" "+first.loop(16)+"local.get 8 "+first.suffix()+" i64.extend_i32_u)"
    elif name!="Full":
        raise ValueError(name)
    return head+bulk+" "+first.rise(name=="PairsEnd")+")"


def variants():
    _,controls = first.variants()
    files,specs = first.build(HERE,NAMES,change)
    for name in controls.keys() & specs.keys():
        if specs[name]!=controls[name]:
            raise ValueError("Changed control")
    return files,specs


if __name__=="__main__":
    first.main(HERE,variants,sources)
