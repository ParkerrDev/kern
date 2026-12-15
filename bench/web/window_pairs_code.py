"""Rebuild all eight-row candidates and controls and collect optimized code."""
import argparse

import window_order_code as common
import window_sparse_code as previous
import window_pairs_runs as b
from window_dual import prev,old,BASE,run

PROBES = dict(dual=b.active.base,widths=b.widths,masked=b.active.masked,active=b.active,
              close=b.close,planned=b.planned,gated=b.gated)
WEBKIT = ("Prior",*b.PEERS,"Slop")
PROGRAMS = (*WEBKIT,*(n for p in PROBES.values() for n in p.NAMES[1:]))


def controls(word,compiler):
    previous.controls(word,compiler)
    folder = prev.HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    for name in prev.prev.PEERS:
        path = name+".wasm"
        (folder/path).write_bytes((prev.prev.HERE/word/path).read_bytes())
    fields = [flag for key in old.events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    run(compiler,"build",old.events.KERN,"--target","wasm32","--io","--batch","--opt","--simd",
        *fields,"-o",folder/"Slop.wasm")
    path = folder/"sparse.c"
    path.write_text(prev.source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
            "-O3",mode,path,"-o",folder/("C sparse."+ext))
    old.events.link(folder,"C sparse",(*old.events.METHODS,"batch"))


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
