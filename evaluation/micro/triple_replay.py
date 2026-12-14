"""Check local host receipts and export or replay both comparison layouts."""
import argparse
import gzip
import json
import lzma
from pathlib import Path

from . import ROOT, digest, four_fields, images, mask_replay, private_replay
from . import triple_windows, two_fields, window_comparisons
from ..contract import require

HISTORY = ROOT/"history/triple"
STUDIES = {"fields":four_fields, "windows":triple_windows}
SAMPLES = "samples.xz"


def export_run(root, study, report, seed, observed, out):
    notes, cells = two_fields.replay(root,study.programs(),seed,report["inputs"])
    require(notes==observed,"changed observation")
    index = study.SEEDS.index(seed)
    require(cells=={k:v[index] for k,v in report["measurements"].items()},"interval drift")
    raw = gzip.decompress((root/str(seed)/"samples.gz").read_bytes())
    require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw and
            digest(raw)==notes["samples"],"invalid program records")
    for _,_,_,results in json.loads(raw):
        for _,item in results:
            keys = {"output","exit","prepared_ns","wall_ns","user_us","system_us","maxrss_kib"}
            require(set(item)==keys and all(item[k] is None or type(item[k]) is int
                    for k in keys-{"output"}),"unexpected program data")
    out.write(raw+b"\n")


def export(folder,dest):
    dest.mkdir(parents=True)
    sizes = {}
    with lzma.open(dest/SAMPLES,"xb",preset=2) as out:
        for name,study in STUDIES.items():
            root = folder/("windows-run" if name=="windows" else name)
            data = (root/"results.json").read_bytes()
            report = json.loads(data)
            for key,record in report["inputs"]["programs"].items():
                mode,peer = key.split("/")
                builder = window_comparisons if name=="windows" else study
                src = root/key/images.SOURCES["Kern" if peer=="Prior" else peer].name
                image = (root/key/"program").read_bytes()
                require(src.read_text()==builder.source(peer,mode) and
                        record==dict(image=digest(image),source=digest(src.read_bytes())),
                        "changed executable or source")
                sizes[name+"/"+key] = len(image)
            for seed,notes in zip(study.SEEDS,report["observations"],strict=True):
                export_run(root,study,report,seed,notes,out)
            (dest/(name+".json")).write_bytes(data)
    files = [SAMPLES,*(name+".json" for name in STUDIES)]
    receipt = dict(sha256={f:digest((dest/f).read_bytes()) for f in files},bytes=sizes)
    (dest/"receipts.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")


def check_files(folder):
    receipt = json.loads((folder/"receipts.json").read_bytes())
    files = [SAMPLES,*(name+".json" for name in STUDIES)]
    require(receipt["sha256"]=={f:digest((folder/f).read_bytes()) for f in files},
            "changed timing archive or report")
    return receipt["bytes"]


def replay(folder):
    check_files(folder)
    with lzma.open(folder/SAMPLES,"rb") as source:
        for name,study in STUDIES.items():
            report = json.loads((folder/(name+".json")).read_bytes())
            mask_replay.program_replay(source,report,study)
            print(folder.name,name,"answers, intervals and verdicts matched",flush=True)
        require(not source.read(1),"unexpected trailing data")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,metavar=("RUN","DEST"),type=Path)
    args = cli.parse_args()
    if args.export:
        export(*args.export)
        replay(args.export[1])
    else:
        for layout in ("ordered","compact"):
            replay(HISTORY/layout)
