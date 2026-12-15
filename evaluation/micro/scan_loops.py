"""Check the 128-call search regressions in unchanged record parsers."""
import argparse
import gzip
import json
import lzma
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace

from . import ROOT, digest, images, mask_replay, private_replay, scan_checks
from . import scan_records, scan_restart, single_search, two_fields
from ..contract import require

PUBLISHED = ROOT/"history/scan_loops"
SEEDS = {"programs":(19540771,35293987), "controls":(82749371,51348103)}
# Keep adjacent records in the same 1 MiB input buffer as the original study.
CASES = {f"128-{w}-{p}":(w,(p,)*128) for w in (256,4096) for p in (127,128,191,192,w)}
CASES.update({
    "128-8191-128": (8191,(128,)*128),
    "7-131072-128": (131072,(128,)*7),
    "stride": (311,tuple(128+i%64 for i in range(128))),
    "mixed": (311,(131,144,159,176,0,127,191,192,311,24,200,65,1,310,63,150)*8),
})


def programs(group):
    modes = ("prepared",) if group=="controls" else images.MODES
    return {(m,k):scan_records.payload(w,hits) for k,(w,hits) in CASES.items() for m in modes}


def check_images(meta):
    original = json.loads((scan_restart.PUBLISHED/"programs.json").read_bytes())["reports"]["0"]["inputs"]
    for key in ("programs","libc","study","modules"):
        require(meta[key]==original[key],"record parser drift in "+key)
    return original["trace"]["scans"]


def trace(root,rows,scans):
    emulator = shutil.which("qemu-x86_64-static") or shutil.which("qemu-x86_64")
    require(emulator,"missing x86 emulator")
    runs = {}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for name in ("Kern","Prior"):
            image = root/"process"/name/"program"
            pin = scans["process/"+name]
            start = pin["offset"]
            code = image.read_bytes()[start:start+pin["size"]]
            require(digest(code)==pin["sha256"],"unexpected search helper")
            runs[name] = {}
            for key,(_,hits) in CASES.items():
                pcs = scan_checks.executed(emulator,image,*rows["process",key],Path(tmp)/"trace")
                part = {pc-start:n for pc,n in pcs.items() if start<=pc<start+len(code)}
                require(part[0]==len(hits),"wrong number of calls")
                def count(op):
                    return sum(n for pc,n in part.items() if code.startswith(op,pc))
                runs[name][key] = dict(calls=part[0],instructions=sum(part.values()),
                                       cpuid=count(b"\x0f\xa2"),xgetbv=count(b"\x0f\x01\xd0"))
    return dict(runs=runs,emulator=digest(Path(emulator).read_bytes()))


def run(work,prior,cpu):
    root = work/"programs"
    meta = scan_records.inputs(root,prior,cpu is not None)
    meta["trace"] = trace(root,programs("programs"),check_images(meta))
    meta["runner"] = digest(Path(__file__).read_bytes())
    for group,seeds in SEEDS.items():
        copies = group=="controls"
        if copies:
            single_search.copies(root,work/group,meta,cpu is not None)
            meta = dict(meta,copies=single_search.COPIES)
        rows = programs(group)
        meta["cases"] = {k:[digest(v.packet),digest(a)] for (_,k),(v,a) in rows.items()}
        single_search.run(work/group,rows,seeds,meta,cpu,copies)


def export(work,folder):
    folder.mkdir(parents=True)
    reports = {}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for group,seeds in SEEDS.items():
            root = work/group
            report = json.loads((root/"results.json").read_bytes())
            report["host"] = {}
            for seed in seeds:
                path = root/str(seed)
                report["host"][str(seed)] = scan_checks.conditions(path/"host.json")
                raw = gzip.decompress((path/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"bad timing archive")
                stream.write(raw+b"\n")
            reports[group] = report
    data = dict(sha256=digest((folder/"samples.xz").read_bytes()),reports=reports)
    (folder/"programs.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    require(data["sha256"]==digest((folder/"samples.xz").read_bytes()),"changed timing data")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for group,seeds in SEEDS.items():
            report = data["reports"][group]
            check_images(report["inputs"])
            require(report["inputs"]["runner"]==digest(Path(__file__).read_bytes()),"changed study")
            study = SimpleNamespace(programs=lambda:programs(group),SEEDS=seeds)
            names = two_fields.NAMES
            try:
                if group=="controls":
                    require(report["inputs"]["copies"]==single_search.COPIES,"different controls")
                    two_fields.NAMES = tuple(single_search.COPIES)
                    outcomes = {k:single_search.decision(report["verdicts"],"prepared/"+k) for k in CASES}
                    require(report["outcomes"]==outcomes,"changed duplicate verdict")
                mask_replay.program_replay(stream,report,study)
            finally:
                two_fields.NAMES = names
            print(group,"replayed")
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
