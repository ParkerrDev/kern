"""Rebuild both widths, the diagnostic variants and the comparison programs."""
import argparse
import window_order_code as common
import window_resume_runs as b
from window_resume import prev,BASE,old,run
from window_resume_runs import blocks

stride = blocks.stride
follow = stride.follow
fold = follow.fold
PROBES = dict(retry=fold.base,fold=fold,follow=follow,stride=stride,blocks=blocks)
WEBKIT = ("Prior",*b.PEERS,"Slop")
VARIANTS = dict.fromkeys(n for study in PROBES.values() for n in study.NAMES[1:])
PROGRAMS = (*WEBKIT,*VARIANTS)


def controls(word,compiler):
    # The previous compiler's scalar output is still byte-identical to
    # the 261e0cf control. The older builder checks each original digest.
    common.controls(word,compiler)
    folder = prev.HERE/word
    folder.mkdir(parents=True,exist_ok=True)
    files = prev.o.modules(word)
    for name in prev.o.PEERS:
        (folder/(name+".wasm")).write_bytes(files[name]["wasm"])
    fields = [flag for key in old.events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    run(compiler,"build",old.events.KERN,"--target","wasm32","--io","--batch","--opt","--simd",
        *fields,"-o",folder/"Vector.wasm")
    path = folder/"lanes.c"
    path.write_text(prev.source(word))
    for mode,ext in (("-S","s"),("-c","o")):
        run("clang","--target=wasm32","-mbulk-memory","-msimd128","-ffreestanding",
            "-O3",mode,path,"-o",folder/("C lanes."+ext))
    old.events.link(folder,"C lanes",(*old.events.METHODS,"batch"))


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
