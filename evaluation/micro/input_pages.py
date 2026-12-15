"""Compare Slop input layouts on eight operations and earlier record comparisons."""
import argparse
from pathlib import Path
from struct import unpack

from . import ROOT, digest, generate, images, lookahead, measure, oracle
from . import single_search, two_fields, window_comparisons as windows
from ..contract import require

PATCH = ROOT/"history/input_pages.patch"
SIZES = (256,4096,65536,262144,1048576)
SEED = 50814031
IMAGES = lookahead.IMAGES | {
    "Kern":"cd52243344cf8984f827f48dc6308273f7d94464939157d0fd32606feb2edbbd",
    "Prior":lookahead.IMAGES["Kern"],
}
COMPILERS = {
    "Kern":"b2ec65553aa7847ac71d670aeb29c8b0ad3c025893f3054ebd1a1e17453eff85",
    "Prior":"ee3dc5d4fb7b0bb9aac06c2759c69755c5c3758c432d5124eae8d60f6cadc641",
}


def operations():
    cases = {}
    for op in generate.OPS:
        for size in SIZES:
            label = f"{op}-{size}"
            case = generate.primary(op,SEED,size,label)
            reply = oracle.answer(op,case.packet)
            require(reply[:1]==oracle.OK,"invalid operation fixture")
            if op=="byte_compare":
                # One window covers the entire operand. The window program
                # encodes each comparison as one unsigned byte.
                reply = oracle.OK+bytes([unpack("<q",reply[1:])[0]+1])
            cases["prepared",label] = case,reply
    return cases


def records():
    labels = {"981-stride-0","211-packed-29","701-step-1088-27","989-step-1088-27"}
    cases = {key:item for group in ("stride","early","near")
             for key,item in lookahead.STUDIES[group].programs().items()
             if key[1] in labels or "-step-1024-" in key[1]}
    require(len(cases)==16,"incomplete lookahead controls")
    return cases


STUDIES = {
    "records":lookahead.Study(records,(97151357,31691827)),
    "operations":lookahead.Study(operations,(44104351,57392083)),
}


def provenance():
    modules = (images,measure,two_fields,single_search,windows,lookahead,generate,oracle)
    return dict(study=digest(Path(__file__).read_bytes()),patch=digest(PATCH.read_bytes()),
                compilers=COMPILERS,
                modules={m.__name__:digest(Path(m.__file__).read_bytes()) for m in modules})


def run(folder,prior,name,cpu):
    study = STUDIES[name]
    inputs = study.programs()
    root = folder/name
    if cpu is not None:
        for tag,path in (("Kern",images.PROJECT/"slop-cross"),("Prior",prior)):
            require(digest(path.read_bytes())==COMPILERS[tag],"different "+tag+" compiler")
        root.mkdir(parents=True)
        if name!="records":
            (root/"prepared").symlink_to(folder/"records/prepared",target_is_directory=True)
    meta = dict(**provenance(),programs={},prior=digest(prior.read_bytes()),tools=images.tool_info(),
                libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                cases={k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()})
    for tag in two_fields.NAMES:
        path = root/"prepared"/tag
        if cpu is not None and name=="records":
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
