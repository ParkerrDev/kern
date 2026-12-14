"""Recompute slice call observations using the original samples."""
import argparse
import json
import lzma
from pathlib import Path

from . import ROOT, argument_records, argument_windows, digest, four_fields, images
from . import mask_replay, triple_replay, window_comparisons
from ..contract import require

HISTORY = ROOT/"history/arguments"
STUDIES = {"windows":argument_windows,"fields":four_fields,"records":argument_records}
FILES = ["samples.xz",*(name+".json" for name in STUDIES)]


def hashes(folder):
    return {f:digest((folder/f).read_bytes()) for f in FILES}


def export(folder,dest):
    dest.mkdir(parents=True)
    sizes = {}
    with lzma.open(dest/"samples.xz","xb",preset=2) as out:
        for name,study in STUDIES.items():
            root = folder/("windows-run" if name=="windows" else name)
            data = (root/"results.json").read_bytes()
            report = json.loads(data)
            builder = four_fields if name=="fields" else window_comparisons
            for key,record in report["inputs"]["programs"].items():
                mode,peer = key.split("/")
                src = root/key/images.SOURCES["Kern" if peer=="Prior" else peer].name
                image = (root/key/"program").read_bytes()
                require(src.read_text()==builder.source(peer,mode) and
                        record==dict(image=digest(image),source=digest(src.read_bytes())),
                        "changed executable or source")
                sizes[name+"/"+key] = len(image)
            for seed,notes in zip(study.SEEDS,report["observations"],strict=True):
                triple_replay.export_run(root,study,report,seed,notes,out)
            (dest/(name+".json")).write_bytes(data)
    receipt = dict(sha256=hashes(dest),bytes=sizes)
    (dest/"receipts.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")


def replay(folder):
    receipt = json.loads((folder/"receipts.json").read_bytes())
    require(receipt["sha256"]==hashes(folder),"changed timing files")
    with lzma.open(folder/"samples.xz","rb") as source:
        for name,study in STUDIES.items():
            report = json.loads((folder/(name+".json")).read_bytes())
            mask_replay.program_replay(source,report,study)
            print(name,"answers, intervals and verdicts matched",flush=True)
        require(not source.read(1),"trailing timing data")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,metavar=("RUN","DEST"),type=Path)
    args = cli.parse_args()
    if args.export:
        export(*args.export)
        replay(args.export[1])
    else:
        replay(HISTORY)
