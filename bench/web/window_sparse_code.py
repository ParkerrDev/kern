"""Build the Slop control and C and Zig peers, and inspect the optimized batches."""
import argparse

import window_order_code as common
import window_sparse_runs as b
from window_retry import prev,old,BASE,run
from window_sparse_runs import nest

hit = nest.hit
PROBES = dict(retry=nest.base,hit=hit,nest=nest)
WEBKIT = ("Prior",*b.PEERS,"Slop")
PROGRAMS = (*WEBKIT,*(n for p in PROBES.values() for n in p.NAMES[1:]))


def controls(word,compiler):
    common.controls(word,compiler)
    folder = prev.HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    files = common.o.modules(word)
    for name in common.o.PEERS:
        (folder/(name+".wasm")).write_bytes(files[name]["wasm"])
    fields = [flag for key in old.events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    run(compiler,"build",old.events.KERN,"--target","wasm32","--io","--batch","--opt","--simd",
        *fields,"-o",folder/"Slop.wasm")
    for name,source in (("lanes",prev.prev.source),("resume",prev.source)):
        path = folder/(name+".c")
        path.write_text(source(word))
        for mode,ext in (("-S","s"),("-c","o")):
            run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
                "-O3",mode,path,"-o",folder/("C "+name+"."+ext))
        old.events.link(folder,"C "+name,(*old.events.METHODS,"batch"))


def webkit(builds):
    return common.webkit(builds,b,WEBKIT)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--previous",help="path to the compiler built at "+BASE)
    cli.add_argument("--webkit",action="store_true")
    args = cli.parse_args()
    for word in old.WIDTHS:
        if args.previous:
            controls(word,args.previous)
            for probe in PROBES.values():
                probe.build(word)
            b.build(word)
        common.listings(word,b,PROGRAMS,BASE)
        if args.webkit:
            for tag in b.LAYOUTS:
                for name in WEBKIT:
                    common.dump(word,tag,name,b)
