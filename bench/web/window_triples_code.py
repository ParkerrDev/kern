"""Build all candidates and controls and collect machine code outside timing."""
import argparse

import window_order_code as common
import window_pairs_code as previous
import window_triples_runs as b
import window_triple as triple
from window_triples_runs import old,prev,BASE,run

PROBES = dict(triple=triple,consecutive=b.compact.run,shifted=b.compact.shifted,
              quads=b.quads,uniform=b.compact.uniform,ahead=b.ahead,compact=b.compact)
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
    path = folder/"pairs.c"
    path.write_text(prev.source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
            "-O3",mode,path,"-o",folder/("C pairs."+ext))
    old.events.link(folder,"C pairs",(*old.events.METHODS,"batch"))
    (b.HERE/word).mkdir(parents=True,exist_ok=True)
    (b.HERE/word/"Rust.wasm").write_bytes((common.span.HERE/word/"Rust loop.wasm").read_bytes())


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
