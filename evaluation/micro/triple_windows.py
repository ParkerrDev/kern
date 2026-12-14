"""Measure range-checked byte comparisons in moving and overlapping windows."""
import argparse
from pathlib import Path

from . import digest, images, measure, single_search, two_fields, window_comparisons as windows
from ..contract import require

SEEDS = (61392741, 33061757)
CASES = windows.CASES + (
    (319,256,159,1024), (320,256,159,1024), (321,256,159,1024),
    (8192,256,127,1024), (8192,256,128,1024), (8192,256,242,1024),
    (8192,256,243,1024), (8192,256,244,1024),
    (8192,256,207,4), (8192,256,207,16), (8192,256,207,128), (8192,256,207,2048),
    (8192,1024,893,512), (65536,1024,950,512),
    (8192,512,-1,1024), (65536,512,-1,64))


def programs():
    pairs = (windows.payload(*case) for case in CASES)
    inputs = {("prepared",v.label):(v,reply) for v,reply in pairs}
    require(len(inputs)==len(CASES),"duplicate moving window")
    return inputs


def run(folder,prior,cpu):
    inputs = programs()
    meta = {"programs":{},"prior":digest(prior.read_bytes()),"tools":images.tool_info(),
            "libc":digest(Path("/usr/lib/libc.so.6").read_bytes()),
            "modules":{m.__name__:digest(Path(m.__file__).read_bytes())
                       for m in (images,measure,two_fields,single_search,windows)},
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
