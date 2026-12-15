"""Time guarded hints on the earlier compact loops and new prefix distributions."""
import argparse
from pathlib import Path
import random

from . import ROOT, digest, images, input_pages, lookahead, measure
from . import single_search, two_fields, window_comparisons as windows
from .generate import vector
from ..contract import require

PATCH = ROOT/"history/split_hints.patch"
DEST = ROOT/"history/split_hints"
IMAGES = input_pages.IMAGES | {
    "Kern":"1974fc08b47762b4c4b95230e89ede32024ac0a31a2e31babad94399f00aab68",
    "Prior":input_pages.IMAGES["Kern"],
}
LAYOUTS = ((153,192),(283,320),(451,512),(937,1152))
STARTS = (24,25,32,33)


def packet(width,step,late):
    # A group of 192 balances both signs in every eligible byte.
    count = ((1<<20)-max(STARTS))//step//192*192
    rng = random.Random(8160563+width)
    left = bytearray(rng.randbytes(count*step))
    right = left.copy()
    reply = bytearray([0])
    positions = [(lane,sign) for lane in range(24) for sign in (0,2)
                 for _ in range(2*(3-late) if lane<16 else 4*late)]
    require(len(positions)==192,"wrong lane weights")
    for i,(lane,sign) in enumerate(rng.sample(positions*(count//192),count)):
        at = i*step+lane
        low,high = b"\x7f\xff",b"\x80\x00"
        left[at:at+2],right[at:at+2] = (low,high) if sign==0 else (high,low)
        reply.append(sign)
    return bytes(left),bytes(right),bytes(reply)


def fresh(layouts):
    cases = {}
    for width,step in layouts:
        for late in range(4):
            left,right,reply = packet(width,step,late)
            for start in STARTS:
                before,after = bytes(start),bytes(max(STARTS)-start)
                label = f"{width}-late{late}-{start}"
                case = vector(label,"byte_compare",before+left+after,before+right+after,
                              n=width,offset=start,needle=step//16-1)
                cases["prepared",label] = case,reply
    return cases


SEEDS = {
    "early":(70438039,61983317),
    "near":(30697277,12088309),
    "far":(14280143,96943663),
    "stride":(66890809,29834779),
    "sweep":(92815153,55361557),
    "short":(53985047,49209643),
    "long":(33572153,25732361),
}
PROGRAMS = {k:s.programs for k,s in lookahead.STUDIES.items()}
PROGRAMS.update(short=lambda:fresh(LAYOUTS[:2]),long=lambda:fresh(LAYOUTS[2:]))
STUDIES = {k:lookahead.Study(PROGRAMS[k],v) for k,v in SEEDS.items()}


def provenance():
    modules = (images,measure,two_fields,single_search,windows,lookahead,input_pages)
    return dict(study=digest(Path(__file__).read_bytes()),patch=digest(PATCH.read_bytes()),
                modules={m.__name__:digest(Path(m.__file__).read_bytes()) for m in modules})


def run(folder,prior,name,cpu):
    study = STUDIES[name]
    inputs = study.programs()
    meta = dict(**provenance(),programs={},prior=digest(prior.read_bytes()),tools=images.tool_info(),
                compiler=digest((images.PROJECT/"slop-cross").read_bytes()),
                libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                cases={k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()})
    root = folder/name
    if cpu is not None:
        root.mkdir(parents=True)
        if name!="early":
            (root/"prepared").symlink_to(folder/"early/prepared",target_is_directory=True)
    for tag in two_fields.NAMES:
        path = root/"prepared"/tag
        if cpu is not None and name=="early":
            windows.build(path,"prepared",tag,prior)
        src = path/images.SOURCES["Kern" if tag=="Prior" else tag].name
        require(src.read_text()==windows.source(tag,"prepared"),"source drift")
        if tag=="Rust":
            require(src.read_bytes()==(path/"src/bin/micro.rs").read_bytes(),"Rust source drift")
        image = digest((path/"program").read_bytes())
        require(image==IMAGES[tag],"different "+tag+" executable")
        meta["programs"]["prepared/"+tag] = dict(image=image,source=digest(src.read_bytes()))
    single_search.run(root,inputs,study.SEEDS,meta,cpu)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("study",choices=STUDIES)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    run(args.folder.resolve(),args.prior.resolve(),args.study,args.collect)
