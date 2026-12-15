"""Check when a partial prefix is worth an aligned bulk loop."""
import argparse
import os

from build import SRC
from counter_memory import identity
import exit_probes as first

HERE = first.HERE/"align"
LIMITS = {"Prior":512,"Low":384,"Later":640,"At768":768,"Kilo":1024,"Twice":2048,"Off":None,"Copy":512}
NAMES = tuple(LIMITS)
MODES = {"block":(0,128),"wide":(127,384),"prefix":(127,512),"later":(127,640),
         "at768":(127,768),"large":(127,1024),"twice":(127,2048),"double":(127,256)}


def sources():
    return {**first.sources(),"exit_align.py":identity((SRC/"exit_align.py").read_bytes())}


def change(batch,name):
    marker = "i32.const 512\n            i32.ge_u"
    if batch.count(marker)!=1:
        raise ValueError("Unexpected prefix")
    limit = LIMITS[name]
    if limit is not None:
        return batch.replace(marker,marker.replace("512",str(limit)))
    start = "local.get 17\n            "+marker
    stop = "loop  ;; label = @5"
    head,rest = batch.split(start)
    return head+rest[rest.index(stop):]


def variants():
    return first.build(HERE,NAMES,change)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files,specs = variants()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        first.p.study(args.cpu,HERE,files,specs,rounds=first.ROUNDS,modes=MODES,fingerprint=sources)
