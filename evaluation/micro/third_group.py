"""Measure the same record parsers with different hits in successive fields."""
import argparse
import gzip
import json
import lzma
from pathlib import Path
import shutil
import sys

from . import ROOT, digest, images, mask_replay, private_replay, scan_checks
from . import scan_records as records, single_search
from ..contract import require

PUBLISHED = ROOT/"history/third_group"
SEEDS = (71539301, 26531777)
# Width, start offset, key, first hit in each field. Width indicates absence.
EDGE = (131, 144, 159, 176)
CASES = {
    "before": (256, 0, 0, (*EDGE, 127)),
    "first": (256, 0, 0, (*EDGE, 128)),
    "last": (256, 0, 0, (*EDGE, 191)),
    "after": (256, 0, 0, (*EDGE, 192)),
    "aligned": (4096, 63, 255, (129, 145, 151, 187, 172)),
    "early": (4096, 13, 165, (129, 0, 145, 31, 151, 126, 187, 172)),
    "late": (4096, 13, 165, (*EDGE, 130, 155, 191, 4096)),
    "long": (8192, 62, 255, (*EDGE, 186, 128, 8192, 130)),
    "stride": (311, 7, 0, tuple(range(130, 192, 4))),
    "mixed": (311, 7, 0, (130, 12, 311, 304, 175, 118, 191, 172, 49, 257, 301, 0)),
}


def programs():
    return {(mode,name):records.payload(width,hits,offset,key)
            for mode in images.MODES for name,(width,offset,key,hits) in CASES.items()}


def run(work,prior,cpu):
    source = work/"repeat"
    folder = work/"varied"
    meta = records.inputs(source,prior,False)
    rows = programs()
    meta["cases"] = {k:[digest(v.packet),digest(a)] for (_,k),(v,a) in rows.items()}
    meta["variation"] = digest(Path(__file__).read_bytes())
    for key,entry in meta["programs"].items():
        path = folder/key/"program"
        if cpu is not None:
            path.parent.mkdir(parents=True)
            shutil.copy(source/key/"program",path)
        require(digest(path.read_bytes())==entry["image"],"different record parser")
    single_search.run(folder,rows,SEEDS,meta,cpu)


def export(work,folder):
    source = work/"varied"
    report = json.loads((source/"results.json").read_bytes())
    original = json.loads((folder/"programs.json").read_bytes())["inputs"]
    require(all(report["inputs"][k]==v for k,v in original.items() if k!="cases"),
            "unexpected change in parser or toolchain")
    report["host"] = {str(s):scan_checks.conditions(source/str(s)/"host.json") for s in SEEDS}
    with lzma.open(folder/"varied.xz","xb",preset=2) as stream:
        for seed in SEEDS:
            raw = gzip.decompress((source/str(seed)/"samples.gz").read_bytes())
            require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"bad program archive")
            stream.write(raw+b"\n")
    (folder/"varied.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")


def replay(folder):
    report = json.loads((folder/"varied.json").read_bytes())
    require(report["inputs"]["variation"]==digest(Path(__file__).read_bytes()),"changed generator")
    with lzma.open(folder/"varied.xz","rb") as stream:
        mask_replay.program_replay(stream,report,sys.modules[__name__])
        require(stream.read(1)==b"","extra timing data")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--collect",type=int,metavar="CPU")
    action.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--archive",type=Path,default=PUBLISHED)
    args = cli.parse_args()
    if args.collect is not None or args.export:
        require(args.work and args.prior,"specify prior checkout and work folder")
        run(args.work.resolve(),args.prior.resolve(),args.collect)
        if args.export:
            export(args.work,args.archive)
    if args.collect is None:
        replay(args.archive)
