"""Compare two fixed prefetch distances on identical ordered records."""
import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import digest, images, line_sweep, measure, offset_records, single_search
from . import stride_lines, switch_records, two_fields, window_comparisons as windows
from .generate import vector
from ..contract import require

WIDTHS = (151,437,701,989)
STARTS = (5,27,41)
DELTAS = (-16,0,16,64)
IMAGES = {
    "Kern":"fd10c49671bc589a35da0f497424cd4001e01df2e67cf4c03f36f9f13bad63fb",
    "Prior":"1a3bd41c7ceade139d7b38dd08bd38e5cb91b4310135071dcc1698c8815ff909",
    "GCC":"c5dd31f7bdc18bf52eac59a993759fdb4a5dbf27ade9cf3c62031889722bd552",
    "Clang":"fdaf5b41fc9bd92f702dc80827d8a4acd75fe314a7f2ca0b87701fd7de7e849f",
    "Rust":"6865447949adb8e667c705316bd789bc225d2e30cd671a1e48338fb393b5d054",
}


def early():
    cases = {}
    for width in offset_records.WIDTHS:
        for start in offset_records.STARTS:
            case,reply = offset_records.packet(width,"packed",start)
            cases["prepared",case.label] = case,reply
    for width in switch_records.WIDTHS:
        case,reply = switch_records.packet(width,"pair")
        cases["prepared",case.label] = case,reply
    require(len(cases)==24,"wrong number of existing prefixes")
    return cases


def neighbors(center):
    # Reserve space for the widest gap and the largest start. The
    # generator rounds down to complete groups of 192 records.
    cases = {}
    require(center in (1024,2048),"unexpected spacing")
    for width in WIDTHS:
        left,right,reply = stride_lines.records(width,max(STARTS),center+max(DELTAS)-48)
        for start in STARTS:
            for delta in DELTAS:
                step = center+delta
                name = f"{width}-step-{step}-{start}"
                case = vector(name,"byte_compare",stride_lines.layout(left,start,width,step),
                              stride_lines.layout(right,start,width,step),
                              offset=start,n=width,needle=step//16-1)
                cases["prepared",name] = case,reply
    require(len(cases)==48,"wrong number of spacing controls")
    return cases


@dataclass(frozen=True)
class Study:
    programs: Callable
    SEEDS: tuple[int,int]


STUDIES = {
    "stride":Study(stride_lines.programs,(56411563,86248289)),
    "early":Study(early,(90148057,81990301)),
    "sweep":Study(line_sweep.programs,(25912151,15675901)),
    "near":Study(lambda:neighbors(1024),(73040831,98565059)),
    "far":Study(lambda:neighbors(2048),(30343547,12346549)),
}


def provenance():
    modules = (images,measure,two_fields,single_search,windows,stride_lines,
               line_sweep,switch_records,offset_records)
    return dict(study=digest(Path(__file__).read_bytes()),
                modules={m.__name__:digest(Path(m.__file__).read_bytes()) for m in modules})


def run(folder,prior,name,cpu):
    study = STUDIES[name]
    inputs = study.programs()
    meta = dict(**provenance(),programs={},prior=digest(prior.read_bytes()),tools=images.tool_info(),
                libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                cases={k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()})
    root = folder/name
    if cpu is not None:
        root.mkdir(parents=True)
        if name!="stride":
            (root/"prepared").symlink_to(folder/"stride/prepared",target_is_directory=True)
    for tag in two_fields.NAMES:
        path = root/"prepared"/tag
        if cpu is not None and name=="stride":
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
