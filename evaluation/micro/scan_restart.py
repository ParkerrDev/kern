"""Compare the third SSE2 search group with the earlier aligned restart."""
import argparse
import gzip
import json
import lzma
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace

from . import ROOT, bounded_edges, bounded_search as base, digest, images, mask_replay
from . import private_replay, scan_batch, scan_checks, scan_records, single_search
from ..contract import require

PUBLISHED = ROOT/"history/scan_restart"
COUNTS = (2,3,4,0)  # Zero selects the variable-count programs.


def cases(n):
    end = base.LIMITS[n]
    rows = bounded_edges.cases(n)
    for width,hit in ((256,127),(311,151),(4096,191),(4096,192),(8192,2048),(end,end)):
        rows[f"{width}-{hit}"] = (width,hit)
    return rows


def programs(n):
    if not n:
        return scan_records.programs()
    return {(mode,key):scan_records.payload(width,[hit]*n,offset=37,key=255)
            for mode in images.MODES for key,(width,hit) in cases(n).items()}


def seeds(n):
    return base.seeds(n) if n else scan_records.SEEDS


def extract(tmp,image,source,n,prior):
    path = source/"native/task/runtime.s"
    if n:
        text = path.read_text()
        marker = ".macro tx_advance site"
        text = images.insert(text,marker,".equ TX_SHORT_TASK,1\n"+marker)
        adjust = "128" if prior else "TX_SCAN_PREFIX"
        text = images.insert(text,f"    cmp rcx,8192-{adjust}",
                             f"    cmp rcx,{base.LIMITS[n]+1}-{adjust}")
        path = tmp/"source.s"
        path.write_text(text)
    pin = scan_batch.extract(tmp,path,"scan",image,private=True)
    blob = (tmp/"scan.bin").read_bytes()
    return dict(**pin,offset=image.index(blob)),blob


def trace(root,prior,n,meta):
    emulator = shutil.which("qemu-x86_64-static") or shutil.which("qemu-x86_64")
    require(emulator,"missing x86 emulator")
    scans = {}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for mode in images.MODES:
            for name,source in (("Prior",prior),("Kern",images.PROJECT)):
                key = mode+"/"+name
                path = root/key/"program"
                raw = path.read_bytes()
                require(digest(raw)==meta["programs"][key]["image"],"different executable")
                info,blob = extract(Path(tmp),raw,source,n,name=="Prior")
                scans[key] = info
                if mode!="process":
                    continue
                results = {}
                for (m,label),(req,answer) in programs(n).items():
                    if m!=mode:
                        continue
                    pcs = scan_checks.executed(emulator,path,req,answer,Path(tmp)/"trace")
                    start = info["offset"]
                    hits = [(pc-start,k) for pc,k in pcs.items() if start<=pc<start+len(blob)]
                    require(pcs[start]==(n or int(label.split("-")[0])),"unexpected search count")
                    def count(opcode):
                        return sum(k for pc,k in hits if blob.startswith(opcode,pc))
                    results[label] = dict(calls=pcs[start],instructions=sum(k for _,k in hits),
                                          cpuid=count(b"\x0f\xa2"),xgetbv=count(b"\x0f\x01\xd0"))
                info["sites"] = results
    return dict(scans=scans,emulator=digest(Path(emulator).read_bytes()))


def run(work,prior,cpu):
    for n in COUNTS:
        root = work/str(n)
        inputs = programs(n)
        if n:
            meta = base.inputs(root,prior,n,cpu is not None)
            meta["cases"] = {k:[digest(v.packet),digest(a)] for (_,k),(v,a) in inputs.items()}
        else:
            meta = scan_records.inputs(root,prior,cpu is not None)
        meta["runner"] = digest(Path(__file__).read_bytes())
        meta["trace"] = trace(root,prior,n,meta)
        single_search.run(root,inputs,seeds(n),meta,cpu)


def export(work,folder):
    folder.mkdir(parents=True,exist_ok=True)
    reports = {}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for n in COUNTS:
            path = work/str(n)
            row = json.loads((path/"results.json").read_bytes())
            row["host"] = {}
            for seed in seeds(n):
                run = path/str(seed)
                row["host"][str(seed)] = scan_checks.conditions(run/"host.json")
                raw = gzip.decompress((run/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"bad program archive")
                stream.write(raw+b"\n")
            reports[str(n)] = row
    data = dict(sha256=digest((folder/"samples.xz").read_bytes()),reports=reports)
    (folder/"programs.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    require(digest((folder/"samples.xz").read_bytes())==data["sha256"],"changed samples")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for n in COUNTS:
            report = data["reports"][str(n)]
            require(report["inputs"]["runner"]==digest(Path(__file__).read_bytes()),"study drift")
            study = SimpleNamespace(programs=lambda i=n:programs(i),SEEDS=seeds(n))
            mask_replay.program_replay(stream,report,study)
            print(n,"field program pairs replayed")
        require(stream.read(1)==b"","extra samples")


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
