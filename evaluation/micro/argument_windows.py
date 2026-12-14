"""Recheck the existing window cases and exercise every right alignment."""
import argparse
from pathlib import Path

from . import digest, images, measure, single_search, triple_windows, two_fields
from . import window_comparisons as windows
from ..contract import require

SEEDS = (32764183, 90714517)
EXTRA = (8192,256,244,2048)


def programs():
    inputs = triple_windows.programs()
    for start in range(16):
        v,reply = windows.payload(*EXTRA,start=start)
        inputs["prepared",f"{v.label}-offset{start}"] = (v,reply)
    require(len(inputs)==len(triple_windows.CASES)+16,"duplicate window")
    return inputs


def run(folder,prior,cpu):
    inputs = programs()
    modules = (images,measure,two_fields,single_search,windows,triple_windows)
    meta = {"programs":{},"prior":digest(prior.read_bytes()),"tools":images.tool_info(),
            "libc":digest(Path("/usr/lib/libc.so.6").read_bytes()),
            "modules":{m.__name__:digest(Path(m.__file__).read_bytes()) for m in modules},
            "study":digest(Path(__file__).read_bytes()),
            "cases":{k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()}}
    for name in two_fields.NAMES:
        path = folder/"prepared"/name
        if cpu is not None:
            windows.build(path,"prepared",name,prior)
        src = path/images.SOURCES["Kern" if name=="Prior" else name].name
        require(src.read_text()==windows.source(name,"prepared"),"source drift")
        if name=="Rust":
            require(src.read_bytes()==(path/"src/bin/micro.rs").read_bytes(),"Rust source drift")
        meta["programs"]["prepared/"+name] = dict(image=digest((path/"program").read_bytes()),
                                                   source=digest(src.read_bytes()))
    single_search.run(folder,inputs,SEEDS,meta,cpu)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    run(args.folder.resolve(),args.prior.resolve(),args.collect)
